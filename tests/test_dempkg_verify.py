"""Verification reports and the shared install path on disposable databases."""

from contextlib import contextmanager, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from dem.db.engine import make_engine
from dem.db.models import Package, PackageRelease
from dem.db.seed import seed_inference_rules, seed_language_catalog
from scripts import beta_base
from scripts.dempkg import lockfile, verify
from scripts.dempkg.__main__ import main
from scripts.dempkg.install import install_lock
from scripts.dempkg.repository import DempkgError, Repository
from scripts.import_packages import _prepare_database
from test_dempkg_build import _record_writes
from test_dempkg_repository import releases
from test_package_import import engines, snapshot, tamper, write_example_releases
from webapi.package_export import write_package_export
from webapi.workspace_export import _json_bytes


BASE = "example.base"
LEAF = "example.leaf"
EARLY = "example.aaa"
VERSION = "1.0.0"
LOCK_CHECKS = {"lock_releases", "lock_frozen", "lock_digests", "lock_runtime", "lock_snapshot"}


@contextmanager
def _empty_url(directory):
    name = "import_test_" + uuid4().hex
    admin = make_engine("postgresql+psycopg://dem_dev@localhost:5432/postgres", isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            connection.execute(text("CREATE DATABASE " + name))
        try:
            yield "postgresql+psycopg://dem_dev@localhost:5432/" + name
        finally:
            with admin.connect() as connection:
                connection.execute(text("DROP DATABASE " + name + " WITH (FORCE)"))
    finally:
        admin.dispose()


def _repo_and_lock(directory, sources, names=(BASE, LEAF)):
    repository = Repository(directory / "repo")
    for path in sources:
        repository.add(path)
    lock = lockfile.pin({"schema_version": 1, "packages": dict.fromkeys(names, VERSION)}, repository)
    return repository, lock


def _cli(*arguments):
    output = StringIO()
    with redirect_stdout(output):
        code = main([str(arg) for arg in arguments])
    return code, json.loads(output.getvalue())


def _lock_path(directory, lock):
    path = directory / "lock.json"
    path.write_bytes(_json_bytes(lock))
    return path


def _install_cli(url, repository, lock, directory):
    code, report = _cli("install", _lock_path(directory, lock), "--repo", repository.root, "--database-url", url)
    assert code == 0 and report["ok"] is True, report
    return report["releases"]


@pytest.fixture(scope="module")
def repository_lock(tmp_path_factory, releases):
    return _repo_and_lock(tmp_path_factory.mktemp("verify-repo"), releases[0])


@pytest.fixture(scope="module")
def installed(tmp_path_factory, repository_lock):
    repository, lock = repository_lock
    directory = tmp_path_factory.mktemp("verify-installed")
    with _empty_url(directory) as url:
        _install_cli(url, repository, lock, directory)
        engine = make_engine(url)
        try:
            yield engine, lock, url
        finally:
            engine.dispose()


@pytest.fixture
def empty_database_url(tmp_path):
    with _empty_url(tmp_path) as url:
        yield url


def _database_exists(url: str) -> bool:
    from sqlalchemy.engine import make_url

    parsed = make_url(url)
    admin = make_engine(parsed.set(database="postgres").render_as_string(hide_password=False))
    try:
        with admin.connect() as conn:
            return bool(conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": parsed.database}))
    finally:
        admin.dispose()


def _track_scratch_databases(monkeypatch):
    created = []
    original = verify.temporary_postgres_database

    @contextmanager
    def tracked(*args, **kwargs):
        with original(*args, **kwargs) as url:
            created.append(url)
            yield url

    monkeypatch.setattr(verify, "temporary_postgres_database", tracked)
    return created


@pytest.fixture(scope="module")
def full_report(tmp_path_factory, repository_lock):
    repository, lock = repository_lock
    directory = tmp_path_factory.mktemp("verify-full")
    with pytest.MonkeyPatch.context() as patch:
        tracked = _track_scratch_databases(patch)
        code, report = _cli("verify", "full", _lock_path(directory, lock), "--repo", repository.root)
    assert code == 0 and report["ok"] is True, report
    assert len(tracked) == 1 and not _database_exists(tracked[0])
    return report


def test_verify_archives_cli(repository_lock, tmp_path):
    repository, lock = repository_lock
    code, report = _cli("verify", "archive", _lock_path(tmp_path, lock), "--repo", repository.root)
    assert code == 0
    assert report == {"ok": True, "level": "archive", "proofs_revalidated": False,
                      "checks": {"lock": {"ok": True}}, "order": [BASE, LEAF]}


def test_verify_installed_is_read_only(installed, tmp_path):
    engine, lock, url = installed
    baseline = beta_base.verify(engine)
    with Session(engine) as session:
        before = snapshot(session)
    lock_path = _lock_path(tmp_path, lock)
    with _record_writes(engine) as writes:
        report = verify.verify_installed(engine, lock)
    assert writes == []
    assert report["ok"] and report["proofs_revalidated"] is False
    assert report["level"] == "installed"
    assert report["warnings"] == baseline["warnings"]
    assert {name: report["checks"][name] for name in baseline["checks"]} == baseline["checks"]
    assert report["checks"].keys() == baseline["checks"].keys() | LOCK_CHECKS
    assert all(report["checks"][name]["ok"] for name in LOCK_CHECKS)
    assert _cli("verify", "installed", lock_path, "--database-url", url) == (
        0, json.loads(json.dumps(report))
    )
    with Session(engine) as session:
        assert snapshot(session) == before


def test_full_matches_cli_install_then_installed_report(full_report, installed):
    engine, lock, _ = installed
    assert full_report["level"] == "full" and full_report["dialect"] == "postgresql"
    assert full_report["proofs_revalidated"] is True
    assert full_report["order"] == [BASE, LEAF]
    report = verify.verify_installed(engine, lock)
    assert full_report["checks"] == json.loads(json.dumps(report["checks"]))


def _check_failed(report, name):
    assert report["checks"][name]["ok"] is False, name
    assert report["ok"] is False
    return report["checks"][name]


def _assert_guard_matters(monkeypatch, guard, check, engine, lock):
    with monkeypatch.context() as patch:
        patch.setattr(verify, guard, lambda *args: {"ok": True})
        with pytest.raises(AssertionError, match=check):
            _check_failed(verify.verify_installed(engine, lock), check)


def test_lock_digest_mismatch_is_reported(installed, tmp_path, monkeypatch):
    engine, original, url = installed
    lock = json.loads(json.dumps(original))
    pin = lock["packages"][BASE]
    digest = pin["sha256"]
    pin["sha256"] = ("0" if digest[0] != "0" else "1") + digest[1:]
    report = verify.verify_installed(engine, lock)
    assert _check_failed(report, "lock_digests")["mismatches"] == [BASE]
    assert report["checks"]["lock_releases"]["ok"]
    _assert_guard_matters(monkeypatch, "_check_lock_digests", "lock_digests", engine, lock)
    code, payload = _cli("verify", "installed", _lock_path(tmp_path, lock), "--database-url", url)
    assert code == 1 and "error" not in payload
    assert payload == json.loads(json.dumps(report))


def test_lock_digest_check_compares_stored_digest(monkeypatch):
    expected = "a" * 64
    release = SimpleNamespace(id=1, name=BASE, version=VERSION, content_digest="b" * 64)
    packages = {BASE: {"version": VERSION, "sha256": expected}}
    rebuilt = {release.id: expected}

    def assert_rejected():
        assert verify._check_lock_digests([release], packages, rebuilt) == {
            "ok": False, "mismatches": [BASE],
        }, "stored digest mismatch"

    assert_rejected()
    original_check = verify._check_lock_digests

    def compare_rebuilt_only(releases, packages, rebuilt):
        rows = [SimpleNamespace(**{**vars(row), "content_digest": rebuilt.get(row.id)})
                for row in releases]
        return original_check(rows, packages, rebuilt)

    monkeypatch.setattr(verify, "_check_lock_digests", compare_rebuilt_only)
    with pytest.raises(AssertionError, match="stored digest mismatch"):
        assert_rejected()


def _change_runtime(lock, field):
    if field == "dem_runtime":
        lock["runtime"][field] = ">=999.0.0"
    else:
        lock["runtime"][field] += 1


@pytest.mark.parametrize("field", ["dem_runtime", "export_schema_version"])
def test_lock_runtime_mismatch_is_reported(installed, field, monkeypatch):
    engine, original, _ = installed
    lock = json.loads(json.dumps(original))
    _change_runtime(lock, field)
    report = verify.verify_installed(engine, lock)
    assert _check_failed(report, "lock_runtime")["mismatches"] == [BASE, LEAF]
    assert all(item.get("ok", True) for name, item in report["checks"].items() if name != "lock_runtime")
    _assert_guard_matters(monkeypatch, "_check_lock_runtime", "lock_runtime", engine, lock)


def test_installed_agrees_with_archive_check_on_changed_lock(installed, repository_lock):
    engine, original, _ = installed
    repository, _ = repository_lock
    assert lockfile.check(original, repository) == [BASE, LEAF]
    assert verify.verify_installed(engine, original)["ok"] is True

    for change in ("swap_digests", "dem_runtime", "export_schema_version", "version", "extra_package"):
        lock = json.loads(json.dumps(original))
        packages = lock["packages"]
        if change == "swap_digests":
            packages[BASE]["sha256"], packages[LEAF]["sha256"] = packages[LEAF]["sha256"], packages[BASE]["sha256"]
        elif change == "version":
            packages[LEAF]["version"] = "2.0.0"
        elif change == "extra_package":
            packages["example.missing"] = dict(packages[LEAF])
        else:
            _change_runtime(lock, change)
        with pytest.raises(DempkgError):
            lockfile.check(lock, repository)
        assert verify.verify_installed(engine, lock)["ok"] is False, change


@pytest.mark.parametrize("change,missing,extra", [
    ("omit", [], [[LEAF, VERSION]]),
    ("add", [["example.missing", VERSION]], []),
    ("version", [[LEAF, "2.0.0"]], [[LEAF, VERSION]]),
])
def test_release_set_mismatch(installed, change, missing, extra, monkeypatch):
    engine, original, _ = installed
    lock = json.loads(json.dumps(original))
    packages = lock["packages"]
    if change == "omit":
        del packages[LEAF]
    elif change == "add":
        packages["example.missing"] = dict(packages[LEAF])
    else:
        packages[LEAF]["version"] = "2.0.0"
    check = _check_failed(verify.verify_installed(engine, lock), "lock_releases")
    assert (check["missing"], check["extra"]) == (missing, extra)
    _assert_guard_matters(monkeypatch, "_check_release_set", "lock_releases", engine, lock)


def test_rejects_v1_lock(installed):
    engine, lock, _ = installed
    with pytest.raises(DempkgError, match="invalid v2 lock shape"):
        verify.verify_installed(engine, lockfile.to_v1(lock))


def test_snapshot_release_ids_must_match(installed, monkeypatch):
    engine, lock, _ = installed
    baseline = beta_base.verify

    def extra_id(engine):
        report = baseline(engine)
        report["checks"]["digests"]["actual"][999] = "0" * 64
        return report

    monkeypatch.setattr(beta_base, "verify", extra_id)
    report = verify.verify_installed(engine, lock)
    assert _check_failed(report, "lock_snapshot") == {"ok": False, "missing": [], "extra": [999]}
    assert all(report["checks"][name]["ok"] for name in LOCK_CHECKS - {"lock_snapshot"})
    _assert_guard_matters(monkeypatch, "_check_release_snapshot", "lock_snapshot", engine, lock)


def _assert_baseline_matters(monkeypatch, check, engine, lock):
    baseline = beta_base.verify

    def always_ok(engine):
        report = baseline(engine)
        report["ok"] = True
        for item in report["checks"].values():
            if "ok" in item:
                item["ok"] = True
        return report

    with monkeypatch.context() as patch:
        patch.setattr(beta_base, "verify", always_ok)
        with pytest.raises(AssertionError, match=check):
            _check_failed(verify.verify_installed(engine, lock), check)


@pytest.mark.parametrize("tampered", [False, True], ids=["missing_trigger", "tampered_content"])
def test_existing_checks_detect_missing_trigger_and_tampering(
    empty_database_url, repository_lock, tmp_path, monkeypatch, tampered,
):
    url = empty_database_url
    repository, lock = repository_lock
    _install_cli(url, repository, lock, tmp_path)
    engine = make_engine(url)
    try:
        with engine.begin() as connection:
            suffix = " ON theorem" if connection.dialect.name == "postgresql" else ""
            connection.exec_driver_sql("DROP TRIGGER published_theorem_update" + suffix)
            if tampered:
                connection.execute(text("UPDATE theorem SET description='tampered' WHERE id=(SELECT MIN(id) FROM theorem)"))
        report = verify.verify_installed(engine, lock)
        _check_failed(report, "triggers")
        failed = {name for name, item in report["checks"].items() if item.get("ok") is False}
        if tampered:
            assert failed == {"triggers", "digests", "lock_digests"}
            assert _check_failed(report, "lock_digests")["mismatches"] == [BASE]
            _assert_baseline_matters(monkeypatch, "digests", engine, lock)
        else:
            assert failed == {"triggers"}
            _assert_baseline_matters(monkeypatch, "triggers", engine, lock)
    finally:
        engine.dispose()


def test_unfrozen_release_and_missing_digests(empty_database_url, repository_lock, tmp_path, monkeypatch):
    _, lock = repository_lock
    _prepare_database(empty_database_url, True)
    engine = make_engine(empty_database_url)
    try:
        write_example_releases(tmp_path, engine)
        report = verify.verify_installed(engine, lock)
        assert _check_failed(report, "lock_frozen")["unfrozen"] == [[BASE, VERSION], [LEAF, VERSION]]
        assert _check_failed(report, "lock_digests")["mismatches"] == [BASE, LEAF]
        _check_failed(report, "ownership")
        for check in ("revision", "triggers", "digests", "mathematical_state", "lock_snapshot"):
            assert report["checks"][check]["ok"], check
        _assert_guard_matters(monkeypatch, "_check_frozen", "lock_frozen", engine, lock)
    finally:
        engine.dispose()


def test_create_all_database_fails_revision(engines, repository_lock, monkeypatch):
    repository, lock = repository_lock
    engine = engines()
    with Session(engine) as session:
        install_lock(session, lock, repository)
    report = verify.verify_installed(engine, lock)
    assert _check_failed(report, "revision")["actual"] == []
    _assert_baseline_matters(monkeypatch, "revision", engine, lock)


def test_full_l2_rejection_cleans_up(releases, tmp_path, monkeypatch):
    (base, leaf), _, _ = releases
    broken = tamper(leaf, tmp_path / "bad-status.dempkg",
                    lambda data: data["theorems.jsonl"][0].update(status="conjecture"))
    repository, lock = _repo_and_lock(tmp_path, (base, broken))
    assert verify.verify_archives(lock, repository)["ok"] is True
    tracked = _track_scratch_databases(monkeypatch)
    with pytest.raises(DempkgError, match="^theorem status mismatch after L2$"):
        verify.verify_full(lock, repository)
    assert len(tracked) == 1 and not _database_exists(tracked[0])


def test_installed_cli_rejects_non_postgres_url_without_creating_file(repository_lock, tmp_path):
    _, lock = repository_lock
    path = tmp_path / "missing.db"
    code, report = _cli("verify", "installed", _lock_path(tmp_path, lock),
                        "--database-url", "sqlite:///" + path.as_posix())
    assert code == 1
    assert report == {"ok": False, "level": "installed", "proofs_revalidated": False,
                      "error": "Only PostgreSQL databases are supported"}
    assert not path.exists()


def test_full_reports_role_catalog_drift_after_install(
    empty_database_url, releases, installed, full_report, tmp_path, monkeypatch,
):
    original_engine, original_lock, _ = installed
    url = empty_database_url
    _prepare_database(url, True)
    engine = make_engine(url)
    first = tmp_path / "early.dempkg"
    try:
        # Roll back the source rows so the same disposable database can receive the install.
        with Session(engine) as session:
            seed_language_catalog(session)
            seed_inference_rules(session)
            package = Package(name=EARLY, owner="example", visibility="private")
            session.add(package)
            session.flush()
            release = PackageRelease(package_id=package.id, version=VERSION,
                                     dem_runtime_range=original_lock["runtime"]["dem_runtime"], manifest={})
            session.add(release)
            session.flush()
            write_package_export(session, first, release.id)

        repository, lock = _repo_and_lock(tmp_path, (first, *releases[0]), (EARLY, BASE, LEAF))
        assert lockfile.check(lock, repository) == [EARLY, BASE, LEAF]
        result = _install_cli(url, repository, lock, tmp_path)
        assert [row["package"] for row in result] == [EARLY, BASE, LEAF]
        report = verify.verify_installed(engine, lock)
        assert _check_failed(report, "digests")["mismatches"] == [result[0]["release_id"]]
        assert _check_failed(report, "lock_digests")["mismatches"] == [EARLY]
        failed = {name for name, item in report["checks"].items() if item.get("ok") is False}
        assert failed == {"digests", "lock_digests"}

        tracked = _track_scratch_databases(monkeypatch)
        code, full = _cli("verify", "full", _lock_path(tmp_path, lock), "--repo", repository.root)
        assert code == 1 and full["ok"] is False and full["proofs_revalidated"] is True
        assert full["level"] == "full" and full["dialect"] == "postgresql"
        assert full["order"] == [EARLY, BASE, LEAF]
        assert _check_failed(full, "lock_digests")["mismatches"] == [EARLY]
        assert {name for name, item in full["checks"].items() if item.get("ok") is False} == failed
        assert len(tracked) == 1 and not _database_exists(tracked[0])

        del lock["packages"][EARLY]
        assert lock == original_lock
        assert verify.verify_installed(original_engine, lock)["ok"]
        assert full_report["ok"] and full_report["order"] == [BASE, LEAF]
    finally:
        engine.dispose()
