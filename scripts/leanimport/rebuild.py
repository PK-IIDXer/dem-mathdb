"""Rebuild imported Lean statements with DEM's ordinary proof kernel.

This is the N11-C M3 experiment.  It deliberately lives outside the seed and
the importer: callers run it against a writable copy of the ``lean_vocabulary``
snapshot after the checked statements have been imported.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from dem.db.models import (
    Axiom,
    AxiomSystem,
    ImportRecord,
    InferenceRule,
    Proof,
    ProofStep,
    Theorem,
)
from dem.db.seed_labels import definition_axiom_name
from dem.db.seeds._lean_kit import Derivation, LeanKit
from dem.db.seeds.lean_foundation import LEAN_CHOICE_AXIOM, LEAN_CHOICE_COUNTERPART
from dem.errors import ProofValidationError, ValidationError
from webapi.schemas import AxiomComparisonOut


STEP_LIMIT = 10_000
MANDATORY = (
    "of_not_not",
    "imp_iff_not_or",
    "Set.nontrivial_pair",
    "Set.subset_union_left",
)
OPTIONAL = ("Nat.lt_irrefl", "inv_ne_zero", "mul_inv_cancel_left")

# Stage 2-B adds explicit IsSet guards; old set recipes took 49 / 25 steps.
EXPECTED_STATEMENTS = {'Set.nontrivial_pair': '∀ x. (IsSet(x)) → (∀ y. (IsSet(y)) → (y ∈ x) → (∀ z. '
                        '(IsSet(z)) → (z ∈ x) → (¬(y = z)) → '
                        '(Nontrivial[zf](∪[zf]({}[zf](y), {}[zf](z))))))',
 'of_not_not': '(¬(¬(φ))) → φ',
 'imp_iff_not_or': '(φ → ψ) ↔ ((¬(φ)) ∨ ψ)',
 'Set.subset_union_left': '∀ x. (IsSet(x)) → (∀ y. (IsSet(y)) → (⊆[zf](y, x)) → (∀ z. '
                          '(IsSet(z)) → (⊆[zf](z, x)) → (⊆[zf](y, ∪[zf](y, z)))))'}

# The featured Lean/DEM axiom-dependency comparisons, written onto the import
# record once the DEM proof is verified (public-phase1 §15).  The theorem panel
# shows exactly these records' comparisons and names no axiom itself.
AXIOM_COMPARISONS = {
    "of_not_not": AxiomComparisonOut(
        lean="選択公理に依存",
        lean_axiom=LEAN_CHOICE_AXIOM,
        lean_axiom_note="排中律を選択公理から導くため",
        dem="選択公理なし・排中律のみ",
        dem_unused_axiom=LEAN_CHOICE_COUNTERPART,
    ),
}


@dataclass(frozen=True)
class RebuildResult:
    declaration: str
    theorem_id: int
    proof_id: int
    status: str
    own_steps: int
    own_step_kinds: dict[str, int]
    own_rule_kinds: dict[str, int]
    prerequisite_proofs: int
    prerequisite_steps: int
    definition_axioms: list[str]
    used_axioms: list[str]
    lean_axioms: list[str]
    valid_in_system: dict[str, bool]


Builder = Callable[[Derivation], None]


def _double_negation_elimination(d: Derivation, proposition: str) -> int:
    """Derive ``¬¬P → P`` directly from Peirce and intuitionistic axioms."""
    not_p = f"¬({proposition})"
    not_not_p = f"¬({not_p})"
    raw_not_p = f"({proposition}) → ⊥"

    assumed_double = d.assume(not_not_p)
    assumed_raw_not = d.assume(raw_not_p)
    raw_to_not = d.ax("not_intro", {"φ": proposition})
    proved_not = d.mp(assumed_raw_not, raw_to_not)
    double_to_raw = d.ax("not_elim", {"φ": not_p})
    not_to_bottom = d.mp(assumed_double, double_to_raw)
    bottom = d.mp(proved_not, not_to_bottom)
    explosion = d.ax("bottom_elim", {"φ": proposition})
    proved = d.mp(bottom, explosion)
    raw_not_to_p = d.disch(assumed_raw_not, proved)
    peirce = d.ax("peirce", {"φ": proposition, "ψ": "⊥"})
    proved_again = d.mp(raw_not_to_p, peirce)
    return d.disch(assumed_double, proved_again)


def _build_of_not_not(d: Derivation) -> None:
    _double_negation_elimination(d, "φ")


def _excluded_middle(d: Derivation, proposition: str) -> int:
    """Derive ``P ∨ ¬P`` from formula-resolved intuitionistic axioms and Peirce."""
    not_p = f"¬({proposition})"
    excluded = f"({proposition}) ∨ ({not_p})"
    not_excluded = f"¬({excluded})"

    assumed_not_em = d.assume(not_excluded)
    assumed_p = d.assume(proposition)
    em_from_p = d.rule("or_left", {"φ": proposition, "ψ": not_p}, args=(assumed_p,))
    not_em_to_bot = d.mp(assumed_not_em, d.ax("not_elim", {"φ": excluded}))
    bot_from_p = d.mp(em_from_p, not_em_to_bot)
    p_to_bot = d.disch(assumed_p, bot_from_p)
    proved_not_p = d.mp(p_to_bot, d.ax("not_intro", {"φ": proposition}))
    em_from_not_p = d.rule("or_right", {"φ": proposition, "ψ": not_p}, args=(proved_not_p,))
    bot_from_not_em = d.mp(em_from_not_p, not_em_to_bot)
    not_em_to_bot_imp = d.disch(assumed_not_em, bot_from_not_em)
    double = d.mp(not_em_to_bot_imp, d.ax("not_intro", {"φ": not_excluded}))
    elimination = _double_negation_elimination(d, excluded)
    return d.mp(double, elimination)


def _build_imp_iff_not_or(d: Derivation) -> None:
    em_phi = _excluded_middle(d, "φ")

    assumed_imp = d.assume("φ → ψ")
    assumed_phi = d.assume("φ")
    proved_psi = d.mp(assumed_phi, assumed_imp)
    disj_from_phi = d.rule("or_right", {"φ": "¬(φ)", "ψ": "ψ"}, args=(proved_psi,))
    case_phi = d.disch(assumed_phi, disj_from_phi)
    assumed_not_phi = d.assume("¬(φ)")
    disj_from_not_phi = d.rule("or_left", {"φ": "¬(φ)", "ψ": "ψ"}, args=(assumed_not_phi,))
    case_not_phi = d.disch(assumed_not_phi, disj_from_not_phi)
    disj = d.rule(
        "or_elim",
        {"φ": "φ", "ψ": "¬(φ)", "χ": "(¬(φ)) ∨ ψ"},
        args=(case_phi, case_not_phi, em_phi),
    )
    forward = d.disch(assumed_imp, disj)

    assumed_or = d.assume("(¬(φ)) ∨ ψ")
    assumed_not_phi2 = d.assume("¬(φ)")
    assumed_phi2 = d.assume("φ")
    bot = d.mp(assumed_phi2, d.mp(assumed_not_phi2, d.ax("not_elim", {"φ": "φ"})))
    psi_from_bot = d.mp(bot, d.ax("bottom_elim", {"φ": "ψ"}))
    back_case1 = d.disch(assumed_not_phi2, d.disch(assumed_phi2, psi_from_bot))
    assumed_psi2 = d.assume("ψ")
    assumed_phi3 = d.assume("φ")
    back_case2 = d.disch(assumed_psi2, d.disch(assumed_phi3, assumed_psi2))
    imp_from_or = d.rule(
        "or_elim",
        {"φ": "¬(φ)", "ψ": "ψ", "χ": "φ → ψ"},
        args=(back_case1, back_case2, assumed_or),
    )
    backward = d.disch(assumed_or, imp_from_or)
    d.rule("iff_intro", {"φ": "φ → ψ", "ψ": "(¬(φ)) ∨ ψ"}, args=(forward, backward))


def _build_nontrivial_pair(d: Derivation) -> None:
    from dem.db.seeds.lean_vocabulary import _LeanVocabularySeeder, is_set, SINGLETON, BINARY_UNION
    v = _LeanVocabularySeeder(d.kit.session)
    pair = f"{BINARY_UNION}({SINGLETON}(y), {SINGLETON}(z))"
    sx, sy = d.assume(is_set("x")), d.assume(is_set("y"))
    hy = d.assume("y ∈ x")
    sz = d.assume(is_set("z"))
    hz = d.assume("z ∈ x")
    neq = d.assume("¬(y = z)")
    single_sets = [v.function_sethood(d, SINGLETON, (term,)) for term in ("y", "z")]
    members = []
    for index, (term, term_set) in enumerate((("y", sy), ("z", sz))):
        eq = d.ax("eq_refl", terms={"x": term})
        eligible = v.eligible(d, term, term_set)
        rhs = d.conjunction(eligible, eq)
        characterized = v.function_member(d, SINGLETON, (term,), term)
        member = d.iff_mp(characterized, rhs, f"{term} ∈ {SINGLETON}({term})",
                          f"(∃ i. {term} ∈ i) ∧ ({term} = {term})", reverse=True)
        left, right = f"{term} ∈ {SINGLETON}(y)", f"{term} ∈ {SINGLETON}(z)"
        branch = d.rule("or_left" if index == 0 else "or_right", {"φ": left, "ψ": right}, args=(member,))
        characterized = v.function_member(d, BINARY_UNION,
            (f"{SINGLETON}(y)", f"{SINGLETON}(z)"), term, single_sets)
        members.append(d.iff_mp(characterized, branch, f"{term} ∈ {pair}",
                               f"({left}) ∨ ({right})", reverse=True))
    zbody = f"IsSet(u) ∧ ((u ∈ {pair}) ∧ (¬(y = u)))"
    zproof = d.conjunction(sz, d.conjunction(members[1], neq))
    ez = d.exists_intro("u", zbody, "z", zproof)
    ybody = f"IsSet(u) ∧ ((u ∈ {pair}) ∧ (∃ w. IsSet(w) ∧ ((w ∈ {pair}) ∧ (¬(u = w)))))"
    ey = d.exists_intro("u", ybody, "y", d.conjunction(sy, d.conjunction(members[0], ez)))
    pair_set = v.function_sethood(d, BINARY_UNION, (f"{SINGLETON}(y)", f"{SINGLETON}(z)"))
    rhs = d.conjunction(pair_set, ey)
    definition = d.inst(d.ax(definition_axiom_name("Nontrivial[zf]")), pair)
    result = d.iff_mp(definition, rhs, f"Nontrivial[zf]({pair})", f"IsSet({pair}) ∧ (∃ u. {ybody})", reverse=True)
    result = d.disch(neq, result)
    result = d.gen(d.disch(sz, d.disch(hz, result)), "z")
    result = d.gen(d.disch(sy, d.disch(hy, result)), "y")
    d.gen(d.disch(sx, result), "x")


def _build_subset_union_left(d: Derivation) -> None:
    from dem.db.seeds.lean_vocabulary import _LeanVocabularySeeder, is_set, SUBSET, BINARY_UNION
    v = _LeanVocabularySeeder(d.kit.session)
    union = f"{BINARY_UNION}(y, z)"
    sx, sy = d.assume(is_set("x")), d.assume(is_set("y"))
    sub_y = d.assume(f"{SUBSET}(y, x)")
    sz = d.assume(is_set("z"))
    sub_z = d.assume(f"{SUBSET}(z, x)")
    su = d.assume(is_set("u"))
    member = d.assume("u ∈ y")
    branch = d.rule("or_left", {"φ": "u ∈ y", "ψ": "u ∈ z"}, args=(member,))
    characterized = v.function_member(d, BINARY_UNION, ("y", "z"), "u", (sy, sz))
    result = d.iff_mp(characterized, branch, f"u ∈ {union}", "(u ∈ y ∨ u ∈ z)", reverse=True)
    result = d.gen(d.disch(su, d.disch(member, result)), "u")
    union_set = v.function_sethood(d, BINARY_UNION, ("y", "z"))
    rhs = d.conjunction(sy, d.conjunction(union_set, result))
    definition = d.inst_all(d.ax(definition_axiom_name(SUBSET)), ("y", union))
    rhs_text = f"{is_set('y')} ∧ ({is_set(union)} ∧ (∀ u. ({is_set('u')} → u ∈ y → u ∈ {union})))"
    result = d.iff_mp(definition, rhs, f"{SUBSET}(y, {union})", rhs_text, reverse=True)
    result = d.gen(d.disch(sz, d.disch(sub_z, result)), "z")
    result = d.gen(d.disch(sy, d.disch(sub_y, result)), "y")
    d.gen(d.disch(sx, result), "x")


BUILDERS: dict[str, Builder] = {
    "of_not_not": _build_of_not_not,
    "imp_iff_not_or": _build_imp_iff_not_or,
    "Set.nontrivial_pair": _build_nontrivial_pair,
    "Set.subset_union_left": _build_subset_union_left,
}


def _imported_theorem(session: Session, declaration: str) -> Theorem:
    theorem = session.scalar(
        select(Theorem)
        .join(ImportRecord, ImportRecord.theorem_id == Theorem.id)
        .where(ImportRecord.declaration == declaration)
    )
    if theorem is None:
        raise ValidationError(f"imported declaration {declaration!r} is absent")
    return theorem


def _step_counts(session: Session, proof_id: int) -> dict[str, int]:
    counts = Counter(
        session.scalars(select(ProofStep.step_kind).where(ProofStep.proof_id == proof_id))
    )
    return {
        "axiom": counts["axiom"],
        "theorem": counts["theorem"],
        "rule": counts["rule"],
        "premise": counts["premise"],
        "assumption": counts["assumption"],
    }


def _rule_counts(session: Session, proof_id: int) -> dict[str, int]:
    rows = session.execute(
        select(InferenceRule.kind, func.count())
        .join(ProofStep, ProofStep.inference_rule_id == InferenceRule.id)
        .where(ProofStep.proof_id == proof_id)
        .group_by(InferenceRule.kind)
        .order_by(InferenceRule.kind)
    )
    return {kind: int(count) for kind, count in rows}


def _prerequisite_metrics(session: Session, proof_id: int) -> tuple[int, int]:
    seen: set[int] = set()
    pending = list(
        session.scalars(
            select(ProofStep.applied_proof_id).where(
                ProofStep.proof_id == proof_id,
                ProofStep.applied_proof_id.is_not(None),
            )
        )
    )
    while pending:
        current = pending.pop()
        if current is None or current == proof_id or current in seen:
            continue
        seen.add(current)
        pending.extend(
            session.scalars(
                select(ProofStep.applied_proof_id).where(
                    ProofStep.proof_id == current,
                    ProofStep.applied_proof_id.is_not(None),
                )
            )
        )
    steps = session.scalar(
        select(func.count()).select_from(ProofStep).where(ProofStep.proof_id.in_(seen))
    ) if seen else 0
    return len(seen), int(steps or 0)


def _record_axiom_comparison(
    session: Session,
    record: ImportRecord | None,
    used_axioms: Sequence[Axiom],
    comparison: AxiomComparisonOut,
) -> None:
    """Write a comparison only when the data bears out both of its sides.

    ``used_axioms`` are those of the statement's verified DEM proof.
    """
    if record is None:
        return  # Nothing displays a comparison without the import record.
    if comparison.lean_axiom not in json.loads(record.source_axioms):
        raise ValidationError(
            f"{record.declaration} does not depend on {comparison.lean_axiom} in Lean"
        )
    if session.scalar(select(Axiom.id).where(Axiom.name == comparison.dem_unused_axiom)) is None:
        raise ValidationError(f"axiom {comparison.dem_unused_axiom!r} is absent")
    if any(axiom.name == comparison.dem_unused_axiom for axiom in used_axioms):
        raise ValidationError(
            f"the DEM proof of {record.declaration} uses {comparison.dem_unused_axiom}"
        )
    record.axiom_comparison = comparison.model_dump_json()
    session.flush()


def rebuild_theorem(
    session: Session,
    theorem: Theorem,
    declaration: str,
    *,
    enforce_statement: bool = True,
    step_limit: int = STEP_LIMIT,
) -> RebuildResult:
    if declaration not in BUILDERS:
        raise ValidationError(f"no M3 proof recipe for {declaration!r}")
    kit = LeanKit(session)
    actual = kit.show(theorem.conclusion_formula_id)
    if enforce_statement and actual != EXPECTED_STATEMENTS[declaration]:
        raise ValidationError(
            f"statement gate rejected {declaration}: expected "
            f"{EXPECTED_STATEMENTS[declaration]!r}, got {actual!r}"
        )
    verified = kit.verified_proof(theorem)
    if verified is not None:
        proof = verified
    else:
        proof = kit.proofs.create_proof(theorem.id, remarks="N11-C M3 rebuild")
        derivation = Derivation(kit, proof.id)
        BUILDERS[declaration](derivation)
        if len(derivation.records) > step_limit:
            raise ValidationError(
                f"{declaration} exceeded the {step_limit}-step M3 stop limit"
            )
        kit.proofs.validate(proof.id)
    proof = kit.proofs.get(proof.id)
    counts = _step_counts(session, proof.id)
    prerequisites, prerequisite_steps = _prerequisite_metrics(session, proof.id)
    systems = list(session.scalars(select(AxiomSystem).order_by(AxiomSystem.id)))
    used_axioms = kit.proofs.list_used_axioms(proof.id)
    record = session.scalar(
        select(ImportRecord).where(
            ImportRecord.theorem_id == theorem.id,
            ImportRecord.declaration == declaration,
        )
    )
    comparison = AXIOM_COMPARISONS.get(declaration)
    if comparison is not None:
        _record_axiom_comparison(session, record, used_axioms, comparison)
    return RebuildResult(
        declaration=declaration,
        theorem_id=theorem.id,
        proof_id=proof.id,
        status=proof.status,
        own_steps=sum(counts.values()),
        own_step_kinds=counts,
        own_rule_kinds=_rule_counts(session, proof.id),
        prerequisite_proofs=prerequisites,
        prerequisite_steps=prerequisite_steps,
        definition_axioms=[
            axiom.name for axiom in used_axioms if axiom.name.endswith(" 定義公理")
        ],
        used_axioms=[axiom.name for axiom in used_axioms],
        lean_axioms=json.loads(record.source_axioms) if record is not None else [],
        valid_in_system={
            system.name: kit.proofs.is_valid_in_system(proof.id, system.id)
            for system in systems
        },
    )


def rebuild_imported(
    session: Session, declarations: Sequence[str] = MANDATORY
) -> list[RebuildResult]:
    results = []
    for declaration in declarations:
        results.append(
            rebuild_theorem(session, _imported_theorem(session, declaration), declaration)
        )
    return results


def _load_lean_metrics(
    analysis_path: Path | None,
    extract_path: Path | None,
    depth_path: Path | None,
) -> dict[str, dict[str, Any]]:
    metrics: dict[str, dict[str, Any]] = {}
    extract_by_sample: dict[int, dict[str, Any]] = {}
    if extract_path is not None:
        extract_rows = json.loads(extract_path.read_text(encoding="utf-8"))
        extract_by_sample = {int(row["sample_id"]): row for row in extract_rows}
    if analysis_path is not None:
        analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
        for row in analysis["rows"]:
            name = row.get("name")
            if name not in MANDATORY + OPTIONAL:
                continue
            extracted = extract_by_sample.get(int(row["sample_id"]), {})
            tactics = extracted.get("tactics", {})
            metrics[name] = {
                "proof_term_constants": row.get("proof_direct_size"),
                "proof_cone_size": row.get("proof_closure_size"),
                "proof_cone_kinds": row.get("proof_closure_kinds"),
                "tactic_count": sum(int(count) for count in tactics.values()),
                "tactics": tactics,
                "defeq_tactics": extracted.get("defeq_tactics", []),
                "proof_lines": extracted.get("proof_lines"),
            }
    if depth_path is not None:
        for row in json.loads(depth_path.read_text(encoding="utf-8")):
            metrics.setdefault(row["name"], {}).update(row)
    return metrics


def measurement_payload(
    results: Sequence[RebuildResult],
    *,
    analysis_path: Path | None = None,
    extract_path: Path | None = None,
    depth_path: Path | None = None,
) -> dict[str, Any]:
    lean = _load_lean_metrics(analysis_path, extract_path, depth_path)
    return {
        "step_limit": STEP_LIMIT,
        "results": [
            {**asdict(result), "lean": lean.get(result.declaration)}
            for result in results
        ],
        "optional_not_rebuilt": {
            "Nat.lt_irrefl": (
                "omega induction is derivable from the current omega definition, but this "
                "branch has neither that theorem nor the natural-number transitivity lemmas "
                "needed to carry the argument; stage C arithmetic is not required"
            ),
            "inv_ne_zero": (
                "the structure encoding is sufficient to state the theorem, but the needed "
                "nonzero/inverse consequence is embedded in the right-nested "
                "IsGroupWithZero definition and has no reusable projection lemma"
            ),
            "mul_inv_cancel_left": (
                "the structure encoding is sufficient to state the theorem, but the "
                "associativity, identity, and inverse laws are embedded in the right-nested "
                "IsGroup definition and have no reusable projection lemmas"
            ),
        },
        "definitional_rewrites": {
            "of_not_not": ["Not: basic_not_intro / basic_not_elim"],
            "imp_iff_not_or": ["Not: basic_not_intro / basic_not_elim"],
            "Set.nontrivial_pair": [
                "singleton: {}[zf] definition plus membership lemma",
                "binary union: ∪[zf] definition plus membership lemma",
                "Set.Nontrivial: Nontrivial[zf] definition axiom",
            ],
            "Set.subset_union_left": [
                "binary union: ∪[zf] definition plus membership lemma",
                "Set.Subset: ⊆[zf] definition axiom",
            ],
        },
        "negative_controls": {
            "kernel_mutations": ["union_to_intersection", "reverse_subset"],
            "universe_rejections": {
                "Cardinal.lift_le": ["Cardinal", "Cardinal.instLE", "Cardinal.lift"],
                "Ordinal.lift_lift": ["Ordinal", "Ordinal.lift"],
                "small_of_injective": ["Small"],
            },
            "reflection": {
                "declaration": "Nat.even_add_one",
                "mechanism": "grind",
                "disposition": "not rebuilt: reflection is not a DEM proof import",
            },
            "statement_gate": {
                "declaration": "Rat.num_zero",
                "missing_constant": "Rat.num",
                "disposition": "no M3 conjecture exists",
            },
        },
    }


def _main() -> int:
    from scripts.leanimport.importer import _database_url

    parser = argparse.ArgumentParser()
    parser.add_argument("--database-url", required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--include-optional", action="store_true")
    parser.add_argument("--analysis", type=Path)
    parser.add_argument("--extract", type=Path)
    parser.add_argument("--depth", type=Path)
    args = parser.parse_args()
    engine = create_engine(_database_url(args.database_url))
    declarations = MANDATORY + OPTIONAL if args.include_optional else MANDATORY
    with Session(engine) as session, session.begin():
        results = rebuild_imported(session, declarations)
        payload = measurement_payload(
            results,
            analysis_path=args.analysis,
            extract_path=args.extract,
            depth_path=args.depth,
        )
    rendered = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
