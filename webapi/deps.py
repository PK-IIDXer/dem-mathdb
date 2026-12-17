from __future__ import annotations

import os
from collections import OrderedDict
from collections.abc import Iterator
from dataclasses import dataclass
from threading import RLock
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.engine import make_url

from dem.api import DemApi, DemServices
from dem.db.triggers import INCOMPLETE_FORMULAS_SQL
from webapi.schema_revision import content_schema_head

MANAGEMENT_DATABASE_ENV = "DEM_MANAGEMENT_DATABASE_URL"
WORKSPACE_ENGINE_CACHE_MAX_SIZE = 16
DEVELOPMENT_ACCOUNT_ID = UUID("00000000-0000-0000-0000-000000000001")
DEVELOPMENT_EXTERNAL_SUBJECT = "development:single-account"
_SINGLE_DATABASE_KEY = "single-database"
LOCAL_WORKSPACE_NAMESPACE = "local.workspace"
_API_LOCAL_NAMESPACE_KEY = "api_local_namespace"


def _require_postgresql_url(url: str) -> str:
    value = url.strip()
    if not value:
        raise RuntimeError("DEM_DATABASE_URL is required and must be a PostgreSQL URL")
    try:
        parsed = make_url(value)
    except Exception as exc:
        raise RuntimeError("DEM_DATABASE_URL is not a valid SQLAlchemy URL") from exc
    if parsed.get_backend_name() != "postgresql":
        raise RuntimeError(
            f"Only PostgreSQL databases are supported (got dialect {parsed.get_backend_name()!r})"
        )
    return value


def _database_url() -> str:
    return _require_postgresql_url(os.environ.get("DEM_DATABASE_URL", ""))


def is_read_only() -> bool:
    """Deployment-wide switch that blocks all write requests (see webapi/main.py)."""
    return os.environ.get("DEM_READ_ONLY", "false").strip().lower() in ("1", "true", "yes")


@dataclass(frozen=True)
class RequestAccount:
    """Account identity resolved at the request boundary."""

    id: UUID


@dataclass(frozen=True)
class WorkspaceRequestContext:
    """Single-database request metadata and its content-database API."""

    workspace_id: UUID
    slug: str
    title: str | None
    local_namespace_name: str
    api: DemApi


@dataclass
class _CachedWorkspaceApi:
    storage_uri: str
    api: DemApi


class WorkspaceApiCache:
    """Thread-safe LRU of PostgreSQL engines; evicted pools are disposed."""

    def __init__(self, max_size: int = WORKSPACE_ENGINE_CACHE_MAX_SIZE) -> None:
        if max_size < 1:
            raise ValueError("max_size must be positive")
        self.max_size = max_size
        self._entries: OrderedDict[str, _CachedWorkspaceApi] = OrderedDict()
        self._lock = RLock()

    def get(
        self,
        workspace_key: str,
        storage_uri: str,
        *,
        required_revision: str | None = None,
    ) -> DemApi:
        storage_uri = _require_postgresql_url(storage_uri)
        with self._lock:
            cached = self._entries.get(workspace_key)
            if cached is not None and cached.storage_uri == storage_uri:
                self._entries.move_to_end(workspace_key)
                return cached.api
            if cached is not None:
                self._entries.pop(workspace_key)
                cached.api.engine.dispose()

            from webapi.beta import BETA_POOL_TIMEOUT_SECONDS, enabled

            pool_options = {"pool_timeout": BETA_POOL_TIMEOUT_SECONDS} if enabled() else {}
            api = DemApi.from_url(storage_uri, **pool_options)
            try:
                with api.engine.connect() as connection:
                    if required_revision is not None:
                        revisions = list(
                            connection.scalars(
                                text("SELECT version_num FROM alembic_version")
                            )
                        )
                        if revisions != [required_revision]:
                            raise RuntimeError(
                                "database schema revision is not ready for this API"
                            )
                        incomplete = list(
                            connection.execute(text(INCOMPLETE_FORMULAS_SQL))
                        )
                        if incomplete:
                            formula_id = incomplete[0][0]
                            raise RuntimeError(
                                f"database has incomplete formula {formula_id}"
                            )
            except Exception:
                api.engine.dispose()
                raise
            self._entries[workspace_key] = _CachedWorkspaceApi(storage_uri, api)
            while len(self._entries) > self.max_size:
                _, evicted = self._entries.popitem(last=False)
                evicted.api.engine.dispose()
            return api

    def close(self) -> None:
        with self._lock:
            entries = list(self._entries.values())
            self._entries.clear()
        for entry in entries:
            entry.api.engine.dispose()

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)


_workspace_api_cache = WorkspaceApiCache()


def resolve_request_account(request: Request) -> RequestAccount:
    """Single-account seam for local and public-beta deployments."""
    del request
    return RequestAccount(id=DEVELOPMENT_ACCOUNT_ID)


def get_workspace_request_context(
    request: Request,
    account: RequestAccount = Depends(resolve_request_account),
) -> WorkspaceRequestContext:
    """Resolve a request to the configured PostgreSQL content database."""
    del request, account
    return WorkspaceRequestContext(
        workspace_id=UUID(int=0),
        slug="export",
        title=None,
        local_namespace_name=LOCAL_WORKSPACE_NAMESPACE,
        api=_workspace_api_cache.get(_SINGLE_DATABASE_KEY, _database_url()),
    )


def get_dem_api(
    request: Request,
    account: RequestAccount = Depends(resolve_request_account),
) -> DemApi:
    """Resolve a request to the content-database API."""
    return get_workspace_request_context(request, account).api


def _verify_prepared_database(api: DemApi) -> None:
    with api.engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        revisions = list(
            connection.scalars(text("SELECT version_num FROM alembic_version"))
        )
        if revisions != [content_schema_head()]:
            raise RuntimeError("schema is not ready")
        if connection.execute(text(INCOMPLETE_FORMULAS_SQL)).first() is not None:
            raise RuntimeError("formulas are not complete")


def initialize_on_startup() -> None:
    """Verify the prepared PostgreSQL content database on startup.

    Both beta and development deployments require an already-migrated
    PostgreSQL database at the Alembic head revision with no incomplete
    formulas. Beta runs read-only checks and fails with a sanitized error;
    development additionally runs idempotent core seeding after verification.
    """
    from webapi.beta import enabled

    management_url = os.environ.get(MANAGEMENT_DATABASE_ENV, "").strip()
    if enabled():
        try:
            if management_url:
                raise RuntimeError("beta requires a single prepared database")
            api = _workspace_api_cache.get(_SINGLE_DATABASE_KEY, _database_url())
            _verify_prepared_database(api)
        except Exception:
            raise RuntimeError("Beta database startup check failed") from None
        return

    if management_url:
        raise RuntimeError(
            "DEM_MANAGEMENT_DATABASE_URL is no longer supported; configure a single PostgreSQL DEM_DATABASE_URL"
        )
    api = _workspace_api_cache.get(_SINGLE_DATABASE_KEY, _database_url())
    _verify_prepared_database(api)
    api.seed_core()


def dem_services(
    request: Request,
    context: WorkspaceRequestContext = Depends(get_workspace_request_context),
) -> Iterator[DemServices]:
    """One request transaction; callers use function scope to commit before send.

    Keep the transaction around endpoint execution and response serialization.
    Deferred database guards must finish before any successful response is sent.
    """
    with context.api.transaction() as dem:
        dem.session.info[_API_LOCAL_NAMESPACE_KEY] = context.local_namespace_name
        from webapi.beta import BetaReject, SESSION_KEY, enabled, settings, write_state

        if enabled():
            limits = settings(request.app)
            dem.session.info[SESSION_KEY] = limits
            if getattr(request.state, "beta_category", "read") == "write":
                state = write_state(context.api.engine, limits)
                if state != "open":
                    raise BetaReject(503, f"beta.{state}", f"Beta write state: {state}")
        yield dem


def get_local_namespace_name(
    dem: DemServices = Depends(dem_services, scope="function"),
) -> str:
    """The namespace for entities authored by this API request."""
    return str(
        dem.session.info.get(_API_LOCAL_NAMESPACE_KEY, LOCAL_WORKSPACE_NAMESPACE)
    )


def close_database_connections() -> None:
    """Dispose cached database pools."""
    _workspace_api_cache.close()
