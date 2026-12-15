"""Disposable PostgreSQL databases for dempkg verification and package builds."""

from __future__ import annotations

from contextlib import contextmanager
import os
import re
import time
from uuid import uuid4

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from .repository import DempkgError

SCRATCH_ADMIN_URL_ENV = "DEM_SCRATCH_DATABASE_URL"
TEST_PG_ADMIN_URL_ENV = "DEM_TEST_PG_ADMIN_URL"
DEFAULT_SCRATCH_ADMIN_URL = "postgresql+psycopg://dem_dev@localhost:5432/postgres"
_SAFE_DB_NAME = re.compile(r"^[a-z][a-z0-9_]{0,62}$")


def resolve_scratch_admin_url(admin_url: str | None = None) -> str:
    value = (
        (admin_url or "").strip()
        or os.environ.get(SCRATCH_ADMIN_URL_ENV, "").strip()
        or os.environ.get(TEST_PG_ADMIN_URL_ENV, "").strip()
        or DEFAULT_SCRATCH_ADMIN_URL
    )
    try:
        parsed = make_url(value)
    except Exception as exc:
        raise DempkgError(f"invalid PostgreSQL scratch admin URL: {exc}") from exc
    if parsed.get_backend_name() != "postgresql":
        raise DempkgError(
            f"scratch database requires PostgreSQL (got {parsed.get_backend_name()!r})"
        )
    if parsed.drivername == "postgresql":
        parsed = parsed.set(drivername="postgresql+psycopg")
    return parsed.render_as_string(hide_password=False)


def planned_scratch_url(admin_url: str | None, placeholder_name: str) -> str:
    parsed = make_url(resolve_scratch_admin_url(admin_url))
    return parsed.set(database=placeholder_name).render_as_string(hide_password=True)


def _drop_postgres_database(admin, name: str) -> None:
    """Drop a disposable database, waiting briefly if autovacuum holds a session."""
    for attempt in range(30):
        try:
            with admin.connect() as connection:
                connection.execute(text(f'DROP DATABASE IF EXISTS "{name}"'))
            return
        except DBAPIError as exc:
            pgcode = getattr(exc.orig, "sqlstate", None) or getattr(exc.orig, "pgcode", None)
            if pgcode != "55006" or attempt == 29:
                break
            time.sleep(0.1)
    with admin.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


@contextmanager
def temporary_postgres_database(
    admin_url: str | None = None,
    *,
    prefix: str = "dempkg_scratch_",
):
    resolved = resolve_scratch_admin_url(admin_url)
    base_url = make_url(resolved)
    name = f"{prefix}{uuid4().hex[:16]}".lower()
    if not _SAFE_DB_NAME.fullmatch(name):
        raise DempkgError(f"unsafe scratch database name: {name!r}")
    admin = create_engine(base_url, isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{name}"'))
        target_url = base_url.set(database=name).render_as_string(hide_password=False)
        try:
            yield target_url
        finally:
            _drop_postgres_database(admin, name)
    finally:
        admin.dispose()
