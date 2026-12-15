"""Manage local package archives and install digest-pinned locks."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from scripts.beta_base import existing_engine, readonly_session
from webapi.workspace_export import _json_bytes

from . import lockfile
from .build import build_workspace, export_frozen, export_workspace
from .build_package import build_package
from .install import _installed_database
from .repository import DempkgError, Repository, _write_atomic, read_archive
from .resolve import resolve
from .verify import verify_archives, verify_full, verify_installed


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise DempkgError(message)


def _parser():
    parser = _Parser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("inspect").add_argument("archive", type=Path)

    repo_commands = commands.add_parser("repo").add_subparsers(dest="action", required=True)
    add = repo_commands.add_parser("add")
    add.add_argument("archive", type=Path)
    for command in (add, repo_commands.add_parser("list"), repo_commands.add_parser("reindex")):
        command.add_argument("--repo", type=Path, required=True)

    lock_commands = commands.add_parser("lock").add_subparsers(dest="action", required=True)
    pin = lock_commands.add_parser("pin")
    pin.add_argument("--output", type=Path, required=True)
    for command in (pin, lock_commands.add_parser("check")):
        command.add_argument("lock", type=Path)
        command.add_argument("--repo", type=Path, required=True)

    resolve_lock = lock_commands.add_parser(
        "resolve", description="Create a lock from exact release requirements. Proof validation runs during install.",
    )
    resolve_lock.add_argument("requirements", nargs="*")
    resolve_lock.add_argument("--repo", type=Path, required=True)
    resolve_lock.add_argument("--output", type=Path, required=True)

    install = commands.add_parser("install")
    install.add_argument("lock", type=Path)
    install.add_argument("--repo", type=Path, required=True)
    install.add_argument("--database-url", required=True)
    install.add_argument("--prepare-only", action="store_true")

    verify_commands = commands.add_parser("verify").add_subparsers(dest="level", required=True)
    archive = verify_commands.add_parser(
        "archive", description="Check the lock and archives without revalidating proofs.",
    )
    installed = verify_commands.add_parser(
        "installed", description="Compare the installed database with the lock without revalidating proofs.",
    )
    full = verify_commands.add_parser(
        "full", description="Revalidate proofs in a disposable PostgreSQL database and check the installed state.",
    )
    for command in (archive, installed, full):
        command.add_argument("lock", type=Path)
    for command in (archive, full):
        command.add_argument("--repo", type=Path, required=True)
    full.add_argument("--scratch-admin-url")
    installed.add_argument("--database-url", required=True)

    build = commands.add_parser("build")
    build.add_argument("--freeze", action="store_true")
    build.add_argument("--lock-output", type=Path)
    export = commands.add_parser("export")
    export.add_argument("--package")
    export.add_argument("--version")
    for command in (build, export):
        command.add_argument("--repo", type=Path, required=True)
        command.add_argument("--database-url", required=True)
    package_build = commands.add_parser("build-package")
    package_build.add_argument("package")
    package_build.add_argument("--tree", type=Path, required=True)
    package_build.add_argument("--package-table", "--table", required=True)
    package_build.add_argument("--lock", type=Path)
    package_build.add_argument("--archives", type=Path)
    package_build.add_argument("--output", type=Path, required=True)
    package_build.add_argument("--child-timeout", type=float, default=1800)
    package_build.add_argument("--scratch-admin-url")
    package_build.add_argument("--prepare-only", action="store_true")
    return parser


def _run_install(args, repository):
    lock, archives, order = lockfile._checked_lock(args.lock, repository)
    if args.prepare_only:
        return {"order": order}
    with _installed_database(args.database_url, lock, archives) as (_, results):
        pass
    return {"releases": [asdict(result) for result in results]}


def _run_verify(args):
    if args.level == "installed":
        try:
            engine = existing_engine(args.database_url)
        except (ValueError, OSError, SQLAlchemyError) as exc:
            raise DempkgError(str(exc)) from exc
        try:
            return verify_installed(engine, args.lock)
        finally:
            engine.dispose()
    repository = Repository(args.repo)
    if args.level == "archive":
        return verify_archives(args.lock, repository)
    return verify_full(args.lock, repository, scratch_admin_url=args.scratch_admin_url)


def _run_build_or_export(args, repository):
    if args.command == "build":
        if args.lock_output is not None and not args.freeze:
            raise DempkgError("--lock-output requires --freeze")
    elif (args.package is None) != (args.version is None):
        raise DempkgError("--package and --version must be specified together")

    try:
        engine = existing_engine(args.database_url)
        try:
            if args.command == "build":
                result = build_workspace(engine, repository, freeze=args.freeze)
                if args.lock_output is not None:
                    _write_atomic(args.lock_output, _json_bytes(result["lock"]))
                return result
            with readonly_session(engine) as session:
                if args.package is not None:
                    return {"releases": [export_frozen(session, repository, args.package, args.version)]}
                return {"releases": export_workspace(session, repository)}
        finally:
            engine.dispose()
    except DempkgError:
        raise
    except (ValueError, OSError, SQLAlchemyError) as exc:
        raise DempkgError(str(exc)) from exc


def _run(args):
    if args.command == "build-package":
        try:
            return build_package(args)
        except (OSError, ValueError) as exc:
            raise DempkgError(str(exc)) from exc
    if args.command == "verify":
        return _run_verify(args)
    if args.command == "inspect":
        archive, digest = read_archive(args.archive)
        return {
            "package": archive.manifest["package"],
            "version": archive.manifest["version"],
            "depends": archive.manifest["depends"],
            "sha256": digest,
            "row_counts": {filename: len(rows) for filename, rows in archive.rows.items()},
        }
    repository = Repository(args.repo)
    if args.command == "install":
        return _run_install(args, repository)
    if args.command in ("build", "export"):
        return _run_build_or_export(args, repository)
    if args.command == "repo":
        if args.action == "add":
            return repository.add(args.archive)
        if args.action == "reindex":
            return {"packages": repository.rebuild_index()}
        return {"packages": repository.list()}
    if args.action == "pin":
        lock = lockfile.pin(args.lock, repository)
        _write_atomic(args.output, _json_bytes(lock))
        return {"lock": lock}
    if args.action == "resolve":
        lock, order = resolve(args.requirements, repository)
        _write_atomic(args.output, _json_bytes(lock))
        return {"lock": lock, "order": order}
    return {"order": lockfile.check(args.lock, repository)}


def main(argv=None):
    args = None
    try:
        args = _parser().parse_args(argv)
        result = _run(args)
    except DempkgError as exc:
        result = {"ok": False, "error": str(exc)}
        if args is not None and args.command == "verify":
            result.update(level=args.level, proofs_revalidated=False)
        print(json.dumps(result))
        return 1
    report = {"ok": True, **result}
    print(json.dumps(report, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
