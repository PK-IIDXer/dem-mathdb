"""Real request transactions on disposable, verified seed snapshot copies."""
import asyncio
import hashlib
import json
import os
import re
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine, event, select

from dem.api import DemApi
from dem.db.models import PackageRelease
from webapi.package_export import release_export_members
from scripts.beta_base import archive_digests, publish_all
from webapi import beta, deps
from webapi.main import app
from beta_state import patch_state
from beta_http import asgi_request


def request(method, path, body=None, *, timeout=30):
    return asyncio.run(asgi_request(app, method, path, body, raise_app_exceptions=False, timeout=timeout))


_WRITE_SQL = re.compile(
    r"(?:INSERT|UPDATE|DELETE|REPLACE|MERGE|CREATE|ALTER|DROP|TRUNCATE|WITH)\b", re.IGNORECASE
)
_SQL_PREFIX = re.compile(r"[\s;\ufeff]+|--[^\n]*(?:\n|$)|/\*")
_BLOCK_COMMENT = re.compile(r"/\*|\*/")


def _sql_start(statement, nested_comments):
    offset = 0
    while prefix := _SQL_PREFIX.match(statement, offset):
        offset = prefix.end()
        if prefix.group() == "/*":
            depth = 1
            for marker in _BLOCK_COMMENT.finditer(statement, offset):
                if marker.group() == "*/":
                    depth -= 1
                    if depth == 0:
                        offset = marker.end()
                        break
                elif nested_comments:
                    depth += 1
            else:
                return len(statement)
    return offset


@contextmanager
def _committed_writes(engine):
    """Collect write statements in each committed transaction on this engine."""
    pending = {}
    committed = []

    def record(connection, cursor, statement, parameters, context, executemany):
        offset = _sql_start(statement, engine.dialect.name == "postgresql")
        if _WRITE_SQL.match(statement, offset):
            # Legacy SQLite can execute DDL and CTE DML outside a DBAPI
            # transaction even when SQLAlchemy has autobegun a transaction.
            driver = connection.connection.driver_connection
            if (engine.dialect.name == "sqlite" and not driver.in_transaction
                    or getattr(driver, "autocommit", False) is True):
                committed.append((statement,))
            else:
                pending.setdefault(connection, []).append(statement)

    def rollback(connection):
        # Connection.close() also rolls back when a transaction is open.
        pending.pop(connection, None)

    def commit(connection):
        if statements := pending.pop(connection, None):
            committed.append(tuple(statements))

    listeners = []
    try:
        for name, listener in (("after_cursor_execute", record), ("commit", commit), ("rollback", rollback)):
            event.listen(engine, name, listener)
            listeners.append((name, listener))
        yield committed
    finally:
        for name, listener in reversed(listeners):
            event.remove(engine, name, listener)
        pending.clear()


@contextmanager
def no_committed_writes(engine):
    """Fail if a rejected API request committed any writes."""
    with _committed_writes(engine) as committed:
        yield
    assert not committed, f"Unexpected committed SQL writes: {committed!r}"


def report(name, result):
    directory = os.environ.get("BETA2_REPORT_DIR")
    if directory:
        target = Path(directory)
        target.mkdir(parents=True, exist_ok=True)
        (target / (name + ".json")).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


@pytest.fixture
def base_api(request, fresh_seeded_session, seed_snapshot_factory, monkeypatch):
    phase = getattr(request.module, "SEED_PHASE", None)
    if phase is None:
        from beta_fixture import base_phase
        phase = base_phase()
    bind = fresh_seeded_session.get_bind()
    engine = bind.engine if hasattr(bind, "engine") else bind
    own_engine = None
    pg_factory = None
    pg_phase = None
    previous = app.dependency_overrides.copy()
    try:
        if engine.dialect.name == "postgresql":
            pg_factory = seed_snapshot_factory.postgresql
            pg_phase = "beta2" + uuid4().hex[:12]
            name = pg_factory._worker_database(pg_phase, pg_factory.get(phase))
            own_engine = create_engine(engine.url.set(database=name))
            engine = own_engine
        api = DemApi(engine)
        context = deps.WorkspaceRequestContext(UUID(int=0), "test", None, "local.workspace", api)
        app.dependency_overrides[deps.get_workspace_request_context] = lambda: context
        for variable in ("DEM_READ_ONLY", "DEM_BETA", "DEM_BETA_FLAG_DIR"):
            monkeypatch.delenv(variable, raising=False)
        monkeypatch.setattr(beta, "runtime", beta.Runtime())
        request.addfinalizer(patch_state(app.state, "beta_limits", beta.Limits()))
        yield api
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        try:
            if own_engine is not None:
                own_engine.dispose()
        finally:
            if pg_factory is not None and pg_phase is not None:
                pg_factory.drop_worker_database(pg_phase)


@pytest.fixture
def published_api(base_api):
    publish_all(base_api.engine)
    return base_api


def digests(api):
    with api.session() as dem:
        return archive_digests(dem.session)


def content_digests(api):
    """Hash the ordered, named export bytes without ZIP compression or disk I/O."""
    result = {}
    with api.session() as dem:
        for release in dem.session.scalars(select(PackageRelease).where(
                PackageRelease.published_at.is_not(None)).order_by(PackageRelease.id)):
            members = []
            for filename, chunks in release_export_members(dem.session, release.id):
                digest = hashlib.sha256()
                for chunk in chunks:
                    digest.update(chunk)
                members.append((filename, digest.hexdigest()))
            # JSON frames names, digests and member order unambiguously.
            result[release.id] = hashlib.sha256(json.dumps(
                members, ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")).hexdigest()
    return result
