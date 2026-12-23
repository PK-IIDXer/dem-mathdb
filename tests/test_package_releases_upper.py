"""Final-corpus reference-join and partition checks on the full public cascade."""
import json
from collections import Counter

import pytest
from sqlalchemy import and_, func, select
from sqlalchemy.exc import ProgrammingError

from beta_fixture import base_phase
from dem.db.models import Package, PackageRelease, SharedVariable, Symbol
from dem.db.seeds.public_catalog import PACKAGE_ENTITIES
from dem.db.seeds.public_packages import MODELS, PACKAGE_GROUPS, package_name
from dem.services.package import check_release_dependencies
import dem.services.package as package_service
from webapi.package_export import write_package_export
from webapi.workspace_export import write_workspace_export, WorkspaceExportMetadata

SEED_PHASE = base_phase()

# Public packages currently use explicit comprehension/predicate/function definitions
# without descriptive existence-uniqueness proof links.
EXPECTED_EMPTY_REFERENCES = {"definition.existence_uniqueness_proof_id"}


def _reference_counts(session):
    counts = {}
    for reason, owner, source, target, predicate in package_service._dependency_references():
        assert reason not in counts
        target = target.alias("dependency_target")
        counts[reason] = session.scalar(
            select(func.count()).select_from(source.join(target, predicate(target)))
            .where(owner.c.release_id.is_not(None))
        )
    return counts


def _assert_reference_coverage(counts):
    empty = {reason for reason, count in counts.items() if count == 0}
    assert empty == EXPECTED_EMPTY_REFERENCES, counts
    assert counts["definition.new_symbol_id,namespace_id,name"] > 0


def test_complete_corpus_reference_joins(seeded_session, tmp_path):
    counts = _reference_counts(seeded_session)
    (tmp_path / "reference-counts.json").write_text(
        json.dumps(counts, indent=2), encoding="utf-8"
    )
    _assert_reference_coverage(counts)


def test_id_only_join_mutation_is_detected(seeded_session, monkeypatch):
    # Reintroduce the erroneous remote-id assumption for every local column.
    monkeypatch.setattr(package_service, "_reference_join", lambda constraint, dest:
        and_(*(dest.c.id == fk.parent for fk in constraint.elements)))
    if seeded_session.bind.dialect.name == "sqlite":
        counts = _reference_counts(seeded_session)
        assert counts["definition.new_symbol_id,namespace_id,name"] == 0
        with pytest.raises(AssertionError):
            _assert_reference_coverage(counts)
    else:
        # PostgreSQL rejects the mismatched integer/text operator before coverage;
        # isolate its failed transaction so later corpus checks can still run.
        with pytest.raises(ProgrammingError) as error:
            with seeded_session.begin_nested():
                _reference_counts(seeded_session)
        assert error.value.orig.sqlstate == "42883"  # Undefined operator/function, independent of locale.


def test_complete_corpus_partition(seeded_session, tmp_path):
    session = seeded_session
    catalog = {model.__tablename__: {} for model in MODELS}
    for phase in PACKAGE_ENTITIES.values():
        for kind, ids in phase["entities"].items():
            for pid in ids:
                assert pid not in catalog[kind]
                catalog[kind][pid] = package_name(phase["package"])
    shared_symbol_pids = set(
        session.scalars(
            select(Symbol.public_id).join(
                SharedVariable, SharedVariable.symbol_id == Symbol.id
            )
        )
    )
    releases = list(
        session.execute(
            select(PackageRelease.id, Package.name)
            .join(Package, Package.id == PackageRelease.package_id)
            .order_by(Package.name)
        )
    )
    assert {name for _, name in releases} == {package_name(key) for key, _, _ in PACKAGE_GROUPS}
    names = dict(releases)
    for model in MODELS:
        rows = list(session.execute(select(model.public_id, model.release_id)))
        if model is Symbol:
            shared_rows = [(pid, rel) for pid, rel in rows if pid in shared_symbol_pids]
            assert all(rel is None for _, rel in shared_rows)
            rows = [(pid, rel) for pid, rel in rows if pid not in shared_symbol_pids]
        assert {pid for pid, _ in rows} == set(catalog[model.__tablename__])
        assert all(names.get(release) == catalog[model.__tablename__][pid] for pid, release in rows)
    report = []
    totals = Counter()
    for release, name in releases:
        assert check_release_dependencies(session, release) == []
        first = write_package_export(session, tmp_path / f"{name}.dempkg", release)
        second = write_package_export(session, tmp_path / "repeat.dempkg", release)
        assert first.path.read_bytes() == second.path.read_bytes()
        totals.update(first.row_counts)
        report.append({"package": name, "counts": first.row_counts, "bytes": first.path.stat().st_size})
    whole = write_workspace_export(
        session, tmp_path / "whole.dempkg", WorkspaceExportMetadata("test.whole", "complete seed")
    )
    assert whole.row_counts["shared_variables.jsonl"] == len(shared_symbol_pids)
    for kind in ("symbols", "definitions", "axioms", "axiom_systems", "theorems", "proofs", "proof_steps"):
        assert totals[kind + ".jsonl"] == whole.row_counts[kind + ".jsonl"]
    (tmp_path / "package-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
