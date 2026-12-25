"""Pinned statements and adversarial proof replays for public ordered rings."""

from dataclasses import replace
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from dem.db.models import AxiomSystem
from dem.db.seeds._notation import validate_display_shapes
from dem.db.seeds.public_ordered_rings import OrderedRingProofs
from dem.db.seeds.public_ordered_rings_data import (
    DEFINITIONS as ORDERED_RING_DEFINITIONS,
    ADD_COMPAT, POS_MUL, frac_diff,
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


SEED_PHASE = "public_ordered_rings"
SPEC = json.loads((Path(__file__).parent / "fixtures" / "public-ordered-rings-spec.json").read_text(encoding="utf-8"))
DEFINITIONS = {row[0]: row for row in ORDERED_RING_DEFINITIONS}


def test_ordered_ring_statements(fresh_seeded_session):
    session = fresh_seeded_session
    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    assert_ownership(session, SEED_PHASE)
    systems = list(session.scalars(select(AxiomSystem).order_by(AxiomSystem.id)))
    assert [row.name for row in systems] == SPEC["systems"]
    assert [row["name"] for row in SPEC["definitions"]] == [row[0] for row in ORDERED_RING_DEFINITIONS]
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


UNSCALED_DIFF = "add(R, op(R, b, s), neg(R, op(R, a, t)))"


def verify_unscaled_counterexample(session):
    """In any ordered ring, (1, -1) and (-1, 1) disagree against (0, 1) without st."""
    p = OrderedRingProofs(session, "ordered-rings")
    p.base = p.atom("R")
    zero, one, _, neg, _ = p.arithmetic()
    minus_one = neg(one)

    def comparison(a, s):
        terms = {"a": a, "s": s, "b": zero, "t": one}
        subst = {p.atom(v)[0].symbol_id: term for v, term in terms.items()}
        diff = [item for token in p.parse(UNSCALED_DIFF) for item in subst.get(token.symbol_id, [token])]
        return p.op("le", p.base, zero, diff)

    unscaled = p.iff(comparison(one, minus_one), comparison(minus_one, one))
    premises = (p.parse("IsOrderedRing(R)"), unscaled)
    _, equivalent = p.start(premises)
    positive = p.use("ORG13")
    negative = p.rw(p.use("ORG8", zero, one, minus_one), p.use("R11", minus_one), p.use("R13", one))

    # Check all FO2a side conditions with the genuine scaled theorem.
    p.positive_nz(one)
    p.iff_out(p.use("NZ2", minus_one), p.pair(p.mem(minus_one), p.unequal(negative)), True)
    p.sym(p.use("R22", one, one))  # 1·1 = (-1)·(-1)
    p.use("FO2a", a=one, s=minus_one, e=minus_one, h=one, b=zero, t=one)

    # The unscaled equivalence reduces to (0 ≤ -1) ↔ (0 ≤ 1).
    reduced = p.rw(equivalent, p.use("R18", minus_one), p.use("R18", one),
                   p.use("A15", minus_one), p.use("A15", one), p.use("R17", one),
                   p.use("R11", minus_one), p.use("R11", one))
    impossible = p.iff_out(reduced, p.weaken(positive), True)
    p.not_out(p.iff_out(p.use("LO4", zero, minus_one), negative, True), impossible)
    proof = p.finish("Unscaled fraction comparison contradiction", p.parse("⊥"), premises=premises)
    assert proof.status == "verified"


@pytest.mark.content_mutation
@pytest.mark.parametrize(("symbol", "old", "new", "keys"), [
    pytest.param("IsOrderedRing", f" ∧ {POS_MUL}", "", ("ORG5", "ORG16"), id="ORR-M1"),
    pytest.param("IsOrderedRing", POS_MUL, POS_MUL.replace("lt(", "le("), ("ORG16",), id="ORR-M2"),
    pytest.param("IsOrderedRing", "¬(zero(R) = unit(R)) ∧ ", "", ("ORG2", "ORG13"), id="ORR-M3"),
    pytest.param("IsOrderedRing", f"{ADD_COMPAT} ∧ ", "", ("ORG4", "ORG12"), id="ORR-M4"),
    pytest.param("abs", "neg(R, x)", "x", ("AB2",), id="ORR-M5"),
    pytest.param("NatIn", "zero(R) ∈ u ∧ ", "", ("NI3",), id="ORR-M6"),
    pytest.param("NatIn", "add(R, y, unit(R))", "add(R, y, y)", ("NI4",), id="ORR-M7"),
    pytest.param("IsArchimedean", "¬(IsBoundedAbove(NatIn(R), R))", "IsBoundedAbove(NatIn(R), R)",
                 ("AR2",), id="ORR-M8"),
    pytest.param("FracOrd", frac_diff("a", "s", "b", "t"), frac_diff("b", "s", "a", "t"),
                 ("FO1", "FO9"), id="ORR-M9"),
    pytest.param("FracOrd", frac_diff("a", "s", "b", "t"), UNSCALED_DIFF,
                 ("FO1",), id="ORR-M10"),
    pytest.param("ordFrac", "AddOpr(Frac(R)), Opr(Frac(R))", "Opr(Frac(R)), AddOpr(Frac(R))",
                 ("FO3",), id="ORR-M11"),
    pytest.param("ordRingStr", "ℓord", "ℓadd", ("ORS4",), id="ORR-M12"),
    pytest.param("IsOrderedRingIso", "le(S, ev(f, x), ev(f, y))", "le(S, ev(f, y), ev(f, x))",
                 ("ORI2", "ORI3", "ORI4"), id="ORR-M13"),
])
def test_ordered_ring_definition_mutation(fresh_seeded_session, symbol, old, new, keys):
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

    if symbol == "FracOrd" and new == UNSCALED_DIFF:
        verify_unscaled_counterexample(session)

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
    pytest.param("ORG5", "lt(R, zero(R), y)", id="ORR-P1"),
    pytest.param("AR4", "IsArchimedean(R)", id="ORR-P2"),
    pytest.param("SQc", "HasLubProperty(F)", id="ORR-P3"),
    pytest.param("OF4", "lt(F, zero(F), x)", id="ORR-P4"),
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


@pytest.mark.parametrize(("name", "other"), [("ordRingStr", "ringStr"), ("abs", "Car")])
def test_ordered_ring_display_shapes(fresh_seeded_session, name, other):
    session = fresh_seeded_session
    validate_display_shapes(session)
    symbols = SymbolService(session)
    symbols.get_by_name(name).latex_template = symbols.get_by_name(other).latex_template
    with session.no_autoflush, pytest.raises(ConflictError) as error:
        validate_display_shapes(session)
    assert error.value.code == "symbol.display_collision"
