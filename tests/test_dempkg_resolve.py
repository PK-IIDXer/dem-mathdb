"""Exact pin collection and the boundary between lock checking and install."""

import json

import pytest
from sqlalchemy.orm import Session

from scripts.dempkg import lockfile, resolve as resolver
from scripts.dempkg.__main__ import main
from scripts.dempkg.install import install_lock
from scripts.dempkg.repository import DempkgError, Repository
from test_dempkg_repository import _files, releases
from test_package_import import engines, snapshot, tamper
from webapi.workspace_export import _json_bytes


BASE = "example.base"
LEAF = "example.leaf"
TOP = "example.top"
VERSION = "1.0.0"
BASE_ROOT = f"{BASE}@{VERSION}"
LEAF_ROOT = f"{LEAF}@{VERSION}"


def _repository(tmp_path, sources):
    repository = Repository(tmp_path / "repo")
    for path in sources:
        repository.add(path)
    return repository


def _pin(repository, *names):
    return lockfile.pin({"schema_version": 1, "packages": dict.fromkeys(names, VERSION)}, repository)


@pytest.mark.parametrize("roots,expected", [
    ([LEAF_ROOT], [BASE, LEAF]),
    ([BASE_ROOT], [BASE]),
    ([LEAF], [BASE, LEAF]),
    ([], []),
])
def test_resolve_matches_pin(roots, expected, releases, tmp_path):
    repository = _repository(tmp_path, releases[0] if roots else ())
    lock, order = resolver.resolve(roots, repository)
    assert lock == _pin(repository, *expected)
    assert order == lockfile.check(lock, repository) == expected


def test_resolve_is_stable_across_root_order_and_duplicates(releases, tmp_path):
    repository = _repository(tmp_path, releases[0])
    first, first_order = resolver.resolve([LEAF_ROOT, BASE_ROOT], repository)
    second, second_order = resolver.resolve([BASE_ROOT, LEAF_ROOT, LEAF, BASE_ROOT], repository)
    assert _json_bytes(first) == _json_bytes(second)
    assert first_order == second_order == [BASE, LEAF]


def test_resolve_independent_roots(releases, tmp_path):
    (base, leaf), _, _ = releases

    def detach(data):
        data["manifest.json"]["depends"].clear()
        data["dem.lock"]["packages"].clear()

    independent = tamper(leaf, tmp_path / "independent.dempkg", detach)
    repository = _repository(tmp_path, (base, independent))
    lock, order = resolver.resolve([LEAF_ROOT, BASE_ROOT], repository)
    assert lock == _pin(repository, BASE, LEAF)
    assert order == lockfile.check(lock, repository) == [BASE, LEAF]


def test_resolve_three_levels(releases, tmp_path):
    (base, leaf), _, _ = releases

    def add_top(data):
        data["manifest.json"].update(package=TOP, depends={LEAF: "=" + VERSION})
        data["dem.lock"]["packages"][LEAF] = VERSION

    top = tamper(leaf, tmp_path / "top.dempkg", add_top)
    repository = _repository(tmp_path, (base, leaf, top))
    lock, order = resolver.resolve([f"{TOP}@{VERSION}"], repository)
    assert lock == _pin(repository, BASE, LEAF, TOP)
    assert order == lockfile.check(lock, repository) == [BASE, LEAF, TOP]


def test_resolve_reads_once_and_ignores_index_metadata(releases, tmp_path, monkeypatch):
    repository = _repository(tmp_path, releases[0])
    expected = resolver.resolve([LEAF_ROOT], repository)
    index = repository.list()
    index[LEAF][VERSION].update(depends={}, dem_runtime="untrusted index value")
    (repository.root / "index.json").write_bytes(_json_bytes(index))
    before = _files(repository.root)
    load = repository.load
    calls = []

    def record_load(name, version):
        calls.append((name, version))
        return load(name, version)

    monkeypatch.setattr(repository, "load", record_load)
    assert resolver.resolve([LEAF_ROOT], repository) == expected
    assert calls == [(LEAF, VERSION), (BASE, VERSION)]
    assert _files(repository.root) == before


_INVALID_ROOTS = ["example.base@^1.0.0", "example.base@=1.0.0", "example.base@1.0", "", "Example.base"]


def _assert_rejection(repository, roots, reason):
    before = _files(repository.root)
    with pytest.raises(DempkgError) as rejected:
        resolver.resolve(roots, repository)
    assert _files(repository.root) == before
    if str(rejected.value) != reason:
        raise AssertionError(str(rejected.value)) from rejected.value


@pytest.mark.parametrize("root", _INVALID_ROOTS)
def test_invalid_root(root, releases, tmp_path):
    repository = _repository(tmp_path, releases[0])
    _assert_rejection(repository, [root], f"invalid package requirement: {root!r}")


def test_root_syntax_guard_mutation(releases, tmp_path, monkeypatch):
    monkeypatch.setattr(resolver, "_check_root_syntax", lambda *args: None)
    with pytest.raises(AssertionError, match="^invalid release name or version$"):
        test_invalid_root(_INVALID_ROOTS[0], releases, tmp_path)


_REJECTIONS = {
    "missing_package": (["example.missing"], "package not found in repository: example.missing"),
    "missing_version": ([f"{BASE}@3.0.0"], f"archive not found: {BASE}@3.0.0 (required by root requirement)"),
    "ambiguity": ([BASE], f"ambiguous version for {BASE}: 1.0.0, 2.0.0"),
    "root_versions": ([f"{BASE}@2.0.0", BASE_ROOT],
                      f"version conflict for {BASE}: 1.0.0 required by root requirement, "
                      "2.0.0 required by root requirement"),
    "root_pin": ([f"{BASE}@2.0.0", LEAF_ROOT],
                 f"version conflict for {BASE}: 2.0.0 required by root requirement, 1.0.0 required by {LEAF_ROOT}"),
    "missing_dependency": ([LEAF_ROOT], f"archive not found: {BASE_ROOT} (required by {LEAF_ROOT})"),
    "closure": ([LEAF_ROOT], f"lock is not the declared dependency closure: {LEAF}"),
    "cycle": ([LEAF_ROOT], "cyclic lock"),
    "changed_bytes": ([LEAF_ROOT], f"archive SHA-256 does not match index: {LEAF}-{VERSION}.dempkg"),
}


@pytest.mark.parametrize("case", _REJECTIONS)
def test_resolve_rejection(case, releases, tmp_path):
    (base, leaf), _, _ = releases
    if case == "closure":
        leaf = tamper(leaf, tmp_path / "unclosed.dempkg", lambda data: data["manifest.json"].update(depends={}))
    elif case == "cycle":
        def close_cycle(data):
            data["manifest.json"]["depends"][LEAF] = "=" + VERSION
            data["dem.lock"]["packages"][LEAF] = VERSION

        base = tamper(base, tmp_path / "cycle.dempkg", close_cycle)
    sources = [leaf] if case == "missing_dependency" else [base, leaf]
    if case in {"ambiguity", "root_versions", "root_pin"}:
        sources.append(tamper(base, tmp_path / "second-version.dempkg",
                              lambda data: data["manifest.json"].update(version="2.0.0")))
    repository = _repository(tmp_path, sources)
    if case == "changed_bytes":
        stored, = (repository.root / "archives" / LEAF).rglob("*.dempkg")
        tamper(stored, stored, lambda data: data["manifest.json"].update(description="changed"))

    roots, reason = _REJECTIONS[case]
    _assert_rejection(repository, roots, reason)


@pytest.mark.parametrize("guard,case,error,reason", [
    ("_check_implicit_versions", "missing_package", IndexError, "list index out of range"),
    ("_check_implicit_versions", "ambiguity", pytest.fail.Exception, "DID NOT RAISE"),
    ("_check_version_conflict", "root_versions", pytest.fail.Exception, "DID NOT RAISE"),
    ("_check_version_conflict", "root_pin", AssertionError,
     r"^lock dependency version mismatch: example\.leaf requires example\.base 1\.0\.0$"),
])
def test_resolve_guard_mutation(guard, case, error, reason, releases, tmp_path, monkeypatch):
    monkeypatch.setattr(resolver, guard, lambda *args: None)
    with pytest.raises(error, match=reason):
        test_resolve_rejection(case, releases, tmp_path)


def test_missing_archive_diagnostic_mutation(releases, tmp_path, monkeypatch):
    monkeypatch.setattr(resolver, "_load_required_archive", lambda repo, name, version, who: repo.load(name, version))
    with pytest.raises(AssertionError, match=r"^archive missing from index: example\.base-1\.0\.0\.dempkg$"):
        test_resolve_rejection("missing_dependency", releases, tmp_path)


def test_resolve_and_install(releases, engines, tmp_path):
    repository = _repository(tmp_path, releases[0])
    lock, order = resolver.resolve([LEAF_ROOT], repository)
    with Session(engines()) as session:
        results = install_lock(session, lock, repository)
        assert [row.package for row in results] == order == [BASE, LEAF]
        assert [row.content_digest for row in results] == [lock["packages"][name]["sha256"] for name in order]


def test_resolve_lock_still_requires_install_proof_validation(releases, engines, tmp_path):
    (base, leaf), _, _ = releases
    bad_leaf = tamper(leaf, tmp_path / "bad-status.dempkg",
                      lambda data: data["theorems.jsonl"][0].update(status="conjecture"))
    repository = _repository(tmp_path, (base, bad_leaf))
    lock, order = resolver.resolve([LEAF_ROOT], repository)
    assert order == lockfile.check(lock, repository) == [BASE, LEAF]
    with Session(engines()) as session:
        with pytest.raises(DempkgError, match="^theorem status mismatch after L2$"):
            install_lock(session, lock, repository)
        assert all(not rows for rows in snapshot(session).values())


def test_lock_resolve_cli(releases, tmp_path, capsys):
    repository = _repository(tmp_path, releases[0])
    before = _files(repository.root)
    args = ["lock", "resolve", "--repo", str(repository.root), "--output"]
    output = tmp_path / "lock.json"
    assert main([*args, str(output), LEAF_ROOT]) == 0
    lock, order = resolver.resolve([LEAF_ROOT], repository)
    assert json.loads(capsys.readouterr().out) == {"ok": True, "lock": lock, "order": order}
    assert output.read_bytes() == _json_bytes(lock)

    missing_output = tmp_path / "missing.json"
    roots, reason = _REJECTIONS["missing_version"]
    assert main([*args, str(missing_output), *roots]) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False, "error": reason}
    assert not missing_output.exists()
    assert _files(repository.root) == before
