"""Opt-in exact reconstruction of registered public releases."""
from dataclasses import asdict
import json
import os

from beta_fixture import base_phase
from dem.db.seeds.public_packages import PACKAGES
from time import perf_counter

from sqlalchemy import select
from sqlalchemy.orm import Session
import pytest

from test_workspace_import import engines
from dem.db.models import Package, PackageRelease
from scripts.package_import import reconstruct_lock
from scripts.import_workspace import peak_rss_bytes
from webapi.package_export import write_package_export
from webapi.workspace_export import write_workspace_export, WorkspaceExportMetadata
from package_system_export import orphan_formula_public_ids, without_formulas, assert_same_system

SEED_PHASE = base_phase()
pytestmark = pytest.mark.skipif(os.environ.get("DEM_PACKAGE_RECONSTRUCT_FULL") != "1",
                                reason="requires DEM_PACKAGE_RECONSTRUCT_FULL=1")


def test_lock_reconstructs_identical_system_twice(seeded_session, tmp_path, engines):
    _reconstruct_twice(seeded_session, tmp_path, engines, SEED_PHASE)


def _reconstruct_twice(session, tmp_path, engines, phase):
    metadata = WorkspaceExportMetadata("example.reconstruction", "exact lock reconstruction")
    original = tmp_path / "original.dempkg"
    whole = write_workspace_export(session, original, metadata)
    expected = tmp_path / "system.dempkg"
    excluded = orphan_formula_public_ids(session)
    excluded_counts = without_formulas(original, expected, excluded)
    entries = list(session.execute(select(PackageRelease.id, Package.name, PackageRelease.version)
                                   .join(Package).order_by(Package.name)))
    assert {(name, version) for _, name, version in entries} == {(row["name"], row["version"]) for row in PACKAGES}
    archives = tmp_path / "archives"
    for release, name, _ in entries:
        write_package_export(session, archives / f"{name}.dempkg", release)
    lock = {"schema_version": 1, "packages": {name: version for _, name, version in entries}}
    (tmp_path / "dem.lock").write_text(json.dumps(lock, indent=2), encoding="utf-8")
    report = {"phase": phase, "source_counts": whole.row_counts,
              "excluded_orphans": excluded_counts, "runs": []}
    report_path = tmp_path / "reconstruction-report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    for run in range(2):
        started = perf_counter()
        with Session(engines()) as target:
            results = reconstruct_lock(target, lock, archives)
            for result in results:
                path = tmp_path / f"{run}-{result.package}.dempkg"
                write_package_export(target, path, result.release_id)
                assert path.read_bytes() == (archives / f"{result.package}.dempkg").read_bytes()
            rebuilt = tmp_path / f"rebuilt-{run}.dempkg"
            write_workspace_export(target, rebuilt, metadata)
            assert_same_system(expected, rebuilt)
            if run:
                assert rebuilt.read_bytes() == (tmp_path / "rebuilt-0.dempkg").read_bytes()
        report["runs"].append({"wall_seconds": perf_counter() - started,
                               "releases": [asdict(row) for row in results]})
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    report["peak_rss_bytes"] = peak_rss_bytes()
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
