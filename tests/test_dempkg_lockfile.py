"""Digest pins and compatibility with exact v1 reconstruction."""

import hashlib
import json

import pytest
from sqlalchemy.orm import Session

from scripts.dempkg import lockfile, repository as storage
from scripts.dempkg.repository import DempkgError, Repository
from scripts.package_import import reconstruct_lock
from test_dempkg_repository import releases
from test_package_import import engines, tamper


BASE = "example.base"
LEAF = "example.leaf"


def _v1(*names):
    return {"schema_version": 1, "packages": {name: "1.0.0" for name in names}}


def test_pin_check_and_reconstruct(releases, tmp_path, engines):
    paths, _, _ = releases
    root = tmp_path / "repo"
    repository = Repository(root)
    for path in paths:
        repository.add(path)
    v1 = _v1(LEAF, BASE)
    lock = lockfile.pin(v1, repository)
    assert lockfile.check(lock, repository) == [BASE, LEAF]
    assert lockfile.to_v1(lock) == v1

    flat = tmp_path / "flat"
    flat.mkdir()
    for path in (root / "archives").rglob("*.dempkg"):
        (flat / path.name).write_bytes(path.read_bytes())
    with Session(engines()) as session:
        results = reconstruct_lock(session, lockfile.to_v1(lock), flat)
    assert [result.package for result in results] == [BASE, LEAF]
    assert [result.content_digest for result in results] == [
        lock["packages"][name]["sha256"] for name in (BASE, LEAF)]


def test_check_accepts_multiple_roots(releases, tmp_path):
    paths, _, _ = releases

    def detach(data):
        data["manifest.json"]["depends"].clear()
        data["dem.lock"]["packages"].clear()

    # This case exercises archive graph ordering only.
    independent = tamper(paths[1], tmp_path / "independent.dempkg", detach)
    repository = Repository(tmp_path / "repo")
    for path in (independent, paths[0]):
        repository.add(path)
    lock = lockfile.pin(_v1(LEAF, BASE), repository)
    assert lockfile.check(lock, repository) == [BASE, LEAF]


def test_empty_lock(tmp_path):
    repository = Repository(tmp_path / "repo")
    lock = lockfile.pin(_v1(), repository)
    assert lockfile.to_v1(lock) == _v1()
    assert lockfile.check(lock, repository) == []


_RUNTIME = {"dem_runtime": "demo", "export_schema_version": 2}
_PIN = {"version": "1.0.0", "sha256": "a" * 64}
_SHAPE = {
    "v1": (_v1(BASE), "_check_lock_shape", "invalid v2 lock shape"),
    "extra_key": ({"unexpected": 1}, "_check_lock_shape", "invalid v2 lock shape"),
    "missing_runtime": ({}, "_check_lock_shape", "invalid v2 lock shape"),
    "bool_schema": ({"schema_version": True}, "_check_schema_version", "unsupported lock schema version"),
    "float_schema": ({"schema_version": 2.0}, "_check_schema_version", "unsupported lock schema version"),
    "runtime_fields": ({"runtime": {"dem_runtime": "demo"}}, "_check_runtime_shape", "invalid lock runtime shape"),
    "runtime_extra": ({"runtime": {**_RUNTIME, "extra": 1}}, "_check_runtime_shape", "invalid lock runtime shape"),
    "runtime_type": ({"runtime": {**_RUNTIME, "export_schema_version": True}},
                     "_check_runtime_shape", "invalid lock runtime types"),
    "packages_type": ({"packages": []}, "_check_packages", "invalid lock packages"),
    "name": ({"packages": {"../example.base": _PIN}}, "_check_package_pin", "invalid package name"),
    "pin_key": ({"packages": {BASE: {**_PIN, "extra": True}}}, "_check_package_pin", "invalid package pin shape"),
    "version": ({"packages": {BASE: {**_PIN, "version": "^1.0.0"}}},
                "_check_package_pin", "lock must contain exact versions"),
    "digest_length": ({"packages": {BASE: {**_PIN, "sha256": "a" * 63}}},
                      "_check_package_pin", "invalid lock SHA-256"),
    "digest_uppercase": ({"packages": {BASE: {**_PIN, "sha256": "A" * 64}}},
                         "_check_package_pin", "invalid lock SHA-256"),
}


@pytest.mark.parametrize("case", _SHAPE)
def test_lock_shape_rejection(case):
    update, _, reason = _SHAPE[case]
    value = {"schema_version": 2, "runtime": _RUNTIME, "packages": {BASE: _PIN}}
    if case == "v1":
        value = update
    elif case == "missing_runtime":
        del value["runtime"]
    else:
        value.update(update)
    with pytest.raises(DempkgError, match=reason):
        lockfile.read_lock_v2(value)


@pytest.mark.parametrize("case", _SHAPE)
def test_lock_shape_guard_mutation(case, monkeypatch):
    monkeypatch.setattr(lockfile, _SHAPE[case][1], lambda *args: None)
    with pytest.raises(pytest.fail.Exception, match="DID NOT RAISE"):
        test_lock_shape_rejection(case)


_REJECTIONS = {
    "missing_index": (lockfile, "_check_archives_present", "archive missing from index"),
    "missing_file": (lockfile, "_check_archives_present", "archive file missing"),
    "digest": (lockfile, "_check_lock_digest", "archive SHA-256 does not match lock"),
    "identity": (storage, "_check_archive_path", "archive path/manifest mismatch"),
    "runtime": (lockfile, "_check_runtime", "lock runtime mismatch"),
    "export_schema": (lockfile, "_check_runtime", "lock runtime mismatch"),
    "open_lock": (lockfile, "_check_dependency_pins", "lock is missing dependency"),
    "dependency_version": (lockfile, "_check_dependency_pins", "lock dependency version mismatch"),
    "closure": (lockfile, "_check_lock_closure", "lock is not the declared dependency closure: example.leaf"),
    "cycle": (lockfile, "_check_acyclic", "cyclic lock"),
}


def _depends_on(data, name, version):
    data["manifest.json"]["depends"][name] = "=" + version
    data["dem.lock"]["packages"][name] = version


@pytest.mark.parametrize("case", _REJECTIONS)
def test_lock_rejection(case, releases, tmp_path):
    (base, leaf), _, _ = releases
    if case == "dependency_version":
        leaf = tamper(leaf, tmp_path / "bad-leaf.dempkg", lambda data: _depends_on(data, BASE, "2.0.0"))
    elif case == "closure":
        leaf = tamper(leaf, tmp_path / "bad-leaf.dempkg", lambda data: data["manifest.json"].update(depends={}))
    elif case == "cycle":
        base = tamper(base, tmp_path / "bad-base.dempkg", lambda data: _depends_on(data, LEAF, "1.0.0"))

    root = tmp_path / "repo"
    repository = Repository(root)
    for source in (base, leaf):
        repository.add(source)
    lock = lockfile.pin(_v1(BASE, LEAF), repository)
    base_path, = (root / "archives" / BASE).rglob("*.dempkg")
    if case == "missing_index":
        (root / "index.json").unlink()
    elif case == "missing_file":
        base_path.unlink()
    elif case == "digest":
        digest = lock["packages"][BASE]["sha256"]
        lock["packages"][BASE]["sha256"] = ("0" if digest[0] != "0" else "1") + digest[1:]
    elif case == "identity":
        wrong = tamper(base, tmp_path / "other-version.dempkg",
                       lambda data: data["manifest.json"].update(version="2.0.0"))
        raw = wrong.read_bytes()
        base_path.write_bytes(raw)
        digest = hashlib.sha256(raw).hexdigest()
        lock["packages"][BASE]["sha256"] = digest
        index = repository.list()
        index[BASE]["1.0.0"]["sha256"] = digest
        (root / "index.json").write_text(json.dumps(index), encoding="utf-8")
    elif case == "runtime":
        lock["runtime"]["dem_runtime"] = "different"
    elif case == "export_schema":
        lock["runtime"]["export_schema_version"] += 1
    elif case == "open_lock":
        del lock["packages"][BASE]

    with pytest.raises(DempkgError, match=_REJECTIONS[case][2]):
        lockfile.check(lock, repository)


@pytest.mark.parametrize("case", _REJECTIONS)
def test_lock_guard_mutation(case, releases, tmp_path, monkeypatch):
    module, guard, _ = _REJECTIONS[case]
    monkeypatch.setattr(module, guard, lambda *args: None)
    with pytest.raises(pytest.fail.Exception, match="DID NOT RAISE"):
        test_lock_rejection(case, releases, tmp_path)
