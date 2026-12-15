"""The reviewed range-2 spike remains as a fixed executable witness."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPIKE = ROOT / "scripts" / "leanimport" / "StructureEncodingSpike.lean"


def _source() -> str:
    return SPIKE.read_text(encoding="utf-8")


def test_spike_contains_no_admitted_proof() -> None:
    source = _source()
    assert "sorry" not in source
    assert "admit" not in source


def test_spike_pins_total_graphs_and_bidirectional_rows() -> None:
    source = _source()
    assert "typed : graph ∈ ZFSet.funs A A" in source
    assert "typed : graph ∈ ZFSet.funs (ZFSet.prod A A) A" in source
    assert "theorem UnaryGraph.apply_eq_unique" in source
    assert "theorem BinaryGraph.apply_eq_unique" in source
    assert "theorem isSemiring_iff_realization" in source
    assert "theorem isCommRing_iff_realization" in source
    assert "ring : RingTuple A" in source
    assert "commMonoid : CommMonoidTuple A" in source
    assert "mul_coherence" in source
    assert "one_coherence" in source


def test_spike_uses_canonical_omitted_fields_and_real_first_gates() -> None:
    source = _source()
    for canonical in (
        "nsmulRec",
        "npowRecAuto",
        "Nat.unaryCast",
        "zsmulRec",
        "Int.castDef",
    ):
        assert canonical in source
    assert "@Odd.add_even (Elem A) (semiringOf d h)" in source
    assert "@WeierstrassCurve.b₄_of_isCharThreeJNeZeroNF" in source
