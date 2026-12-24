"""HTTP boundary of GET /what-if/axioms."""

import asyncio
import json
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from what_if_fixture import build_impact_world

from dem.services.system_tags import ONBOARDING_TAG
from webapi import beta
from webapi.deps import dem_services
from webapi.main import app
from webapi.pagination import encode_cursor
from webapi.schemas import (
    TheoremOut,
    WhatIfAxiomOut,
    WhatIfAxiomsOut,
    WhatIfTheoremCountsOut,
    WhatIfTheoremOut,
)

PATH = "/what-if/axioms"
VISIBLE_AFFECTED = ["T1", "T2", "T3", "T4", "T5", "T9", "T13", "T14"]  # without A
VISIBLE_DIRECT = ["T1", "T3", "T4", "T9"]


def _request(params=(), *, method="GET"):
    async def call():
        messages = []
        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
            "http_version": "1.1", "method": method, "scheme": "http",
            "path": PATH, "raw_path": PATH.encode(), "root_path": "",
            "query_string": urlencode(params, doseq=True).encode(),
            "headers": [(b"host", b"test")], "server": ("test", 80),
            "client": ("127.0.0.1", 1234),
        }
        sent = False

        async def receive():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": b"", "more_body": False}
            await asyncio.Event().wait()

        async def send(message):
            messages.append(message)

        await asyncio.wait_for(app(scope, receive, send), timeout=30)
        start = next(m for m in messages if m["type"] == "http.response.start")
        body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
        return start["status"], json.loads(body)

    return asyncio.run(call())


@pytest.fixture
def world(pg_empty_session, monkeypatch):
    for name in ("DEM_READ_ONLY", "DEM_BETA"):
        monkeypatch.delenv(name, raising=False)
    built = build_impact_world(pg_empty_session)
    previous = app.dependency_overrides.copy()
    app.dependency_overrides[dem_services] = lambda: built.dem
    try:
        yield built
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def _a(world, **extra):
    return {"without": world.axioms["A"].public_id, **extra}


def _ok(params):
    status, body = _request(params)
    assert status == 200, body
    return body


def _names(world, body):
    ids = {theorem.public_id: name for name, theorem in world.theorems.items()}
    return [ids[item["theorem"]["public_id"]] for item in body["items"]]


def _totals(body):
    return {key: value for key, value in body.items() if key not in {"items", "next_cursor", "direct_only"}}


def test_response_shape_and_visible_counts(world):
    body = _ok(_a(world))
    a = world.axioms["A"]
    assert set(body) == set(WhatIfAxiomsOut.model_fields)
    assert set(body["theorem_counts"]) == set(WhatIfTheoremCountsOut.model_fields)
    assert body["without"] == [
        {"public_id": a.public_id, "name": a.name, "namespace_name": a.namespace.name}
    ]
    assert set(body["without"][0]) == set(WhatIfAxiomOut.model_fields)
    for item in body["items"]:
        assert set(item) == set(WhatIfTheoremOut.model_fields)
        assert set(item["theorem"]) == set(TheoremOut.model_fields)

    assert (body["verified_proof_count"], body["affected_proof_count"]) == (14, 8)
    assert body["theorem_counts"] == {"all_proofs": 6, "some_proofs": 2, "none": 6}
    assert body["direct_theorem_count"] == 4
    assert body["direct_only"] is False
    assert body["next_cursor"] is None
    assert _names(world, body) == VISIBLE_AFFECTED

    items = dict(zip(_names(world, body), body["items"], strict=True))
    assert items["T3"]["impact"] == "some_proofs"
    assert (items["T3"]["affected_proof_count"], items["T3"]["verified_proof_count"]) == (1, 2)
    assert items["T3"]["citation"] == "direct"
    assert items["T3"]["direct_axiom_public_ids"] == [a.public_id]
    assert items["T2"]["impact"] == "all_proofs"
    assert items["T2"]["citation"] == "indirect"
    assert items["T2"]["indirect_axiom_public_ids"] == [a.public_id]
    assert items["T2"]["direct_axiom_public_ids"] == []


def test_pages_cover_every_row_once(world):
    whole = _ok(_a(world))
    pages, cursor = [], None
    while True:
        body = _ok(_a(world, limit=3, **({"cursor": cursor} if cursor else {})))
        pages.append(body)
        cursor = body["next_cursor"]
        if cursor is None:
            break
        assert len(pages) < 10
    assert [len(page["items"]) for page in pages] == [3, 3, 2]
    ids = [item["theorem"]["id"] for page in pages for item in page["items"]]
    assert ids == sorted(set(ids))
    assert ids == [item["theorem"]["id"] for item in whole["items"]]
    assert all(_totals(page) == _totals(whole) for page in pages)


def test_a_page_that_ends_the_list_has_no_cursor(world):
    body = _ok(_a(world, limit=8))
    assert len(body["items"]) == 8
    assert body["next_cursor"] is None


def test_direct_only_filters_the_list_before_paging(world):
    whole = _ok(_a(world))
    first = _ok(_a(world, direct_only="true", limit=2))
    second = _ok(_a(world, direct_only="true", limit=2, cursor=first["next_cursor"]))
    assert _names(world, first) + _names(world, second) == VISIBLE_DIRECT
    assert second["next_cursor"] is None
    for page in (first, second):
        assert page["direct_only"] is True
        assert _totals(page) == _totals(whole)


def test_duplicate_axioms_are_merged(world):
    public_id = world.axioms["A"].public_id
    body = _ok({"without": [public_id, public_id]})
    assert [axiom["public_id"] for axiom in body["without"]] == [public_id]


@pytest.mark.parametrize("params", [{}, {"without": ""}, {"without": "   "}])
def test_an_axiom_is_required(world, params):
    status, body = _request(params)
    assert (status, body["code"]) == (422, "what_if.axioms_required")


def test_unknown_and_defining_axioms_are_refused(world):
    a = world.axioms["A"]
    for value in (str(uuid4()), str(a.id), a.public_id.upper()):
        status, body = _request({"without": [a.public_id, value]})
        assert status == 404
        assert body["code"] == "what_if.axiom_not_found"
        assert body["details"] == {"public_ids": [value]}
        assert body["entity"] == "Axiom"

    defining = world.defining["predicate"].public_id
    status, body = _request({"without": [a.public_id, defining]})
    assert (status, body["code"]) == (422, "what_if.defining_axiom")
    assert body["details"] == {"public_ids": [defining]}


@pytest.mark.parametrize("extra", [
    {"limit": 0}, {"limit": 501}, {"direct_only": "maybe"},
])
def test_invalid_parameters(world, extra):
    status, body = _request(_a(world, **extra))
    assert status == 422
    assert isinstance(body["detail"], list)


@pytest.mark.parametrize("cursor", ["", "not base64", "MA=="])
def test_invalid_cursor(world, cursor):
    for without in (world.axioms["A"].public_id, "unknown"):  # the cursor is checked first
        status, body = _request({"without": without, "cursor": cursor})
        assert (status, body) == (422, {"detail": "Invalid pagination cursor"})


def test_at_most_fifty_axiom_values(world):
    public_id = world.axioms["A"].public_id
    assert _ok({"without": [public_id] * 50})["affected_proof_count"] == 8
    status, body = _request({"without": [public_id] * 51})
    assert status == 422
    assert isinstance(body["detail"], list)


def test_cursor_past_the_end(world):
    body = _ok(_a(world, cursor=encode_cursor(10**12)))
    assert body["items"] == []
    assert body["next_cursor"] is None
    assert body["affected_proof_count"] == 8


def test_onboarding_theorems_are_left_out(world):
    tag = world.dem.tags.get_or_create(ONBOARDING_TAG)
    world.dem.tags.attach("theorem", world.theorems["T1"].id, tag.id)
    body = _ok(_a(world))
    assert _names(world, body) == VISIBLE_AFFECTED[1:]
    assert "T2" in _names(world, body)
    assert (body["verified_proof_count"], body["affected_proof_count"]) == (13, 7)


def test_read_only_deployment_serves_the_simulation(world, monkeypatch):
    monkeypatch.setenv("DEM_READ_ONLY", "1")
    assert _request(_a(world))[0] == 200
    assert _request(_a(world), method="POST")[0] == 403


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_there_is_no_write_method(world, method):
    assert _request(_a(world), method=method)[0] == 405


def test_beta_counts_it_as_an_ordinary_read(world, monkeypatch):
    monkeypatch.setenv("DEM_BETA", "1")
    monkeypatch.setattr(beta, "runtime", beta.Runtime())
    assert _request(_a(world))[0] == 200
    assert beta.category("GET", PATH) == "read"
    assert PATH not in beta.HEAVY_ROUTES
