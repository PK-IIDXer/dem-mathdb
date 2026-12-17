"""Worker executed outside the tooling package, using only the selected tree."""
import argparse
from collections import Counter
import hashlib
import importlib
import sys
import json
from pathlib import Path
import time
import traceback


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_rows(before, after, catalog, release_id):
    """Check immutable dependencies and exact, explicitly catalogued ownership."""
    for identity, owner in before.items():
        require(identity in after and after[identity] == owner,
                f"existing row removed or reassigned: {identity}")
    for identity in after.keys() - before.keys():
        require(identity in catalog, f"new row outside catalog: {identity}")
        require(after[identity] == release_id, f"new row has wrong owner: {identity}")
    owned = {identity for identity, owner in after.items() if owner == release_id}
    require(owned == catalog, f"target catalog mismatch: missing={sorted(catalog-owned)}, extra={sorted(owned-catalog)}")


def check_releases(before, after, name, version):
    created = [row for row in after if row['id'] not in {r['id'] for r in before}]
    require(len(created) == 1 and (created[0]['name'], created[0]['version']) == (name, version),
            "expected exactly one new target release")
    require([row for row in after if row['id'] != created[0]['id']] == before,
            "dependency releases changed")
    require(not created[0]['published'], "target was published during seed")
    return created[0]['id']


def check_publication(before, after, target_id):
    require({row['id'] for row in before} == {row['id'] for row in after}, "release set changed during publish")
    old = {row['id'] for row in before if row['published']}
    new = {row['id'] for row in after if row['published']}
    require(new - old == {target_id} and old <= new, "publish froze releases other than the target")


def check_export(name, digest, expected):
    require(digest == expected, f"export digest mismatch: {name}")


def check_depends(actual, expected):
    require(actual == expected, "target manifest dependencies differ from table")


def check_target_archive(pins, manifest, lock):
    expected_pins = {name: pin['version'] for name, pin in lock['packages'].items()}
    require(pins == expected_pins,
            f"target archive pins differ from lock: actual={pins}, expected={expected_pins}")
    runtime = {'dem_runtime': manifest['dem_runtime'], 'export_schema_version': manifest['schema_version']}
    require(runtime == lock['runtime'],
            f"target archive runtime differs from lock: actual={runtime}, expected={lock['runtime']}")


def counts(session):
    """Count all tables through the transaction's connection, including uncommitted rows."""
    from sqlalchemy import inspect, text
    return {name: session.execute(text('SELECT COUNT(*) FROM "'+name.replace('"', '""')+'"')).scalar_one()
            for name in inspect(session.connection()).get_table_names()}


def entity_owners(session, models):
    """Separate validated shared variables from release-owned catalog rows."""
    from sqlalchemy import select
    from dem.db.models import SharedVariable, Symbol
    from dem.services.shared_variable import is_shared_variable

    shared = set()
    for symbol in session.scalars(select(Symbol).join(SharedVariable, SharedVariable.symbol_id == Symbol.id)):
        require(is_shared_variable(session, symbol), "invalid marked shared variable")
        shared.add(symbol.id)
    return {(kind, pid): owner for kind, model in models.items()
            for identity, pid, owner in session.execute(select(model.id, model.public_id, model.release_id))
            if model is not Symbol or identity not in shared}


def archive_difference(left, right):
    from scripts.package_import import read_release
    first, second = read_release(left), read_release(right)
    def rows(values):
        return Counter(json.dumps(row, sort_keys=True, ensure_ascii=False) for row in values)
    return {'manifest_equal': first.manifest == second.manifest, 'pins_equal': first.pins == second.pins,
            'rows': {kind: {'missing': sum((rows(first.rows[kind])-rows(second.rows[kind])).values()),
                            'added': sum((rows(second.rows[kind])-rows(first.rows[kind])).values())}
                     for kind in first.rows if rows(first.rows[kind]) != rows(second.rows[kind])}}


def check_no_tooling():
    require(not any(name == 'scripts.dempkg' or name.startswith('scripts.dempkg.')
                    for name in sys.modules), "seed must not import scripts.dempkg")


class SeedImportBlocker:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'scripts.dempkg' or fullname.startswith('scripts.dempkg.'):
            raise ImportError("seed must not import scripts.dempkg")
        return None


def checked_imports(table_name):
    check_no_tooling()
    sys.meta_path.insert(0, SeedImportBlocker())
    tree = Path.cwd().resolve()
    modules = [importlib.import_module(name) for name in
               ('dem', 'dem.db.seeds', 'scripts.import_packages', 'scripts.beta_base')]
    for module in modules:
        require(module.__file__ is not None and Path(module.__file__).resolve().is_relative_to(tree),
                f"module outside selected tree: {module.__name__}")
    table = importlib.import_module(table_name)
    check_no_tooling()
    require(table.__file__ is not None and Path(table.__file__).resolve().is_relative_to(tree),
            f"module outside selected tree: {table_name}")
    modules.append(table)
    require(callable(table.assign_public_releases), "table has no assignment function")
    return table, {module.__name__: module.__file__ for module in modules}


def describe(table):
    from webapi.workspace_export import _manifest, WorkspaceExportMetadata
    packages = list(table.PACKAGES)
    fields = {'key','name','version','depends','phase','seed'}
    require(all(type(row) is dict and fields <= set(row) <= fields | {'schema_version'}
                and ('schema_version' not in row or type(row['schema_version']) is int)
                for row in packages),
            "invalid package table rows")
    for field in ('key', 'name', 'phase'):
        require(len({row[field] for row in packages}) == len(packages), f"duplicate table {field}")
    catalog = {}
    for value in table.PACKAGE_ENTITIES.values():
        catalog.setdefault(value['package'], []).extend(
            [kind, pid] for kind, ids in value['entities'].items() for pid in ids)
    require(set(catalog) == {row['key'] for row in packages}, "table/catalog keys differ")
    manifest = _manifest(WorkspaceExportMetadata('', ''), [])
    schemas = {row.get('schema_version', manifest['schema_version']) for row in packages}
    require(len(schemas) <= 1, "package table archive schemas differ")
    if schemas:
        manifest = _manifest(WorkspaceExportMetadata('', ''), [], schema=schemas.pop())
    return {'packages': packages, 'catalog': catalog,
            'runtime': {'dem_runtime': manifest['dem_runtime'], 'export_schema_version': manifest['schema_version']}}


def inspect_archives(paths):
    from scripts.package_import import read_release
    return [{'path': str(path), 'manifest': archive.manifest, 'pins': archive.pins}
            for path in paths for archive in [read_release(path)]]


def seed(table, args, result):
    from sqlalchemy import event, select
    from sqlalchemy.orm import Session
    from dem.db.models import Symbol, Definition, Axiom, AxiomSystem, Theorem, Proof, Package, PackageRelease
    from dem.db.engine import make_engine
    from scripts.beta_base import publish_all, verify, readonly_session
    from scripts.import_packages import _prepare_database
    from scripts.package_import import read_release
    from webapi.package_export import write_package_export

    lock = json.loads(args.lock.read_text(encoding='utf-8'))
    spec = next(row for row in table.PACKAGES if row['key'] == args.key)
    by_key = {row['key']: row for row in table.PACKAGES}
    models = {model.__tablename__: model for model in (Symbol, Definition, Axiom, AxiomSystem, Theorem, Proof)}
    catalog = set()
    for phase in table.PACKAGE_ENTITIES.values():
        if phase['package'] == args.key:
            for kind, ids in phase['entities'].items():
                require(kind in models, f"unknown catalog row kind: {kind}")
                catalog.update((kind, pid) for pid in ids)
    result['timings'] = {}
    def timed(label, function):
        result['stage'] = label
        start = time.perf_counter()
        try:
            return function()
        finally:
            result['timings'][label] = time.perf_counter() - start
    if not lock['packages']:
        timed('migrate', lambda: _prepare_database(args.database_url, True))
    engine = make_engine(args.database_url)
    updates = []
    @event.listens_for(engine, 'before_cursor_execute')
    def observe(connection, cursor, statement, parameters, context, many):
        if statement.lstrip().upper().startswith(('UPDATE ', 'DELETE ')):
            updates.append({'sql': statement, 'parameters': repr(parameters)})
    result['update_delete_attempts'] = updates
    def entities(session):
        return entity_owners(session, models)
    def releases(session):
        return [dict(id=row.id, name=name, version=row.version, published=row.published_at is not None,
                     digest=row.content_digest) for name, row in session.execute(
                         select(Package.name, PackageRelease).join(PackageRelease).order_by(PackageRelease.id))]
    try:
        with Session(engine) as session, session.begin():
            before, old_releases = entities(session), releases(session)
            result['counts_before'] = counts(session)
            require({(r['name'], r['version'], r['digest']) for r in old_releases} ==
                    {(name, pin['version'], pin['sha256']) for name, pin in lock['packages'].items()}
                    and all(r['published'] for r in old_releases), "seed input releases differ from lock")
            module_name, function = spec['seed'].split(':')
            module = importlib.import_module(module_name)
            require(Path(module.__file__).resolve().is_relative_to(Path.cwd().resolve()), "seed module outside tree")
            def make():
                getattr(module, function)(session)
                session.flush()
            timed('seed', make)
            check_no_tooling()
            result['counts_after_seed'] = counts(session)
            timed('assign', lambda: table.assign_public_releases(session))
            session.flush()
            result['counts_after_assign'] = counts(session)
            target_id = timed('release_check', lambda: check_releases(old_releases, releases(session), spec['name'], spec['version']))
            timed('catalog_check', lambda: check_rows(before, entities(session), catalog, target_id))
            before_publish = releases(session)
            result['checks'] = {'rows_and_catalog': True, 'release_set': True}
        timed('publish', lambda: publish_all(engine))
        with readonly_session(engine) as session:
            check_publication(before_publish, releases(session), target_id)
        result['checks']['publication'] = True
        verification = timed('verify', lambda: verify(engine))
        require(verification['ok'], f"verify failed: {verification}")
        result['verify'] = verification
        def export():
            exported = {}
            with readonly_session(engine) as session:
                for row in releases(session):
                    path = args.result.parent / f"release-{row['id']}.dempkg"
                    write_package_export(session, path, row['id'])
                    digest = hashlib.sha256(path.read_bytes()).hexdigest()
                    expected = row['digest'] if row['id'] == target_id else lock['packages'][row['name']]['sha256']
                    check_export(row['name'], digest, expected)
                    exported[row['name']] = {'path': str(path), 'sha256': digest, 'version': row['version']}
                    if row['id'] == target_id:
                        archive = read_release(path)
                        check_depends(archive.manifest['depends'],
                                      {by_key[key]['name']: '='+by_key[key]['version'] for key in spec['depends']})
                        check_target_archive(archive.pins, archive.manifest, lock)
            return exported
        result['exports'] = timed('export', export)
        result['target'] = result['exports'][spec['name']]
        result['checks'].update(verify=True, exports=True, manifest_dependencies=True,
                                manifest_pins=True, manifest_runtime=True)
        result['stage'] = 'complete'
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('describe', 'inspect-archive', 'seed', 'diff'))
    parser.add_argument('paths', nargs='*', type=Path)
    parser.add_argument('--package-table', required=True)
    parser.add_argument('--result', required=True, type=Path)
    parser.add_argument('--database-url')
    parser.add_argument('--key')
    parser.add_argument('--lock', type=Path)
    args = parser.parse_args()
    result = {'ok': False, 'stage': 'imports'}
    try:
        table, result['module_paths'] = checked_imports(args.package_table)
        result['stage'] = args.mode
        if args.mode == 'describe': result.update(describe(table))
        elif args.mode == 'inspect-archive': result['archives'] = inspect_archives(args.paths)
        elif args.mode == 'diff': result['difference'] = archive_difference(*args.paths)
        else:
            seed(table, args, result)
            check_no_tooling()
        result['ok'] = True
    except Exception as exc:
        result.update(error=str(exc), error_type=type(exc).__name__, traceback=traceback.format_exc())
    args.result.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
