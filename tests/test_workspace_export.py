"""Phase 3.8 machine-readable workspace export contracts."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
from zipfile import ZipFile

import pytest
from sqlalchemy import func, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from dem.api import DemApi
from dem.db.models.language import Formula, FormulaToken
from dem.db.models.theorem import Proof, Theorem
from dem.services.proof import ProofService
from webapi.schema_revision import upgrade_content_schema
from webapi.workspace_export import (
    _JSONL_EXPORTS,
    _compile_export_query,
    WorkspaceExportMetadata,
    WorkspaceExportSchemaError,
    export_member_names,
    write_workspace_export,
)


SEED_PHASE = "public_rationals"


def test_workspace_export_text_ordering_compiles_for_each_dialect() -> None:
    for item in _JSONL_EXPORTS:
        sqlite_sql = _compile_export_query(item.query, sqlite.dialect())
        postgres_sql = _compile_export_query(item.query, postgresql.dialect())

        assert "[[utf8:" not in sqlite_sql
        assert "[[utf8:" not in postgres_sql
        if "[[utf8:" in item.query:
            assert " AS BLOB)" in sqlite_sql
            assert "convert_to(" in postgres_sql
            assert " AS BYTEA)" not in postgres_sql


def _records(archive: ZipFile, filename: str) -> Iterator[dict[str, object]]:
    with archive.open(filename) as member:
        for line in member:
            yield json.loads(line)


def _non_null(record: dict[str, object], field: str) -> set[object]:
    value = record[field]
    return {value} if value is not None else set()


def test_workspace_export_reference_closure_supports_reverification(
    seeded_session: Session, tmp_path: Path
) -> None:
    """Every transported reference resolves inside the same export archive."""
    destination = tmp_path / "complete-workspace.dempkg"
    result = write_workspace_export(
        seeded_session,
        destination,
        WorkspaceExportMetadata(
            package="workspace.reference-closure",
            description="Top-level seed snapshot reference-closure test",
        ),
    )

    with ZipFile(result.path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert set(archive.namelist()) == {
            "manifest.json",
            *export_member_names(manifest["schema_version"]),
        }
        assert manifest["depends"] == {}
        assert manifest["license"] is None
        assert manifest["derived_fields"] == {
            "proofs.jsonl": ["status"],
            "theorems.jsonl": ["status"],
        }
        assert "content_id" not in manifest["identity"]

        namespace_rows = list(_records(archive, "namespaces.jsonl"))
        namespaces = {row["name"] for row in namespace_rows}
        formula_types = {
            row["name"] for row in _records(archive, "formula_types.jsonl")
        }
        symbol_type_rows = list(_records(archive, "symbol_types.jsonl"))
        symbol_types = {row["name"] for row in symbol_type_rows}
        symbol_rows = list(_records(archive, "symbols.jsonl"))
        shared_var_rows = (
            list(_records(archive, "shared_variables.jsonl"))
            if "shared_variables.jsonl" in archive.namelist()
            else []
        )
        symbols = {row["public_id"] for row in symbol_rows} | {
            row["public_id"] for row in shared_var_rows
        }
        inference_rules = {
            row["name"] for row in _records(archive, "inference_rules.jsonl")
        }
        formula_rows = list(_records(archive, "formulas.jsonl"))
        formulas = {row["public_id"] for row in formula_rows}
        definition_rows = list(_records(archive, "definitions.jsonl"))
        definitions = {row["public_id"] for row in definition_rows}
        axiom_rows = list(_records(archive, "axioms.jsonl"))
        axioms = {row["public_id"] for row in axiom_rows}
        axiom_systems = {
            row["name"] for row in _records(archive, "axiom_systems.jsonl")
        }
        theorem_rows = list(_records(archive, "theorems.jsonl"))
        theorems = {row["public_id"] for row in theorem_rows}
        theorem_premise_rows = list(
            _records(archive, "theorem_premises.jsonl")
        )
        theorem_premises = {
            (row["theorem_public_id"], row["ord"])
            for row in theorem_premise_rows
        }
        proof_rows = list(_records(archive, "proofs.jsonl"))
        proofs = {row["public_id"] for row in proof_rows}
        proof_theorems = {
            row["public_id"]: row["theorem_public_id"] for row in proof_rows
        }
        step_rows = list(_records(archive, "proof_steps.jsonl"))
        steps = {(row["proof_public_id"], row["ord"]) for row in step_rows}

        assert all(
            row["parent"] is None or row["parent"] in namespaces
            for row in namespace_rows
        )
        assert all(row["output_formula_type"] in formula_types for row in symbol_type_rows)
        assert all(
            row["input_formula_type"] is None
            or row["input_formula_type"] in formula_types
            for row in symbol_type_rows
        )
        assert all(row["symbol_type"] in symbol_types for row in symbol_rows)
        assert all(row["namespace"] in namespaces for row in symbol_rows)
        assert all(row["formula_type"] in formula_types for row in formula_rows)

        for row in _records(archive, "symbol_aliases.jsonl"):
            assert row["symbol_public_id"] in symbols
        for row in _records(archive, "symbol_roles.jsonl"):
            assert row["symbol_public_id"] in symbols
        for row in _records(archive, "formula_tokens.jsonl"):
            assert row["formula_public_id"] in formulas
            assert _non_null(row, "symbol_public_id") <= symbols

        for row in definition_rows:
            assert row["new_symbol_public_id"] in symbols
            assert _non_null(row, "display_formula_public_id") <= formulas
            assert _non_null(row, "existence_uniqueness_proof_public_id") <= proofs
        for row in _records(archive, "definition_formal_params.jsonl"):
            assert row["definition_public_id"] in definitions
            assert row["param_symbol_public_id"] in symbols

        for row in axiom_rows:
            assert row["formula_public_id"] in formulas
            assert _non_null(row, "definition_public_id") <= definitions
        for row in _records(archive, "axiom_system_members.jsonl"):
            assert row["axiom_system"] in axiom_systems
            assert row["axiom_public_id"] in axioms

        for row in theorem_rows:
            assert row["namespace"] in namespaces
            assert row["conclusion_formula_public_id"] in formulas
        for row in theorem_premise_rows:
            assert row["theorem_public_id"] in theorems
            assert row["formula_public_id"] in formulas
        for row in proof_rows:
            assert row["theorem_public_id"] in theorems

        for row in step_rows:
            assert row["proof_public_id"] in proofs
            assert row["conclusion_formula_public_id"] in formulas
            assert _non_null(row, "axiom_public_id") <= axioms
            assert _non_null(row, "applied_proof_public_id") <= proofs
            assert _non_null(row, "inference_rule") <= inference_rules
            assert _non_null(row, "gen_variable_symbol_public_id") <= symbols
            if row["premise_ord"] is not None:
                assert (
                    proof_theorems[row["proof_public_id"]],
                    row["premise_ord"],
                ) in theorem_premises
        for row in _records(archive, "proof_step_args.jsonl"):
            assert (row["proof_public_id"], row["step_ord"]) in steps
            assert (row["proof_public_id"], row["referenced_step_ord"]) in steps
        for row in _records(archive, "proof_step_subst_terms.jsonl"):
            assert (row["proof_public_id"], row["step_ord"]) in steps
            assert row["source_symbol_public_id"] in symbols
            assert row["target_formula_public_id"] in formulas
        prop_subst_rows = list(_records(archive, "proof_step_subst_props.jsonl"))
        prop_substs = {
            (row["proof_public_id"], row["step_ord"], row["source_symbol_public_id"])
            for row in prop_subst_rows
        }
        for row in prop_subst_rows:
            assert (row["proof_public_id"], row["step_ord"]) in steps
            assert row["source_symbol_public_id"] in symbols
            assert row["body_formula_public_id"] in formulas
        for row in _records(archive, "proof_step_subst_prop_params.jsonl"):
            assert (row["proof_public_id"], row["step_ord"]) in steps
            assert (
                row["proof_public_id"],
                row["step_ord"],
                row["source_symbol_public_id"],
            ) in prop_substs
            assert row["source_symbol_public_id"] in symbols
            assert row["formal_param_symbol_public_id"] in symbols

    proof_service = ProofService(seeded_session)
    for proof_id in seeded_session.scalars(select(Proof.id).order_by(Proof.id)):
        assert {
            axiom.public_id for axiom in proof_service.list_used_axioms(proof_id)
        } <= axioms

    theorem_count = seeded_session.scalar(select(func.count()).select_from(Theorem))
    proof_count = seeded_session.scalar(select(func.count()).select_from(Proof))
    formula_count = seeded_session.scalar(select(func.count()).select_from(Formula))
    token_count = seeded_session.scalar(select(func.count()).select_from(FormulaToken))
    assert result.row_counts["theorems.jsonl"] == theorem_count >= 800
    assert result.row_counts["proofs.jsonl"] == proof_count >= 800
    assert result.row_counts["formulas.jsonl"] == formula_count > 10_000
    assert result.row_counts["formula_tokens.jsonl"] == token_count > 100_000


def test_workspace_export_is_byte_deterministic(
    seed_snapshot_factory, tmp_path: Path
) -> None:
    metadata = WorkspaceExportMetadata(
        package="workspace.determinism",
        description="Deterministic workspace export test",
    )
    first = tmp_path / "first.dempkg"
    second = tmp_path / "second.dempkg"

    with seed_snapshot_factory.empty_database_url() as database_url:
        upgrade_content_schema(database_url)
        api = DemApi.from_url(database_url)
        try:
            with api.session() as dem:
                write_workspace_export(dem.session, first, metadata)
                write_workspace_export(dem.session, second, metadata)
        finally:
            api.engine.dispose()

    with first.open("rb") as first_file, second.open("rb") as second_file:
        assert hashlib.file_digest(first_file, "sha256").digest() == hashlib.file_digest(
            second_file, "sha256"
        ).digest()


def test_workspace_export_requires_the_import_record_schema(
    seed_snapshot_factory, tmp_path: Path
) -> None:
    destination = tmp_path / "old-schema.dempkg"

    with seed_snapshot_factory.empty_database_url() as database_url:
        upgrade_content_schema(database_url, "20260923_0001")
        api = DemApi.from_url(database_url)
        try:
            with api.session() as dem:
                with pytest.raises(
                    WorkspaceExportSchemaError,
                    match="older than 20260923_0002.*upgrade before export",
                ):
                    write_workspace_export(
                        dem.session,
                        destination,
                        WorkspaceExportMetadata(
                            package="workspace.old-schema",
                            description="Old schema rejection test",
                        ),
                    )
        finally:
            api.engine.dispose()

    assert not destination.exists()
