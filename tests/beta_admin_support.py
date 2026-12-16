"""Shared PostgreSQL lifecycle fixtures for test_beta_admin and test_beta_admin_lifecycle."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from dem.db.models import Axiom, Base
from dem.services.axiom import AxiomService
from dem.services.tag import TagService
from scripts import beta_base
from scripts.beta_admin import BetaAdmin, Names, Settings

ADMIN_URL = "postgresql+psycopg://dem_dev@localhost:5432/postgres"


@pytest.fixture(scope="module")
def pg_bin():
    binary = os.environ.get("DEM_BETA_PG_BIN")
    if not binary:
        found = shutil.which("pg_dump")
        binary = str(Path(found).parent) if found else "C:/Program Files/PostgreSQL/18/bin"
    return Path(binary)


@pytest.fixture(scope="module")
def snapshot_dump(request, seed_snapshot_factory, tmp_path_factory, pg_bin):
    phase = getattr(request.module, "SEED_PHASE", None)
    if phase is None:
        from beta_fixture import base_phase
        phase = base_phase()
    factory = seed_snapshot_factory.postgresql
    name = factory._worker_database(f"beta3a_{phase}", factory.get(phase))
    path = tmp_path_factory.mktemp(f"beta3a-{phase}") / "snapshot.dump"
    env = dict(os.environ, PGHOST="localhost", PGPORT="5432", PGUSER="dem_dev", PGDATABASE=name)
    pg_dump = pg_bin / ("pg_dump.exe" if os.name == "nt" else "pg_dump")
    result = subprocess.run([str(pg_dump), "--no-password", "-Fc", "--file", str(path)], env=env, capture_output=True, timeout=180)
    assert result.returncode == 0
    return path


@pytest.fixture
def operator(snapshot_dump, tmp_path, monkeypatch, pg_bin):
    monkeypatch.setenv("DEM_BETA", "1")
    config = Settings(
        ADMIN_URL, tmp_path / "flags", tmp_path / "status.json", tmp_path / "backups", tmp_path / "state",
        "a" * 40, pg_bin, owner="dem_dev", app="dem_dev", names=Names("dem_beta_test_" + uuid4().hex[:12]),
    )
    admin = None

    def builder(name):
        admin._utility("pg_restore", name, ["--exit-on-error", "--no-owner", "--no-privileges", "--dbname", name, str(snapshot_dump)])
        engine = admin._data_engine(name)
        try:
            beta_base.publish_all(engine)
        finally:
            engine.dispose()

    # Only the permission probe is substituted: local dem_dev cannot create
    # separate roles. Real kernel validation, triggers and archives remain.
    admin = BetaAdmin(
        config,
        builder=builder,
        permission_probe=lambda name: {"ok": True, "test_only": "no CREATEROLE; real role tests skipped separately"},
    )
    try:
        yield admin
    finally:
        admin.hook = lambda stage: None
        with admin._operation():
            for suffix in ("live_old", "live_next", "live", "base_old", "base_next", "base"):
                admin._drop(config.names.name(suffix))
        admin.close()


def bootstrap(admin):
    assert admin.execute("build-base")["ok"]
    assert admin.execute("reset prepare")["prepared"]
    assert admin.execute("reset swap")["swapped"]
    assert admin._flag.exists()
    admin.execute("reset finish")


def live_engine(admin):
    return create_engine(admin.url.set(database=admin.names.name("live")), poolclass=NullPool)


def user_write(admin, name):
    engine = live_engine(admin)
    try:
        with Session(engine) as session, session.begin():
            TagService(session).get_or_create(name)
            formula_id = session.scalar(select(Axiom.formula_id).order_by(Axiom.id))
            AxiomService(session).register(name, formula_id)
    finally:
        engine.dispose()


def tags(admin):
    engine = live_engine(admin)
    try:
        with engine.connect() as connection:
            return set(connection.scalars(select(Base.metadata.tables["tag"].c.name)))
    finally:
        engine.dispose()
