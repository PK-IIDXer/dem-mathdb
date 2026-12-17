"""Workspace build and frozen export against the existing publisher."""

from contextlib import contextmanager
import json

import pytest
from sqlalchemy import delete, event, select
from sqlalchemy.orm import Session

from dem.db.engine import make_engine
from dem.db.models import Base, Package, PackageRelease, ReleaseDependency, ReleaseLockEntry, Theorem
from dem.services.proof import ProofService
from scripts.beta_base import BaseCheckError, publish_all, readonly_session
from scripts.dempkg import build, dependencies, lockfile, repository as storage
from scripts.dempkg.__main__ import main
from scripts.dempkg.install import install_lock
from scripts.dempkg.repository import DempkgError, Repository
from test_dempkg_repository import _files
from test_package_import import engines, snapshot, tamper, write_example_releases
from webapi.package_export import write_package_export
from webapi.workspace_export import _json_bytes


BASE = "example.base"
LEAF = "example.leaf"
MID = "example.mid"
UNUSED = "example.unused"
VERSION = "1.0.0"


def test_schema_three_build_pin_install_verify(engines, tmp_path):
    from dem.db.models import Symbol
    from dem.services.shared_variable import mark_shared_variable
    from scripts.dempkg.verify import verify_full, verify_installed

    engine = engines()
    write_example_releases(tmp_path / "source", engine)
    with Session(engine) as session:
        for symbol in session.scalars(select(Symbol).where(Symbol.name.in_(("x", "phi")))):
            symbol.release_id = None
            session.flush()
            mark_shared_variable(session, symbol)
        for release in session.scalars(select(PackageRelease)):
            release.manifest = {**release.manifest, "schema_version": 3}
        session.commit()
    repository = Repository(tmp_path / "repo")
    result = build.build_workspace(engine, repository, freeze=True)
    assert result['lock']['runtime']['export_schema_version'] == 3
    assert verify_full(result['lock'], repository)['ok']
    assert verify_installed(engine, result['lock'])['checks']['lock_runtime']['ok']
    mismatched = json.loads(json.dumps(result['lock']))
    mismatched['runtime']['export_schema_version'] = 2
    assert not verify_installed(engine, mismatched)['checks']['lock_runtime']['ok']


@contextmanager
def _record_writes(engine):
    writes = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().split()[0].upper() in {"INSERT", "UPDATE", "DELETE"}:
            writes.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield writes
    finally:
        event.remove(engine, "before_cursor_execute", record)


def _state(engine):
    with Session(engine) as session:
        return snapshot(session)


def _published(engine):
    with Session(engine) as session:
        return session.execute(select(Package.name, PackageRelease.version, PackageRelease.published_at,
                                      PackageRelease.content_digest)
                               .join(PackageRelease).order_by(Package.name, PackageRelease.version)).all()


def _assert_build_rejected(engine, repository, reason, *, freeze=True):
    before = _state(engine)
    files = _files(repository.root)
    with pytest.raises(DempkgError, match=reason):
        build.build_workspace(engine, repository, freeze=freeze)
    assert all(published_at is None for _, _, published_at, _ in _published(engine))
    assert _state(engine) == before
    assert _files(repository.root) == files


def test_preview_build_install_and_repeat(engines, tmp_path):
    engine, legacy, destination = engines(), engines(), engines()
    sources, _, _ = write_example_releases(tmp_path / "source", engine)
    write_example_releases(tmp_path / "legacy", legacy)
    assert publish_all(legacy)["ok"]
    repository = Repository(tmp_path / "repo")
    before = _state(engine)
    with _record_writes(engine) as writes:
        preview = build.build_workspace(engine, repository, freeze=False)
    assert writes == []
    assert _state(engine) == before
    assert not repository.root.exists()
    assert preview["frozen"] is False
    assert [row["package"] for row in preview["releases"]] == [BASE, LEAF]
    assert all(row["frozen"] is False for row in preview["releases"])

    result = build.build_workspace(engine, repository, freeze=True)
    assert result["frozen"] is True
    assert result["releases"] == [{k: v for k, v in row.items() if k != "frozen"} for row in preview["releases"]]
    assert lockfile.check(result["lock"], repository) == [BASE, LEAF]
    expected_digests = [(row["package"], row["version"], row["sha256"]) for row in result["releases"]]
    for db in (engine, legacy):
        published = _published(db)
        assert all(published_at is not None for _, _, published_at, _ in published)
        assert [(name, version, digest) for name, version, _, digest in published] == expected_digests

    with Session(destination) as session:
        installed = install_lock(session, result["lock"], repository)
        assert [row.package for row in installed] == [BASE, LEAF]
        for source, row in zip(sources, installed, strict=True):
            archive, digest = repository.load(row.package, row.version)
            output = tmp_path / "installed" / source.name
            write_package_export(session, output, row.release_id)
            assert output.read_bytes() == archive.data == source.read_bytes()
            assert row.content_digest == digest == result["lock"]["packages"][row.package]["sha256"]

    frozen = _state(engine)
    files = _files(repository.root)
    with _record_writes(engine) as writes:
        assert build.build_workspace(engine, repository, freeze=True) == result
        exported = Repository(tmp_path / "exported")
        with readonly_session(engine) as session:
            assert build.export_frozen(session, exported, BASE, VERSION) == result["releases"][0]
    assert writes == []
    assert _state(engine) == frozen
    assert _files(repository.root) == files
    assert exported.load(BASE, VERSION) == repository.load(BASE, VERSION)


def test_build_rejects_conflict_before_freeze(engines, tmp_path):
    engine = engines()
    (base, _), _, _ = write_example_releases(tmp_path, engine)
    conflicting = tamper(base, tmp_path / "conflict.dempkg",
                         lambda data: data["manifest.json"].update(description="conflict"))
    repository = Repository(tmp_path / "repo")
    repository.add(conflicting)
    _assert_build_rejected(engine, repository, "already exists with a different SHA-256")


def test_conflict_guard_mutation(engines, tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "_check_release_conflict", lambda *args: None)
    with pytest.raises(pytest.fail.Exception, match="DID NOT RAISE"):
        test_build_rejects_conflict_before_freeze(engines, tmp_path)


def _leaf_release(session):
    return session.scalar(select(PackageRelease).join(Package).where(Package.name == LEAF))


@pytest.mark.parametrize("case,error,reason", [
    ("undeclared", ValueError, "undeclared release references"),
    ("unfinished", BaseCheckError, "base contains unfinished proofs"),
])
def test_build_and_existing_publisher_reject_invalid_workspace(case, error, reason, engines, tmp_path):
    current, legacy = engines(), engines()
    for label, engine in (("current", current), ("legacy", legacy)):
        write_example_releases(tmp_path / label, engine)
        with Session(engine) as session, session.begin():
            leaf = _leaf_release(session)
            if case == "undeclared":
                for model in (ReleaseDependency, ReleaseLockEntry):
                    session.execute(delete(model).where(model.release_id == leaf.id))
            else:
                theorem = session.scalar(select(Theorem).where(Theorem.release_id == leaf.id))
                proof = ProofService(session).create_proof(theorem.id)
                proof.release_id = leaf.id

    _assert_build_rejected(current, Repository(tmp_path / "repo"), reason)
    before = _state(legacy)
    with pytest.raises(error, match=reason):
        publish_all(legacy)
    assert _state(legacy) == before
    assert all(published_at is None for _, _, published_at, _ in _published(legacy))


def test_build_rejects_archive_outside_install_format(engines, tmp_path):
    engine = engines()
    write_example_releases(tmp_path, engine)
    with Session(engine) as session, session.begin():
        _leaf_release(session).dem_runtime_range = ">=0.1.0,<0.3.0"
    _assert_build_rejected(engine, Repository(tmp_path / "repo"), "manifest/runtime metadata mismatch")
    assert publish_all(engine)["ok"]


def test_preview_checks_lock_closure(engines, tmp_path, monkeypatch):
    engine = engines()
    write_example_releases(tmp_path, engine)
    with Session(engine) as session:
        leaf_id = _leaf_release(session).id

    def export_with_extra_pin(session, path, release_id):
        result = write_package_export(session, path, release_id)
        if release_id == leaf_id:
            tamper(path, path, lambda data: data["manifest.json"].update(depends={}))
        return result

    monkeypatch.setattr(build, "write_package_export", export_with_extra_pin)
    repository = Repository(tmp_path / "repo")
    for freeze in (False, True):
        _assert_build_rejected(engine, repository, "lock is not the declared dependency closure: example.leaf",
                               freeze=freeze)


def test_preview_lock_guard_mutation(engines, tmp_path, monkeypatch):
    monkeypatch.setattr(lockfile, "_check_lock", lambda *args: None)
    with pytest.raises(pytest.fail.Exception, match="DID NOT RAISE"):
        test_preview_checks_lock_closure(engines, tmp_path, monkeypatch)


def _add_second_version(engine):
    with Session(engine) as session, session.begin():
        first = session.scalar(select(PackageRelease).join(Package).where(Package.name == BASE))
        session.add(PackageRelease(package_id=first.package_id, version="0.9.0",
                                   dem_runtime_range=first.dem_runtime_range, manifest={}))


def test_build_rejects_multiple_versions_and_export_accepts_them(engines, tmp_path):
    engine = engines()
    write_example_releases(tmp_path, engine)
    _add_second_version(engine)
    repository = Repository(tmp_path / "repo")
    for freeze in (False, True):
        _assert_build_rejected(engine, repository, r"^multiple versions for example\.base: 0\.9\.0, 1\.0\.0$",
                               freeze=freeze)
    assert publish_all(engine)["ok"]
    with readonly_session(engine) as session:
        result = build.export_workspace(session, repository)
    assert [(row["package"], row["version"]) for row in result] == [(BASE, "0.9.0"), (BASE, VERSION), (LEAF, VERSION)]
    assert [(name, version, digest) for name, version, _, digest in _published(engine)] == [
        (row["package"], row["version"], repository.load(row["package"], row["version"])[1]) for row in result
    ]


def test_one_version_guard_mutation(engines, tmp_path, monkeypatch):
    monkeypatch.setattr(build, "_check_one_version", lambda *args: None)
    with pytest.raises(pytest.fail.Exception, match="DID NOT RAISE"):
        test_build_rejects_multiple_versions_and_export_accepts_them(engines, tmp_path)


def test_export_rejects_unfrozen_and_unknown_release(engines, tmp_path):
    engine = engines()
    write_example_releases(tmp_path, engine)
    repository = Repository(tmp_path / "repo")
    before = _state(engine)
    with readonly_session(engine) as session:
        with pytest.raises(DempkgError, match="release not found: example.base@2.0.0"):
            build.export_frozen(session, repository, BASE, "2.0.0")
        with pytest.raises(DempkgError, match="release is not frozen: example.base@1.0.0"):
            build.export_frozen(session, repository, BASE, VERSION)
    assert _state(engine) == before
    assert not repository.root.exists()


def test_frozen_guard_mutation(engines, tmp_path, monkeypatch):
    monkeypatch.setattr(build, "_check_release_frozen", lambda *args: None)
    with pytest.raises(pytest.fail.Exception, match="DID NOT RAISE"):
        test_export_rejects_unfrozen_and_unknown_release(engines, tmp_path)


def _change_next_export(monkeypatch):
    def export(session, path, release_id):
        result = write_package_export(session, path, release_id)
        tamper(path, path, lambda data: data["manifest.json"].update(description="changed export"))
        monkeypatch.setattr(build, "write_package_export", write_package_export)
        return result

    monkeypatch.setattr(build, "write_package_export", export)


def test_export_checks_frozen_digest(engines, tmp_path, monkeypatch):
    engine = engines()
    write_example_releases(tmp_path, engine)
    publish_all(engine)
    before = _state(engine)
    repository = Repository(tmp_path / "repo")
    _change_next_export(monkeypatch)
    with readonly_session(engine) as session:
        with pytest.raises(DempkgError, match="frozen release digest mismatch: example.base@1.0.0"):
            build.export_frozen(session, repository, BASE, VERSION)
    assert _state(engine) == before
    assert not repository.root.exists()


def test_frozen_digest_guard_mutation(engines, tmp_path, monkeypatch):
    monkeypatch.setattr(build, "_check_frozen_digest", lambda *args: None)
    with pytest.raises(pytest.fail.Exception, match="DID NOT RAISE"):
        test_export_checks_frozen_digest(engines, tmp_path, monkeypatch)


def test_build_checks_export_bytes_after_freeze(engines, tmp_path, monkeypatch):
    engine = engines()
    write_example_releases(tmp_path, engine)
    repository = Repository(tmp_path / "repo")
    _change_next_export(monkeypatch)
    with pytest.raises(DempkgError, match=r"release export changed after freeze: example\.base@1\.0\.0 .*database has already been frozen"):
        build.build_workspace(engine, repository, freeze=True)
    assert all(published_at is not None for _, _, published_at, _ in _published(engine))
    assert not repository.root.exists()


def test_build_bytes_guard_mutation(engines, tmp_path, monkeypatch):
    monkeypatch.setattr(build, "_check_build_bytes", lambda *args: None)
    with pytest.raises(pytest.fail.Exception, match="DID NOT RAISE"):
        test_build_checks_export_bytes_after_freeze(engines, tmp_path, monkeypatch)


def test_empty_workspace(engines, tmp_path):
    engine = engines()
    repository = Repository(tmp_path / "repo")
    assert build.build_workspace(engine, repository, freeze=False) == {
        "frozen": False, "releases": [], "warnings": [],
    }
    result = build.build_workspace(engine, repository, freeze=True)
    assert result["releases"] == []
    assert lockfile.check(result["lock"], repository) == []
    assert not repository.root.exists()


def test_build_and_export_cli(seed_snapshot_factory, tmp_path, capsys):
    with seed_snapshot_factory.empty_database_url() as url:
        engine = make_engine(url)
        try:
            Base.metadata.create_all(engine)
            write_example_releases(tmp_path / "source", engine)
        finally:
            engine.dispose()

        def cli(command, repo, *extra, code=0, database_url=url):
            assert main([command, "--database-url", database_url, "--repo", str(repo), *map(str, extra)]) == code
            payload = json.loads(capsys.readouterr().out)
            assert payload["ok"] is (code == 0)
            return payload

        root = tmp_path / "repo"
        lock_path = tmp_path / "lock.json"
        assert cli("build", root)["frozen"] is False
        assert cli("build", root, "--lock-output", lock_path, code=1)["error"] == "--lock-output requires --freeze"
        assert cli("export", root, "--package", BASE, code=1)["error"] == "--package and --version must be specified together"
        assert cli("export", root, code=1)["error"] == f"release is not frozen: {BASE}@{VERSION}"
        missing = tmp_path / "missing.db"
        assert cli("build", root, code=1, database_url=f"sqlite:///{missing.as_posix()}")["error"] == (
            "Only PostgreSQL databases are supported"
        )
        assert not missing.exists()
        assert not root.exists()
        assert not lock_path.exists()

        result = cli("build", root, "--freeze", "--lock-output", lock_path)
        assert result["frozen"] is True
        assert lock_path.read_bytes() == _json_bytes(result["lock"])
        assert cli("export", tmp_path / "all")["releases"] == result["releases"]
        assert cli("export", tmp_path / "single", "--package", LEAF, "--version", VERSION)["releases"] == result["releases"][1:]


def _add_warning_dependencies(engine, case):
    if case == "fixture":
        return
    with Session(engine) as session, session.begin():
        base = session.scalar(select(PackageRelease).join(Package).where(Package.name == BASE))
        leaf = _leaf_release(session)
        package = Package(name=UNUSED if case == "unused" else MID, owner="example", visibility="private")
        session.add(package)
        session.flush()
        release = PackageRelease(package_id=package.id, version=VERSION,
                                 dem_runtime_range=base.dem_runtime_range, manifest={})
        session.add(release)
        session.flush()

        def add_dependency(source, target):
            session.add(ReleaseDependency(release_id=source.id, depends_package_id=target.package_id,
                                          range="=" + target.version))
            session.add(ReleaseLockEntry(release_id=source.id, locked_release_id=target.id))

        add_dependency(leaf, release)
        if case != "unused":
            add_dependency(release, base)
        if case == "through":
            session.delete(session.get(ReleaseDependency, (leaf.id, base.package_id)))


def _warning(package, dependency, *reached):
    return {"kind": "dependency_not_referenced", "package": package, "version": VERSION,
            "dependency": dependency, "reached_only_through": list(reached)}


_WARNING_CASES = {
    "fixture": [],
    "unused": [_warning(LEAF, UNUSED)],
    "through": [_warning(LEAF, MID, BASE), _warning(MID, BASE)],
    "also_direct": [_warning(LEAF, MID), _warning(MID, BASE)],
}


@pytest.mark.parametrize("case", _WARNING_CASES)
def test_dependency_warnings(case, engines, tmp_path):
    engine = engines()
    write_example_releases(tmp_path, engine)
    _add_warning_dependencies(engine, case)
    repository = Repository(tmp_path / "repo")
    before = _state(engine)
    with _record_writes(engine) as writes:
        preview = build.build_workspace(engine, repository, freeze=False)
    assert writes == []
    assert _state(engine) == before
    assert not repository.root.exists()
    assert preview["warnings"] == _WARNING_CASES[case], "dependency warnings"
    result = build.build_workspace(engine, repository, freeze=True)
    assert result["warnings"] == preview["warnings"]


@pytest.mark.parametrize("guard,case", [
    ("_unreferenced_dependencies", "unused"),
    ("_reached_only_through", "through"),
])
def test_dependency_warning_mutations(guard, case, engines, tmp_path, monkeypatch):
    monkeypatch.setattr(dependencies, guard, lambda *args: set())
    with pytest.raises(AssertionError, match="dependency warnings"):
        test_dependency_warnings(case, engines, tmp_path)


def test_dependency_warnings_do_not_change_build(engines, tmp_path, monkeypatch):
    normal, without_warnings = engines(), engines()
    for engine, label in ((normal, "normal"), (without_warnings, "without")):
        write_example_releases(tmp_path / label, engine)
        _add_warning_dependencies(engine, "through")
    normal_repo = Repository(tmp_path / "normal-repo")
    other_repo = Repository(tmp_path / "other-repo")
    result = build.build_workspace(normal, normal_repo, freeze=True)
    monkeypatch.setattr(build, "dependency_warnings", lambda *args: [])
    other = build.build_workspace(without_warnings, other_repo, freeze=True)
    assert result["warnings"] == _WARNING_CASES["through"]
    assert {**result, "warnings": []} == other
    assert _files(normal_repo.root) == _files(other_repo.root)


@pytest.mark.parametrize("case", ["undeclared", "unfinished", "conflict", "multiple_versions", "closure", "post_freeze_bytes"])
def test_rejected_builds_skip_dependency_warnings(case, engines, tmp_path, monkeypatch):
    def unexpected_warning(*args):
        pytest.fail("computed warnings for a rejected build")

    monkeypatch.setattr(build, "dependency_warnings", unexpected_warning)
    if case == "undeclared":
        test_build_and_existing_publisher_reject_invalid_workspace(
            case, ValueError, "undeclared release references", engines, tmp_path,
        )
    elif case == "unfinished":
        test_build_and_existing_publisher_reject_invalid_workspace(
            case, BaseCheckError, "base contains unfinished proofs", engines, tmp_path,
        )
    elif case == "conflict":
        test_build_rejects_conflict_before_freeze(engines, tmp_path)
    elif case == "multiple_versions":
        test_build_rejects_multiple_versions_and_export_accepts_them(engines, tmp_path)
    elif case == "closure":
        test_preview_checks_lock_closure(engines, tmp_path, monkeypatch)
    else:
        test_build_checks_export_bytes_after_freeze(engines, tmp_path, monkeypatch)


def test_dependency_warnings_use_shared_reference_joins(engines, tmp_path, monkeypatch):
    engine = engines()
    write_example_releases(tmp_path, engine)
    monkeypatch.setattr(dependencies, "_dependency_references", lambda: ())
    repository = Repository(tmp_path / "repo")
    preview = build.build_workspace(engine, repository, freeze=False)
    assert preview["warnings"] == [_warning(LEAF, BASE)]


def test_build_cli_reports_warning_and_succeeds(seed_snapshot_factory, tmp_path, capsys):
    with seed_snapshot_factory.empty_database_url() as url:
        engine = make_engine(url)
        try:
            Base.metadata.create_all(engine)
            write_example_releases(tmp_path / "source", engine)
            _add_warning_dependencies(engine, "unused")
        finally:
            engine.dispose()

        repository = tmp_path / "repo"
        assert main(["build", "--database-url", url, "--repo", str(repository)]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["ok"] is True
        assert payload["frozen"] is False
        assert payload["warnings"] == [_warning(LEAF, UNUSED)]
        assert not repository.exists()
