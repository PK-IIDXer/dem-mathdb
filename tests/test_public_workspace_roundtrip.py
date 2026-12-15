import json
from pathlib import Path

from beta_fixture import base_phase
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dem.db.engine import make_engine
from dem.db.models import Namespace, Proof, Theorem
from dem.services.theorem import TheoremService
from scripts.workspace_import import import_workspace
from webapi.schema_revision import upgrade_content_schema
from webapi.workspace_export import WorkspaceExportMetadata, write_workspace_export

SEED_PHASE = base_phase()


def _spec_theorem_ids(source_theorems):
    fixtures = Path(__file__).parent / "fixtures"
    paths = sorted(fixtures.glob("public-*-spec.json"), key=lambda path: path.name)
    assert paths, f"no public spec fixtures in {fixtures}"
    for path in paths:
        spec = json.loads(path.read_text(encoding="utf-8"))
        rows = [row for key, section in spec.items()
                if isinstance(section, list) and (key == "theorems" or key.endswith("_theorems"))
                for row in section]
        unpinned_names = spec.get("statements", {}).keys() | spec.get("proofs", {}).keys()
        assert rows or unpinned_names, f"{path.name}: no theorem entries"
        for row in rows:
            yield path.name, row["name"], row["id"]
        # The foundation spec names its theorems in mappings without ID pins.
        for name in sorted(unpinned_names):
            yield path.name, name, source_theorems.get_by_name(name).public_id


def test_workspace_roundtrip(fresh_seeded_session, seed_snapshot_factory, tmp_path):
    archive = tmp_path / "workspace.dem"
    restored = tmp_path / "restored.dem"
    write_workspace_export(
        fresh_seeded_session, archive, WorkspaceExportMetadata("test.seed", SEED_PHASE)
    )
    with seed_snapshot_factory.empty_database_url() as target_url:
        upgrade_content_schema(target_url)
        engine = make_engine(target_url)
        try:
            with Session(engine) as preparation, preparation.begin():
                pending = {row.id: row for row in preparation.scalars(select(Namespace))}
                while pending:
                    parents = {row.parent_id for row in pending.values()}
                    leaves = [key for key in pending if key not in parents]
                    assert leaves, "cycle in migration-created namespaces"
                    for key in leaves:
                        preparation.delete(pending.pop(key))
                    preparation.flush()
            with Session(engine) as target:
                result = import_workspace(target, archive)
                for statement in (
                    select(func.count()).select_from(Theorem),
                    select(func.count()).select_from(Proof).where(Proof.status == "verified"),
                ):
                    assert target.scalar(statement) == fresh_seeded_session.scalar(statement) > 0

                source_theorems = TheoremService(fresh_seeded_session)
                target_theorems = TheoremService(target)
                for fixture, name, expected_id in _spec_theorem_ids(source_theorems):
                    actual_id = target_theorems.get_by_name(name).public_id
                    assert actual_id == expected_id, f"{fixture}: {name} public_id mismatch"

                write_workspace_export(target, restored, result.metadata)
        finally:
            engine.dispose()
    assert restored.read_bytes() == archive.read_bytes()
