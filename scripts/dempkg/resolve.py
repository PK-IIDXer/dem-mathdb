"""Collect exact release pins from local archives."""

from collections import deque

from scripts.package_import import NAME, VERSION

from . import lockfile
from .repository import ArchiveNotFound, DempkgError


def _check_root_syntax(name, separator, version):
    if not NAME.fullmatch(name) or (separator and not VERSION.fullmatch(version)):
        raise DempkgError(f"invalid package requirement: {name + separator + version!r}")


def _parse_root(requirement):
    if not isinstance(requirement, str):
        raise DempkgError(f"invalid package requirement: {requirement!r}")
    name, separator, version = requirement.partition("@")
    _check_root_syntax(name, separator, version)
    return name, version if separator else None


def _check_implicit_versions(name, versions):
    if not versions:
        raise DempkgError(f"package not found in repository: {name}")
    if len(versions) > 1:
        raise DempkgError(f"ambiguous version for {name}: {', '.join(versions)}")


def _check_version_conflict(name, previous, version, requested_by):
    selected_version, selected_by = previous
    if selected_version != version:
        raise DempkgError(
            f"version conflict for {name}: {selected_version} required by {selected_by}, "
            f"{version} required by {requested_by}"
        )


def _load_required_archive(repository, name, version, requested_by):
    try:
        return repository.load(name, version)
    except ArchiveNotFound as exc:
        raise DempkgError(f"archive not found: {name}@{version} (required by {requested_by})") from exc


def resolve(requirements, repository) -> tuple[dict, list[str]]:
    """Create a lock and dependency order. Proof validation runs only during install."""
    roots = sorted((_parse_root(requirement) for requirement in requirements),
                   key=lambda root: (root[0], root[1] or ""))
    index = repository.list() if any(version is None for _, version in roots) else {}
    selected = {}
    pending = deque()

    def select(name, version, requested_by):
        if name in selected:
            _check_version_conflict(name, selected[name], version, requested_by)
            return
        selected[name] = (version, requested_by)
        pending.append(name)

    for name, version in roots:
        if version is None:
            versions = sorted(index.get(name, {}))
            _check_implicit_versions(name, versions)
            version = versions[0]
        select(name, version, "root requirement")

    archives = {}
    while pending:
        name = pending.popleft()
        version, requested_by = selected[name]
        archive, digest = _load_required_archive(repository, name, version, requested_by)
        archives[name] = (archive, digest)
        for dependency, exact_version in sorted(archive.pins.items()):
            select(dependency, exact_version, f"{name}@{version}")

    if archives:
        first_archive, _ = next(iter(archives.values()))
        lock = {
            "schema_version": 2,
            "runtime": lockfile._runtime(first_archive.manifest),
            "packages": {name: {"version": selected[name][0], "sha256": archives[name][1]}
                         for name in sorted(archives)},
        }
    else:
        lock = lockfile.pin({"schema_version": 1, "packages": {}}, repository)

    _, _, order = lockfile._check_lock(lock, lambda name, version: archives[name])
    return lock, order
