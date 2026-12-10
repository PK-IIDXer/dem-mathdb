"""Pinned statements and adversarial proof replays for public fields and localizations."""

from dataclasses import replace
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from dem.db.models import AxiomSystem
from dem.db.models.inference import AxiomSystemMember
from dem.db.seeds._notation import validate_display_shapes
from dem.db.seeds.public_fields_data import (
    DEFINITIONS as FIELD_DEFINITIONS,
    LOC_ADD,
    LOC_MUL,
    LOC_PAIRS,
    LOC_REL,
    LOC_WITNESS,
    MULT_CLOSED,
    NONZERO_INV,
    STATEMENTS,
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


SEED_PHASE = "public_fields"
SPEC = json.loads((Path(__file__).parent / "fixtures" / "public-fields-spec.json").read_text(encoding="utf-8"))
DEFINITIONS = {row[0]: row for row in FIELD_DEFINITIONS}


def test_field_statements(fresh_seeded_session):
    session = fresh_seeded_session
    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    assert_ownership(session, SEED_PHASE)
    systems = list(session.scalars(select(AxiomSystem).order_by(AxiomSystem.id)))
    assert [row.name for row in systems] == SPEC["systems"]
    assert [row["name"] for row in SPEC["definitions"]] == [row[0] for row in FIELD_DEFINITIONS]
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
        for formula_text, record in zip((conclusion, *premises), (formula, *actual_premises), strict=True):
            tokens = fs.parse_text(formula_text)[0]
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
    candidate = ps.create_proof(copy.id, name="Field proof replay control")
    for spec, tokens in ps.reconstruct_steps(original.id):
        ps.add_step(candidate.id, spec, fs.register(tokens).id)
    ps.validate(candidate.id)
    assert candidate.status == "verified"


@pytest.mark.content_mutation
@pytest.mark.parametrize(("symbol", "old", "new", "keys"), [
    pytest.param("IsIntegralDomain", "¬(zero(R) = unit(R)) ∧ ", "", ("DM2",), id="FLR-M1"),
    pytest.param("IsField", "¬(zero(F) = unit(F)) ∧ ", "", ("FD2",), id="FLR-M2"),
    pytest.param("IsField", NONZERO_INV, "(∀ x. (x ∈ Car(F) → IsInvertible(F, x)))", ("FD3", "FD4"), id="FLR-M3"),
    pytest.param("IsMultSubset", "IsSet(S) ∧ ", "", ("MS1",), id="FLR-M4a"),
    pytest.param("IsMultSubset", "unit(R) ∈ S ∧ ", "", ("MS3",), id="FLR-M4b"),
    pytest.param("IsMultSubset", f"(unit(R) ∈ S ∧ {MULT_CLOSED})", "unit(R) ∈ S", ("MS4",), id="FLR-M4c"),
    pytest.param("LocRel", LOC_WITNESS, "op(R, a, t) = op(R, b, s)", ("LR1", "LR2"), id="FLR-M5"),
    pytest.param("LocRel", LOC_WITNESS, "(∃ u. op(R, op(R, a, t), u) = op(R, op(R, b, s), u))", ("LR1",), id="FLR-M6"),
    pytest.param("LocRel", LOC_WITNESS, "(∃ u. (u ∈ S ∧ op(R, op(R, a, s), u) = op(R, op(R, b, t), u)))", ("LR1",), id="FLR-M7"),
    pytest.param("LocAdd", "add(R, op(R, a, t), op(R, b, s)), op(R, s, t)",
                 "add(R, op(R, a, s), op(R, b, t)), op(R, s, t)", ("LR4a",), id="FLR-M8"),
    pytest.param("LocMul", "⟨,⟩(op(R, a, b), op(R, s, t))", "⟨,⟩(op(R, s, t), op(R, a, b))", ("LR4b",), id="FLR-M9"),
    pytest.param("Loc",
                 f"QuotOp({LOC_ADD}, {LOC_PAIRS}, {LOC_REL}), QuotOp({LOC_MUL}, {LOC_PAIRS}, {LOC_REL})",
                 f"QuotOp({LOC_MUL}, {LOC_PAIRS}, {LOC_REL}), QuotOp({LOC_ADD}, {LOC_PAIRS}, {LOC_REL})",
                 ("LR6a", "LR9"), id="FLR-M10"),
    pytest.param("LocMap", "⟨,⟩(x, unit(R))", "⟨,⟩(unit(R), x)", ("LR14",), id="FLR-M11"),
    pytest.param("NonZero", "x ∈ Car(R) ∧ ¬(x = zero(R))", "x ∈ Car(R)", ("NZ2",), id="FLR-M12"),
])
def test_field_definition_mutation(fresh_seeded_session, symbol, old, new, keys):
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
    changed = axs.register(f"Altered field definition for {symbol}", formula.id)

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


@pytest.mark.parametrize(("key", "dropped"), [
    pytest.param("LR20", "(∀ s. (s ∈ S → IsInvertible(T, ev(f, s))))", id="FLR-M13-LR20-inv"),
    pytest.param("FR4", "IsInjection(f, Car(R), Car(F))", id="FLR-M13-FR4-inj"),
    pytest.param("FD13", "¬(zero(S) = unit(S))", id="FLR-M13-FD13-nontriv"),
])
def test_missing_hypothesis_rejects_proof(fresh_seeded_session, key, dropped):
    session = fresh_seeded_session
    ts, fs = TheoremService(session), FormulaService(session)
    original = original_proof(session, key)
    verify_unmodified_copy(session, original)
    theorem = ts.get(original.theorem_id)
    premises = STATEMENTS[key][1]
    new_ids = [fs.register(fs.parse_text(p)[0]).id for p in premises if p != dropped]
    copy = ts.register(f"Altered premises for {key}", theorem.conclusion_formula_id, new_ids)
    removed = premises.index(dropped)

    def keep_unjustified_assumption(step, tokens):
        if isinstance(step, PremiseStepInput):
            if step.premise_ord == removed:
                return AssumptionStepInput(), tokens
            if step.premise_ord > removed:
                return replace(step, premise_ord=step.premise_ord - 1), tokens
        return step, tokens

    replay(session, original, theorem_id=copy.id, rewrite=keep_unjustified_assumption)


@pytest.mark.parametrize("key", [pytest.param("LR20", id="FLR-M13-LR20-comm")])
def test_weakened_commutativity_rejects_localization_universal_property(fresh_seeded_session, key):
    session = fresh_seeded_session
    ts, fs, ps = TheoremService(session), FormulaService(session), ProofService(session)
    original = original_proof(session, key)
    verify_unmodified_copy(session, original)
    theorem = ts.get(original.theorem_id)
    comm_premise = STATEMENTS[key][1].index("IsCommRing(R)")
    weaker = fs.parse_text("IsRing(R)")[0]
    premise_ids = [formula.id for _, formula in ts.list_premises(theorem.id)]
    premise_ids[comm_premise] = fs.register(weaker).id
    copy = ts.register(
        "Localization universal property without commutativity",
        theorem.conclusion_formula_id,
        premise_ids,
    )
    candidate = ps.create_proof(copy.id, name="Localization proof with IsRing instead of IsCommRing")
    steps = ps.reconstruct_steps(original.id)
    comm_step, = (
        ord_ for ord_, (step, _) in enumerate(steps)
        if isinstance(step, PremiseStepInput) and step.premise_ord == comm_premise
    )
    with pytest.raises(ProofValidationError) as rejection:
        for ord_, (step, tokens) in enumerate(steps):
            ps.add_step(candidate.id, step, fs.register(weaker if ord_ == comm_step else tokens).id)
        ps.validate(candidate.id)
    assert rejection.value.code == "proof.arg_mismatch"
    assert candidate.status != "verified"


def test_field_proofs_require_extensionality(fresh_seeded_session):
    session = fresh_seeded_session
    axs, ps = AxiomService(session), ProofService(session)
    proofs = [original_proof(session, key) for key in ("LR6", "LR20", "FR1")]
    zf = axs.get_system_by_name("ZF").id
    extensionality = axs.get_by_name("ZF外延性公理").id
    members = session.scalars(select(AxiomSystemMember.axiom_id).where(
        AxiomSystemMember.axiom_system_id == zf,
    )).all()
    assert extensionality in members
    weaker = axs.register_system("ZF without extensionality (fields)")
    for axiom_id in members:
        axs.add_to_system(weaker.id, axiom_id)
    assert all(ps.is_valid_in_system(proof.id, zf) and ps.is_valid_in_system(proof.id, weaker.id) for proof in proofs)
    axs.remove_from_system(weaker.id, extensionality)
    assert all(not ps.is_valid_in_system(proof.id, weaker.id) for proof in proofs)


def test_field_display_shapes(fresh_seeded_session):
    session = fresh_seeded_session
    validate_display_shapes(session)
    symbols = SymbolService(session)
    symbols.get_by_name("Loc").latex_template = symbols.get_by_name("LocMap").latex_template
    with session.no_autoflush, pytest.raises(ConflictError) as error:
        validate_display_shapes(session)
    assert error.value.code == "symbol.display_collision"
