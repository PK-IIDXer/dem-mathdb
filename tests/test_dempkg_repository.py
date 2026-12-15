"""Local storage, rejection reasons and guard mutations."""

import hashlib
import json
import subprocess
import sys

import pytest

from dem.db.engine import make_engine
from dem.db.models import Base
from scripts import package_import
from scripts.dempkg import repository as storage
from scripts.dempkg.__main__ import main
from scripts.dempkg.repository import DempkgError, Repository
from test_package_import import tamper, write_example_releases


@pytest.fixture(scope="module")
def releases(tmp_path_factory, seed_snapshot_factory):
    with seed_snapshot_factory.empty_database_url() as url:
        engine = make_engine(url)
        try:
            Base.metadata.create_all(engine)
            return write_example_releases(tmp_path_factory.mktemp("dempkg-releases"), engine)
        finally:
            engine.dispose()


def _files(root):
    return {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}


def test_add_load_and_rebuild(releases, tmp_path):
    paths, _, _ = releases
    root = tmp_path / "repo"
    repository = Repository(root)
    for source, name in zip(paths, ("example.base", "example.leaf"), strict=True):
        entry = repository.add(source)
        archive, digest = repository.load(name, "1.0.0")
        assert archive.data == source.read_bytes()
        assert entry == {"sha256": digest, "depends": archive.manifest["depends"],
                         "dem_runtime": archive.manifest["dem_runtime"]}
        assert digest == hashlib.sha256(archive.data).hexdigest()
        assert repository.list()[name]["1.0.0"] == entry
        assert (root / "archives" / name / "1.0.0" / f"{name}-1.0.0.dempkg").read_bytes() == archive.data
    before = _files(root)
    index = root / "index.json"
    index_bytes = index.read_bytes()
    for source in paths:
        repository.add(source)
    assert _files(root) == before
    index.unlink()
    assert repository.rebuild_index() == json.loads(index_bytes)
    assert _files(root) == before


def test_add_uses_the_validated_bytes_once(releases, tmp_path, monkeypatch):
    paths, _, _ = releases
    source = tmp_path / paths[0].name
    original = paths[0].read_bytes()
    source.write_bytes(original)
    reads = []

    def read_and_replace(path):
        reads.append(path)
        archive = package_import.read_release(path)
        source.write_bytes(b"replaced after reading")
        return archive

    monkeypatch.setattr(storage, "read_release", read_and_replace)
    root = tmp_path / "repo"
    entry = Repository(root).add(source)
    stored, = (root / "archives").rglob("*.dempkg")
    assert reads == [source]
    assert stored.read_bytes() == original
    assert entry["sha256"] == hashlib.sha256(original).hexdigest()


_REJECTIONS = {
    "conflict": (storage, "_check_release_conflict", "already exists with a different SHA-256"),
    "unindexed_conflict": (storage, "_check_release_conflict", "already exists with a different SHA-256"),
    "manifest_lock": (package_import, "_check_manifest_pins", "manifest/lock disagreement"),
    "runtime_catalog": (storage, "_check_runtime_catalog", "runtime catalog mismatch: inference_rules.jsonl"),
    "stored_digest": (storage, "_check_index_digest", "archive SHA-256 does not match index"),
    "wrong_path": (storage, "_check_archive_path", "archive path/manifest mismatch"),
}


@pytest.mark.parametrize("case", _REJECTIONS)
def test_repository_rejection(case, releases, tmp_path):
    paths, _, _ = releases
    root = tmp_path / "repo"
    repository = Repository(root)
    repository.add(paths[0])
    source = tmp_path / "changed.dempkg"
    if case in {"conflict", "unindexed_conflict", "stored_digest"}:
        tamper(paths[0], source, lambda data: data["manifest.json"].update(description="different"))
        if case == "unindexed_conflict":
            (root / "index.json").unlink()
        if case == "stored_digest":
            stored, = (root / "archives").rglob("*.dempkg")
            stored.write_bytes(source.read_bytes())
    elif case == "manifest_lock":
        tamper(paths[1], source, lambda data: data["manifest.json"]["depends"].update({"example.base": "=2.0.0"}))
    elif case == "runtime_catalog":
        tamper(paths[1], source, lambda data: data["inference_rules.jsonl"][0].update(remarks="changed"))
    elif case == "wrong_path":
        (root / "archives" / "wrong.dempkg").write_bytes(paths[1].read_bytes())

    before = _files(root)
    with pytest.raises(DempkgError, match=_REJECTIONS[case][2]):
        if case == "stored_digest":
            repository.load("example.base", "1.0.0")
        elif case == "wrong_path":
            repository.rebuild_index()
        else:
            repository.add(source)
    assert _files(root) == before


@pytest.mark.parametrize("case", _REJECTIONS)
def test_repository_guard_mutation(case, releases, tmp_path, monkeypatch):
    module, guard, _ = _REJECTIONS[case]
    monkeypatch.setattr(module, guard, lambda *args: None)
    with pytest.raises(pytest.fail.Exception, match="DID NOT RAISE"):
        test_repository_rejection(case, releases, tmp_path)


_INVALID_IDENTITIES = [
    ("../x", "1.0.0"),
    ("example.base", "../1.0.0"),
    ("Example.base", "1.0.0"),
    ("example.base", "1.0"),
    ("example.base\n", "1.0.0"),
    (None, "1.0.0"),
]


def _assert_invalid_identity(repository, name, version):
    with pytest.raises(DempkgError, match="^invalid release name or version$"):
        repository.load(name, version)


@pytest.mark.parametrize("name,version", _INVALID_IDENTITIES)
def test_load_rejects_invalid_identity(name, version, tmp_path, monkeypatch):
    repository = Repository(tmp_path / "repo")

    def unexpected_access(*args):
        pytest.fail("invalid identity reached repository lookup")

    monkeypatch.setattr(repository, "list", unexpected_access)
    monkeypatch.setattr(repository, "_archive_path", unexpected_access)
    _assert_invalid_identity(repository, name, version)


@pytest.mark.parametrize("name,version", _INVALID_IDENTITIES)
def test_load_identity_guard_mutation(name, version, releases, tmp_path, monkeypatch):
    repository = Repository(tmp_path / "repo")
    entry = repository.add(releases[0][0])
    path = repository._archive_path("example.base", "1.0.0")
    # Hold storage constant so the identity guard is the only possible rejection.
    monkeypatch.setattr(repository, "_archive_path", lambda *args: path)
    monkeypatch.setattr(repository, "list", lambda: {name: {version: entry}})
    monkeypatch.setattr(storage, "_check_release_identity", lambda *args: None)
    with pytest.raises(pytest.fail.Exception, match="DID NOT RAISE"):
        _assert_invalid_identity(repository, name, version)


def test_cli(releases, tmp_path, capsys):
    paths, _, _ = releases
    root = tmp_path / "repo"
    v1 = tmp_path / "dem.lock"
    v2 = tmp_path / "dem.lock.json"
    v1.write_text(json.dumps({"schema_version": 1, "packages": {
        "example.base": "1.0.0", "example.leaf": "1.0.0"}}), encoding="utf-8")

    def cli(*args, code=0):
        assert main([str(arg) for arg in args]) == code
        captured = capsys.readouterr()
        assert not captured.err
        payload = json.loads(captured.out)
        assert payload["ok"] is (code == 0)
        return payload

    result = subprocess.run([sys.executable, "-m", "scripts.dempkg", "inspect", paths[1]],
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert not result.stderr
    inspected = json.loads(result.stdout)
    assert inspected["ok"] is True
    assert inspected["package"] == "example.leaf"
    assert inspected["version"] == "1.0.0"
    assert inspected["depends"] == {"example.base": "=1.0.0"}
    assert inspected["sha256"] == hashlib.sha256(paths[1].read_bytes()).hexdigest()
    assert inspected["row_counts"]["theorems.jsonl"] == 1
    assert cli("repo", "add", paths[0], "--repo", root)["depends"] == {}
    assert cli("repo", "add", paths[1], "--repo", root)["sha256"] == inspected["sha256"]
    index = cli("repo", "list", "--repo", root)["packages"]
    assert set(index) == {"example.base", "example.leaf"}
    (root / "index.json").unlink()
    assert cli("repo", "reindex", "--repo", root)["packages"] == index
    pinned = cli("lock", "pin", v1, "--repo", root, "--output", v2)["lock"]
    assert json.loads(v2.read_bytes()) == pinned
    assert cli("lock", "check", v2, "--repo", root)["order"] == ["example.base", "example.leaf"]
    broken = tmp_path / "broken.dempkg"
    broken.write_bytes(b"broken")
    assert "BadZipFile" in cli("repo", "add", broken, "--repo", root, code=1)["error"]
