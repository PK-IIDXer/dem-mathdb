"""Opt-in build of every registered public release."""

import os

from beta_fixture import base_phase
from dem.db.seeds.public_packages import PACKAGES

import pytest

from beta2_support import base_api
from scripts.dempkg.build import build_workspace
from scripts.dempkg.lockfile import check
from scripts.dempkg.repository import Repository


SEED_PHASE = base_phase()
pytestmark = pytest.mark.skipif(os.environ.get("DEM_DEMPKG_BUILD_UPPER") != "1",
                                reason="requires DEM_DEMPKG_BUILD_UPPER=1")


def test_build_public_releases(base_api, tmp_path):
    repository = Repository(tmp_path / "repo")
    result = build_workspace(base_api.engine, repository, freeze=True)
    assert result["frozen"] is True
    releases = result["releases"]
    assert {(row["package"], row["version"]) for row in releases} == {(row["name"], row["version"]) for row in PACKAGES}
    assert set(check(result["lock"], repository)) == {row["package"] for row in releases}
    assert all(row["sha256"] == result["lock"]["packages"][row["package"]]["sha256"] for row in releases)
