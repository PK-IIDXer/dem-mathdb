"""Pinned statements and adversarial proof replays for the public integers."""

from dataclasses import replace
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from dem.db.models import AxiomSystem
from dem.db.models.inference import AxiomSystemMember
from dem.db.seeds._notation import validate_display_shapes
from dem.db.seeds.public_algebra import MONOID_DEFINITIONS, MULTIPLICATIVE_LAW, UNIT_GH
from dem.db.seeds.public_grothendieck_data import GROTH_DEFINITIONS, WITNESS
from dem.db.seeds.public_integers_data import (
    AGREE_M, DIST_M, DIST_M_LEFT, INTEGER_DEFINITIONS, PAIR_MULT, Q_MUL, STATEMENTS, Z_ADD,
)
from dem.errors import ConflictError, ProofValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.symbol import SymbolService
from dem.services.theorem import TheoremService
from dem.types import AssumptionStepInput, AxiomStepInput, PremiseStepInput, TheoremStepInput
from test_public_grothendieck import proof_path, replay
from test_public_relations_maps import assert_definition
from test_public_shared_variables import assert_ownership


SEED_PHASE = "public_integers"
SPEC = json.loads((Path(__file__).parent / "fixtures" / "public-integers-spec.json").read_text(encoding="utf-8"))
DEFINITIONS = {row[0]: row for row in MONOID_DEFINITIONS + GROTH_DEFINITIONS + INTEGER_DEFINITIONS}


def test_integer_statements(fresh_seeded_session):
    session = fresh_seeded_session
    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    assert_ownership(session, SEED_PHASE)
    systems = list(session.scalars(select(AxiomSystem).order_by(AxiomSystem.id)))
    assert [row.name for row in systems] == SPEC["systems"]
    assert [row["name"] for row in SPEC["definitions"]] == [row[0] for row in INTEGER_DEFINITIONS]
    for row in SPEC["definitions"]:
        assert_definition(session, row)
    assert [row["key"] for row in SPEC["theorems"]] == list(STATEMENTS)
    for row in SPEC["theorems"]:
        name, premises, conclusion = STATEMENTS[row["key"]]
        assert (name, premises, conclusion) == (row["name"], tuple(p["dss"] for p in row["premises"]), row["dss"])
        theorem = ts.get_by_name(name)
        proof, = ps.list_for_theorem(theorem.id)
        assert (theorem.public_id, theorem.status, proof.public_id, proof.status) == (
            row["id"], "proven", row["proof_id"], "verified",
        )
        formula = fs.get(theorem.conclusion_formula_id)
        actual_premises = [formula for _, formula in ts.list_premises(theorem.id)]
        assert (formula.hash, [p.hash for p in actual_premises]) == (row["hash"], [p["hash"] for p in row["premises"]])
        for text, record in zip((conclusion, *premises), (formula, *actual_premises), strict=True):
            tokens = fs.parse_text(text)[0]
            assert tokens == ps._tokens_for_formula(record.id) == fs.parse_text(fs.print_text(tokens))[0]
        assert len(ps.list_steps(proof.id)) == row["steps"] <= 200
        valid = [s.name for s in systems if ps.is_valid_in_system(proof.id, s.id)]
        assert valid == row["valid"] and {"ZF", "ZFC", "MK"} <= set(valid)
        used = sorted(ax.name for ax in ps.list_used_axioms(proof.id))
        assert used == row["axioms"]
        assert not {"ZF選択公理", "ZF冪集合公理"} & set(used)




def original_proof(session, key):
    theorem = TheoremService(session).get_by_name(STATEMENTS[key][0])
    proof, = ProofService(session).list_for_theorem(theorem.id)
    return proof


def verify_unmodified_copy(session, original):
    ts, fs, ps = TheoremService(session), FormulaService(session), ProofService(session)
    theorem = ts.get(original.theorem_id)
    premises = [formula.id for _, formula in ts.list_premises(theorem.id)]
    copy = ts.register(f"Unmodified replay of {theorem.name}", theorem.conclusion_formula_id, premises)
    candidate = ps.create_proof(copy.id, name="Integer proof replay control")
    for spec, tokens in ps.reconstruct_steps(original.id):
        ps.add_step(candidate.id, spec, fs.register(tokens).id)
    ps.validate(candidate.id)
    assert candidate.status == "verified"


@pytest.mark.content_mutation
@pytest.mark.parametrize(("symbol", "old", "new", "keys"), [
    pytest.param("GrRel", WITNESS, "op(M, a, d) = op(M, c, b)", ("IZ4",), id="GI-M1"),
    pytest.param("IsMonoidHom", f"({UNIT_GH} ∧ {MULTIPLICATIVE_LAW})", MULTIPLICATIVE_LAW, ("IZ5",), id="GI-M5"),
    pytest.param("ZPairMul", PAIR_MULT, "⟨,⟩((a · d) + (b · c), (a · c) + (b · d))", ("E4", "E6", "U1"), id="GI-M10"),
    pytest.param("ZPairMul", PAIR_MULT, "⟨,⟩((a · c) + (b · d), (a · d) + (b · d))", ("Z8",), id="GI-M11"),
    pytest.param("ℤ", f"{Z_ADD}, {Q_MUL}", f"{Q_MUL}, {Z_ADD}", ("Z2", "Z10"), id="GI-M12"),
    pytest.param("ιℤ", "GrMap(mag(ω, Add))", "GrMap(mag(ω, Mul))", ("E1",), id="GI-M13"),
    pytest.param("LeqZ", "⟨,⟩(x, y)", "⟨,⟩(y, x)", ("ZO1", "ZO9"), id="Z-M1"),
    pytest.param("LeqZ", "n ∈ ω", "n ∈ {}(0)", ("ZO7",), id="Z-M2"),
    pytest.param("ℤ", "LeqZ", "∅", ("ZO2", "ZO10"), id="Z-M3"),
    pytest.param("LeqN", "⟨,⟩(n, m)", "⟨,⟩(m, n)", ("NO10", "NO6"), id="Z-M4"),
    pytest.param("ordN", "LeqN", "LeqZ", ("NO2", "NO7"), id="Z-M5"),
])
def test_integer_definition_mutation(fresh_seeded_session, symbol, old, new, keys):
    session = fresh_seeded_session
    fs, ps, axs = FormulaService(session), ProofService(session), AxiomService(session)
    _, kind, params, body, _ = DEFINITIONS[symbol]
    assert body.count(old) == 1
    body = body.replace(old, new)
    term = f"{symbol}({', '.join(params)})" if params else symbol
    connector = "↔" if kind.__name__ == "PredicateDefinitionInput" else "="
    equation = f"({term} {connector} ({body}))"
    mutated = " ".join(f"∀ {param}." for param in params) + " " + equation if params else equation
    actual = axs.get_by_name(f"{symbol} 定義公理")
    formula = fs.register(fs.parse_text(mutated)[0])
    assert formula.hash != fs.get(actual.formula_id).hash
    changed = axs.register(f"Altered integer definition for {symbol}", formula.id)

    def mutate_axiom(step, tokens):
        if isinstance(step, AxiomStepInput) and step.axiom_id == actual.id:
            return replace(step, axiom_id=changed.id), ps.compute_substituted_tokens(formula.id, step.subst)
        return step, tokens

    verified = set()
    for key in keys:
        original = original_proof(session, key)
        path = proof_path(session, original.id, actual.id)
        assert path
        leaf = ps.get(path[-1])
        for control in (original, leaf):
            if control.id not in verified:
                verify_unmodified_copy(session, control)
                verified.add(control.id)
        child = replay(session, leaf, rewrite=mutate_axiom)
        for parent_id, child_source in reversed(tuple(zip(path[:-1], path[1:], strict=True))):
            def reject_dependency(step, tokens):
                if isinstance(step, TheoremStepInput) and step.applied_proof_id == child_source:
                    return replace(step, applied_proof_id=child.id), tokens
                return step, tokens

            child = replay(session, ps.get(parent_id), rewrite=reject_dependency)


@pytest.mark.parametrize(("key", "old"), [
    pytest.param("U1", AGREE_M, id="GI-M14"),
    pytest.param("ZO16", STATEMENTS["ZO16"][1][1], id="Z-P1"),
])
def test_missing_uniqueness_premise_rejects_proof(fresh_seeded_session, key, old):
    session = fresh_seeded_session
    ts, fs = TheoremService(session), FormulaService(session)
    original = original_proof(session, key)
    verify_unmodified_copy(session, original)
    theorem = ts.get(original.theorem_id)
    premises = STATEMENTS[key][1]
    new_ids = [fs.register(fs.parse_text(p)[0]).id for p in premises if p != old]
    copy = ts.register("Altered integer uniqueness premises", theorem.conclusion_formula_id, new_ids)
    removed = premises.index(old)

    def keep_unjustified_assumption(step, tokens):
        if isinstance(step, PremiseStepInput):
            if step.premise_ord == removed:
                return AssumptionStepInput(), tokens
            if step.premise_ord > removed:
                return replace(step, premise_ord=step.premise_ord - 1), tokens
        return step, tokens

    replay(session, original, theorem_id=copy.id, rewrite=keep_unjustified_assumption)


@pytest.mark.parametrize("key", [pytest.param("U1", id="GI-M15")])
def test_left_distributivity_alone_rejects_uniqueness_proof(fresh_seeded_session, key):
    session = fresh_seeded_session
    ts, fs, ps = TheoremService(session), FormulaService(session), ProofService(session)
    original = original_proof(session, key)
    verify_unmodified_copy(session, original)
    theorem = ts.get(original.theorem_id)
    dist_premise = STATEMENTS[key][1].index(DIST_M)
    left_only = fs.parse_text(
        f"(∀ x. ∀ y. ∀ z. (x ∈ Car(ℤ) → (y ∈ Car(ℤ) → (z ∈ Car(ℤ) → {DIST_M_LEFT}))))",
    )[0]
    premise_ids = [formula.id for _, formula in ts.list_premises(theorem.id)]
    premise_ids[dist_premise] = fs.register(left_only).id
    copy = ts.register("Integer uniqueness with left distributivity only", theorem.conclusion_formula_id, premise_ids)
    candidate = ps.create_proof(copy.id, name="Integer proof without right distributivity")
    zo = original_proof(session, "Zo")
    steps = ps.reconstruct_steps(original.id)
    dist_step, = (ord_ for ord_, (step, _) in enumerate(steps)
                  if isinstance(step, PremiseStepInput) and step.premise_ord == dist_premise)
    use_step, = (ord_ for ord_, (step, _) in enumerate(steps)
                 if isinstance(step, TheoremStepInput) and step.applied_proof_id == zo.id)
    assert dist_step < use_step
    assert steps[use_step][0].arg_step_ords[dist_premise] == dist_step

    with pytest.raises(ProofValidationError) as rejection:
        for ord_, (step, tokens) in enumerate(steps):
            ps.add_step(candidate.id, step, fs.register(left_only if ord_ == dist_step else tokens).id)
        ps.validate(candidate.id)
    assert rejection.value.code == "proof.arg_mismatch"
    assert rejection.value.step_ord == use_step
    assert rejection.value.details["arg_index"] == dist_premise
    assert candidate.status != "verified"


def test_integer_proofs_require_extensionality(fresh_seeded_session):
    session = fresh_seeded_session
    axs, ps = AxiomService(session), ProofService(session)
    proofs = [original_proof(session, key) for key in ("Z1", "U1", "ZO2")]
    zf = axs.get_system_by_name("ZF").id
    extensionality = axs.get_by_name("ZF外延性公理").id
    members = session.scalars(select(AxiomSystemMember.axiom_id).where(
        AxiomSystemMember.axiom_system_id == zf,
    )).all()
    assert extensionality in members
    weaker = axs.register_system("ZF without extensionality")
    for axiom_id in members:
        axs.add_to_system(weaker.id, axiom_id)
    assert all(ps.is_valid_in_system(proof.id, zf) and ps.is_valid_in_system(proof.id, weaker.id) for proof in proofs)
    axs.remove_from_system(weaker.id, extensionality)
    assert all(not ps.is_valid_in_system(proof.id, weaker.id) for proof in proofs)


def test_integer_display_shapes(fresh_seeded_session):
    session = fresh_seeded_session
    validate_display_shapes(session)
    symbols = SymbolService(session)
    symbols.get_by_name("ℤ").latex_template = symbols.get_by_name("ω").latex_template
    with session.no_autoflush, pytest.raises(ConflictError) as error:
        validate_display_shapes(session)
    assert error.value.code == "symbol.display_collision"
