"""Verified statements and adversarial proof replays for the public group completion."""

import itertools
import json
from collections import defaultdict
from functools import cache
from dataclasses import replace
from pathlib import Path

import pytest
from sqlalchemy import select

from dem.db.models import AxiomSystem
from dem.db.models.inference import AxiomSystemMember
from dem.db.models.theorem import ProofStep
from dem.db.seeds.public_algebra import COMM_G, MAP_GH, MONOID_DEFINITIONS, MONOID_STATEMENTS, MULTIPLICATIVE_LAW, UNIT_GH
from dem.db.seeds.public_grothendieck_data import CANCEL_M, GROTH_DEFINITIONS, GROUPS_STATEMENTS, WITNESS
from dem.errors import ConflictError, ProofValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.db.seeds._notation import validate_display_shapes
from dem.services.symbol import SymbolService
from dem.services.theorem import TheoremService
from dem.types import AssumptionStepInput, AxiomStepInput, PremiseStepInput, TheoremStepInput
from test_public_relations_maps import assert_definition

SEED_PHASE = "public_groups"
FIXTURES = Path(__file__).parent / "fixtures"
DEFINITIONS = {row[0]: row for row in MONOID_DEFINITIONS + GROTH_DEFINITIONS}
STATEMENTS = MONOID_STATEMENTS | GROUPS_STATEMENTS


def test_monoid_and_completion_statements(fresh_seeded_session):
    session = fresh_seeded_session
    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    systems = list(session.scalars(select(AxiomSystem).order_by(AxiomSystem.id)))
    for package, section, statements in (
        ("algebra", "monoid", MONOID_STATEMENTS), ("groups", "grothendieck", GROUPS_STATEMENTS),
    ):
        fixture = json.loads((FIXTURES / f"public-{package}-spec.json").read_text(encoding="utf-8"))
        for row in fixture[f"{section}_definitions"]:
            assert_definition(session, row)
        assert [row["key"] for row in fixture[f"{section}_theorems"]] == list(statements)
        for row in fixture[f"{section}_theorems"]:
            name, premises, conclusion = statements[row["key"]]
            assert (name, premises, conclusion) == (row["name"], tuple(p["dss"] for p in row["premises"]), row["dss"])
            theorem = ts.get_by_name(name)
            proof, = ps.list_for_theorem(theorem.id)
            assert (theorem.public_id, proof.public_id, proof.status) == (row["id"], row["proof_id"], "verified")
            formula = fs.get(theorem.conclusion_formula_id)
            actual_premises = [formula for _, formula in ts.list_premises(theorem.id)]
            assert (formula.hash, [p.hash for p in actual_premises]) == (row["hash"], [p["hash"] for p in row["premises"]])
            for text, record in zip((conclusion, *premises), (formula, *actual_premises), strict=True):
                tokens = fs.parse_text(text)[0]
                assert tokens == ps._tokens_for_formula(record.id) == fs.parse_text(fs.print_text(tokens))[0]
            assert len(ps.list_steps(proof.id)) == row["steps"] <= 200
            valid = [s.name for s in systems if ps.is_valid_in_system(proof.id, s.id)]
            assert valid == row["valid"]
            assert {"ZF", "ZFC", "MK"} <= set(valid)
            used = sorted(ax.name for ax in ps.list_used_axioms(proof.id))
            assert used == row["axioms"]
            assert not {"ZF選択公理", "ZF冪集合公理"} & set(used)


_REPLAY_COUNTER = itertools.count(1)


def replay(session, original, *, theorem_id=None, rewrite=lambda step, tokens: (step, tokens)):
    ps, fs = ProofService(session), FormulaService(session)
    stages = ps.reconstruct_steps(original.id)
    if theorem_id is None:
        theorems = TheoremService(session)
        template = theorems.get(original.theorem_id)
        premises = [formula.id for _, formula in theorems.list_premises(template.id)]
        copy = theorems.register(
            f"Replay #{next(_REPLAY_COUNTER)} of {template.name}",
            template.conclusion_formula_id,
            premises,
        )
        theorem_id = copy.id
    candidate = ps.create_proof(theorem_id, name="Completion proof replay")
    with pytest.raises(ProofValidationError):
        for step, tokens in stages:
            altered, new_tokens = rewrite(step, tokens)
            ps.add_step(candidate.id, altered, fs.register(new_tokens).id)
        ps.validate(candidate.id)
    assert candidate.status != "verified"
    return candidate


def proof_path(session, root, axiom):
    direct = set(session.scalars(select(ProofStep.proof_id).where(ProofStep.axiom_id == axiom).distinct()))
    references = defaultdict(list)
    for proof, child in session.execute(
        select(ProofStep.proof_id, ProofStep.applied_proof_id)
        .where(ProofStep.applied_proof_id.is_not(None)).order_by(ProofStep.proof_id, ProofStep.ord)
    ):
        references[proof].append(child)

    @cache
    def find(proof):
        if proof in direct:
            return (proof,)
        for child in references[proof]:
            suffix = find(child)
            if suffix:
                return (proof, *suffix)
        return ()

    return find(root)


@pytest.mark.content_mutation
@pytest.mark.parametrize(("symbol", "old", "new", "keys"), [
    pytest.param("GrRel", WITNESS, "op(M, a, d) = op(M, c, b)", ("GR1", "GR2"), id="GI-M1"),
    pytest.param("GrRel", "k ∈ Car(M) ∧ ", "", ("GR1",), id="GI-M2"),
    pytest.param("GrRel", "op(M, op(M, a, d), k) = op(M, op(M, c, b), k)",
                 "op(M, op(M, a, c), k) = op(M, op(M, b, d), k)", ("GR2",), id="GI-M3"),
    pytest.param("IsCommMonoid", f" ∧ {COMM_G}", "", ("CM2",), id="GI-M4"),
    pytest.param("IsMonoidHom", f"({UNIT_GH} ∧ {MULTIPLICATIVE_LAW})", MULTIPLICATIVE_LAW, ("MH2",), id="GI-M5"),
    pytest.param("IsMonoidHom", f"{MAP_GH} ∧ ", "", ("MH1", "MH5"), id="GI-M6"),
    pytest.param("GrOp", "⟨,⟩(op(M, a, c), op(M, b, d))", "⟨,⟩(op(M, a, d), op(M, b, c))", ("GR4",), id="GI-M7"),
    pytest.param("GrMap", "⟨,⟩(x, unit(M))", "⟨,⟩(unit(M), x)", ("GR14",), id="GI-M8"),
    pytest.param("Groth", "QuotOp(GrOp(M),", "QuotOp(Opr(M),", ("GR9",), id="GI-M9"),
    pytest.param("IsCommMonoid", "IsMonoid(G)", "IsSemigroup(G)", ("CM1", "GR11"), id="GI-M19"),
])
def test_mutated_definition_rejects_proofs(fresh_seeded_session, symbol, old, new, keys):
    session = fresh_seeded_session
    fs, ps, axs, ts = FormulaService(session), ProofService(session), AxiomService(session), TheoremService(session)
    _, kind, parameters, body, _ = DEFINITIONS[symbol]
    assert body.count(old) == 1
    body = body.replace(old, new)
    binders = " ".join(f"∀ {param}." for param in parameters)
    connector = "↔" if kind.__name__ == "PredicateDefinitionInput" else "="
    mutated_text = f"({binders} ({symbol}({', '.join(parameters)}) {connector} ({body})))"
    actual = axs.get_by_name(f"{symbol} 定義公理")
    formula = fs.register(fs.parse_text(mutated_text)[0])
    assert formula.hash != fs.get(actual.formula_id).hash
    mutation = axs.register(f"Altered definition for {symbol}", formula.id)

    def mutate_axiom(step, tokens):
        if isinstance(step, AxiomStepInput) and step.axiom_id == actual.id:
            return replace(step, axiom_id=mutation.id), ps.compute_substituted_tokens(formula.id, step.subst)
        return step, tokens

    for key in keys:
        original, = ps.list_for_theorem(ts.get_by_name(STATEMENTS[key][0]).id)
        path = proof_path(session, original.id, actual.id)
        assert path
        child = replay(session, ps.get(path[-1]), rewrite=mutate_axiom)
        for parent_id in reversed(path[:-1]):
            def reject_dependency(step, tokens):
                if isinstance(step, TheoremStepInput) and step.applied_proof_id == child_source:
                    return replace(step, applied_proof_id=child.id), tokens
                return step, tokens

            child_source = path[path.index(parent_id) + 1]
            child = replay(session, ps.get(parent_id), rewrite=reject_dependency)


@pytest.mark.parametrize(("key", "old", "new"), [
    pytest.param("GR18", "IsGroup(H)", "IsMonoid(H)", id="GI-M16"),
    pytest.param("GR16", CANCEL_M, None, id="GI-M18"),
])
def test_mutated_premise_rejects_original_proof(fresh_seeded_session, key, old, new):
    session = fresh_seeded_session
    ts, fs, ps = TheoremService(session), FormulaService(session), ProofService(session)
    name, premises, _ = STATEMENTS[key]
    theorem = ts.get_by_name(name)
    original, = ps.list_for_theorem(theorem.id)
    changed = [new if p == old else p for p in premises]
    premise_ids = [fs.register(fs.parse_text(p)[0]).id for p in changed if p is not None]
    candidate = ts.register(f"Altered premises for {key}", theorem.conclusion_formula_id, premise_ids)
    removed = premises.index(old) if new is None else None

    def keep_unjustified_assumption(step, tokens):
        if isinstance(step, PremiseStepInput) and step.premise_ord == removed:
            return AssumptionStepInput(), tokens
        return step, tokens

    replay(session, original, theorem_id=candidate.id, rewrite=keep_unjustified_assumption)


def test_extensionality_is_required_for_the_completion_identity(fresh_seeded_session):
    session = fresh_seeded_session
    axs, ps, ts = AxiomService(session), ProofService(session), TheoremService(session)
    proof, = ps.list_for_theorem(ts.get_by_name(STATEMENTS["GR11"][0]).id)
    zf = axs.get_system_by_name("ZF").id
    assert ps.is_valid_in_system(proof.id, zf)
    extensionality = axs.get_by_name("ZF外延性公理").id
    members = session.scalars(select(AxiomSystemMember.axiom_id).where(
        AxiomSystemMember.axiom_system_id == zf,
    )).all()
    assert extensionality in members
    weaker = axs.register_system("ZF without extensionality")
    for axiom_id in members:
        axs.add_to_system(weaker.id, axiom_id)
    assert ps.is_valid_in_system(proof.id, weaker.id)
    axs.remove_from_system(weaker.id, extensionality)
    assert not ps.is_valid_in_system(proof.id, weaker.id)


def test_completion_display_shapes(fresh_seeded_session):
    session = fresh_seeded_session
    validate_display_shapes(session)
    symbols = SymbolService(session)
    gr_rel = symbols.get_by_name("GrRel")
    gr_map = symbols.get_by_name("GrMap")
    gr_map.latex_template = gr_rel.latex_template
    with session.no_autoflush, pytest.raises(ConflictError) as error:
        validate_display_shapes(session)
    assert error.value.code == "symbol.display_collision"
