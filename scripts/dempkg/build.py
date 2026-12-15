"""Freeze workspace releases and register their verified exports."""

from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from dem.db.models import Package, PackageRelease
from dem.errors import DemError
from scripts.beta_base import publish_all, readonly_session
from webapi.package_export import write_package_export

from . import lockfile
from .dependencies import dependency_warnings
from .repository import DempkgError, read_archive


def _release_query():
    return select(Package.name, PackageRelease).join(PackageRelease)


def _list_releases(session):
    return session.execute(_release_query().order_by(Package.name, PackageRelease.version)).all()


def _check_release_frozen(name, release):
    if release.published_at is None:
        raise DempkgError(f"release is not frozen: {name}@{release.version}")


def _check_frozen_digest(name, release, digest):
    if release.content_digest != digest:
        raise DempkgError(f"frozen release digest mismatch: {name}@{release.version}")


def _check_archive_identity(name, version, archive):
    manifest = archive.manifest
    if (manifest["package"], manifest["version"]) != (name, version):
        raise DempkgError(f"archive manifest name or version does not match release: {name}@{version}")


def _check_build_bytes(name, version, before, after):
    if before != after:
        raise DempkgError(
            f"release export changed after freeze: {name}@{version} (database has already been frozen)"
        )


def _check_one_version(releases):
    versions = defaultdict(list)
    for name, release in releases:
        versions[name].append(release.version)
    for name, available in versions.items():
        if len(available) > 1:
            raise DempkgError(f"multiple versions for {name}: {', '.join(available)}")


def _export_checked(session, directory, name, release):
    path = directory / f"{release.id}.dempkg"
    try:
        write_package_export(session, path, release.id)
    except (DemError, SQLAlchemyError, ValueError, OSError) as exc:
        raise DempkgError(str(exc)) from exc
    archive, digest = read_archive(path)
    if release.published_at is not None:
        _check_frozen_digest(name, release, digest)
    _check_archive_identity(name, release.version, archive)
    return path, archive, digest


def _register_frozen(session, repository, directory, name, release, *, before=None):
    _check_release_frozen(name, release)
    path, _, digest = _export_checked(session, directory, name, release)
    if before is not None:
        _check_build_bytes(name, release.version, before, digest)
    repository.add(path)
    return {"package": name, "version": release.version, "sha256": digest}


def export_frozen(session, repository, name, version):
    """Export and register one frozen release using the supplied session."""
    with session.no_autoflush:
        row = session.execute(_release_query().where(Package.name == name, PackageRelease.version == version)).one_or_none()
        if row is None:
            raise DempkgError(f"release not found: {name}@{version}")
        with TemporaryDirectory(prefix="dempkg-export-") as directory:
            return _register_frozen(session, repository, Path(directory), *row)


def export_workspace(session, repository):
    """Register all versions after confirming every release is frozen."""
    with session.no_autoflush, TemporaryDirectory(prefix="dempkg-export-") as directory:
        releases = _list_releases(session)
        for name, release in releases:
            _check_release_frozen(name, release)
        return [_register_frozen(session, repository, Path(directory), name, release)
                for name, release in releases]


def _preview(engine, repository, *, include_warnings):
    with readonly_session(engine) as session, TemporaryDirectory(prefix="dempkg-preview-") as directory:
        releases = _list_releases(session)
        _check_one_version(releases)
        archives = {}
        results = []
        for name, release in releases:
            _, archive, digest = _export_checked(session, Path(directory), name, release)
            repository.check_addable(name, release.version, digest)
            archives[name] = (archive, digest)
            results.append({"package": name, "version": release.version, "sha256": digest,
                            "frozen": release.published_at is not None})
        if archives:
            first_archive, _ = next(iter(archives.values()))
            lock = {"schema_version": 2, "runtime": lockfile._runtime(first_archive.manifest),
                    "packages": {name: {"version": archive.manifest["version"], "sha256": digest}
                                 for name, (archive, digest) in archives.items()}}
            lockfile._check_lock(lock, lambda name, version: archives[name])
        warnings = dependency_warnings(session, releases) if include_warnings else []
        return results, warnings


def build_workspace(engine, repository, *, freeze):
    """Preview a workspace or freeze it with the existing publisher and register it."""
    before, warnings = _preview(engine, repository, include_warnings=not freeze)
    if not freeze:
        return {"frozen": False, "releases": before, "warnings": warnings}
    if before:
        try:
            publish_all(engine)
        except (ValueError, SQLAlchemyError, DemError, OSError) as exc:
            raise DempkgError(str(exc)) from exc

    digests = {(row["package"], row["version"]): row["sha256"] for row in before}
    with readonly_session(engine) as session, TemporaryDirectory(prefix="dempkg-build-") as directory:
        releases = _list_releases(session)
        if {(name, release.version) for name, release in releases} != digests.keys():
            raise DempkgError("workspace release set changed during build (database has already been frozen)")
        results = [_register_frozen(session, repository, Path(directory), name, release,
                                    before=digests[name, release.version]) for name, release in releases]

        v1 = {"schema_version": 1, "packages": {row["package"]: row["version"] for row in results}}
        lock = lockfile.pin(v1, repository)
        lockfile.check(lock, repository)
        # Publication can reject a workspace that passed the archive preview.
        warnings = dependency_warnings(session, releases)
    return {"frozen": True, "releases": results, "lock": lock, "warnings": warnings}
