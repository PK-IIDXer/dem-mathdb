"""Additional K0 checks use the selected system's persisted formulas."""
from pathlib import Path

import pytest
from sqlalchemy import select
from dem.db.models import Axiom, AxiomSystem, AxiomSystemMember
from scripts.leanimport import generate
from scripts.leanimport.mapping import MappingError
from scripts.leanimport.mk_checks import build_mutations

SEED_PHASE = "lean_mk"
MAPPING = Path(__file__).resolve().parents[1] / "leanimport/mapping/mathlib-v4.33.1.json"


def _database_url(session) -> str:
    return session.get_bind().engine.url.render_as_string(hide_password=False)


def test_additional_k0_checks_the_exact_36_mk_members(seeded_session, tmp_path):
    database = _database_url(seeded_session)
    report = generate.build(database, MAPPING, tmp_path, additional_k0_systems=("MK",))
    expected = set(seeded_session.scalars(select(Axiom.name).join(AxiomSystemMember)
        .join(AxiomSystem).where(AxiomSystem.name == "MK")))
    assert len(report.k0_axioms) == 34
    extra = report.additional_k0["K0Extra1.lean"]
    assert extra["system"] == "MK" and set(extra["axioms"]) == expected and len(expected) == 36
    source = (tmp_path / "K0Extra1.lean").read_text(encoding="utf-8")
    assert source.count("theorem k0_") == 36
    assert "DemLeanIsSetSpike.ax_class_comprehension" in source
    assert "DemLeanIsSetSpike.ax_class_extensionality" in source
    assert "sorry" not in source
    # Second read-only build must observe the exact same database fingerprint.
    repeat = generate.build(database, MAPPING, tmp_path / "repeat", additional_k0_systems=("MK",))
    assert repeat.database_fingerprint == report.database_fingerprint


@pytest.mark.parametrize("systems", [("missing-system",), ("MK", "MK"), ("",), ("Leanの土台",)])
def test_additional_k0_refuses_missing_duplicate_or_invalid_systems(seeded_session, tmp_path, systems):
    with pytest.raises(MappingError):
        generate.build(_database_url(seeded_session), MAPPING, tmp_path,
                       additional_k0_systems=systems)


def test_mk_mutations_change_only_the_target_generated_axiom(seeded_session, tmp_path):
    generate.build(_database_url(seeded_session), MAPPING, tmp_path,
                   additional_k0_systems=("MK",))
    source = tmp_path / "K0Extra1.lean"
    original = source.read_text(encoding="utf-8")
    records = build_mutations(source, tmp_path)
    assert len(records) == 2 and all(r["expected"] == "reject" for r in records)
    for row in records:
        mutated = (tmp_path / row["artifact"]).read_text(encoding="utf-8")
        assert mutated != original and mutated.count("theorem k0_") == 36
        assert mutated.count("DemLeanIsSetSpike.ax_class_comprehension") == 1
        assert mutated.count("DemLeanIsSetSpike.ax_class_extensionality") == 1
        assert "Lean.collectAxioms" in mutated and "sorry" not in mutated
    malformed = tmp_path / "bad.lean"
    malformed.write_text(original.replace("MK類内包公理図式", "different"), encoding="utf-8")
    with pytest.raises(ValueError, match="missing generated axiom"):
        build_mutations(malformed, tmp_path)
