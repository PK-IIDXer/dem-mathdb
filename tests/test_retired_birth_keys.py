"""Every retired birth key stays absent from the public seed."""
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from dem.db.models import Base
from dem.db.seeds import public_algebra
from dem.identity import public_id_from_key

FIXTURES = Path(__file__).parent / "fixtures"


def retirements():
    data = json.loads((FIXTURES / "retired-birth-keys.json").read_text(encoding="utf-8"))
    assert set(data) == {"schema_version", "entries"} and data["schema_version"] == 1
    seen = set()
    for row in data["entries"]:
        assert set(row) == {"key", "kinds", "retired_after", "reason"}
        assert row["key"] not in seen and row["key"].startswith("dem.public.algebra::")
        assert row["kinds"] == ["symbol", "definition", "axiom"]
        assert row["retired_after"] == "beta-2026-11.23" and row["reason"]
        seen.add(row["key"])
        for kind in row["kinds"]:
            yield public_id_from_key(kind, row["key"])
    assert seen == {f"dem.public.algebra::{name}" for name in ("op", "IsSemigroup", "IsMonoid")}


def assert_absent(session, ids):
    for table in Base.metadata.sorted_tables:
        if "public_id" in table.c:
            matches = set(session.scalars(select(table.c.public_id).where(table.c.public_id.in_(ids))))
            assert not matches, (table.name, matches)


def test_retired_ids_are_absent(all_seeded_session):
    assert_absent(all_seeded_session, set(retirements()))


@pytest.mark.parametrize("name", ("op", "IsSemigroup", "IsMonoid"))
def test_reused_key_is_detected(seed_snapshot_factory, monkeypatch, name):
    monkeypatch.setattr(public_algebra, "BUNDLED_KEYS", public_algebra.BUNDLED_KEYS - {name})
    with seed_snapshot_factory.session("public_class_relations", "sqlite") as session:
        public_algebra.register_definitions(session)
        with pytest.raises(AssertionError, match="symbol"):
            assert_absent(session, set(retirements()))
