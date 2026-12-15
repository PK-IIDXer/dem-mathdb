"""The stage B-2 importer is a conjecture-only, whole-database-audited path."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
from sqlalchemy import func, inspect, select, text
from sqlalchemy.orm import Session

from dem.db.models import (
    Axiom,
    AxiomSystem,
    AxiomSystemMember,
    ImportRecord,
    Proof,
    ProofStep,
    Symbol,
)
from dem.db.seeds.lean_foundation import LEAN_FOUNDATION, LEAN_FOUNDATION_WITHOUT_CHOICE
from dem.services.proof import ProofService
from dem.errors import ValidationError
from scripts.leanimport.importer import (
    NAMESPACE,
    WriteBoundaryError,
    _database_url,
    assert_write_boundary,
    import_checked,
    snapshot_database,
)

SEED_PHASE = "lean_vocabulary"

NOT = "7ef55380-cb00-59f7-989f-1347cab26b12"
IMPLIES = "e72831d9-19bc-5094-abd7-359f275f87a1"


def _node(public_id: str, *children: dict) -> dict:
    return {"kind": "symbol", "public_id": public_id, "children": list(children)}


def _input() -> tuple[dict, dict, dict]:
    proposition = {"kind": "schema", "arity": 0, "ordinal": 0, "children": []}
    double_negation = _node(NOT, _node(NOT, copy.deepcopy(proposition)))
    translation = {
        "accepted": True,
        "formula": _node(IMPLIES, double_negation, copy.deepcopy(proposition)),
        "prop_encoding": [{"binder": "a", "encoding": "P1"}],
    }
    source = {
        "name": "of_not_not",
        "module": "Mathlib.Logic.Basic",
        "file": "Mathlib/Logic/Basic.lean",
        "line": 77,
        "statement": "∀ {a : Prop}, ¬¬a → a",
        "source_statement_hash": "0" * 64,
        "universe_params": 0,
        "axioms": ["Classical.choice", "propext", "Quot.sound"],
        "upstream_origin": "human",
    }
    checks = {
        "model": "passed",
        "roundtrip": "passed",
        "mapping_hash": __import__("scripts.leanimport.mapping", fromlist=["load"]).load(Path(__file__).resolve().parents[1] / "leanimport/mapping/mathlib-v4.33.1.json").content_hash,
        "translator_version": __import__("scripts.leanimport.translator", fromlist=["VERSION"]).VERSION,
        "toolchain": "Lean 4.33.1",
        "artifact_hash": "2" * 64,
    }
    return source, translation, checks


def _used_axioms(session: Session) -> dict[int, tuple[int, ...]]:
    service = ProofService(session)
    return {
        proof_id: tuple(row.id for row in service.list_used_axioms(proof_id))
        for proof_id in session.scalars(select(Proof.id).order_by(Proof.id))
    }


def _foundation_counts(session: Session) -> tuple[int, dict[str, int], int]:
    primitive = session.scalar(
        select(func.count()).select_from(Axiom).where(Axiom.origin_kind == "primitive")
    )
    systems = dict(
        session.execute(
            select(AxiomSystem.name, func.count(AxiomSystemMember.axiom_id))
            .join(AxiomSystemMember)
            .where(
                AxiomSystem.name.in_(
                    (LEAN_FOUNDATION, LEAN_FOUNDATION_WITHOUT_CHOICE)
                )
            )
            .group_by(AxiomSystem.id)
        ).all()
    )
    trusted_steps = session.scalar(select(func.count()).select_from(ProofStep))
    return int(primitive or 0), systems, int(trusted_steps or 0)


def test_import_diff_is_exact_and_validation_state_is_unchanged(
    fresh_seeded_session: Session,
) -> None:
    session = fresh_seeded_session
    source, translation, checks = _input()
    before = snapshot_database(session)
    axioms_before = _used_axioms(session)
    counts_before = _foundation_counts(session)

    result = import_checked(
        session, source, translation, checks, accepted_by="stage-b2-reviewer"
    )
    session.flush()
    after = snapshot_database(session)
    assert_write_boundary(before, after)

    changed = {table for table in before if before[table] != after[table]}
    assert changed <= {
        "theorem",
        "formula",
        "formula_token",
        "import_record",
        "authoring_provenance",
        "symbol",
        "namespace",
    }
    assert result.created
    assert session.scalar(
        text("select status from theorem where id = :id"), {"id": result.theorem_id}
    ) == "conjecture"
    assert session.scalar(
        text("select translator_version from import_record where theorem_id = :id"),
        {"id": result.theorem_id},
    ) == checks["translator_version"]
    new_namespaces = {
        row["name"]
        for key, row in after["namespace"].items()
        if key not in before["namespace"]
    }
    assert NAMESPACE in new_namespaces
    assert new_namespaces <= {"dem.lean", NAMESPACE}
    assert _used_axioms(session) == axioms_before
    assert _foundation_counts(session) == counts_before
    assert counts_before[0] == 35  # 8 public_core + 15 alternate logic + 12 ZF primitive axioms
    assert sorted(counts_before[1].values()) == [33, 34]


def test_snapshot_uses_only_the_session_target_schema_and_is_stable(
    fresh_seeded_session: Session,
) -> None:
    session = fresh_seeded_session
    table_names = set(inspect(session.connection()).get_table_names())
    before = snapshot_database(session)

    assert set(before) == table_names
    assert "alembic_version" in before
    assert snapshot_database(session) == before

    import_checked(session, *_input(), accepted_by="stage-b2-reviewer")
    session.flush()
    after = snapshot_database(session)
    assert snapshot_database(session) == after
    assert after["alembic_version"] == before["alembic_version"]


def test_symbol_usage_count_is_already_the_recalculated_index(
    fresh_seeded_session: Session,
) -> None:
    session = fresh_seeded_session
    import_checked(session, *_input(), accepted_by="stage-b2-reviewer")
    session.flush()
    before = dict(session.execute(select(Symbol.id, Symbol.usage_count)).all())
    from dem.services.symbol import SymbolService

    SymbolService(session).recalculate_usage_counts()
    session.flush()
    assert dict(session.execute(select(Symbol.id, Symbol.usage_count)).all()) == before


def test_import_reads_attribution_from_the_mathlib_source_header(
    fresh_seeded_session: Session,
    tmp_path: Path,
) -> None:
    source, translation, checks = _input()
    source.pop("upstream_origin")
    source_file = tmp_path / source["file"]
    source_file.parent.mkdir(parents=True)
    source_file.write_text(
        "/-\n"
        "Copyright (c) 2016 Jeremy Avigad. All rights reserved.\n"
        "Released under Apache 2.0 license as described in the file LICENSE.\n"
        "Authors: Jeremy Avigad, Leonardo de Moura\n"
        "-/\n",
        encoding="utf-8",
    )

    result = import_checked(
        fresh_seeded_session,
        source,
        translation,
        checks,
        accepted_by="stage-b2-reviewer",
        mathlib_root=tmp_path,
    )
    record = fresh_seeded_session.scalar(
        select(ImportRecord).where(ImportRecord.theorem_id == result.theorem_id)
    )
    assert record is not None
    assert record.copyright == "Copyright (c) 2016 Jeremy Avigad. All rights reserved."
    assert record.authors == "Jeremy Avigad, Leonardo de Moura"
    assert record.upstream_origin == "human"


def test_import_attributes_core_declarations_to_lean(
    fresh_seeded_session: Session,
    tmp_path: Path,
) -> None:
    source, translation, checks = _input()
    source.update(
        {
            "name": "core_of_not_not",
            "module": "Init.Prelude",
            "file": "Init/Prelude.lean",
        }
    )
    source.pop("upstream_origin")
    checks["toolchain"] = (
        "Lean (version 4.33.1, x86_64-w64-windows-gnu, "
        "commit 819816b2e0a3bf405af45ae5c7af2491d8f5bee6, Release)"
    )
    source_file = tmp_path / source["file"]
    source_file.parent.mkdir(parents=True)
    source_file.write_text(
        "/-\n"
        "Copyright (c) 2020 Microsoft Corporation. All rights reserved.\n"
        "Released under Apache 2.0 license as described in the file LICENSE.\n"
        "Authors: Leonardo de Moura, Mario Carneiro\n"
        "-/\n",
        encoding="utf-8",
    )

    result = import_checked(
        fresh_seeded_session,
        source,
        translation,
        checks,
        accepted_by="stage-b2-reviewer",
        lean_root=tmp_path,
    )
    record = fresh_seeded_session.scalar(
        select(ImportRecord).where(ImportRecord.theorem_id == result.theorem_id)
    )
    assert record is not None
    assert record.library == "lean"
    assert record.library_commit == "819816b2e0a3bf405af45ae5c7af2491d8f5bee6"
    assert record.copyright == "Copyright (c) 2020 Microsoft Corporation. All rights reserved."
    assert record.authors == "Leonardo de Moura, Mario Carneiro"
    assert record.upstream_origin == "human"


def test_equal_formula_reuses_theorem_and_imported_conjecture_cannot_be_cited(
    fresh_seeded_session: Session,
) -> None:
    session = fresh_seeded_session
    source, translation, checks = _input()
    first = import_checked(
        session, source, translation, checks, accepted_by="stage-b2-reviewer"
    )
    second_source = {**source, "name": "Classical.not_not_elim"}
    second = import_checked(
        session,
        second_source,
        translation,
        checks,
        accepted_by="stage-b2-reviewer",
    )
    assert not second.created
    assert second.theorem_id == first.theorem_id
    assert session.scalar(text("select count(*) from import_record")) == 2

    proof_service = ProofService(session)
    draft = proof_service.create_proof(first.theorem_id)
    with pytest.raises(ValidationError) as error:
        proof_service.suggest_step(
            draft.id, kind="theorem", applied_theorem_id=first.theorem_id
        )
    assert error.value.code == "proof.unverified_citation"


@pytest.mark.parametrize("failed_check", ["model", "roundtrip"])
def test_d6_refuses_a_statement_missing_either_lean_check(
    fresh_seeded_session: Session, failed_check: str
) -> None:
    source, translation, checks = _input()
    checks[failed_check] = "failed"
    before = snapshot_database(fresh_seeded_session)
    with pytest.raises(ValueError, match="both Lean checks"):
        import_checked(
            fresh_seeded_session,
            source,
            translation,
            checks,
            accepted_by="stage-b2-reviewer",
        )
    assert snapshot_database(fresh_seeded_session) == before


@pytest.mark.parametrize("forbidden", ["proof", "axiom_system_member"])
def test_whole_database_guard_detects_forbidden_writes(
    fresh_seeded_session: Session, forbidden: str
) -> None:
    session = fresh_seeded_session
    before = snapshot_database(session)
    if forbidden == "proof":
        theorem_id = session.scalar(select(Proof.theorem_id).limit(1))
        session.execute(
            text(
                "insert into proof "
                "(public_id, theorem_id, identity_ordinal, status) "
                "values ('mutation-proof', :theorem_id, 999999, 'draft')"
            ),
            {"theorem_id": theorem_id},
        )
    else:
        pair = session.execute(
            text(
                "select s.id, a.id from axiom_system s cross join axiom a "
                "where not exists (select 1 from axiom_system_member m "
                "where m.axiom_system_id=s.id and m.axiom_id=a.id) limit 1"
            )
        ).one()
        session.execute(
            text(
                "insert into axiom_system_member (axiom_system_id, axiom_id) "
                "values (:system_id, :axiom_id)"
            ),
            {"system_id": pair[0], "axiom_id": pair[1]},
        )
    session.flush()
    with pytest.raises(WriteBoundaryError, match=forbidden):
        assert_write_boundary(before, snapshot_database(session))


def test_importer_source_cannot_silently_drop_the_boundary_check() -> None:
    import inspect
    import scripts.leanimport.importer as importer

    source = inspect.getsource(importer.import_checked)
    assert "before = snapshot_database(session)" in source
    assert "assert_write_boundary(before, after)" in source


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("outside_table", "outside_importer_boundary"),
        ("symbol_column", "symbol UPDATE is restricted to usage_count"),
        ("namespace_update", "UPDATE is forbidden during import: namespace"),
        ("namespace_delete", "DELETE is forbidden during import: namespace"),
        ("theorem_status", "imported theorem must have conjecture status"),
        ("provenance_via", "import provenance must use via='import'"),
        ("proof", "write outside importer boundary: proof"),
        ("proof_step", "write outside importer boundary: proof_step"),
        ("proof_step_arg", "write outside importer boundary: proof_step_arg"),
        (
            "proof_step_subst_term",
            "write outside importer boundary: proof_step_subst_term",
        ),
        (
            "proof_step_subst_prop",
            "write outside importer boundary: proof_step_subst_prop",
        ),
        (
            "proof_step_subst_prop_param",
            "write outside importer boundary: proof_step_subst_prop_param",
        ),
        ("axiom", "write outside importer boundary: axiom"),
        (
            "axiom_system_member",
            "write outside importer boundary: axiom_system_member",
        ),
    ],
)
def test_boundary_guard_rejects_the_same_mutation_matrix_on_each_dialect(
    fresh_seeded_session: Session, mutation: str, message: str
) -> None:
    before = snapshot_database(fresh_seeded_session)
    after = copy.deepcopy(before)

    if mutation == "outside_table":
        before["outside_importer_boundary"] = {}
        after["outside_importer_boundary"] = {
            ("mutation",): {"id": "mutation"}
        }
    elif mutation == "symbol_column":
        key = next(iter(after["symbol"]))
        after["symbol"][key]["name"] = "mutation"
    elif mutation == "namespace_update":
        key = next(iter(after["namespace"]))
        after["namespace"][key]["name"] = "mutation"
    elif mutation == "namespace_delete":
        after["namespace"].pop(next(iter(after["namespace"])))
    elif mutation == "theorem_status":
        after["theorem"][("mutation",)] = {"status": "proven"}
    elif mutation == "provenance_via":
        after["authoring_provenance"][("mutation",)] = {"via": "manual"}
    else:
        after[mutation][("mutation",)] = {"id": "mutation"}

    with pytest.raises(WriteBoundaryError, match=message):
        assert_write_boundary(before, after)


def test_boundary_failure_rolls_back_the_savepoint_on_each_dialect(
    fresh_seeded_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    import scripts.leanimport.importer as importer

    before = snapshot_database(fresh_seeded_session)

    def reject_write(*_args: object) -> None:
        raise WriteBoundaryError("forced boundary failure")

    monkeypatch.setattr(importer, "assert_write_boundary", reject_write)
    with pytest.raises(WriteBoundaryError, match="forced boundary failure"):
        importer.import_checked(
            fresh_seeded_session,
            *_input(),
            accepted_by="stage-b2-reviewer",
        )

    assert snapshot_database(fresh_seeded_session) == before


def test_importer_database_url_requires_postgres_url() -> None:
    postgres_url = "postgresql+psycopg://dem_dev@localhost/example"
    assert _database_url(postgres_url) == postgres_url
    assert _database_url("postgresql://dem_dev@localhost/example") == postgres_url
    with pytest.raises(ValueError, match="PostgreSQL"):
        _database_url("sqlite:///workspace.db")
    with pytest.raises(ValueError, match="required"):
        _database_url(None)

@pytest.mark.parametrize('axioms', [['propext', 'sorryAx'], ['demLeakAx'], 'missing', None, 'propext', {}, [None], ['']])
def test_import_rejects_untrusted_or_missing_axioms_without_any_write(
    fresh_seeded_session: Session, axioms,
) -> None:
    source, translation, checks = _input()
    if axioms == 'missing':
        del source['axioms']
    else:
        source['axioms'] = axioms
    before = snapshot_database(fresh_seeded_session)
    assert set(before) == set(inspect(fresh_seeded_session.connection()).get_table_names())
    with pytest.raises(ValueError, match='Lean の公理'):
        import_checked(fresh_seeded_session, source, translation, checks, accepted_by='axiom-policy-test')
    assert snapshot_database(fresh_seeded_session) == before


@pytest.mark.parametrize('axioms', [[], ['propext'], ['propext', 'Classical.choice', 'Quot.sound']])
def test_import_accepts_standard_axiom_subsets(fresh_seeded_session: Session, axioms) -> None:
    import json
    source, translation, checks = _input()
    source['axioms'] = axioms
    result = import_checked(fresh_seeded_session, source, translation, checks, accepted_by='axiom-policy-test')
    record = fresh_seeded_session.scalar(select(ImportRecord).where(ImportRecord.theorem_id == result.theorem_id))
    assert json.loads(record.source_axioms) == axioms


@pytest.mark.parametrize("field,value", [
    ("translator_version", "b1b-range2.expr-v1.canonical-v2.axioms-v1.numerals-v1"),
    ("translator_version", None),
    ("mapping_hash", "0" * 64),
])
def test_import_rejects_stale_checks_before_any_write(
    fresh_seeded_session: Session, field: str, value,
) -> None:
    source, translation, checks = _input()
    checks[field] = value
    before = snapshot_database(fresh_seeded_session)
    with pytest.raises(ValueError, match="rerun Lean checks"):
        import_checked(fresh_seeded_session, source, translation, checks, accepted_by="stale-check-test")
    assert snapshot_database(fresh_seeded_session) == before
