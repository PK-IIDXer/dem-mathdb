"""Pinned statements and adversarial proof replays for public orders."""

from dataclasses import replace
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from dem.db.models import AxiomSystem
from dem.db.models.inference import AxiomSystemMember
from dem.db.seeds._notation import validate_display_shapes
from dem.db.seeds.public_orders_data import (
    DEFINITIONS as ORDER_DEFINITIONS,
    ANTISYM, LEAST_UB, NONEMPTY, REFL, TOTAL, TRANS,
    STATEMENTS,
)
from dem.errors import ConflictError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.symbol import SymbolService
from dem.services.theorem import TheoremService
from dem.types import AssumptionStepInput, AxiomStepInput, PremiseStepInput, TheoremStepInput
from test_public_grothendieck import proof_path, replay
from test_public_relations_maps import assert_definition
from test_public_shared_variables import assert_ownership


SEED_PHASE = "public_orders"
SPEC = json.loads((Path(__file__).parent / "fixtures" / "public-orders-spec.json").read_text(encoding="utf-8"))
DEFINITIONS = {row[0]: row for row in ORDER_DEFINITIONS}


def test_order_statements(fresh_seeded_session):
    session = fresh_seeded_session
    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    assert_ownership(session, SEED_PHASE)
    systems = list(session.scalars(select(AxiomSystem).order_by(AxiomSystem.id)))
    assert [row.name for row in systems] == SPEC["systems"]
    assert [row["name"] for row in SPEC["definitions"]] == [row[0] for row in ORDER_DEFINITIONS]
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
    candidate = ps.create_proof(copy.id, name="Order proof replay control")
    for spec, tokens in ps.reconstruct_steps(original.id):
        ps.add_step(candidate.id, spec, fs.register(tokens).id)
    ps.validate(candidate.id)
    assert candidate.status == "verified"


@pytest.mark.content_mutation
@pytest.mark.parametrize(("symbol", "old", "new", "keys"), [
    pytest.param("IsPreorder", f"{REFL} ∧ ", "", ("OR3",), id="ORD-M1"),
    pytest.param("IsPreorder", f" ∧ {TRANS}", "", ("OR4", "PS2"), id="ORD-M2"),
    pytest.param("IsPreorder", "IsSet(X) ∧ ", "", ("OR1",), id="ORD-M3"),
    pytest.param("IsPartialOrder", f" ∧ {ANTISYM}", "", ("OR7", "EX4"), id="ORD-M4"),
    pytest.param("IsTotalOrder", f" ∧ {TOTAL}", "", ("OR10", "EX3"), id="ORD-M5"),
    pytest.param("IsWellOrder", f"{NONEMPTY} → ", "", ("EX1",), id="ORD-M6"),
    pytest.param("IsWellOrder", "⟨,⟩(m, a)", "⟨,⟩(a, m)", ("OR13",), id="ORD-M7"),
    pytest.param("ℓord", "{}({}({}(∅)))", "{}(∅)", ("OS0b",), id="ORD-M8"),
    pytest.param("ordStr", "ℓcar, X), ⟨,⟩(ℓord", "ℓord, X), ⟨,⟩(ℓcar", ("OS1", "OS2"), id="ORD-M9"),
    pytest.param("le", "⟨,⟩(x, y)", "⟨,⟩(y, x)", ("OS5",), id="ORD-M10"),
    pytest.param("lt", " ∧ ¬(x = y)", "", ("LT1",), id="ORD-M11"),
    pytest.param("IsUpperBound", "u ∈ Car(P) ∧ ", "", ("UB1",), id="ORD-M12"),
    pytest.param("IsBoundedAbove", "A ⊂ Car(P) ∧ ", "", ("UB5",), id="ORD-M13"),
    pytest.param("IsSupremum", f" ∧ {LEAST_UB}", "", ("SP3",), id="ORD-M14"),
    pytest.param("sup", "IsSupremum", "IsUpperBound", ("SP4",), id="ORD-M15"),
    pytest.param("max", DEFINITIONS["max"][3], DEFINITIONS["min"][3], ("MX1",), id="ORD-M16"),
    pytest.param("HasLubProperty", "IsBoundedAbove(A, P) ∧ ", "", ("LUB1",), id="ORD-M17"),
])
def test_order_definition_mutation(fresh_seeded_session, symbol, old, new, keys):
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
    changed = axs.register(f"Altered order definition for {symbol}", formula.id)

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
    pytest.param("SP3", "IsPoset(P)", id="ORD-P1"),
    pytest.param("LO3", "IsLinearOrder(P)", id="ORD-P2"),
    pytest.param("OR13", NONEMPTY, id="ORD-P3"),
    pytest.param("GT2", "IsPoset(P)", id="ORD-P4"),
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


def test_order_proofs_require_extensionality(fresh_seeded_session):
    session = fresh_seeded_session
    axs, ps = AxiomService(session), ProofService(session)
    proofs = [original_proof(session, key) for key in ("SP4",)]
    zf = axs.get_system_by_name("ZF").id
    extensionality = axs.get_by_name("ZF外延性公理").id
    members = session.scalars(select(AxiomSystemMember.axiom_id).where(
        AxiomSystemMember.axiom_system_id == zf,
    )).all()
    assert extensionality in members
    weaker = axs.register_system("ZF without extensionality (orders)")
    for axiom_id in members:
        axs.add_to_system(weaker.id, axiom_id)
    assert all(ps.is_valid_in_system(proof.id, zf) and ps.is_valid_in_system(proof.id, weaker.id) for proof in proofs)
    axs.remove_from_system(weaker.id, extensionality)
    assert all(not ps.is_valid_in_system(proof.id, weaker.id) for proof in proofs)


@pytest.mark.parametrize(("name", "other"), [("max", "min"), ("ordStr", "mag")])
def test_order_display_shapes(fresh_seeded_session, name, other):
    session = fresh_seeded_session
    validate_display_shapes(session)
    symbols = SymbolService(session)
    symbols.get_by_name(name).latex_template = symbols.get_by_name(other).latex_template
    with session.no_autoflush, pytest.raises(ConflictError) as error:
        validate_display_shapes(session)
    assert error.value.code == "symbol.display_collision"
