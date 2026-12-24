"""The reviewed registry file, its synchronisation, the CLI and the proof draft."""

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from beta2_support import base_api, digests, published_api  # noqa: F401  (fixtures)
from sqlalchemy import event, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from what_if_fixture import build_impact_world

from dem.api import DemApi
from dem.db.models import AxiomConcern, AxiomConcernMember, PackageRelease
from dem.db.models.inference import Axiom
from dem.db.models.language import Namespace, Symbol
from dem.identity import DEFAULT_NAMESPACE_NAME
from dem.services import axiom_concern_sync as sync
from dem.types import (
    AxiomStepInput,
    PremiseStepInput,
    SymbolTypeName,
    TheoremStepInput,
    Token,
)
from scripts import axiom_concerns as cli
from scripts import beta_admin, beta_base

# The smallest seed that carries package releases; only the published case uses it.
SEED_PHASE = "public_demo"
ROOT = Path(__file__).resolve().parents[1]
RAISED = "2026-01-01T00:00:00Z"
RESOLVED = "2026-02-01T00:00:00Z"


def item(**changes):
    return {
        "public_id": str(uuid4()), "title": "t", "description": None, "source_url": None,
        "raised_at": RAISED, "resolved_at": None, "axiom_public_ids": [str(uuid4())],
        **changes,
    }


def registry(*items, **changes):
    return json.dumps({"schema_version": 1, "concerns": list(items), **changes}).encode()


def entries(*items):
    return sync.parse_registry(registry(*items))


def rejected(code, call):
    with pytest.raises(sync.ConcernFileError) as caught:
        call()
    assert caught.value.code == code, caught.value.message
    return caught.value


# --- the file -------------------------------------------------------------


def test_repository_registry_is_valid():  # R1
    sync.parse_registry(beta_base.CONCERNS_FILE.read_bytes())
    assert beta_base.CONCERNS_FILE == ROOT / "data" / "axiom-concerns.json"


def test_accepted_boundaries():
    first, second = entries(
        item(title="a" * 200, description="line\r\n\tnext " + "a" * 9000,
             source_url="https://example.org:8443/a?b=c#d",
             raised_at="2026-01-01T09:00:00.123456+09:00", resolved_at=RESOLVED),
        item(source_url="http://[::1]/x", resolved_at=RAISED),
    )
    assert first.raised_at == datetime(2026, 1, 1, 0, 0, 0, 123456, tzinfo=timezone.utc)
    assert second.resolved_at == second.raised_at
    assert sync.parse_registry(registry()) == ()


def _without(mapping, key):
    return {name: value for name, value in mapping.items() if name != key}


_ONE = "00000000-0000-4000-8000-00000000000a"
_FUTURE = (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")

FILE_CASES = {
    "invalid_json": [
        b"{", b"\xff\xfe", b"\xef\xbb\xbf" + registry(),
        b'{"schema_version":1,"schema_version":1,"concerns":[]}',
        b'{"schema_version":1,"concerns":[{"title":"a","title":"b"}]}',
        b'{"schema_version":NaN,"concerns":[]}',
        b'{"schema_version":1,"concerns":[Infinity]}',
        b"[" * 100_000,
    ],
    "invalid_schema": [
        b"[]", b'{"schema_version":1}', registry(extra=1),
        registry(schema_version=True), registry(schema_version=1.0),
        registry(schema_version=2), registry(schema_version="1"),
        registry(concerns={}), registry(1),
        registry(_without(item(), "resolved_at")), registry(item(extra=1)),
        registry(item(title=1)), registry(item(title=None)), registry(item(description=1)),
        registry(item(source_url=1)), registry(item(raised_at=None)),
        registry(item(resolved_at=0)), registry(item(public_id=1)),
        registry(item(axiom_public_ids="a")), registry(item(axiom_public_ids=[1])),
    ],
    "invalid_public_id": [
        registry(item(public_id=_ONE.upper())), registry(item(public_id="{" + _ONE + "}")),
        registry(item(public_id="1")), registry(item(axiom_public_ids=[_ONE.upper()])),
        registry(item(axiom_public_ids=[_ONE.replace("-", "")])),
    ],
    "duplicate_public_id": [registry(item(public_id=_ONE), item(public_id=_ONE))],
    "invalid_title": [
        registry(item(title=value))
        for value in ("", "  ", " a", "a ", "a" * 201, "a\nb", "a\tb", "a\u2028b",
                      "a\x00b", "\ud800")
    ],
    "invalid_description": [
        registry(item(description=value))
        for value in ("", " \n\t", "a" * 10_001, "a\x00", "a\x1b[0m", "a\ud800")
    ],
    "invalid_source_url": [
        registry(item(source_url=value))
        for value in (
            "", "javascript:alert(1)", "data:text/html,x", "ftp://example.org/x",
            "HTTP://example.org", " https://example.org", "//example.org", "https://",
            "https:///path", "http://:80", "https://user@example.org",
            "https://user:pass@example.org", "https://@example.org",
            "https://example.org:99999", "https://example.org:abc", "https://exa mple.org",
            "https://example.org/\n", "https://example.org\\@other.example",
            "https://[::1", "https://example.org/" + "a" * 2048,
        )
    ],
    "invalid_timestamp": [
        *(registry(item(raised_at=value)) for value in (
            "", "2026-01-01", "2026-01-01T00:00:00", "2026-01-01 00:00:00Z",
            "2026-13-01T00:00:00Z", "2026-01-01T00:00:00+0900",
            "2026-01-01T00:00:00.1234567Z", "0001-01-01T00:00:00+14:00",
            "２０２６-01-01T00:00:00Z", "2026-01-01T00:00:00Z\n", _FUTURE,
        )),
        registry(item(resolved_at=_FUTURE)),
        registry(item(resolved_at="2025-12-31T23:59:59Z")),
        registry(item(resolved_at="2026-02-01")),
    ],
    "empty_axiom_set": [registry(item(axiom_public_ids=[]))],
    "duplicate_axiom": [registry(item(axiom_public_ids=[_ONE, _ONE]))],
}


@pytest.mark.parametrize(("code", "data"), [
    pytest.param(code, data, id=f"{code}-{index}")
    for code, cases in FILE_CASES.items()
    for index, data in enumerate(cases)
])
def test_file_check_rejects(code, data):  # R2
    rejected(code, lambda: sync.parse_registry(data))


# --- synchronisation ------------------------------------------------------


@pytest.fixture
def world(pg_empty_session):
    return build_impact_world(pg_empty_session)


def _ids(world, *names):
    return [world.axioms[name].public_id for name in names]


def _sync(world, *items):
    return sync.sync_registry(world.dem.session, entries(*items))


def _stored(session):
    rows = session.execute(text("""
        SELECT c.public_id, c.title, c.description, c.source_url, c.raised_at,
               c.resolved_at, m.axiom_id
        FROM axiom_concern c LEFT JOIN axiom_concern_member m ON m.concern_id = c.id
        ORDER BY c.public_id, m.axiom_id
    """))
    return [tuple(row) for row in rows]


def _record(session, call):
    statements = []

    def record(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    session.flush()
    bind = session.get_bind()
    event.listen(bind, "before_cursor_execute", record)
    try:
        result = call()
    finally:
        event.remove(bind, "before_cursor_execute", record)
    return result, statements


def _writes(statements):
    return [s for s in statements if s.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))]


def test_unknown_and_defining_axioms_are_refused(world):  # R3
    unknown = str(uuid4())
    error = rejected("axiom_not_found", lambda: _sync(
        world, item(axiom_public_ids=[*_ids(world, "A"), unknown])))
    assert error.public_ids == (unknown,)
    for kind, axiom in world.defining.items():
        # A resolved concern has to name ordinary axioms too.
        for resolved_at in (None, RESOLVED):
            error = rejected("defining_axiom", lambda: _sync(world, item(
                axiom_public_ids=[axiom.public_id], resolved_at=resolved_at)))
            assert error.public_ids == (axiom.public_id,), kind
    assert _stored(world.dem.session) == []


def test_add_update_resolve_and_repeat(world):  # R4
    session = world.dem.session
    first = item(axiom_public_ids=_ids(world, "A", "B"))
    closed = item(axiom_public_ids=_ids(world, "C"), resolved_at=RESOLVED)
    result = _sync(world, first, closed)
    assert result == sync.SyncResult(
        (first["public_id"], closed["public_id"]), (), (), 0, 1)
    assert len(_stored(session)) == 3

    again, statements = _record(session, lambda: _sync(world, first, closed))
    assert again == sync.SyncResult((), (), (), 2, 1)
    assert statements and _writes(statements) == []

    edited = {**first, "title": "new", "description": "why", "source_url": "https://example.org/"}
    assert _sync(world, edited, closed) == sync.SyncResult((), (first["public_id"],), (), 1, 1)
    assert {row[1:4] for row in _stored(session) if row[0] == first["public_id"]} == {
        ("new", "why", "https://example.org/")}

    done = {**edited, "resolved_at": RESOLVED}
    assert _sync(world, done, closed) == sync.SyncResult((), (), (first["public_id"],), 1, 0)
    again, statements = _record(session, lambda: _sync(world, done, closed))
    assert again == sync.SyncResult((), (), (), 2, 0)
    assert _writes(statements) == []


@pytest.mark.parametrize(("code", "change"), [
    ("missing_from_file", None),
    ("axioms_changed", {"axiom_public_ids": ("A",)}),
    ("axioms_changed", {"axiom_public_ids": ("A", "B", "C")}),
    ("raised_at_changed", {"raised_at": "2026-01-01T00:00:00.000001Z"}),
    ("resolution_changed", {"resolved_at": None}),
    ("resolution_changed", {"resolved_at": "2026-03-01T00:00:00Z"}),
])
def test_history_cannot_be_rewritten(world, code, change):  # R5
    recorded = item(axiom_public_ids=_ids(world, "A", "B"), resolved_at=RESOLVED)
    _sync(world, recorded)
    before = _stored(world.dem.session)
    if change is None:
        files = []
    else:
        if "axiom_public_ids" in change:
            change = {"axiom_public_ids": _ids(world, *change["axiom_public_ids"])}
        files = [{**recorded, **change}]
    error = rejected(code, lambda: _sync(world, *files))
    assert error.public_ids == (recorded["public_id"],)
    assert _stored(world.dem.session) == before


@pytest.mark.parametrize("bad", ["unknown_axiom", "missing", "changed"])
def test_one_bad_item_writes_nothing(world, bad):  # R6
    recorded = item(axiom_public_ids=_ids(world, "A"))
    _sync(world, recorded)
    before = _stored(world.dem.session)
    edited = {**recorded, "title": "edited"}
    fresh = item(axiom_public_ids=_ids(world, "B"))
    code, files = {
        "unknown_axiom": ("axiom_not_found", [edited, fresh, item()]),
        "missing": ("missing_from_file", [fresh]),
        "changed": ("raised_at_changed", [fresh, {**edited, "raised_at": RESOLVED}]),
    }[bad]
    _, statements = _record(
        world.dem.session, lambda: rejected(code, lambda: _sync(world, *files)))
    assert _writes(statements) == []
    assert _stored(world.dem.session) == before


def test_a_published_axiom_accepts_a_concern_and_keeps_its_digest(published_api):  # R7
    before = digests(published_api)
    with Session(published_api.engine) as session:
        axiom = session.scalars(
            select(Axiom)
            .join(PackageRelease, Axiom.release_id == PackageRelease.id)
            .where(PackageRelease.published_at.is_not(None), Axiom.definition_id.is_(None))
            .order_by(Axiom.id)
            .limit(1)
        ).one()
        result = sync.sync_registry(session, entries(item(axiom_public_ids=[axiom.public_id])))
        assert result.active == 1
        assert beta_base.archive_digests(session) == before
        session.rollback()
    assert digests(published_api) == before


# --- the command line and the base build ----------------------------------


@pytest.fixture
def disposable(seed_snapshot_factory):
    """A committed database of its own with the language and one axiom."""
    with seed_snapshot_factory.empty_schema_url() as url:
        api = DemApi.from_url(url)
        try:
            api.seed_core(include_hilbert_core=False)
            with api.transaction() as dem:
                proposition = dem.symbols.get_symbol_type_by_name(
                    SymbolTypeName.FREE_PROP_VAR.value)
                symbol = dem.symbols.register("concern-phi", proposition.id, 0)
                formula = dem.formulas.register([Token(symbol_id=symbol.id)])
                axiom_id = dem.axioms.register("concern-cli", formula.id).public_id
            yield url, axiom_id, api
        finally:
            api.engine.dispose()


def _count(api):
    with api.engine.connect() as connection:
        return connection.scalar(text("SELECT count(*) FROM axiom_concern"))


def _run(capsys, *argv):
    status = cli.main(list(argv))
    output = capsys.readouterr()
    return status, output.out, output.err


def _write(tmp_path, *items):
    path = tmp_path / "concerns.json"
    path.write_bytes(registry(*items))
    return str(path)


def test_cli_check(capsys, tmp_path):  # R8
    path = _write(tmp_path, item(), item(resolved_at=RESOLVED))
    status, out, _ = _run(capsys, "check", "--file", path)
    assert status == 0
    assert json.loads(out) == {
        "ok": True, "created": [], "updated": [], "resolved": [], "unchanged": 2, "active": 1}

    path = _write(tmp_path, item(public_id=_ONE, axiom_public_ids=[]))
    status, out, _ = _run(capsys, "check", "--file", path)
    body = json.loads(out)
    assert (status, body["ok"], body["error"], body["public_ids"]) == (
        1, False, "empty_axiom_set", [])
    assert set(body) == {"ok", "error", "message", "public_ids"}

    status, out, _ = _run(capsys, "check", "--file", str(tmp_path / "absent.json"))
    assert (status, json.loads(out)) == (1, {"ok": False, "error_type": "FileNotFoundError"})


@pytest.mark.parametrize("argv", [
    [], ["apply"], ["draft"], ["draft", "--database-url", "x"], ["check", "--dry-run"],
])
def test_cli_usage_errors(capsys, argv):  # R8
    with pytest.raises(SystemExit) as caught:
        cli.main(argv)
    assert caught.value.code == 2


@pytest.mark.parametrize("argv", [
    ["check", "--database-url", "{url}"],
    ["--database-url", "{url}", "apply"],
])
def test_cli_usage_errors_never_quote_the_arguments(capsys, argv):  # R8
    url = "postgresql://audit" + ":supersecret@127.0.0.1/db"
    with pytest.raises(SystemExit) as caught:
        cli.main([value.format(url=url) for value in argv])
    captured = capsys.readouterr()
    assert caught.value.code == 2
    assert captured.err == "Invalid command-line arguments.\n"
    for secret in (url, "supersecret", "audit", "127.0.0.1"):
        assert secret not in captured.out + captured.err


def test_cli_module_entry_point():  # R8
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "scripts.axiom_concerns", "check"],
        cwd=ROOT, capture_output=True, encoding="utf-8", timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["ok"] is True


def test_cli_apply_and_dry_run(capsys, tmp_path, disposable):  # R8
    url, axiom_id, api = disposable
    recorded = item(axiom_public_ids=[axiom_id])
    path = _write(tmp_path, recorded)
    arguments = ("apply", "--database-url", url, "--file", path)

    status, out, _ = _run(capsys, *arguments, "--dry-run")
    body = json.loads(out)
    assert (status, body["dry_run"], body["created"]) == (0, True, [recorded["public_id"]])
    assert _count(api) == 0

    status, out, _ = _run(capsys, *arguments)
    assert (status, json.loads(out)) == (0, {
        "ok": True, "created": [recorded["public_id"]], "updated": [], "resolved": [],
        "unchanged": 0, "active": 1})
    assert _count(api) == 1
    status, out, _ = _run(capsys, *arguments)
    assert (status, json.loads(out)["unchanged"]) == (0, 1)

    status, out, _ = _run(
        capsys, "apply", "--database-url", url, "--file", _write(tmp_path))
    assert (status, json.loads(out)["error"]) == (1, "missing_from_file")
    assert _count(api) == 1


def test_cli_never_prints_the_database_url(capsys, tmp_path, disposable):  # R8
    url, _, _ = disposable
    missing = make_url(url).set(password="s3cret-password", database="concern_absent_db")
    for target in (
        missing.render_as_string(hide_password=False),
        "sqlite:///s3cret-password.db",
        "not a url s3cret-password",
    ):
        for argv in (
            ("apply", "--database-url", target, "--file", _write(tmp_path)),
            ("draft", "--database-url", target, "--from-proof", str(uuid4())),
        ):
            status, out, err = _run(capsys, *argv)
            body = json.loads(out)
            assert (status, set(body)) == (1, {"ok", "error_type"}), body
            for secret in ("s3cret", "concern_absent_db", "localhost", "dem_dev"):
                assert secret not in out + err


def test_apply_concerns_for_the_base_build(tmp_path, disposable):  # R13
    url, axiom_id, api = disposable
    empty = {"created": 0, "updated": 0, "resolved": 0, "unchanged": 0, "active": 0}
    assert beta_base.apply_concerns(api.engine, _write(tmp_path)) == empty
    assert _count(api) == 0

    with pytest.raises(beta_base.BaseCheckError, match="cannot read"):
        beta_base.apply_concerns(api.engine, tmp_path / "absent.json")
    unknown = item()
    with pytest.raises(beta_base.BaseCheckError, match="axiom_not_found") as caught:
        beta_base.apply_concerns(api.engine, _write(tmp_path, unknown))
    assert caught.value.__cause__.code == "axiom_not_found"
    for public_id in unknown["axiom_public_ids"]:
        assert public_id in str(caught.value)
    assert url not in str(caught.value)
    (tmp_path / "broken.json").write_bytes(b"{")
    with pytest.raises(beta_base.BaseCheckError, match="invalid_json"):
        beta_base.apply_concerns(api.engine, tmp_path / "broken.json")
    assert _count(api) == 0

    path = _write(tmp_path, item(axiom_public_ids=[axiom_id]))
    assert beta_base.apply_concerns(api.engine, path) == {**empty, "created": 1, "active": 1}
    assert _count(api) == 1


def test_production_build_reports_why_the_base_build_stopped(monkeypatch):  # R13
    engine = SimpleNamespace(url=make_url("postgresql://localhost/unused"), dispose=lambda: None)
    admin = SimpleNamespace(_data_engine=lambda name: engine)
    for raised, expected in (
        (beta_base.BaseCheckError("rejected (axiom_not_found)"), beta_admin.AdminError),
        (RuntimeError("driver diagnostics"), RuntimeError),  # printed by type name only
    ):
        def fail(url, error=raised):
            raise error

        monkeypatch.setattr(beta_base, "build", fail)
        with pytest.raises(expected) as caught:
            beta_admin.BetaAdmin._production_build(admin, "unused")
        assert str(caught.value) == str(raised)


def test_build_loads_concerns_after_publishing(monkeypatch, seed_snapshot_factory):  # R13
    calls = []
    monkeypatch.setattr(beta_base, "upgrade_content_schema", lambda url: calls.append("schema"))
    monkeypatch.setattr("dem.db.seeds.seed_all", lambda session: calls.append("seed"))
    monkeypatch.setattr(beta_base, "publish_all", lambda engine: calls.append("publish"))
    monkeypatch.setattr(
        beta_base, "apply_concerns", lambda engine: calls.append("concerns") or {"active": 0})
    monkeypatch.setattr(beta_base, "verify", lambda engine: calls.append("verify") or {"ok": True})
    with seed_snapshot_factory.empty_database_url() as url:
        assert beta_base.build(url) == {"ok": True, "axiom_concerns": {"active": 0}}
    assert calls == ["schema", "seed", "publish", "concerns", "verify"]


# --- a draft from a proof of falsum ----------------------------------------


def _symbol(dem, namespace, name):
    return dem.session.scalars(
        select(Symbol).join(Namespace, Namespace.id == Symbol.namespace_id)
        .where(Namespace.name == namespace, Symbol.name == name)
    ).one()


def _falsum_formula(dem):
    return dem.formulas.register(
        [Token(symbol_id=_symbol(dem, DEFAULT_NAMESPACE_NAME, "⊥").id)])


@pytest.fixture
def falsum(world):
    """A proof of falsum reached through a lemma, two definitions and A."""
    dem = world.dem
    formula = _falsum_formula(dem)
    world.axioms["F"] = dem.axioms.register("concern-falsum", formula.id)
    world.theorem("F1", formula.id)
    world.proofs["f1"] = world.proof(
        "F1", world.cite("A"),
        AxiomStepInput(world.defining["predicate"].id),
        AxiomStepInput(world.defining["descriptive"].id),
        world.cite("F"),
    )
    world.theorem("F2", formula.id)
    world.proofs["f2"] = world.proof("F2", world.apply("f1"))
    return world


def test_draft_names_every_axiom_the_proof_uses(falsum):  # R9, R12
    session = falsum.dem.session
    proof_id = falsum.proofs["f2"].public_id
    now = datetime(2026, 5, 4, 3, 2, 1, 999, tzinfo=timezone(timedelta(hours=9)))
    draft, statements = _record(
        session, lambda: sync.draft_from_proof(session, proof_id, now=now))

    expected = sorted(_ids(falsum, "A", "X", "F"))
    assert draft.entry == {
        "public_id": draft.entry["public_id"], "title": "", "description": None,
        "source_url": None, "raised_at": "2026-05-03T18:02:01Z", "resolved_at": None,
        "axiom_public_ids": expected,
    }
    assert [axiom.public_id for axiom in draft.axioms] == expected
    assert {(a.namespace_name, a.name) for a in draft.axioms} == {
        (falsum.axioms[n].namespace.name, falsum.axioms[n].name) for n in ("A", "X", "F")}
    assert statements and all(s.lstrip().upper().startswith("SELECT") for s in statements)

    rejected("invalid_title", lambda: entries(dict(draft.entry)))
    (entry,) = entries({**draft.entry, "title": "filled by a person"})
    assert _sync(falsum, {**draft.entry, "title": "filled"}).created == (entry.public_id,)


def test_draft_refuses_other_proofs(falsum):  # R10
    dem = falsum.dem
    session = dem.session

    def refuse(code, proof_id):
        rejected(code, lambda: sync.draft_from_proof(session, proof_id))

    real = falsum.proofs["f1"].public_id
    for unknown in (str(uuid4()), "not-a-uuid", real.upper(), str(falsum.proofs["f1"].id)):
        refuse("proof_not_found", unknown)

    formula = _falsum_formula(dem)
    falsum.theorem("F3", formula.id)
    refuse("proof_not_verified",
           falsum.proof("F3", falsum.cite("F"), verify=False).public_id)

    premised = dem.theorems.register("concern-premised", formula.id, [formula.id])
    proof = dem.proofs.create_proof(premised.id)
    dem.proofs.add_step(proof.id, PremiseStepInput(0))
    dem.proofs.validate(proof.id)
    refuse("proof_has_premises", proof.public_id)

    refuse("conclusion_not_falsum", falsum.proofs["p1"].public_id)

    logical = dem.symbols.get_symbol_type_by_name(SymbolTypeName.LOGICAL.value)
    other = dem.symbols.register(
        "⊥", logical.id, 0, is_primitive=True, namespace="concern.other")
    lookalike = dem.formulas.register([Token(symbol_id=other.id)])
    falsum.axioms["G"] = dem.axioms.register("concern-lookalike", lookalike.id)
    falsum.theorem("F4", lookalike.id)
    refuse("conclusion_not_falsum", falsum.proof("F4", falsum.cite("G")).public_id)


def test_draft_needs_the_core_falsum(falsum, monkeypatch):  # R10
    monkeypatch.setattr(sync, "DEFAULT_NAMESPACE_NAME", "concern.absent")
    rejected("falsum_not_found", lambda: sync.draft_from_proof(
        falsum.dem.session, falsum.proofs["f1"].public_id))


@pytest.mark.parametrize("only_defining", [False, True])
def test_draft_refuses_a_proof_without_axioms(falsum, monkeypatch, only_defining):  # R11
    used = frozenset({falsum.defining["predicate"].id}) if only_defining else frozenset()
    monkeypatch.setattr(sync, "used_axiom_ids_for_proof", lambda session, proof_id: used)
    error = rejected("proof_uses_no_axiom", lambda: sync.draft_from_proof(
        falsum.dem.session, falsum.proofs["f1"].public_id))
    assert "登録せず" in error.message


def test_cli_draft_reads_only(capsys, disposable):  # R9, R12
    url, _, api = disposable
    with api.transaction() as dem:
        formula = _falsum_formula(dem)
        axiom = dem.axioms.register("concern-falsum", formula.id)
        theorem = dem.theorems.register("concern-absurd", formula.id)
        proof = dem.proofs.create_proof(theorem.id)
        dem.proofs.add_step(proof.id, AxiomStepInput(axiom.id))
        dem.proofs.validate(proof.id)
        proof_id, axiom_id = proof.public_id, axiom.public_id

    status, out, err = _run(capsys, "draft", "--from-proof", proof_id, "--database-url", url)
    assert status == 0, out
    draft = json.loads(out)  # stdout is exactly one item
    assert draft["axiom_public_ids"] == [axiom_id] and draft["title"] == ""
    assert axiom_id in err and "concern-falsum" in err
    assert _count(api) == 0

    status, out, _ = _run(
        capsys, "draft", "--from-proof", str(uuid4()), "--database-url", url)
    assert (status, json.loads(out)["error"]) == (1, "proof_not_found")
