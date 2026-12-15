"""Report archive consistency, installed integrity, or full reconstruction."""

from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from dem.db.models import Package, PackageRelease
from dem.errors import DemError
from dem.services.shared_variable import release_archive_schema
from scripts import beta_base

from . import lockfile
from .install import _installed_database


def verify_archives(lock, repository):
    """Check the lock and its archives without revalidating proofs."""
    _, _, order = lockfile._checked_lock(lock, repository)
    return {"ok": True, "level": "archive", "proofs_revalidated": False,
            "checks": {"lock": {"ok": True}}, "order": order}


def _check_release_set(releases, packages):
    expected = {(name, pin["version"]) for name, pin in packages.items()}
    actual = {(row.name, row.version) for row in releases}
    missing = [list(pair) for pair in sorted(expected - actual)]
    extra = [list(pair) for pair in sorted(actual - expected)]
    return {"ok": not (missing or extra), "missing": missing, "extra": extra}


def _check_frozen(releases):
    unfrozen = [[row.name, row.version] for row in releases if row.published_at is None]
    return {"ok": not unfrozen, "unfrozen": unfrozen}


def _check_lock_digests(releases, packages, rebuilt):
    mismatches = []
    for row in releases:
        pin = packages.get(row.name)
        if pin is not None and pin["version"] == row.version:
            if pin["sha256"] != row.content_digest or pin["sha256"] != rebuilt.get(row.id):
                mismatches.append(row.name)
    return {"ok": not mismatches, "mismatches": mismatches}


def _check_lock_runtime(releases, packages, runtime):
    mismatches = []
    for row in releases:
        pin = packages.get(row.name)
        if pin is not None and pin["version"] == row.version:
            if (row.dem_runtime_range != runtime["dem_runtime"]
                    or release_archive_schema(row.manifest) != runtime["export_schema_version"]):
                mismatches.append(row.name)
    return {"ok": not mismatches, "mismatches": mismatches}


def _check_release_snapshot(releases, rebuilt):
    published = {row.id for row in releases if row.published_at is not None}
    rebuilt_ids = rebuilt.keys()
    missing = sorted(published - rebuilt_ids)
    extra = sorted(rebuilt_ids - published)
    return {"ok": not (missing or extra), "missing": missing, "extra": extra}


def verify_installed(engine, lock):
    """Compare the installed state with a lock without revalidating proofs."""
    lock = lockfile.read_lock_v2(lock)
    packages = lock["packages"]
    report = {"ok": False, "level": "installed", "proofs_revalidated": False, "checks": {}, "warnings": []}
    try:
        baseline = beta_base.verify(engine)
        report["checks"].update(baseline["checks"])
        report["warnings"] = baseline["warnings"]
        with beta_base.readonly_session(engine) as session:
            releases = session.execute(
                select(PackageRelease.id, Package.name, PackageRelease.version,
                       PackageRelease.published_at, PackageRelease.content_digest, PackageRelease.dem_runtime_range,
                       PackageRelease.manifest)
                .join(Package).order_by(Package.name, PackageRelease.version)
            ).all()
    except (ValueError, SQLAlchemyError, DemError, OSError) as exc:
        report["checks"]["installed_read"] = {"ok": False, "error": str(exc)}
        return report

    rebuilt = baseline["checks"]["digests"]["actual"]
    lock_checks = {
        "lock_releases": _check_release_set(releases, packages),
        "lock_frozen": _check_frozen(releases),
        "lock_digests": _check_lock_digests(releases, packages, rebuilt),
        "lock_runtime": _check_lock_runtime(releases, packages, lock["runtime"]),
        "lock_snapshot": _check_release_snapshot(releases, rebuilt),
    }
    report["checks"].update(lock_checks)
    report["ok"] = baseline["ok"] and all(check["ok"] for check in lock_checks.values())
    return report


def verify_full(lock, repository):
    """Revalidate proofs through installation and check the temporary SQLite DB."""
    lock, archives, order = lockfile._checked_lock(lock, repository)
    with TemporaryDirectory(prefix="dempkg-verify-") as directory:
        url = "sqlite:///" + (Path(directory) / "workspace.db").as_posix()
        with _installed_database(url, lock, archives) as (engine, _):
            report = verify_installed(engine, lock)
    return {**report, "level": "full", "proofs_revalidated": True, "order": order, "dialect": "sqlite"}
