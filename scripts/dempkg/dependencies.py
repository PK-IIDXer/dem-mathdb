"""Report declared dependencies without direct entity references."""

from sqlalchemy import select

from dem.db.models import PackageRelease, ReleaseDependency, ReleaseLockEntry
from dem.services.package import _dependency_references, dependency_closure


def _referenced_releases(session, release_id):
    referenced = set()
    for _, owner, source, target, predicate in _dependency_references():
        target = target.alias("dependency_target")
        query = (select(target.c.release_id)
                 .select_from(source.join(target, predicate(target)))
                 .where(owner.c.release_id == release_id, target.c.release_id != release_id)
                 .distinct())
        referenced.update(session.scalars(query))
    return referenced


def _declared_releases(session, release_id):
    query = (select(ReleaseLockEntry.locked_release_id)
             .select_from(ReleaseLockEntry)
             .join(PackageRelease, PackageRelease.id == ReleaseLockEntry.locked_release_id)
             .join(ReleaseDependency, (ReleaseDependency.release_id == ReleaseLockEntry.release_id)
                   & (ReleaseDependency.depends_package_id == PackageRelease.package_id))
             .where(ReleaseLockEntry.release_id == release_id))
    return set(session.scalars(query))


def _unreferenced_dependencies(declared, referenced):
    return declared - referenced


def _reached_only_through(referenced, other_closures):
    return referenced - set().union(*other_closures)


def dependency_warnings(session, releases):
    """Collect warnings for a workspace whose dependency checks have passed."""
    names = {release.id: name for name, release in releases}
    closures = {}
    warnings = []
    for name, release in releases:
        declared = _declared_releases(session, release.id)
        if not declared:
            continue
        referenced = _referenced_releases(session, release.id)
        unreferenced = _unreferenced_dependencies(declared, referenced)
        if not unreferenced:
            continue
        for dependency_id in declared:
            if dependency_id not in closures:
                closures[dependency_id] = dependency_closure(session, dependency_id)
        for dependency_id in unreferenced:
            other_closures = (closures[other] for other in declared - {dependency_id})
            reached = _reached_only_through(referenced, other_closures)
            warnings.append({
                "kind": "dependency_not_referenced",
                "package": name,
                "version": release.version,
                "dependency": names[dependency_id],
                "reached_only_through": sorted(names[target] for target in reached),
            })
    return sorted(warnings, key=lambda warning: (warning["package"], warning["dependency"]))
