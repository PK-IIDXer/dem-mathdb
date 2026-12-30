"""Pinned statements, definition mutations, and adversarial replays for public reals."""

from dataclasses import replace
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from dem.db.models import AxiomSystem
from dem.db.seeds._notation import validate_display_shapes
from dem.db.seeds.public_reals_data import DEFINITIONS as REAL_DEFINITIONS, STATEMENTS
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


SEED_PHASE = "public_reals"
SPEC = json.loads((Path(__file__).parent / "fixtures" / "public-reals-spec.json").read_text(encoding="utf-8"))
DEFINITIONS = {row[0]: row for row in REAL_DEFINITIONS}


def test_real_statements(fresh_seeded_session):
    session = fresh_seeded_session
    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    assert_ownership(session, SEED_PHASE)
    systems = list(session.scalars(select(AxiomSystem).order_by(AxiomSystem.id)))
    assert [row.name for row in systems] == SPEC["systems"]
    assert [row["name"] for row in SPEC["definitions"]] == [row[0] for row in REAL_DEFINITIONS]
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
        assert "ZF選択公理" not in set(used)


def original_proof(session, key):
    theorem = TheoremService(session).get_by_name(STATEMENTS[key][0])
    proof, = ProofService(session).list_for_theorem(theorem.id)
    return proof


def verify_unmodified_copy(session, original):
    ts, fs, ps = TheoremService(session), FormulaService(session), ProofService(session)
    theorem = ts.get(original.theorem_id)
    premises = [formula.id for _, formula in ts.list_premises(theorem.id)]
    copy = ts.register(f"Unmodified replay of {theorem.name}", theorem.conclusion_formula_id, premises)
    candidate = ps.create_proof(copy.id, name="Real proof replay control")
    for spec, tokens in ps.reconstruct_steps(original.id):
        ps.add_step(candidate.id, spec, fs.register(tokens).id)
    ps.validate(candidate.id)
    assert candidate.status == "verified"


@pytest.mark.content_mutation
@pytest.mark.parametrize(("symbol", "old", "new", "keys"), [
    pytest.param("SeqRing", "z = op(R, ev(a, n), ev(b, n))", "z = add(R, ev(a, n), ev(b, n))",
                 ("SR7", "SR34"), id="REAL-M1-SeqRing"),
    pytest.param("IsSeqLimit", "lt(R, zero(R), e)", "le(R, zero(R), e)",
                 ("LM2", "LM3", "LM4", "EM8"), id="REAL-M2-IsSeqLimit"),
    pytest.param("IsCauchySeq", "neg(R, ev(x, m))", "neg(R, ev(x, n))",
                 ("CS2", "CS5"), id="REAL-M3-IsCauchySeq"),
    pytest.param("CauchyRing", "IsCauchySeq(u, R)", "IsMap(u, ω, Car(R))",
                 ("CR1", "CR3"), id="REAL-M4-CauchyRing"),
    pytest.param("NullIdeal", "zero(R)", "unit(R)",
                 ("NL1", "NL5"), id="REAL-M5-NullIdeal"),
    pytest.param("LeqR", "le(ℚ, ev(x, n), add(ℚ, ev(y, n), e))", "le(ℚ, ev(y, n), add(ℚ, ev(x, n), e))",
                 ("LQ2", "EM5"), id="REAL-M6-LeqR"),
    pytest.param("ℝ", "LeqR", "∅",
                 ("RE7", "RO1"), id="REAL-M7-R"),
    pytest.param("ιℝ", "ω × {}(x)", "ω × {}(zero(ℚ))",
                 ("EM2", "EM4"), id="REAL-M8-iotaR"),
])
def test_real_definition_mutation(fresh_seeded_session, symbol, old, new, keys):
    check_definition_mutation(fresh_seeded_session, DEFINITIONS, original_proof, symbol, old, new, keys)


def check_definition_mutation(session, definitions, get_proof, symbol, old, new, keys):
    fs, ps, axs = FormulaService(session), ProofService(session), AxiomService(session)
    _, kind, params, body, _ = definitions[symbol]
    assert body.count(old) == 1
    body = body.replace(old, new)
    term = f"{symbol}({', '.join(params)})" if params else symbol
    connector = "↔" if kind.__name__ == "PredicateDefinitionInput" else "="
    equation = f"({term} {connector} ({body}))"
    mutated = " ".join(f"∀ {param}." for param in params) + " " + equation if params else equation
    actual = axs.get_by_name(f"{symbol} 定義公理")
    formula = fs.register(fs.parse_text(mutated)[0])
    assert formula.hash != fs.get(actual.formula_id).hash
    changed = axs.register(f"Altered real definition for {symbol}", formula.id)

    def mutate_axiom(step, tokens):
        if isinstance(step, AxiomStepInput) and step.axiom_id == actual.id:
            return replace(step, axiom_id=changed.id), ps.compute_substituted_tokens(formula.id, step.subst)
        return step, tokens

    verified = set()
    for key in keys:
        original = get_proof(session, key)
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
    pytest.param("CAT1", "IsCompleteOrderedField(F)", id="REAL-P1-CAT1"),
    pytest.param(
        "RF3",
        "¬(EqClass(Cos(NullIdeal(ℚ), mag(Car(CauchyRing(ℚ)), AddOpr(CauchyRing(ℚ)))), x) = zero(ℝ))",
        id="REAL-P2-RF3",
    ),
    pytest.param("GL6", "IsArchimedean(F)", id="REAL-P3-GL6-arch"),
    pytest.param("GL6", "IsBoundedAbove(A, F)", id="REAL-P4-GL6-ub"),
    pytest.param("GL6", "(∃ a. a ∈ A)", id="REAL-P5-GL6-nonempty"),
    pytest.param("CO2", "IsBoundedAbove(A, ℝ)", id="REAL-P6-CO2-ub"),
    pytest.param("CO2", "(∃ a. a ∈ A)", id="REAL-P7-CO2-nonempty"),
    pytest.param("CAT2", "IsCompleteOrderedField(K)", id="REAL-P8-CAT2-K"),
    pytest.param(
        "GL16",
        "(∀ M. (M ∈ Car(ℤ) → (∃ N. (N ∈ ω ∧ (∀ n. (n ∈ ω → (le(ordN, N, n) → lt(ℤ, M, ev(d, n)))))))))",
        id="REAL-P9-GL16-unbounded",
    ),
])
def test_missing_hypothesis_rejects_proof(fresh_seeded_session, key, dropped):
    check_missing_hypothesis(fresh_seeded_session, STATEMENTS, original_proof, key, dropped)


def check_missing_hypothesis(session, statements, get_proof, key, dropped):
    ts, fs = TheoremService(session), FormulaService(session)
    original = get_proof(session, key)
    verify_unmodified_copy(session, original)
    theorem = ts.get(original.theorem_id)
    premises = statements[key][1]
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


@pytest.mark.parametrize(("name", "other"), [("ℝ", "ℚ"), ("ιℝ", "ιℚ"), ("CauchyRing", "Car")])
def test_real_display_shapes(fresh_seeded_session, name, other):
    session = fresh_seeded_session
    validate_display_shapes(session)
    symbols = SymbolService(session)
    symbols.get_by_name(name).latex_template = symbols.get_by_name(other).latex_template
    with session.no_autoflush, pytest.raises(ConflictError) as error:
        validate_display_shapes(session)
    assert error.value.code == "symbol.display_collision"
