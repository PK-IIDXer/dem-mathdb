"""Workspace exports preserve attribution for imported theorem entities."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from zipfile import ZipFile

from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.models import ImportRecord
from dem.db.models.theorem import Theorem
from webapi.workspace_export import WorkspaceExportMetadata, write_workspace_export


SEED_PHASE = "lean_vocabulary"
SEED_DATABASE = "sqlite"


def test_workspace_export_carries_entity_attribution_and_notice(
    fresh_seeded_session: Session,
    tmp_path: Path,
) -> None:
    theorem = fresh_seeded_session.scalar(select(Theorem).order_by(Theorem.id))
    assert theorem is not None
    now = datetime.now(timezone.utc)
    fresh_seeded_session.add(
        ImportRecord(
            theorem_id=theorem.id,
            source_system="lean4",
            source_system_version="v4.33.1",
            library="mathlib",
            library_version="v4.33.1",
            library_commit="0df444a360eaa60ab8c11dca51a86af692955474",
            declaration="of_not_not",
            module="Mathlib.Logic.Basic",
            file="Mathlib/Logic/Basic.lean",
            line=260,
            source_statement="∀ {a : Prop}, ¬¬a → a",
            source_statement_hash="0" * 64,
            universe_params=0,
            source_axioms='["propext", "Classical.choice", "Quot.sound"]',
            translator_version="b2.expr-v1.canonical-v1",
            mapping_table_version="b1.structure-range2-v1",
            prop_encoding="[]",
            check_model="passed",
            check_roundtrip="passed",
            check_toolchain="Lean 4.33.1 / Mathlib v4.33.1",
            check_artifact_hash="1" * 64,
            checked_at=now,
            license="Apache-2.0",
            copyright="Copyright (c) 2016 Jeremy Avigad. All rights reserved.",
            authors="Jeremy Avigad, Leonardo de Moura",
            upstream_origin="human",
            retrieved_at=now,
        )
    )
    fresh_seeded_session.flush()
    destination = tmp_path / "external-attribution.dempkg"

    write_workspace_export(
        fresh_seeded_session,
        destination,
        WorkspaceExportMetadata(
            package="workspace.external-attribution",
            description="External attribution test",
        ),
    )

    with ZipFile(destination) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["license"] == "Apache-2.0"
        assert manifest["license_scope"] == "imported_entities_only"
        notice = archive.read("NOTICE").decode("utf-8")
        assert "Jeremy Avigad" in notice
        assert "translated into a DEM formula" in notice
        record = json.loads(archive.read("import_records.jsonl"))
        assert record["theorem_public_id"] == theorem.public_id
        assert record["license"] == "Apache-2.0"
        assert record["modification"] == "translated into a DEM formula"
