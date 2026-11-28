"""Real request transactions on disposable, verified seed snapshot copies."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine, select

from dem.api import DemApi
from dem.db.models import PackageRelease
from webapi.package_export import release_export_members
from scripts.beta_base import archive_digests, publish_all
from webapi import beta, deps
from webapi.main import app
from beta_state import patch_state
from beta_http import asgi_request


def request(method, path, body=None):
    return asyncio.run(asgi_request(app, method, path, body, raise_app_exceptions=False))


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
    if engine.dialect.name == "postgresql":
        factory = seed_snapshot_factory.postgresql
        name = factory._worker_database("beta2" + uuid4().hex[:12], factory.get(phase))
        own_engine = create_engine(engine.url.set(database=name))
        engine = own_engine
    api = DemApi(engine)
    context = deps.WorkspaceRequestContext(UUID(int=0), "test", None, "local.workspace", api)
    previous = app.dependency_overrides.copy()
    app.dependency_overrides[deps.get_workspace_request_context] = lambda: context
    for variable in ("DEM_READ_ONLY", "DEM_BETA", "DEM_BETA_FLAG_DIR"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setattr(beta, "runtime", beta.Runtime())
    request.addfinalizer(patch_state(app.state, "beta_limits", beta.Limits()))
    try:
        yield api
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        if own_engine is not None:
            own_engine.dispose()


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
