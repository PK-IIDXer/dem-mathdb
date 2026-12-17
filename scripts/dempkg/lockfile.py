"""Workspace locks that pin exact release archives by SHA-256."""

from collections import defaultdict
from heapq import heapify, heappop, heappush
from pathlib import Path

from scripts.package_import import NAME, VERSION, read_lock
from scripts.workspace_import import _json
from webapi.workspace_export import WorkspaceExportMetadata, _manifest

from .repository import ArchiveNotFound, DempkgError, SHA256


def _check_schema_version(version):
    if type(version) is not int or version != 2:
        raise DempkgError("unsupported lock schema version")


def _check_runtime_shape(runtime):
    if type(runtime) is not dict or set(runtime) != {"dem_runtime", "export_schema_version"}:
        raise DempkgError("invalid lock runtime shape")
    if type(runtime["dem_runtime"]) is not str or type(runtime["export_schema_version"]) is not int:
        raise DempkgError("invalid lock runtime types")


def _check_package_pin(name, pin):
    if type(name) is not str or not NAME.fullmatch(name):
        raise DempkgError("invalid package name")
    if type(pin) is not dict or set(pin) != {"version", "sha256"}:
        raise DempkgError(f"invalid package pin shape: {name}")
    if type(pin["version"]) is not str or not VERSION.fullmatch(pin["version"]):
        raise DempkgError(f"lock must contain exact versions: {name}")
    if type(pin["sha256"]) is not str or not SHA256.fullmatch(pin["sha256"]):
        raise DempkgError(f"invalid lock SHA-256: {name}")


def _check_packages(packages):
    if type(packages) is not dict:
        raise DempkgError("invalid lock packages")
    for name, pin in packages.items():
        _check_package_pin(name, pin)


def _check_lock_shape(value):
    if type(value) is not dict or set(value) != {"schema_version", "runtime", "packages"}:
        raise DempkgError("invalid v2 lock shape")
    _check_schema_version(value["schema_version"])
    _check_runtime_shape(value["runtime"])
    _check_packages(value["packages"])


def read_lock_v2(value) -> dict:
    """Validate a lock dictionary or a path to a JSON lock."""
    if isinstance(value, (str, Path)):
        try:
            value = _json(Path(value).read_bytes())
        except (ValueError, OSError) as exc:
            raise DempkgError(f"cannot read v2 lock: {exc}") from exc
    _check_lock_shape(value)
    return value


def _read_lock_v1(value):
    try:
        return read_lock(value)
    except (ValueError, OSError) as exc:
        raise DempkgError(f"cannot read v1 lock: {exc}") from exc


def to_v1(lock) -> dict:
    packages = read_lock_v2(lock)["packages"]
    result = {"schema_version": 1, "packages": {name: pin["version"] for name, pin in packages.items()}}
    _read_lock_v1(result)
    return result


def _runtime(manifest):
    return {"dem_runtime": manifest["dem_runtime"], "export_schema_version": manifest["schema_version"]}


def _export_runtime():
    return _runtime(_manifest(WorkspaceExportMetadata("", ""), []))


def _check_runtime(name, manifest, runtime):
    if _runtime(manifest) != runtime:
        raise DempkgError(f"lock runtime mismatch: {name}")


def pin(v1_lock, repository) -> dict:
    """Pin the archive bytes for each exact version in a v1 lock."""
    versions = _read_lock_v1(v1_lock)
    # The exporter defines the runtime even when the lock has no releases.
    runtime = _export_runtime()
    packages = {}
    for name, version in versions.items():
        archive, digest = repository.load(name, version)
        if not packages:
            # read_release validates the archive schema and runtime manifest.
            runtime = _runtime(_manifest(WorkspaceExportMetadata("", ""), [],
                                        schema=archive.manifest['schema_version']))
        _check_runtime(name, archive.manifest, runtime)
        packages[name] = {"version": version, "sha256": digest}
    return {"schema_version": 2, "runtime": runtime, "packages": packages}


def _check_archives_present(missing):
    if missing:
        raise DempkgError("; ".join(missing))


def _check_lock_digest(name, expected, actual):
    if expected != actual:
        raise DempkgError(f"archive SHA-256 does not match lock: {name}")


def _check_dependency_pins(name, pins, packages):
    for dependency, version in pins.items():
        if dependency not in packages:
            raise DempkgError(f"lock is missing dependency {dependency} of {name}")
        if packages[dependency]["version"] != version:
            raise DempkgError(f"lock dependency version mismatch: {name} requires {dependency} {version}")


def _check_lock_closure(archives, dependencies):
    for name, archive in archives.items():
        declared = archive.manifest["depends"]
        closure = set(declared)
        for dependency in declared:
            closure.update(dependencies.get(dependency, ()))
        if closure != archive.pins.keys():
            raise DempkgError(f"lock is not the declared dependency closure: {name}")


def _check_acyclic(order, dependencies):
    if len(order) != len(dependencies):
        raise DempkgError("cyclic lock")


def _install_order(dependencies):
    dependents = defaultdict(list)
    pending = {}
    for name, pins in dependencies.items():
        selected = dependencies.keys() & pins.keys()
        pending[name] = len(selected)
        for dependency in selected:
            dependents[dependency].append(name)
    ready = [name for name, count in pending.items() if count == 0]
    heapify(ready)
    order = []
    while ready:
        name = heappop(ready)
        order.append(name)
        for dependent in dependents[name]:
            pending[dependent] -= 1
            if pending[dependent] == 0:
                heappush(ready, dependent)
    _check_acyclic(order, dependencies)
    return order


def _check_lock(lock, load):
    lock = read_lock_v2(lock)
    packages = lock["packages"]
    archives = {}
    dependencies = {}
    missing = []
    for name, entry in sorted(packages.items()):
        try:
            archive, digest = load(name, entry["version"])
        except ArchiveNotFound as exc:
            missing.append(str(exc))
            continue
        _check_lock_digest(name, entry["sha256"], digest)
        _check_runtime(name, archive.manifest, lock["runtime"])
        _check_dependency_pins(name, archive.pins, packages)
        archives[name] = archive
        dependencies[name] = archive.pins
    _check_archives_present(missing)
    closure_error = None
    try:
        _check_lock_closure(archives, dependencies)
    except DempkgError as exc:
        # A cycle can also invalidate the closure. Keep its existing diagnostic.
        closure_error = exc
    order = _install_order(dependencies)
    if closure_error is not None and len(order) == len(dependencies):
        raise closure_error
    return lock, archives, order


def _checked_lock(lock, repository):
    return _check_lock(lock, repository.load)


def check(lock, repository) -> list[str]:
    """Validate the pinned archives and return a stable dependency order."""
    _, _, order = _checked_lock(lock, repository)
    return order
