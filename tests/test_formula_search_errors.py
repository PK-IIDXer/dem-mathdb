"""Formula-search error contracts need only the shared logical layer."""

from dem.types import SymbolTypeName
import asyncio
import json
import pytest
from dem.api import DemServices
from webapi.deps import dem_services
from webapi.main import app


SEED_PHASE = "public_core"


def test_structural_search_reports_formula_syntax_error(api):
    _, post = api
    status, body = post({"pattern": "(unknown", "limit": 50})
    assert status == 422
    assert body["code"] == "formula.syntax_error"


def test_structural_search_rejects_ambiguous_short_symbol(api):
    dem, post = api
    prop_type = dem.symbols.get_symbol_type_by_name(
        SymbolTypeName.FREE_PROP_VAR.value
    )
    dem.symbols.register(
        "search_collision", prop_type.id, 0, namespace="local.search-alpha"
    )
    dem.symbols.register(
        "search_collision", prop_type.id, 0, namespace="local.search-beta"
    )
    status, body = post({"pattern": "search_collision", "limit": 50})
    assert status == 422
    assert body["code"] == "formula.ambiguous_symbol"


@pytest.fixture
def api(fresh_seeded_session):
    dem = DemServices(fresh_seeded_session)
    previous = app.dependency_overrides.copy()
    app.dependency_overrides[dem_services] = lambda: dem

    def post(body):
        async def request():
            payload = json.dumps(body).encode()
            scope = {
                "type": "http",
                "asgi": {"version": "3.0", "spec_version": "2.4"},
                "http_version": "1.1",
                "method": "POST",
                "scheme": "http",
                "path": "/formulas/search",
                "raw_path": b"/formulas/search",
                "root_path": "",
                "query_string": b"",
                "headers": [
                    (b"host", b"test"),
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(payload)).encode()),
                ],
                "server": ("test", 80),
                "client": ("test", 1234),
            }
            messages = []
            sent = False

            async def receive():
                nonlocal sent
                if not sent:
                    sent = True
                    return {"type": "http.request", "body": payload, "more_body": False}
                await asyncio.Event().wait()

            async def send(message):
                messages.append(message)

            await asyncio.wait_for(app(scope, receive, send), timeout=30)
            start = next(item for item in messages if item["type"] == "http.response.start")
            response_body = b"".join(
                item.get("body", b"")
                for item in messages
                if item["type"] == "http.response.body"
            )
            return start["status"], json.loads(response_body)

        return asyncio.run(request())

    try:
        yield dem, post
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
