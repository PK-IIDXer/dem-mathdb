"""Opt-in installation of every registered public release."""

import os

from beta_fixture import base_phase
from dem.db.seeds.public_packages import PACKAGES

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.models import Package, PackageRelease
from scripts.dempkg.install import install_lock
from scripts.dempkg.lockfile import pin
from scripts.dempkg.repository import Repository
from test_package_import import engines
from webapi.package_export import write_package_export


SEED_PHASE = base_phase()
pytestmark = pytest.mark.skipif(os.environ.get("DEM_DEMPKG_INSTALL_UPPER") != "1",
                                reason="requires DEM_DEMPKG_INSTALL_UPPER=1")


def test_install_public_releases(seeded_session, tmp_path, engines):
    entries = list(seeded_session.execute(select(PackageRelease.id, Package.name, PackageRelease.version)
                                          .join(Package).order_by(Package.name)))
    assert {(name, version) for _, name, version in entries} == {(row["name"], row["version"]) for row in PACKAGES}
    repository = Repository(tmp_path / "repo")
    sources = {}
    for release_id, name, version in entries:
        source = tmp_path / "original" / f"{name}-{version}.dempkg"
        write_package_export(seeded_session, source, release_id)
        repository.add(source)
        sources[name] = source
    lock = pin({"schema_version": 1, "packages": {name: version for _, name, version in entries}}, repository)
    with Session(engines()) as session:
        results = install_lock(session, lock, repository)
        assert {row.package for row in results} == set(sources)
        for row in results:
            assert row.content_digest == lock["packages"][row.package]["sha256"]
            output = tmp_path / "reconstructed" / sources[row.package].name
            write_package_export(session, output, row.release_id)
            assert output.read_bytes() == sources[row.package].read_bytes()
