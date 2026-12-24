"""The HTTP boundary of the axiom concerns: the list and every marked response."""

import ast
import asyncio
import json
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlencode

import pytest
from axiom_concern_fixture import RAISED_AT, add_concern
from sqlalchemy import event
from what_if_fixture import build_impact_world

from dem.services import axiom_concern
from dem.types import AxiomStepInput
from scripts import public_api_data as data
from webapi.deps import dem_services
from webapi.main import app

ROOT = Path(__file__).resolve().parents[1]
LATER = RAISED_AT + timedelta(days=1)
PATH = "/axiom-concerns"


def _request(method, path, body=None, params=()):
    async def call():
        messages = []
        payload = b"" if body is None else json.dumps(body).encode()
        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
            "http_version": "1.1", "method": method, "scheme": "http",
            "path": path, "raw_path": path.encode(), "root_path": "",
            "query_string": urlencode(params, doseq=True).encode(),
            "headers": [(b"host", b"test"), (b"content-type", b"application/json")],
            "server": ("test", 80), "client": ("127.0.0.1", 1234),
        }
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
        start = next(m for m in messages if m["type"] == "http.response.start")
        raw = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
        return start["status"], json.loads(raw)

    return asyncio.run(call())


def _ok(path, method="GET", body=None, params=(), status=200):
    actual, payload = _request(method, path, body, params)
    assert actual == status, (method, path, payload)
    return payload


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


class Concerned:
    """One concern on A and a later one on {A, B}, and what each entity shows."""

    def __init__(self, world):
        self.world = world
        session = world.dem.session
        self.a = add_concern(session, [world.axioms["A"]], title="single")
        self.ab = add_concern(
            session, [world.axioms["B"], world.axioms["A"]], title="pair", raised_at=LATER,
            description="line\nnext", source_url="https://example.org/why",
        )

    def theorem(self, name):
        if name in ("T9", "T14"):
            return "all_proofs", [self.a, self.ab]
        if name in ("T1", "T2", "T5", "T12", "T13"):
            return "all_proofs", [self.a]
        if name in ("T3", "T4"):
            return "some_proofs", [self.a]
        return "none", []

    def proof(self, name):
        if name in ("p9", "p14"):
            return [self.a, self.ab]
        if name in ("p1", "p2", "p3a", "p4a", "p5", "p12", "p13", "T7", "T8"):
            return [self.a]
        return []

    def check_theorems(self, items, *required):
        """Every world theorem in `items` carries its judgement."""
        names = {t.public_id: name for name, t in self.world.theorems.items()}
        seen = set()
        for item in items:
            name = names.get(item["public_id"])
            assert (item["concern_status"], item["concern_ids"]) == self.theorem(name), name
            seen.add(name)
        assert set(required) <= seen, (required, seen)

    def check_proofs(self, items, *required):
        world = self.world
        names = {p.public_id: name for name, p in {**world.proofs, **world.drafts}.items()}
        seen = set()
        for item in items:
            name = names.get(item["public_id"])
            assert item["concern_ids"] == self.proof(name), name
            seen.add(name)
        assert set(required) <= seen, (required, seen)


@pytest.fixture
def concerned(world):
    return Concerned(world)


def _note(world, name="concern-note"):
    """An exploration note whose draft line applies the lemma resting on A."""
    note = world.dem.explorations.create(name)
    world.dem.proofs.add_step(note.proof.id, world.apply("p1"))
    return note


@pytest.fixture
def note(concerned):
    """The note's theorem also has a verified proof resting on a third concern."""
    world = concerned.world
    dem = world.dem
    note = _note(world)
    axiom = dem.axioms.register("concern-truth", note.theorem.conclusion_formula_id)
    verified = dem.proofs.create_proof(note.theorem.id)
    dem.proofs.add_step(verified.id, AxiomStepInput(axiom.id))
    dem.proofs.validate(verified.id)
    concern = add_concern(dem.session, [axiom], raised_at=LATER + timedelta(days=1))
    return note, concern


def test_the_list(world):  # W1
    assert _ok(PATH) == []
    session = world.dem.session
    a, b, c = (world.axioms[name] for name in "ABC")
    add_concern(session, [c], resolved_at=LATER)
    pair = add_concern(session, [b, a], title="pair", raised_at=LATER)
    single = add_concern(
        session, [c], title="single", description="why", source_url="https://example.org/")

    def axiom(value):
        return {"public_id": value.public_id, "name": value.name,
                "namespace_name": value.namespace.name}

    assert _ok(PATH) == [
        {"public_id": single, "title": "single", "description": "why",
         "source_url": "https://example.org/", "raised_at": "2026-01-01T00:00:00Z",
         "axioms": [axiom(c)]},
        {"public_id": pair, "title": "pair", "description": None, "source_url": None,
         "raised_at": "2026-01-02T00:00:00Z",
         "axioms": [axiom(value) for value in sorted((a, b), key=lambda v: v.id)]},
    ]


def test_proof_routes(concerned):  # W2
    world = concerned.world
    for name in ("p1", "p3b", "p9", "p14"):
        proof = world.proofs[name]
        for path in (f"/proofs/{proof.id}", f"/proofs/{proof.public_id}",
                     f"/proofs/public/{proof.public_id}"):
            concerned.check_proofs([_ok(path)], name)
    draft = world.drafts["T7"]
    for path in (f"/proofs/{draft.id}", f"/proofs/public/{draft.public_id}"):
        assert _ok(path)["concern_ids"] == [concerned.a]
    concerned.check_proofs(_ok(f"/theorems/{world.theorems['T3'].id}/proofs"), "p3a", "p3b")
    concerned.check_proofs(_ok(f"/theorems/{world.theorems['T8'].id}/proofs"), "p8", "T8")
    assert _ok(f"/theorems/{world.theorems['T6'].id}/proofs") == []
    created = _ok("/proofs", "POST", {"theorem_id": world.theorems["T1"].id}, status=201)
    assert created["concern_ids"] == []  # a new proof has no steps


def test_exploration_routes(concerned, note):  # W2, W3
    exploration, n = note
    a = concerned.a
    ref = exploration.theorem.public_id
    expected = ("all_proofs", [n], [a])

    def judged(body):
        return (body["theorem"]["concern_status"], body["theorem"]["concern_ids"],
                body["proof"]["concern_ids"])

    assert judged(_ok(f"/explorations/{ref}")) == expected
    listed = _ok("/explorations")
    assert [judged(body) for body in listed] == [expected]

    created = _ok("/explorations", "POST", {"name": "concern-new"}, status=201)
    assert judged(created) == ("none", [], [])

    dependencies = _ok(f"/explorations/{ref}/steps/0/dependencies")
    concerned.check_theorems(dependencies["theorems"], "T1")

    promoted = _ok(f"/explorations/{ref}/steps/0/promote", "POST",
                   {"name": "concern-promoted"}, status=201)
    assert judged(promoted) == ("all_proofs", [a], [a])


def test_theorem_routes(concerned):  # W3
    world = concerned.world
    dem = world.dem
    t = world.theorems

    system = dem.axioms.register_system("concern-system")
    for name in "ABC":
        dem.axioms.add_to_system(system.id, world.axioms[name].id)
    concerned.check_theorems(
        _ok(f"/axiom-systems/{system.id}/theorems"), "T1", "T3", "T8", "T9")
    concerned.check_theorems(
        _ok(f"/axioms/{world.axioms['A'].id}/used-in-theorems"), "T1", "T3", "T9")

    concerned.check_theorems(_ok("/theorems"), "T1", "T3", "T6", "T9")
    concerned.check_theorems(_ok("/theorems", params={"limit": 100}), "T1", "T3", "T9")
    applicable = _ok("/theorems/applicable",
                     params={"goal_formula_id": world.body_formula_id, "limit": 100})
    concerned.check_theorems([row["theorem"] for row in applicable], "T1", "T3")

    for name in ("T1", "T3", "T6", "T9"):
        theorem = t[name]
        for path in (f"/theorems/{theorem.id}", f"/theorems/{theorem.public_id}",
                     f"/theorems/public/{theorem.public_id}",
                     f"/theorems/by-name/{theorem.name}"):
            concerned.check_theorems([_ok(path)], name)
    concerned.check_theorems(_ok(f"/theorems/{t['T1'].id}/used-in-theorems"), "T2")

    created = _ok("/theorems", "POST", {
        "name": "concern-conjecture", "conclusion_formula_id": world.body_formula_id,
    }, status=201)
    assert (created["concern_status"], created["concern_ids"]) == ("none", [])

    patched = _ok(f"/theorems/{t['T9'].id}/description", "PATCH", {"description": "d"})
    concerned.check_theorems([patched], "T9")
    rule = dem.tags.get_or_create("system:rule")
    tagged = _ok(f"/theorems/{t['T1'].id}/tags", "POST", {"tag_id": rule.id})
    concerned.check_theorems([tagged], "T1")
    concerned.check_theorems(_ok("/theorems/rules"), "T1")
    untagged = _ok(f"/theorems/{t['T1'].id}/tags/{rule.id}", "DELETE")
    concerned.check_theorems([untagged], "T1")

    lemmas = _ok(f"/proofs/{world.proofs['p14'].id}/direct-dependencies")["lemmas"]
    concerned.check_theorems([row["theorem"] for row in lemmas], "T1")

    what_if = _ok("/what-if/axioms", params={"without": world.axioms["A"].public_id})
    concerned.check_theorems([row["theorem"] for row in what_if["items"]], "T1", "T3", "T9")


# --- how often the graph and the concerns are read ---------------------------


@pytest.fixture
def reads(world, monkeypatch):
    """Count graph loads and concern statements of one request."""
    counts = {"graph": 0, "verified": 0, "concern": 0}

    def counting(name, original):
        def wrapper(session):
            counts[name] += 1
            return original(session)
        return wrapper

    monkeypatch.setattr(
        axiom_concern, "load_proof_axiom_usage",
        counting("graph", axiom_concern.load_proof_axiom_usage))
    monkeypatch.setattr(
        axiom_concern, "load_verified_proof_ids",
        counting("verified", axiom_concern.load_verified_proof_ids))

    def record(connection, cursor, statement, parameters, context, executemany):
        counts["concern"] += "FROM axiom_concern" in statement

    bind = world.dem.session.get_bind()
    event.listen(bind, "before_cursor_execute", record)

    def measure(path, method="GET", body=None, params=(), status=200):
        counts.update(graph=0, verified=0, concern=0)
        result = _ok(path, method, body, params, status)
        return result, (counts["concern"], counts["verified"], counts["graph"])

    try:
        yield measure
    finally:
        event.remove(bind, "before_cursor_execute", record)


@pytest.mark.parametrize("active", [True, False])
def test_each_list_reads_the_graph_once_at_most(world, reads, active):  # W4, W5
    dem = world.dem
    if active:
        add_concern(dem.session, [world.axioms["A"]])
    once = (1, 1, 1) if active else (1, 0, 0)

    one, counted = reads("/theorems", params={"search": world.theorems["T2"].name})
    assert (len(one), counted) == (1, once)
    many, counted = reads("/theorems")
    assert len(many) > 10 and counted == once

    empty, counted = reads("/explorations")
    assert (empty, counted) == ([], (0, 0, 0))
    note = _note(world)
    listed, counted = reads("/explorations")
    assert (len(listed), counted) == (1, once)
    _note(world, "concern-second")
    _note(world, "concern-third")
    listed, counted = reads("/explorations")
    assert (len(listed), counted) == (3, once)

    world.theorem("T15")
    several = world.proof("T15", world.apply("p1"), world.apply("p3b"), world.apply("p4a"))
    for proof, lemmas in ((world.proofs["p2"], 1), (several, 3)):
        body, counted = reads(f"/proofs/{proof.id}/direct-dependencies")
        assert (len(body["lemmas"]), counted) == (lemmas, once)
    body, counted = reads(f"/proofs/{world.proofs['p9'].id}/direct-dependencies")
    assert (body["lemmas"], counted) == ([], (0, 0, 0))

    _, counted = reads(f"/explorations/{note.theorem.public_id}/steps/0/promote", "POST",
                       {"name": "concern-promoted"}, status=201)
    assert counted == once


# --- boundaries ---------------------------------------------------------------


def test_the_web_api_cannot_write_concerns(world):  # W6
    methods = {}
    for included in app.routes:
        routes = (included.effective_route_contexts()
                  if hasattr(included, "effective_route_contexts") else [included])
        for route in routes:
            if "concern" in getattr(route, "path", ""):
                methods.setdefault(route.path, set()).update(route.methods)
    assert methods == {PATH: {"GET"}}
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        assert _request(method, PATH)[0] == 405

    for path in (ROOT / "webapi").rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "axiom_concern_sync" not in source, path
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("dem.db"):
                assert node.module != "dem.db.models.axiom_concern", path
                assert not {"AxiomConcern", "AxiomConcernMember", "*"} & {
                    alias.name for alias in node.names}, path


def test_read_only_deployment_serves_the_list(concerned, monkeypatch):  # W7
    monkeypatch.setenv("DEM_READ_ONLY", "1")
    assert [row["public_id"] for row in _ok(PATH)] == [concerned.a, concerned.ab]


def test_axiom_responses_are_unchanged(concerned):  # W8
    body = _ok(f"/axioms/{concerned.world.axioms['A'].id}")
    assert set(body) == {
        "id", "public_id", "name", "namespace_id", "namespace_name", "formula_id",
        "formula", "origin_kind", "definition_id", "description", "tags", "remarks",
        "created_at",
    }


def test_only_the_public_build_pins_the_report():  # W9
    users = {
        path.relative_to(ROOT).as_posix()
        for directory in ("dem", "webapi", "scripts", "demlang", "demai", "leanimport")
        for path in (ROOT / directory).rglob("*.py")
        if "pin_report" in path.read_text(encoding="utf-8-sig")
    }
    assert users == {"dem/services/axiom_concern.py", "scripts/public_api_data.py"}


def _entries(body):
    """The raw value bytes of one captured response map."""
    source = body.decode("utf-8")
    decoder = json.JSONDecoder()
    position, values = 1, {}
    while position < len(source) - 1:
        key, position = decoder.raw_decode(source, position)
        start = position + 1
        _, position = decoder.raw_decode(source, start)
        values[key] = source[start:position].encode("utf-8")
        position += source[position] == ","
    return values


def test_pinned_capture_equals_ordinary_responses(world, monkeypatch):  # W9
    session = world.dem.session
    add_concern(session, [world.axioms["A"]])
    session.flush()
    loads = []
    original = axiom_concern.load_proof_axiom_usage
    monkeypatch.setattr(
        axiom_concern, "load_proof_axiom_usage",
        lambda s: loads.append(1) or original(s))

    async def compare():
        with data.public_api(session) as application:
            files = await data.capture_data(session, application)
            assert loads == [1]  # one computation for the whole capture
            checked, marked = 0, 0
            for filename, body in files.items():
                for path, saved in _entries(body).items():
                    assert saved == await data.get_body(application, path), (filename, path)
                    checked += 1
                    marked += b'"concern_ids":["' in saved
            return files, checked, marked

    files, checked, marked = asyncio.run(compare())
    assert checked > len(files) and marked
    assert len(json.loads(_entries(files["common.json"])[PATH])) == 1
    assert len(loads) > 1  # unpinned afterwards: ordinary requests compute again
    assert axiom_concern._PINNED_REPORT not in session.info
