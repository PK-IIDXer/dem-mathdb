"""Reconstruct an exact digest-pinned lock in an empty workspace."""

from contextlib import contextmanager

from alembic.util import CommandError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from dem.db.engine import make_engine
from scripts.import_packages import _prepare_database
from scripts.package_import import reconstruct_archives
from scripts.workspace_import import WorkspaceImportError

from .lockfile import _checked_lock, to_v1
from .repository import DempkgError


def _check_installed_digest(result, expected):
    if result.content_digest != expected:
        raise DempkgError(
            f"installed content digest does not match lock: {result.package} "
            "(database has already been written)"
        )


def _reconstruct_checked(session, lock, archives):
    try:
        results = reconstruct_archives(session, to_v1(lock), archives)
    except WorkspaceImportError as exc:
        raise DempkgError(str(exc)) from exc
    for result in results:
        _check_installed_digest(result, lock["packages"][result.package]["sha256"])
    return results


def install_lock(session, lock, repository):
    """Validate the lock and reconstruct it from the same archive objects."""
    lock, archives, _ = _checked_lock(lock, repository)
    return _reconstruct_checked(session, lock, archives)


@contextmanager
def _installed_database(url, lock, archives):
    """Install already checked archives and keep the engine open for the caller."""
    try:
        _prepare_database(url, True)
        engine = make_engine(url)
        try:
            with Session(engine) as session:
                results = _reconstruct_checked(session, lock, archives)
            yield engine, results
        finally:
            engine.dispose()
    except DempkgError:
        raise
    except (ValueError, OSError, SQLAlchemyError, CommandError) as exc:
        raise DempkgError(str(exc)) from exc
