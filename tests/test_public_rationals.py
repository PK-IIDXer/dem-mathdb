"""Pinned statements and adversarial proof replays for the public rationals."""

from dataclasses import replace
import json
from pathlib import Path

import pytest
from sqlalchemy import func, select, text

from beta_fixture import base_phase
from dem.db.models import AxiomSystem, Formula, ProofStep, Theorem
from dem.db.models.inference import AxiomSystemMember
from dem.db.seeds._notation import validate_display_shapes
from dem.db.seeds.public_integers_data import STATEMENTS as INTEGER_STATEMENTS
from dem.db.seeds.public_orders import OrderProofs
from dem.db.seeds.public_rationals_data import (
    NONZERO_INV_Z,
    QUOTIENT_SURJ_F,
    RATIONAL_DEFINITIONS,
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
from webapi import beta


SEED_PHASE = "public_rationals"
SPEC = json.loads((Path(__file__).parent / "fixtures" / "public-rationals-spec.json").read_text(encoding="utf-8"))
DEFINITIONS = {row[0]: row for row in RATIONAL_DEFINITIONS}


def test_rational_statements(fresh_seeded_session):
    session = fresh_seeded_session
    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    assert_ownership(session, SEED_PHASE)
    systems = list(session.scalars(select(AxiomSystem).order_by(AxiomSystem.id)))
    assert [row.name for row in systems] == SPEC["systems"]
    assert [row["name"] for row in SPEC["definitions"]] == [row[0] for row in RATIONAL_DEFINITIONS]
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


def test_seed_leaves_room_for_beta_writes(all_seeded_session):
    session = all_seeded_session
    limits = beta.Limits()
    engine = session.connection().engine
    assert base_phase() == "public_proof_pinning"
    for model, limit, headroom in (
        (Formula, limits.formulas, 10_000),
        (Theorem, limits.theorems, 500),
        (ProofStep, limits.steps, 20_000),
    ):
        assert session.scalar(select(func.count()).select_from(model)) + headroom <= limit
    size = session.scalar(text("SELECT pg_database_size(current_database())"))
    assert size < limits.database_bytes
    assert not beta.runtime.is_full(engine, limits, force=True)


def original_proof(session, key):
    theorem = TheoremService(session).get_by_name(STATEMENTS[key][0])
    proof, = ProofService(session).list_for_theorem(theorem.id)
    return proof


def verify_unmodified_copy(session, original):
    ts, fs, ps = TheoremService(session), FormulaService(session), ProofService(session)
    theorem = ts.get(original.theorem_id)
    premises = [formula.id for _, formula in ts.list_premises(theorem.id)]
    copy = ts.register(f"Unmodified replay of {theorem.name}", theorem.conclusion_formula_id, premises)
    candidate = ps.create_proof(copy.id, name="Rational proof replay control")
    for spec, tokens in ps.reconstruct_steps(original.id):
        ps.add_step(candidate.id, spec, fs.register(tokens).id)
    ps.validate(candidate.id)
    assert candidate.status == "verified"


@pytest.mark.content_mutation
@pytest.mark.parametrize(("symbol", "old", "new", "keys"), [
    pytest.param("ℚ", "ordFrac(ℤ)", "Frac(ℤ)", ("QO1", "QO5"), id="FLR-M15-Q"),
    pytest.param("ιℚ", "LocMap(ℤ, NonZero(ℤ))", "LocMap(ℤ, Car(ℤ))", ("QE1", "QE3"), id="FLR-M16-iotaQ"),
])
def test_rational_definition_mutation(fresh_seeded_session, symbol, old, new, keys):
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
    changed = axs.register(f"Altered rational definition for {symbol}", formula.id)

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
    pytest.param("QU1", NONZERO_INV_Z, id="FLR-M13-QU1-inv"),
    pytest.param("QU2", "IsInjection(f, Car(ℤ), Car(F))", id="FLR-M13-QU2-inj"),
    pytest.param("QU4", QUOTIENT_SURJ_F, id="FLR-M13-QU4-surj"),
    pytest.param("QOa", "lt(ℤ, zero(ℤ), b)", id="Q-P1"),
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


def test_rational_proofs_require_extensionality(fresh_seeded_session):
    session = fresh_seeded_session
    axs, ps = AxiomService(session), ProofService(session)
    proofs = [original_proof(session, key) for key in ("Q1", "QE7", "QU3", "QO1", "Q0")]
    zf = axs.get_system_by_name("ZF").id
    extensionality = axs.get_by_name("ZF外延性公理").id
    members = session.scalars(select(AxiomSystemMember.axiom_id).where(
        AxiomSystemMember.axiom_system_id == zf,
    )).all()
    assert extensionality in members
    weaker = axs.register_system("ZF without extensionality (rationals)")
    for axiom_id in members:
        axs.add_to_system(weaker.id, axiom_id)
    assert all(ps.is_valid_in_system(proof.id, zf) and ps.is_valid_in_system(proof.id, weaker.id) for proof in proofs)
    axs.remove_from_system(weaker.id, extensionality)
    assert all(not ps.is_valid_in_system(proof.id, weaker.id) for proof in proofs)


def test_rational_display_shapes(fresh_seeded_session):
    session = fresh_seeded_session
    validate_display_shapes(session)
    symbols = SymbolService(session)
    symbols.get_by_name("ℚ").latex_template = symbols.get_by_name("ℤ").latex_template
    with session.no_autoflush, pytest.raises(ConflictError) as error:
        validate_display_shapes(session)
    assert error.value.code == "symbol.display_collision"

def test_upper_bound_statement_matches_spec(fresh_seeded_session):
    session = fresh_seeded_session
    proof = original_proof(session, "QO13")
    theorem = TheoremService(session).get(proof.theorem_id)
    formula = FormulaService(session).get(theorem.conclusion_formula_id)
    expected = next(row for row in SPEC["theorems"] if row["key"] == "QO13")
    assert (theorem.status, proof.status, formula.hash) == ("proven", "verified", expected["hash"])


def test_upper_bound_definition_instantiates_to_qo13(fresh_seeded_session):
    session = fresh_seeded_session
    seeded = original_proof(session, "QO13")
    theorem = TheoremService(session).get(seeded.theorem_id)
    builder = OrderProofs(session, "rationals")
    builder.start()
    # The definition axiom binds both arguments universally. Each UI emits an
    # axiom instance and an MP after the definition axiom itself.
    step = builder.definition("IsBoundedAbove", builder.atom("A"), builder.atom("ℚ"))
    expected = builder.ps._tokens_for_formula(theorem.conclusion_formula_id)
    assert builder.tokens(step) == expected
    standalone = builder.finish("Standalone instance of IsBoundedAbove", expected)
    builder.ps.validate(standalone.id)
    result = builder.ts.get(standalone.theorem_id)
    assert standalone.status == "verified"
    assert builder.fs.get(result.conclusion_formula_id).hash == builder.fs.get(theorem.conclusion_formula_id).hash
    # The dependency report includes the logical axiom used by both UI steps.
    assert {axiom.name for axiom in builder.ps.list_used_axioms(standalone.id)} == {
        "IsBoundedAbove 定義公理", "全称除去公理",
    }
    steps = builder.ps.list_steps(standalone.id)
    assert len(steps) == 5
    assert all(step.step_kind != "theorem" for step in steps)


def test_unbounded_natural_order_has_default_supremum_value(fresh_seeded_session):
    # A totalized term may equal 0 even though the set has no upper bound.
    builder = OrderProofs(fresh_seeded_session, "rationals")
    omega, order, s = map(builder.atom, ("ω", "ordN", "s"))
    builder.start()
    not_bounded = builder.cite(INTEGER_STATEMENTS["NO12"][0])
    carrier = builder.left(builder.cite(INTEGER_STATEMENTS["NO2"][0]))
    subset = builder.cite("包含:反射律", terms={"a": omega})
    subset = builder.rewrite(builder.sym(carrier), subset, lambda t: builder.subset(omega, t))
    goal = builder.some("s", builder.op("IsSupremum", s, omega, order))
    exists = builder.assume(goal)
    rule = builder.order("UB4", A=omega, P=order)

    def contradict(supremum):
        upper = builder.order("SP1", supremum, A=omega, P=order)
        _, body = builder.parts(builder.tokens(rule))
        _, exists_upper = builder.parts(body)
        witness = builder.ei(upper, "s", builder.opened(exists_upper, "s"), s)
        bounded = builder.iff_out(rule, builder.pair(subset, witness), True)
        return builder.not_out(not_bounded, bounded)

    impossible = builder.using_witness(exists, "s", contradict)
    no_supremum = builder.not_in(builder.close(exists, impossible))
    default = builder.order("SP5", no_supremum, A=omega, P=order)
    builder.rewrite(builder.sym(builder.definition("0")), default,
                    lambda t: builder.eq(builder.op("sup", order, omega), t))
    proof = builder.finish("Default supremum of the natural order", builder.parse("sup(ordN, ω) = 0"))
    builder.ps.validate(proof.id)
    assert proof.status == "verified"
