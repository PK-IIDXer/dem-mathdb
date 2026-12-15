"""Install pinned bytes through the existing atomic reconstruction."""

from dataclasses import replace
import json

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from dem.db.engine import make_engine
from dem.db.models import InstalledRelease
from dem.db.seed import seed_inference_rules
from scripts.dempkg import install, lockfile
from scripts.dempkg.__main__ import main
from scripts.dempkg.repository import DempkgError, Repository
from scripts.package_import import reconstruct_lock
from scripts.workspace_import import WorkspaceImportError
from test_dempkg_repository import _files, releases
from test_package_import import engines, snapshot, tamper, write_example_releases
from webapi.package_export import write_package_export
from webapi.workspace_export import write_workspace_export


BASE = "example.base"
LEAF = "example.leaf"
TOP = "example.top"
VERSION = "1.0.0"


def _repository(root, sources, names=(BASE, LEAF)):
    repository = Repository(root)
    for source in sources:
        repository.add(source)
    lock = {"schema_version": 1, "packages": dict.fromkeys(names, VERSION)}
    return repository, lockfile.pin(lock, repository)


def _assert_exports(session, results, lock, sources, directory):
    assert [row.package for row in results] == [BASE, LEAF]
    for row, source in zip(results, sources, strict=True):
        assert row.version == VERSION
        assert row.content_digest == lock["packages"][row.package]["sha256"]
        output = directory / (row.package + ".dempkg")
        write_package_export(session, output, row.release_id)
        assert output.read_bytes() == source.read_bytes()


def test_install_matches_existing_reconstruction(releases, tmp_path, engines):
    sources, original, metadata = releases
    root = tmp_path / "repo"
    repository, lock = _repository(root, sources)
    flat = tmp_path / "flat"
    flat.mkdir()
    stored = sorted((root / "archives").rglob("*.dempkg"))
    for source in stored:
        (flat / source.name).write_bytes(source.read_bytes())

    with Session(engines()) as old:
        expected = reconstruct_lock(old, lockfile.to_v1(lock), flat)
        old_workspace = tmp_path / "old.dempkg"
        write_workspace_export(old, old_workspace, metadata)
    with Session(engines()) as new:
        actual = install.install_lock(new, lock, repository)
        _assert_exports(new, actual, lock, stored, tmp_path)
        new_workspace = tmp_path / "new.dempkg"
        write_workspace_export(new, new_workspace, metadata)

    assert [(row.package, row.version, row.content_digest) for row in actual] == [
        (row.package, row.version, row.content_digest) for row in expected
    ]
    assert new_workspace.read_bytes() == old_workspace.read_bytes() == original.read_bytes()


def test_install_uses_each_verified_archive_once(releases, tmp_path, engines, monkeypatch):
    sources, _, _ = releases
    root = tmp_path / "repo"
    repository, lock = _repository(root, sources)
    original_load = repository.load
    calls = []

    def load_and_replace(name, version):
        calls.append((name, version))
        loaded = original_load(name, version)
        stored, = (root / "archives" / name).rglob("*.dempkg")
        stored.write_bytes(b"replaced after validation")
        return loaded

    monkeypatch.setattr(repository, "load", load_and_replace)
    with Session(engines()) as session:
        results = install.install_lock(session, lock, repository)
        _assert_exports(session, results, lock, sources, tmp_path)
    assert calls == [(BASE, VERSION), (LEAF, VERSION)]


def test_install_empty_lock(tmp_path, engines):
    repository, lock = _repository(tmp_path / "repo", (), ())
    with Session(engines()) as session:
        assert install.install_lock(session, lock, repository) == []
        assert all(not rows for rows in snapshot(session).values())


def test_release_bytes_match_selected_database(releases, tmp_path, engines):
    selected, _, _ = write_example_releases(tmp_path, engines())
    assert [path.read_bytes() for path in selected] == [path.read_bytes() for path in releases[0]]


def _assert_rejected(session, repository, lock, reason, *, no_writes=True):
    before = snapshot(session)
    session.rollback()
    files = _files(repository.root)
    writes = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().split()[0].upper() in {"INSERT", "UPDATE", "DELETE"}:
            writes.append(statement)

    engine = session.get_bind()
    event.listen(engine, "before_cursor_execute", record)
    try:
        with pytest.raises(DempkgError) as rejected:
            install.install_lock(session, lock, repository)
    finally:
        event.remove(engine, "before_cursor_execute", record)
    assert snapshot(session) == before
    assert _files(repository.root) == files
    if str(rejected.value) != reason:
        raise AssertionError(str(rejected.value)) from rejected.value
    if no_writes:
        assert writes == []
    return rejected.value


_REASONS = {
    "shape": "invalid v2 lock shape",
    "digest": f"archive SHA-256 does not match lock: {LEAF}",
    "runtime": f"lock runtime mismatch: {BASE}",
    "missing": f"archive file missing: {LEAF}-{VERSION}.dempkg",
    "undeclared": f"lock is not the declared dependency closure: {LEAF}",
    "transitive": f"lock is not the declared dependency closure: {TOP}",
}


def _missing_transitive_pin(data):
    data["manifest.json"].update(package=TOP, depends={LEAF: "=" + VERSION})
    data["dem.lock"]["packages"] = {LEAF: VERSION}


@pytest.mark.parametrize("case", _REASONS)
def test_install_rejects_invalid_input(case, releases, tmp_path, engines):
    (base, leaf), _, _ = releases
    sources, names = [base, leaf], [BASE, LEAF]
    if case == "undeclared":
        sources[1] = tamper(leaf, tmp_path / "undeclared.dempkg",
                            lambda data: data["manifest.json"].update(depends={}))
    elif case == "transitive":
        sources.append(tamper(leaf, tmp_path / "top.dempkg", _missing_transitive_pin))
        names.append(TOP)

    repository, lock = _repository(tmp_path / "repo", sources, names)
    if case == "shape":
        lock["extra"] = True
    elif case == "digest":
        pin = lock["packages"][LEAF]
        digest = pin["sha256"]
        pin["sha256"] = ("0" if digest[0] != "0" else "1") + digest[1:]
    elif case == "runtime":
        lock["runtime"]["export_schema_version"] += 1
    elif case == "missing":
        stored, = (repository.root / "archives" / LEAF).rglob("*.dempkg")
        stored.unlink()

    with Session(engines()) as session:
        _assert_rejected(session, repository, lock, _REASONS[case])


@pytest.mark.parametrize("case", ["undeclared", "transitive"])
def test_closure_guard_mutation_reaches_existing_check(case, releases, tmp_path, engines, monkeypatch):
    monkeypatch.setattr(lockfile, "_check_lock_closure", lambda *args: None)
    with pytest.raises(AssertionError, match="^lock is not the declared dependency closure$") as mismatch:
        test_install_rejects_invalid_input(case, releases, tmp_path, engines)
    assert isinstance(mismatch.value.__cause__.__cause__, WorkspaceImportError)


def test_install_rejects_occupied_destination(releases, tmp_path, engines):
    repository, lock = _repository(tmp_path / "repo", releases[0])
    with Session(engines()) as session:
        seed_inference_rules(session)
        session.commit()
        rejected = _assert_rejected(session, repository, lock, "reconstruction destination is not empty")
    assert isinstance(rejected.__cause__, WorkspaceImportError)


def test_later_release_failure_rolls_back_install(releases, tmp_path, engines):
    (base, leaf), _, _ = releases
    broken = tamper(leaf, tmp_path / "broken.dempkg",
                    lambda data: data["theorems.jsonl"][0].update(status="conjecture"))
    repository, lock = _repository(tmp_path / "repo", (base, broken))
    with Session(engines()) as session:
        with pytest.raises(DempkgError, match="status mismatch") as rejected:
            install.install_lock(session, lock, repository)
        assert isinstance(rejected.value.__cause__, WorkspaceImportError)
        assert all(not rows for rows in snapshot(session).values())


def test_post_install_digest_reports_committed_database(releases, tmp_path, engines, monkeypatch):
    repository, lock = _repository(tmp_path / "repo", releases[0])
    reconstruct = install.reconstruct_archives

    def reconstruct_with_wrong_result(*args):
        base, leaf = reconstruct(*args)
        return [base, replace(leaf, content_digest="0" * 64)]

    monkeypatch.setattr(install, "reconstruct_archives", reconstruct_with_wrong_result)
    with Session(engines()) as session:
        with pytest.raises(DempkgError) as rejected:
            install.install_lock(session, lock, repository)
        assert str(rejected.value) == (
            f"installed content digest does not match lock: {LEAF} (database has already been written)"
        )
        assert not session.in_transaction()
        assert len(snapshot(session)[InstalledRelease.__tablename__]) == 2


def test_post_install_digest_guard_mutation(releases, tmp_path, engines, monkeypatch):
    monkeypatch.setattr(install, "_check_installed_digest", lambda *args: None)
    with pytest.raises(pytest.fail.Exception, match="DID NOT RAISE"):
        test_post_install_digest_reports_committed_database(releases, tmp_path, engines, monkeypatch)


def test_cli_prepare_only_checks_lock_without_database(releases, tmp_path, capsys):
    repository, lock = _repository(tmp_path / "repo", releases[0])
    path = tmp_path / "lock.json"
    path.write_text(json.dumps(lock), encoding="utf-8")
    database = tmp_path / "unopened.db"
    args = ["install", str(path), "--repo", str(repository.root),
            "--database-url", f"sqlite:///{database.as_posix()}", "--prepare-only"]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == {"ok": True, "order": [BASE, LEAF]}
    lock["runtime"]["export_schema_version"] += 1
    path.write_text(json.dumps(lock), encoding="utf-8")
    assert main(args) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False, "error": _REASONS["runtime"]}
    assert not database.exists()


def test_cli_install_persists_verified_lock(releases, tmp_path, capsys):
    sources, expected_workspace, metadata = releases
    repository, lock = _repository(tmp_path / "repo", sources)
    path = tmp_path / "lock.json"
    path.write_text(json.dumps(lock), encoding="utf-8")
    database = tmp_path / "install.db"
    url = f"sqlite:///{database.as_posix()}"
    args = ["install", str(path), "--repo", str(repository.root), "--database-url"]

    assert main([*args, url]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] is True
    assert [(row["package"], row["content_digest"]) for row in report["releases"]] == [
        (name, lock["packages"][name]["sha256"]) for name in (BASE, LEAF)
    ]
    engine = make_engine(url)
    try:
        with Session(engine) as session:
            actual = tmp_path / "installed.dempkg"
            write_workspace_export(session, actual, metadata)
            assert actual.read_bytes() == expected_workspace.read_bytes()
            before = snapshot(session)
        assert main([*args, url]) == 1
        assert json.loads(capsys.readouterr().out)["error"].startswith("destination is not empty: ")
        with Session(engine) as session:
            assert snapshot(session) == before
    finally:
        engine.dispose()

    digest = lock["packages"][BASE]["sha256"]
    lock["packages"][BASE]["sha256"] = ("0" if digest[0] != "0" else "1") + digest[1:]
    path.write_text(json.dumps(lock), encoding="utf-8")
    unopened = tmp_path / "unopened.db"
    assert main([*args, f"sqlite:///{unopened.as_posix()}"]) == 1
    assert json.loads(capsys.readouterr().out) == {
        "ok": False, "error": f"archive SHA-256 does not match lock: {BASE}",
    }
    assert not unopened.exists()
