"""Every retired birth key stays absent from the public seed."""
import copy
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from dem.db.models import Base
from dem.db.seeds import public_algebra, public_integers, public_rationals
from dem.identity import public_id_from_key

FIXTURES = Path(__file__).parent / "fixtures"
EXPECTED = {
    "dem.public.algebra::op": "beta-2026-11.23",
    "dem.public.algebra::IsSemigroup": "beta-2026-11.23",
    "dem.public.algebra::IsMonoid": "beta-2026-11.23",
    "dem.public.integers::ℤ": "beta-2026-12.2",
    "dem.public.rationals::ℚ": "beta-2026-12.2",
}


def retirement_fixture():
    data = json.loads((FIXTURES / "retired-birth-keys.json").read_text(encoding="utf-8"))
    return data


def retirements(data):
    assert set(data) == {"schema_version", "entries"} and data["schema_version"] == 1
    seen = set()
    for row in data["entries"]:
        assert set(row) == {"key", "kinds", "retired_after", "reason"}
        assert row["key"] not in seen and row["key"] in EXPECTED
        assert row["kinds"] == ["symbol", "definition", "axiom"]
        assert row["retired_after"] == EXPECTED[row["key"]] and row["reason"]
        seen.add(row["key"])
        for kind in row["kinds"]:
            yield public_id_from_key(kind, row["key"])
    assert seen == set(EXPECTED)


def assert_absent(session, ids):
    for table in Base.metadata.sorted_tables:
        if "public_id" in table.c:
            matches = set(session.scalars(select(table.c.public_id).where(table.c.public_id.in_(ids))))
            assert not matches, (table.name, matches)


def test_retired_ids_are_absent(all_seeded_session):
    assert_absent(all_seeded_session, set(retirements(retirement_fixture())))


@pytest.mark.parametrize(("module", "keys", "name", "parent"), [
    (public_algebra, "BUNDLED_KEYS", "op", "public_class_relations"),
    (public_algebra, "BUNDLED_KEYS", "IsSemigroup", "public_class_relations"),
    (public_algebra, "BUNDLED_KEYS", "IsMonoid", "public_class_relations"),
    (public_integers, "ORDERED_KEYS", "ℤ", "public_ordered_rings"),
    (public_rationals, "ORDERED_KEYS", "ℚ", "public_integers"),
])
def test_reused_key_is_detected(seed_snapshot_factory, monkeypatch, module, keys, name, parent):
    retired = set(retirements(retirement_fixture()))
    with seed_snapshot_factory.session(parent) as session:
        module.register_definitions(session)
        assert_absent(session, retired)
        session.rollback()
        monkeypatch.setattr(module, keys, getattr(module, keys) - {name})
        module.register_definitions(session)
        with pytest.raises(AssertionError, match="symbol"):
            assert_absent(session, retired)


def test_retirement_fixture_has_exact_ids():
    data = retirement_fixture()
    assert set(retirements(data)) == {
        public_id_from_key(kind, key)
        for key in EXPECTED
        for kind in ("symbol", "definition", "axiom")
    }
    unexpected = copy.deepcopy(data)
    unexpected["entries"][0]["key"] = "dem.public.algebra::unexpected"
    wrong_release = copy.deepcopy(data)
    wrong_release["entries"][-1]["retired_after"] = "beta-2026-11.23"
    for invalid in (unexpected, wrong_release):
        with pytest.raises(AssertionError):
            set(retirements(invalid))
