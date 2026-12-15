"""Portable inference marker export projection."""

import json
from sqlalchemy import select
from zipfile import ZipFile

from dem.api import DemServices
from dem.db.models.theorem import Theorem
from webapi.workspace_export import WorkspaceExportMetadata, write_workspace_export

SEED_PHASE = "public_demo"
SEED_DATABASE = "sqlite"


def test_export_uses_public_theorem_ids_and_tag_names(seeded_session, tmp_path):
    dem = DemServices(seeded_session)
    theorem = seeded_session.scalar(select(Theorem).order_by(Theorem.id))
    marker = dem.tags.get_or_create("system:rule")
    other = dem.tags.get_or_create("ordinary:test")
    dem.tags.attach("theorem", theorem.id, marker.id)
    dem.tags.attach("theorem", theorem.id, other.id)
    destination = tmp_path / "rules.dempkg"
    write_workspace_export(
        seeded_session, destination,
        WorkspaceExportMetadata(package="rules.test", description="rule marker export"),
    )
    with ZipFile(destination) as archive:
        tags = [json.loads(line) for line in archive.open("tags.jsonl")]
        pairs = [json.loads(line) for line in archive.open("theorem_tags.jsonl")]
    assert {row["name"] for row in tags} >= {"system:rule", "ordinary:test"}
    assert {row["tag_name"] for row in pairs if row["theorem_public_id"] == theorem.public_id} >= {
        "system:rule", "ordinary:test",
    }
    assert all(set(row) == {"theorem_public_id", "tag_name"} for row in pairs)
