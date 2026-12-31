"""Verify statements, definitions and proof dependencies for real constructions."""

import json
from pathlib import Path

import pytest
from sqlalchemy import select

from dem.db.models import AxiomSystem
from dem.db.seeds._notation import validate_display_shapes
from dem.db.seeds.public_real_constructions_data import DEFINITIONS, STATEMENTS, IN_LAW, covers
from dem.db.seeds.public_reals_data import null_limit, qdiff
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.theorem import TheoremService
from test_public_reals import check_definition_mutation, check_missing_hypothesis
from test_public_relations_maps import assert_definition
from test_public_shared_variables import assert_ownership


SEED_PHASE = "public_real_constructions"
SPEC = json.loads((Path(__file__).parent / "fixtures" / "public-real-constructions-spec.json").read_text(encoding="utf-8"))


def original_proof(session, key):
    theorem = TheoremService(session).get_by_name(STATEMENTS[key][0])
    proof, = ProofService(session).list_for_theorem(theorem.id)
    return proof


def test_construction_statements(fresh_seeded_session):
    session = fresh_seeded_session
    assert_ownership(session, SEED_PHASE)
    validate_display_shapes(session)
    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    systems = list(session.scalars(select(AxiomSystem).order_by(AxiomSystem.id)))
    assert [s.name for s in systems] == SPEC["systems"]
    assert [row["name"] for row in SPEC["definitions"]] == [d[0] for d in DEFINITIONS]
    for row in SPEC["definitions"]:
        assert_definition(session, row)
    assert [row["key"] for row in SPEC["theorems"]] == list(STATEMENTS)
    for row in SPEC["theorems"]:
        name, premises, goal = STATEMENTS[row["key"]]
        assert (name, premises, goal) == (row["name"], tuple(p["dss"] for p in row["premises"]), row["dss"])
        theorem = ts.get_by_name(name)
        proof = original_proof(session, row["key"])
        assert (theorem.public_id, theorem.status, proof.public_id, proof.status) == (
            row["id"], "proven", row["proof_id"], "verified",
        )
        formulas = [fs.get(theorem.conclusion_formula_id), *(f for _, f in ts.list_premises(theorem.id))]
        for formula, pin in zip(formulas, [row, *row["premises"]], strict=True):
            assert formula.hash == pin["hash"]
            assert fs.parse_text(pin["dss"])[0] == ps._tokens_for_formula(formula.id)
        assert len(ps.list_steps(proof.id)) == row["steps"] <= 200
        valid = [s.name for s in systems if ps.is_valid_in_system(proof.id, s.id)]
        assert valid == row["valid"] and {"ZF", "ZFC", "MK"} <= set(valid)
        assert sorted(ax.name for ax in ps.list_used_axioms(proof.id)) == row["axioms"]
        assert "ZF選択公理" not in row["axioms"]


@pytest.mark.content_mutation
@pytest.mark.parametrize(("symbol", "old", "new", "keys"), [
    ("IsConvergentSeq", "IsSeqLimit(x, a, R)", "a ∈ Car(R)", ("LIM1", "LIM6", "CB6")),
    ("lim", "z ∈ a", "z ∈ x", ("LIM3", "LIM4", "CB9", "CB10", "CB12")),
    ("DedCuts", "A ⊂ Car(ℚ)", "A ⊂ Car(ℝ)", ("DC2", "DC20")),
    ("DedCuts", "∃ x. x ∈ A", "∃ x. x ∈ Car(ℚ)", ("DC2", "DC5")),
    ("DedCuts", "¬(y ∈ A)", "y ∈ A", ("DC2", "DC6")),
    ("DedCuts", "lt(ℚ, x, y) → x ∈ A", "lt(ℚ, y, x) → x ∈ A", ("DC2", "DC14")),
    ("DedCuts", "y ∈ A ∧ lt(ℚ, x, y)", "y ∈ A ∧ le(ℚ, x, y)", ("DC2", "DC13")),
    ("RealCut", "lt(ℝ, ev(ιℝ, x), r)", "le(ℝ, ev(ιℝ, x), r)", ("DC12", "DC29")),
    ("DedEval", "sup(ℝ, Image(ιℝ, x))", "inf(ℝ, Image(ιℝ, x))", ("DC9", "DC10")),
    ("WeierSets", "∃ x. x ∈ A", "∃ x. x ∈ Car(ℚ)", ("WE2", "WE6")),
    ("WeierSets", "IsBoundedAbove(A, ℚ)", "IsBoundedBelow(A, ℚ)", ("WE2", "WE8")),
    ("RatUpper", "IsUpperBound(y, A, ℚ)", "IsLowerBound(y, A, ℚ)", ("WE4", "WE15")),
    ("WeierEq", "RatUpper(x) = RatUpper(y)", "x = y", ("WE25", "WE29")),
    ("WeierLe", "RatUpper(y) ⊂ RatUpper(x)", "RatUpper(x) ⊂ RatUpper(y)", ("WE27", "WE28")),
    ("WeierEval", "sup(ℝ, Image(ιℝ, x))", "inf(ℝ, Image(ιℝ, x))", ("WE11", "WE12")),
    ("MonoSeqs", "IsMap(x, ω, Car(ℚ))", "IsMap(x, ω, Car(ℝ))", ("BM2", "BM3")),
    ("MonoSeqs", "le(ordN, n, m)", "le(ordN, m, n)", ("BM2", "BM11")),
    ("MonoSeqs", "IsBoundedAbove", "IsBoundedBelow", ("BM3", "BM12")),
    ("MonoEq", "zero(ℚ)", "unit(ℚ)", ("BM21", "BM25")),
    ("MonoLe", "RatUpper(Image(y, ω)) ⊂ RatUpper(Image(x, ω))",
     "RatUpper(Image(x, ω)) ⊂ RatUpper(Image(y, ω))", ("BM23", "BM24")),
    ("MonoEval", "Image(x, ω)", "Image(x, ∅)", ("BM4", "BM5")),
    ("PrefixMax", "le(ordN, k, x)", "lt(ordN, k, x)", ("PX6", "PX7")),
    ("PrefixMax", "le(ℚ, ev(f, i), y)", "le(ℚ, y, ev(f, i))", ("PX8", "GA17")),
    ("PrefixMin", "le(ordN, i, x)", "le(ordN, x, i)", ("PN7", "PN9")),
    ("PrefixMin", "le(ℚ, y, ev(f, i))", "le(ℚ, ev(f, i), y)", ("PN8", "GA16")),
    ("GridUp", "IsLeast", "IsGreatest", ("GA2", "GA4")),
    ("GridUp", "{}(r)", "{}(zero(ℝ))", ("GA3", "GA12")),
    ("GridLow", "succ(x)", "x", ("GA6", "GA7")),
    ("GridLow", "neg(ℚ, inv", "inv(ℚ, inv", ("GA7", "GA21")),
    ("IntLeft", "z ∈ a", "z ∈ b", ("NI1", "NI38")),
    ("IntRight", "z ∈ b", "z ∈ a", ("NI2", "NI5")),
    ("IntSeqs", "le(ordN, n, m)", "lt(ordN, n, m)", ("NI7", "NI9")),
    ("IntSeqs", "ev(IntRight(x), m), ev(IntRight(x), n)",
     "ev(IntRight(x), n), ev(IntRight(x), m)", ("NI10",)),
    ("IntSeqs", "zero(ℚ)", "unit(ℚ)", ("NI17", "NI20")),
    ("IntEq", "q ∈ Car(ℚ)", "q ∈ Car(ℝ)", ("NI27", "NI35")),
    ("IntEq", "le(ℚ, q, ev(IntRight(y)", "lt(ℚ, q, ev(IntRight(y)", ("NI34",)),
    ("IntLe", "IntRight(y)", "IntLeft(y)", ("NI29", "NI31")),
    ("IntEval", "∀ n.", "∃ n.", ("NI23", "NI24")),
    ("IntEval", "le(ℝ, y,", "lt(ℝ, y,", ("NI25", "NI40")),
    ("QuotLe", "⟨,⟩(u, v) ∈ S", "⟨,⟩(v, u) ∈ S", ("QD2", "WQ3")),
    ("QuotLe", "y = EqClass(R, v)", "y = EqClass(R, u)", ("QD4", "IQ5")),
    ("RealLift", "IsBijection", "IsSurjection", ("QD5", "MQ5")),
    ("RealLift", "ev(f, x)", "ev(f, g)", ("QD6", "WQ4")),
    ("DedLe", "x ⊂ y", "y ⊂ x", ("DQ2", "DQ9")),
    ("DedRat", "ev(ιℝ, x)", "zero(ℝ)", ("DQ8", "DQ11")),
    ("WeierRat", "{}(x)", "{}(zero(ℚ))", ("WQ8", "WQ10")),
    ("MonoRat", "ω × {}(x)", "{}(x) × ω", ("MQ7", "MQ13")),
    ("IntRat", "⟨,⟩(ω × {}(x), ω × {}(x))", "⟨,⟩(ω × {}(x), ω × {}(zero(ℚ)))", ("IQ8", "IQ12")),
])
def test_definition_mutation(fresh_seeded_session, symbol, old, new, keys):
    definitions = {row[0]: row for row in DEFINITIONS}
    check_definition_mutation(fresh_seeded_session, definitions, original_proof, symbol, old, new, keys)


@pytest.mark.parametrize(("key", "dropped"), [
    ("LIM3", "IsOrderedField(R)"),
    ("LIM6", "IsConvergentSeq(x, R)"),
    ("LIM8", "IsConvergentSeq(y, R)"),
    ("LIM11", "IsCompleteOrderedField(F)"),
    ("RC1", "IsRelation(R, X, X)"),
    ("RC2", "R = KerRel(f, X)"),
    ("RC3", "IsSurjection(f, X, Y)"),
    ("RC3", "R = KerRel(f, X)"),
    ("RC4", STATEMENTS["RC4"][1][2]),
    ("RC4", STATEMENTS["RC4"][1][3]),
    ("DC4", "¬(y ∈ A)"),
    ("DC13", "x ∈ A"),
    ("DC14", STATEMENTS["DC14"][1][2]),
    ("DC15", "A ∈ DedCuts"),
    ("DC20", "r ∈ Car(ℝ)"),
    ("DC21", "s ∈ Car(ℝ)"),
    ("DC23", "X ∈ DedCuts"),
    ("DC24", "A ∈ DedCuts"),
    ("DC28", "x ∈ Car(ℚ)"),
    ("WE5", "x ∈ A"),
    ("WE7", "IsUpperBound(y, A, ℚ)"),
    ("WE9", "A ∈ WeierSets"),
    ("WE15", "y ∈ Car(ℚ)"),
    ("WE16", "X ∈ WeierSets"),
    ("WE17", "A ∈ WeierSets"),
    ("WE18", "A ∈ DedCuts"),
    ("WE20", "r ∈ Car(ℝ)"),
    ("WE23", "x ∈ Car(ℚ)"),
    ("WE28", "A ∈ WeierSets"),
    ("WE32", "A ∈ WeierSets"),
    ("WE33", "x ∈ Car(ℚ)"),
    ("CB6", "x ∈ Car(CauchyRing(ℚ))"),
    ("CB8", "x ∈ Car(CauchyRing(ℚ))"),
    ("CB9", "IsCauchySeq(x, ℚ)"),
    ("CB10", "x ∈ Car(CauchyRing(ℚ))"),
    ("CB10", "y ∈ Car(CauchyRing(ℚ))"),
    ("CB11", "IsSeqLimit(ιℝ ∘ x, r, ℝ)"),
    ("CB11", "IsSeqLimit(ιℝ ∘ y, s, ℝ)"),
    ("CB12", "y ∈ Car(CauchyRing(ℚ))"),
    ("CB13", "IsSeqLimit(ιℝ ∘ x, r, ℝ)"),
    ("CB13", "IsSeqLimit(ιℝ ∘ y, s, ℝ)"),
    ("CB17", "x ∈ Car(ℚ)"),
    ("CB18", "r ∈ Car(ℝ)"),
    ("CB20", "x ∈ Car(CauchyRing(ℚ))"),
    ("CB21", "y ∈ Car(CauchyRing(ℚ))"),
    ("BM3", "x ∈ MonoSeqs"),
    ("BM9", "n ∈ ω"),
    ("BM10", "lt(ℝ, zero(ℝ), e)"),
    ("BM11", STATEMENTS["BM11"][1][4]),
    ("BM11", "le(ordN, N, n)"),
    ("BM12", "x ∈ MonoSeqs"),
    ("BM13", "IsMap(x, ω, Car(ℚ))"),
    ("BM13", "IsCauchySeq(ιℝ ∘ x, ℝ)"),
    ("BM14", "x ∈ MonoSeqs"),
    ("BM16", "x ∈ MonoSeqs"),
    ("BM17", "x ∈ MonoSeqs"),
    ("BM17", "y ∈ MonoSeqs"),
    ("BM18", "y ∈ MonoSeqs"),
    ("BM19", "x ∈ MonoSeqs"),
    ("BM24", "y ∈ MonoSeqs"),
    ("BM28", "x ∈ Car(ℚ)"),
    ("IX2", "le(ordN, k, n)"),
    ("IX3", "IsOrderedField(R)"),
    ("PX1", "le(ordN, n, 0)"),
    ("PX2", "le(ordN, m, succ(n))"),
    ("PX4", "n ∈ ω"),
    ("PN4", "IsMap(f, ω, Car(ℚ))"),
    ("PX5", "IsMap(f, ω, Car(ℚ))"),
    ("PN7", "n ∈ ω"),
    ("PX9", "le(ordN, n, m)"),
    ("PN9", "le(ordN, n, m)"),
    ("GA1", "n ∈ ω"),
    ("GA2", "r ∈ Car(ℝ)"),
    ("GA4", "n ∈ ω"),
    ("GA7", "n ∈ ω"),
    ("GA12", "r ∈ Car(ℝ)"),
    ("GA16", "le(ordN, n, m)"),
    ("GA17", "n ∈ ω"),
    ("GA21", "r ∈ Car(ℝ)"),
    ("GA23", "r ∈ Car(ℝ)"),
    ("GA24", "le(ℝ, u, r)"),
    ("GA24", "le(ℝ, r, v)"),
    ("GA24", "le(ℝ, v, add(ℝ, u, e))"),
    ("GA25", STATEMENTS["GA25"][1][-1]),
    ("GA26", "r ∈ Car(ℝ)"),
    ("GA27", "r ∈ Car(ℝ)"),
    ("GA29", "r ∈ Car(ℝ)"),
    ("NI1", "IsMap(a, ω, Car(ℚ))"),
    ("NI2", "IsMap(b, ω, Car(ℚ))"),
    ("NI5", IN_LAW.replace("IntLeft(x)", "a").replace("IntRight(x)", "b")),
    ("NI5", null_limit(qdiff("a", "b"))),
    ("NI7", "le(ordN, n, m)"),
    ("NI10", "m ∈ ω"),
    ("NI11", "x ∈ IntSeqs"),
    ("NI14", "n ∈ ω"),
    ("NI15", "x ∈ IntSeqs"),
    ("NI18", "q ∈ Car(ℚ)"),
    ("NI19", "lt(ℝ, zero(ℝ), e)"),
    ("NI19", "le(ℝ, ev(ιℝ, q), e)"),
    ("NI20", "x ∈ IntSeqs"),
    ("NI21", covers("r")),
    ("NI21", "r ∈ Car(ℝ)"),
    ("NI22", "x ∈ IntSeqs"),
    ("NI24", "x ∈ IntSeqs"),
    ("NI30", "y ∈ IntSeqs"),
    ("NI31", "x ∈ IntSeqs"),
    ("NI32", "n ∈ ω"),
    ("NI34", "x ∈ IntSeqs"),
    ("NI34", "y ∈ IntSeqs"),
    ("NI37", "r ∈ Car(ℝ)"),
    ("NI38", "r ∈ Car(ℝ)"),
    ("NI39", "x ∈ Car(ℚ)"),
    ("NI40", "x ∈ Car(ℚ)"),
    ("QD1", "IsEquivRel(R, X)"),
    ("QD2", "b ∈ Quot(X, R)"),
    ("QD3", "R = KerRel(f, X)"),
    ("QD3", "EqClass(R, x) = EqClass(R, y)"),
    ("QD4", STATEMENTS["QD4"][1][2]),
    ("QD4", "x ∈ X"),
    ("QD5", STATEMENTS["QD5"][1][0]),
    ("QD5", STATEMENTS["QD5"][1][1]),
    ("QD7", STATEMENTS["QD7"][1][-1]),
    ("QD7", "R = KerRel(f, X)"),
    ("QD8", "y ∈ X"),
    ("QD9", "IsRelation(S, X, X)"),
    ("QD9", STATEMENTS["QD9"][1][-1]),
    ("QD10", "IsMap(h, Car(ℚ), X)"),
    ("QD11", STATEMENTS["QD11"][1][-1]),
    ("QD12", "x ∈ Car(ℚ)"),
    ("DQ2", "x ∈ DedCuts"),
    ("WQ3", "y ∈ WeierSets"),
    ("MQ3", "x ∈ MonoSeqs"),
    ("IQ3", "y ∈ IntSeqs"),
    ("WQ4", "x ∈ WeierSets"),
    ("MQ4", "x ∈ MonoSeqs"),
    ("IQ4", "x ∈ IntSeqs"),
    ("CQ2", "x ∈ Car(ℚ)"),
    *((code + "10", "x ∈ Car(ℚ)") for code in ("DQ", "WQ", "MQ", "IQ", "CQ")),
    *((code + "13", "y ∈ Car(ℚ)") for code in ("DQ", "WQ", "MQ", "IQ", "CQ")),
    ("UI1", STATEMENTS["UI1"][1][-1]),
    ("UI2", STATEMENTS["UI2"][1][-2]),
    ("UI2", "x ∈ X"),
    ("UI3", "y ∈ Y"),
    ("UI3", "ev(u, y) = ev(g, x)"),
    ("UI4", "IsBijection(u, Y, Car(ℝ))"),
    ("UI5", "IsSet(Y)"),
    ("UI6", STATEMENTS["UI6"][1][-1]),
    ("UI7", "IsMap(f, X, Y)"),
    ("UI7", STATEMENTS["UI7"][1][-1]),
    *(("UI2", premise) for premise in STATEMENTS["UI2"][1][:8]),
    *(("UI8", premise) for premise in STATEMENTS["UI8"][1]),
    *((key, premise) for key in ("PC1", "PC2", "PC3", "PC4", "PC5", "PC6", "PC7")
      for premise in STATEMENTS[key][1]),
])
def test_required_hypotheses(fresh_seeded_session, key, dropped):
    check_missing_hypothesis(fresh_seeded_session, STATEMENTS, original_proof, key, dropped)
