"""Local storage for release archives and their derived index."""

from contextlib import contextmanager
import hashlib
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile
from zlib import error as ZlibError

from sqlalchemy.exc import IntegrityError

from dem.errors import DemError
from scripts.package_import import NAME, VERSION, ReleaseArchive, _runtime_catalog, read_release
from scripts.workspace_import import _json
from webapi.workspace_export import _json_bytes


SHA256 = re.compile(r"[0-9a-f]{64}")


class DempkgError(ValueError):
    """A package management operation was rejected."""


class ArchiveNotFound(DempkgError):
    """An exact release is missing from the index or archive storage."""


@contextmanager
def _filesystem_errors():
    try:
        yield
    except OSError as exc:
        raise DempkgError(f"{type(exc).__name__}: {exc}") from exc


def _write_atomic(path, data, *, replace=True):
    with _filesystem_errors():
        output = NamedTemporaryFile(dir=path.parent, delete=False)
        temporary = Path(output.name)
        try:
            with output:
                output.write(data)
            if replace:
                temporary.replace(path)
            else:
                # Publish the completed file without replacing an existing name.
                path.hardlink_to(temporary)
        finally:
            temporary.unlink(missing_ok=True)


def _check_runtime_catalog(archive):
    for filename, expected in _runtime_catalog().items():
        if archive.rows[filename] != expected:
            raise DempkgError(f"runtime catalog mismatch: {filename}")


def read_archive(source) -> tuple[ReleaseArchive, str]:
    """Read and validate one archive and return its digest over the same bytes."""
    try:
        archive = read_release(source)
        _check_runtime_catalog(archive)
    except DempkgError:
        raise
    except (DemError, IntegrityError, KeyError, TypeError, ValueError, BadZipFile,
            OSError, RuntimeError, EOFError, ZlibError) as exc:
        raise DempkgError(f"{type(exc).__name__}: {exc}") from exc
    return archive, hashlib.sha256(archive.data).hexdigest()


def _index_entry(archive, digest):
    return {"sha256": digest, "depends": archive.manifest["depends"],
            "dem_runtime": archive.manifest["dem_runtime"]}


def _check_release_conflict(path, stored_digest, incoming_digest):
    if stored_digest != incoming_digest:
        raise DempkgError(f"release already exists with a different SHA-256: {path.name}")


def _check_index_digest(path, indexed_digest, actual_digest):
    if indexed_digest != actual_digest:
        raise DempkgError(f"archive SHA-256 does not match index: {path.name}")


def _check_archive_path(path, expected):
    if path.parts != expected.parts:
        raise DempkgError(f"archive path/manifest mismatch: {path}")


def _check_release_identity(name, version):
    if (type(name) is not str or not NAME.fullmatch(name)
            or type(version) is not str or not VERSION.fullmatch(version)):
        raise DempkgError("invalid release name or version")


class Repository:
    """A directory of exact releases. Index updates require a single writer."""

    def __init__(self, root):
        self.root = Path(root)
        self._index = self.root / "index.json"
        self._archives = self.root / "archives"

    def _archive_path(self, name, version):
        return self._archives / name / version / f"{name}-{version}.dempkg"

    def _manifest_path(self, archive):
        return self._archive_path(archive.manifest["package"], archive.manifest["version"])

    def list(self) -> dict:
        """Return the stored index for display."""
        with _filesystem_errors():
            try:
                index = _json(self._index.read_bytes())
            except FileNotFoundError:
                return {}
            except ValueError as exc:
                raise DempkgError(f"invalid repository index: {exc}") from exc
        if type(index) is not dict or any(type(versions) is not dict for versions in index.values()):
            raise DempkgError("invalid repository index shape")
        return index

    def _indexed_digest(self, entry):
        if type(entry) is not dict or type(entry.get("sha256")) is not str or not SHA256.fullmatch(entry["sha256"]):
            raise DempkgError("invalid repository index entry")
        return entry["sha256"]

    def _check_addable(self, path, versions, version, digest):
        if version in versions:
            _check_release_conflict(path, self._indexed_digest(versions[version]), digest)
        with _filesystem_errors():
            try:
                stored = path.read_bytes()
            except FileNotFoundError:
                return False
        _check_release_conflict(path, hashlib.sha256(stored).hexdigest(), digest)
        return True

    def check_addable(self, name, version, digest):
        """Check the index and stored bytes for conflicts without writing."""
        _check_release_identity(name, version)
        self._check_addable(self._archive_path(name, version), self.list().get(name, {}), version, digest)

    def add(self, source) -> dict:
        """Register the validated bytes and return their index entry."""
        archive, digest = read_archive(source)
        name, version = archive.manifest["package"], archive.manifest["version"]
        path = self._archive_path(name, version)
        index = self.list()
        versions = index.setdefault(name, {})
        entry = _index_entry(archive, digest)
        if not self._check_addable(path, versions, version, digest):
            with _filesystem_errors():
                path.parent.mkdir(parents=True, exist_ok=True)
                _write_atomic(path, archive.data, replace=False)
        if version not in versions:
            versions[version] = entry
            _write_atomic(self._index, _json_bytes(index))
        return entry

    def load(self, name, version) -> tuple[ReleaseArchive, str]:
        """Load the exact indexed release and verify its bytes and identity."""
        _check_release_identity(name, version)
        versions = self.list().get(name, {})
        path = self._archive_path(name, version)
        if version not in versions:
            raise ArchiveNotFound(f"archive missing from index: {path.name}")
        try:
            archive, digest = read_archive(path)
        except DempkgError as exc:
            if isinstance(exc.__cause__, FileNotFoundError):
                raise ArchiveNotFound(f"archive file missing: {path.name}") from exc
            raise
        _check_index_digest(path, self._indexed_digest(versions[version]), digest)
        _check_archive_path(path, self._manifest_path(archive))
        return archive, digest

    def rebuild_index(self) -> dict:
        """Replace the index only after every archive passes validation."""
        index = {}
        with _filesystem_errors():
            for path in sorted(self._archives.rglob("*.dempkg")):
                archive, digest = read_archive(path)
                _check_archive_path(path, self._manifest_path(archive))
                manifest = archive.manifest
                index.setdefault(manifest["package"], {})[manifest["version"]] = _index_entry(archive, digest)
            self.root.mkdir(parents=True, exist_ok=True)
            _write_atomic(self._index, _json_bytes(index))
        return index
