"""Mutable pagination search and tag cases use the shared public demo layer."""

import json

import pytest

from test_webapi_pagination import api, pagination_session


SEED_PHASE = "public_demo"


@pytest.mark.parametrize("path,kind,service_name,list_method", [
    ("/axioms", "axiom", "axioms", "list_axioms"),
    ("/theorems", "theorem", "theorems", "list_all"),
    ("/definitions", "definition", "definitions", "list_all"),
])
def test_search_and_any_tag_filters_survive_pagination(api, path, kind, service_name, list_method):
    dem, get = api
    service = getattr(dem, service_name)
    listing = getattr(service, list_method)
    rows = listing()[:3]
    assert len(rows) == 3
    tags = [dem.tags.get_or_create(f"page-{kind}-{i}") for i in range(2)]
    for i, row in enumerate(rows):
        service.set_description(row.id, "Pagination needle")
        dem.tags.attach(kind, row.id, tags[i % 2].id)
    dem.tags.attach(kind, rows[0].id, tags[1].id)
    params = {"limit": 1, "search": "NEEDLE", "tag_id": [t.id for t in tags]}
    service_args = {"search": "NEEDLE", "tag_ids": [t.id for t in tags]}
    if kind == "theorem":
        params["status"] = rows[0].status
        service_args["status"] = rows[0].status
    wanted = [row.id for row in listing(**service_args)]
    actual = []
    while True:
        status, headers, body = get(path, params)
        assert status == 200
        actual.extend(row["id"] for row in json.loads(body))
        if b"x-next-cursor" not in headers:
            break
        params["cursor"] = headers[b"x-next-cursor"].decode()
    assert actual == wanted
