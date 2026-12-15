"""Isolated orchestration, pure guards and a tiny SQLite regression; no DEM snapshots."""
import argparse
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from scripts.dempkg import build_package as build
from scripts.dempkg.repository import DempkgError
from test_package_import import engines


spec = importlib.util.spec_from_file_location('package_tree_worker', Path(build.__file__).with_name('tree_worker.py'))
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)
RUNTIME = {'dem_runtime': '0.1.0', 'export_schema_version': 1}
TABLE = [dict(key='core', name='fixture.core', version='1.0.0', depends=[], phase='core', seed='fixture:core'),
         dict(key='child', name='fixture.child', version='1.0.0', depends=['core'], phase='child', seed='fixture:child')]


def lock():
    return {'schema_version': 2, 'runtime': dict(RUNTIME), 'packages': {
        'fixture.core': {'version': '1.0.0', 'sha256': 'a'*64}}}


@pytest.mark.parametrize('change', ['missing', 'extra', 'self', 'version'])
def test_closure_rejects_mismatch(change):
    value = lock()
    if change == 'missing': value['packages'] = {}
    elif change == 'version': value['packages']['fixture.core']['version'] = '2.0.0'
    else: value['packages']['fixture.child' if change == 'self' else 'fixture.other'] = dict(next(iter(value['packages'].values())))
    with pytest.raises(DempkgError): build.check_closure(value, {'fixture.core': '1.0.0'})


def test_closure_accepts_and_rejects_unknown_or_cycles():
    spec, closure = build.dependency_closure(TABLE, 'fixture.child')
    assert spec == TABLE[1] and closure == {'fixture.core': '1.0.0'}
    build.check_closure(lock(), closure)
    with pytest.raises(DempkgError): build.dependency_closure(TABLE, 'fixture.absent')
    rows = copy.deepcopy(TABLE)
    rows[0]['depends'] = ['child']
    with pytest.raises(DempkgError): build.dependency_closure(rows, 'fixture.child')
    rows[0]['depends'] = ['missing']
    with pytest.raises(DempkgError): build.dependency_closure(rows, 'fixture.child')


def test_selects_exact_hash_and_rejects_missing(tmp_path):
    good, other = tmp_path/'right.dempkg', tmp_path/'wrong.dempkg'
    good.write_bytes(b'right'); other.write_bytes(b'wrong')
    pins = {'fixture.core': {'version': '1.0.0', 'sha256': build.sha256(good)}}
    assert build.select_archives(tmp_path, pins) == {'fixture.core': good}
    pins['fixture.core']['sha256'] = '0'*64
    with pytest.raises(DempkgError): build.select_archives(tmp_path, pins)
    with pytest.raises(DempkgError): build.select_archives(tmp_path/'absent', {})


@pytest.mark.parametrize('change', ['name', 'version', 'runtime', 'pin'])
def test_archive_metadata_rejections(change):
    value = lock()
    info = {'manifest': {'package': 'fixture.core', 'version': '1.0.0', 'dem_runtime': RUNTIME['dem_runtime'],
                         'schema_version': 1}, 'pins': {}}
    build.check_archive('fixture.core', value['packages']['fixture.core'], info, value)
    if change == 'name': info['manifest']['package'] = 'fixture.other'
    elif change == 'version': info['manifest']['version'] = '2.0.0'
    elif change == 'runtime': info['manifest']['schema_version'] = 2
    else: info['pins'] = {'fixture.missing': '1.0.0'}
    with pytest.raises(DempkgError): build.check_archive('fixture.core', value['packages']['fixture.core'], info, value)


@pytest.mark.parametrize('change', ['status', 'missing', 'extra', 'digest'])
def test_install_report_rejections(change):
    report = {'status': 'passed', 'releases': [{'package': 'fixture.core', 'version': '1.0.0', 'content_digest': 'a'*64}]}
    build.check_install(report, lock())
    if change == 'status': report['status'] = 'failed'
    elif change == 'missing': report['releases'] = []
    elif change == 'extra': report['releases'].append(dict(report['releases'][0]))
    else: report['releases'][0]['content_digest'] = 'b'*64
    with pytest.raises(DempkgError): build.check_install(report, lock())


@pytest.mark.parametrize('change', ['removed', 'reassigned', 'uncatalogued', 'owner', 'not_created'])
def test_catalog_and_dependency_rows_rejections(change):
    before = {('symbol', 'old'): 1}
    after = {**before, ('symbol', 'new'): 2}
    catalog = {('symbol', 'new')}
    worker.check_rows(before, after, catalog, 2)
    if change == 'removed': del after[('symbol', 'old')]
    elif change == 'reassigned': after[('symbol', 'old')] = 2
    elif change == 'uncatalogued': after[('symbol', 'extra')] = 2
    elif change == 'owner': after[('symbol', 'new')] = None
    else: catalog.add(('proof', 'missing'))
    message = {'removed': 'existing row', 'reassigned': 'existing row', 'uncatalogued': 'outside catalog',
               'owner': 'wrong owner', 'not_created': 'target catalog mismatch'}[change]
    with pytest.raises(ValueError, match=message): worker.check_rows(before, after, catalog, 2)


def release(identity, name, published):
    return dict(id=identity, name=name, version='1.0.0', published=published, digest='a'*64 if published else None)


@pytest.mark.parametrize('change', ['no_target', 'extra', 'dependency', 'published'])
def test_release_set_rejections(change):
    old = [release(1, 'fixture.core', True)]
    new = old + [release(2, 'fixture.child', False)]
    assert worker.check_releases(old, new, 'fixture.child', '1.0.0') == 2
    if change == 'no_target': new = old
    elif change == 'extra': new.append(release(3, 'fixture.extra', False))
    elif change == 'dependency': new = new[1:]
    else: new[-1]['published'] = True
    message = {'no_target': 'exactly one', 'extra': 'exactly one', 'dependency': 'dependency releases',
               'published': 'published during seed'}[change]
    with pytest.raises(ValueError, match=message): worker.check_releases(old, new, 'fixture.child', '1.0.0')


@pytest.mark.parametrize('change', ['wrong_freeze', 'release_set'])
def test_publication_rejects_other_release(change):
    before = [release(1, 'fixture.core', True), release(2, 'fixture.child', False), release(3, 'fixture.other', False)]
    after = copy.deepcopy(before); after[1]['published'] = True
    worker.check_publication(before, after, 2)
    if change == 'wrong_freeze': after[2]['published'] = True
    else: after.pop()
    with pytest.raises(ValueError): worker.check_publication(before, after, 2)


def test_export_and_manifest_mismatch():
    worker.check_export('fixture.core', 'a', 'a')
    with pytest.raises(ValueError): worker.check_export('fixture.core', 'a', 'b')
    worker.check_depends({'fixture.core': '=1.0.0'}, {'fixture.core': '=1.0.0'})
    with pytest.raises(ValueError): worker.check_depends({}, {'fixture.core': '=1.0.0'})


@pytest.mark.parametrize('change', ['missing', 'extra', 'version'])
def test_target_archive_pins_match_lock(change):
    value = lock()
    manifest = {'dem_runtime': RUNTIME['dem_runtime'], 'schema_version': RUNTIME['export_schema_version']}
    pins = {'fixture.core': '1.0.0'}
    worker.check_target_archive(pins, manifest, value)
    if change == 'missing': pins.clear()
    elif change == 'extra': pins['fixture.other'] = '1.0.0'
    else: pins['fixture.core'] = '2.0.0'
    with pytest.raises(ValueError, match='target archive pins differ'):
        worker.check_target_archive(pins, manifest, value)


@pytest.mark.parametrize('field', ['dem_runtime', 'schema_version'])
def test_target_archive_runtime_matches_lock(field):
    value = lock()
    manifest = {'dem_runtime': RUNTIME['dem_runtime'], 'schema_version': RUNTIME['export_schema_version']}
    worker.check_target_archive({'fixture.core': '1.0.0'}, manifest, value)
    manifest[field] = 'other-runtime' if field == 'dem_runtime' else 2
    with pytest.raises(ValueError, match='target archive runtime differs'):
        worker.check_target_archive({'fixture.core': '1.0.0'}, manifest, value)


def test_empty_target_archive_pins_match_root_lock():
    value = lock()
    value['packages'] = {}
    worker.check_target_archive({}, {'dem_runtime': RUNTIME['dem_runtime'], 'schema_version': 1}, value)


def test_counts_use_writing_transaction_during_sqlite_spill(tmp_path):
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    engine = create_engine('sqlite+pysqlite:///' + (tmp_path/'spill.db').as_posix(),
                           connect_args={'timeout': 0.05})
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql('PRAGMA journal_mode=DELETE')
            connection.exec_driver_sql('CREATE TABLE payload (id INTEGER PRIMARY KEY, data TEXT NOT NULL)')
            connection.exec_driver_sql('CREATE TABLE other (value INTEGER)')
            connection.exec_driver_sql('INSERT INTO other VALUES (1), (2), (3)')
        with Session(engine) as session, session.begin():
            session.execute(text('PRAGMA cache_size=4'))
            session.execute(text('PRAGMA cache_spill=ON'))
            session.execute(text('INSERT INTO payload (data) VALUES (:data)'), [{'data': 'x'*4096} for _ in range(128)])
            assert worker.counts(session) == {'other': 3, 'payload': 128}
    finally:
        engine.dispose()


def test_repeat_and_tree_mismatch(tmp_path):
    first, second = tmp_path/'a', tmp_path/'b'
    first.write_bytes(b'a'); second.write_bytes(b'a')
    build.check_repeat(first, second)
    second.write_bytes(b'b')
    with pytest.raises(DempkgError): build.check_repeat(first, second)
    before = build.tree_digest(tmp_path)
    first.write_bytes(b'changed')
    with pytest.raises(DempkgError): build.check_tree(before, build.tree_digest(tmp_path))


def fixture_build(tmp_path, monkeypatch, *, prepare=False, fault=None):
    tree = tmp_path/'tree'; (tree/'dem').mkdir(parents=True); (tree/'scripts').mkdir()
    (tree/'scripts/import_packages.py').write_text('')
    archives = tmp_path/'archives'; archives.mkdir()
    source = archives/'dep.dempkg'; source.write_bytes(b'dep')
    value = lock(); value['packages']['fixture.core']['sha256'] = build.sha256(source)
    lock_path = tmp_path/'input.lock'; build.write_json(lock_path, value)
    output = tmp_path/'output'
    args = argparse.Namespace(command='build-package', package='fixture.child', tree=tree, package_table='fixture.table',
                              lock=lock_path, archives=archives, output=output, child_timeout=60, prepare_only=prepare)
    calls = []
    def fake(command, cwd, log, timeout):
        command = [str(part) for part in command]; calls.append(command)
        def argument(name): return Path(command[command.index(name)+1])
        if 'reconstruct' in command:
            report = {'status':'passed','releases':[dict(package='fixture.core',version='1.0.0',content_digest=build.sha256(source),l2_seconds=1)]}
            build.write_json(argument('--report'), report)
        else:
            mode = command[4]
            data = {'ok':True}
            if mode == 'describe': data.update(packages=TABLE, catalog={}, runtime=RUNTIME)
            elif mode == 'inspect-archive':
                path = next(Path(v) for v in command if v.endswith('.dempkg'))
                data['archives'] = [dict(path=str(path), manifest=dict(package='fixture.core', version='1.0.0',
                    dem_runtime=RUNTIME['dem_runtime'],schema_version=1),pins={})]
            elif mode == 'diff': data['difference'] = {'rows': {'symbols.jsonl': {'added':1,'missing':0}}}
            else:
                archive = argument('--result').parent/'target.dempkg'
                archive.write_bytes(b'other' if fault == 'repeat' and 'run-2' in str(archive) else b'same')
                data['target'] = {'path':str(archive),'sha256':build.sha256(archive)}
                if fault == 'tree': (tree/'changed.txt').write_text('changed')
            build.write_json(argument('--result'), data)
        return dict(command=command,cwd=str(cwd),exit_code=0,seconds=0)
    monkeypatch.setattr(build, 'run_child', fake)
    return args, calls


def test_orchestration_success_and_isolated_runs(tmp_path, monkeypatch):
    args, calls = fixture_build(tmp_path, monkeypatch)
    result = build.build_package(args)
    assert result['ok'] and result['repeat_equal'] and result['tree_unchanged']
    assert result['runs'][0]['seed']['target']['path'] != result['runs'][1]['seed']['target']['path']
    assert json.loads((args.output/'closure.lock').read_text())['packages']['fixture.child']['sha256'] == result['sha256']
    assert sum('reconstruct' in c for c in calls) == 2


def test_prepare_has_no_database_or_install(tmp_path, monkeypatch):
    args, calls = fixture_build(tmp_path, monkeypatch, prepare=True)
    result = build.build_package(args)
    assert result['ok'] and result['prepared_only'] and result['planned_children']
    assert not list(args.output.rglob('*.db')) and not any('reconstruct' in c for c in calls)


@pytest.mark.parametrize('fault', ['repeat', 'tree'])
def test_orchestration_rejects_changed_outputs(tmp_path, monkeypatch, fault):
    args, _ = fixture_build(tmp_path, monkeypatch, fault=fault)
    result = build.build_package(args)
    assert not result['ok'] and not (args.output/'closure.lock').exists()
    if fault == 'repeat': assert result['archive_difference']['rows']


def test_existing_output_is_untouched(tmp_path, monkeypatch):
    args, calls = fixture_build(tmp_path, monkeypatch)
    args.output.mkdir(); sentinel=args.output/'sentinel'; sentinel.write_bytes(b'keep')
    with pytest.raises(DempkgError, match='output already exists'): build.build_package(args)
    assert sentinel.read_bytes() == b'keep' and not calls


def test_child_uses_selected_tree_environment(tmp_path, monkeypatch):
    class Result: returncode = 0
    observed = {}
    def fake(command, **options): observed.update(options); return Result()
    monkeypatch.setattr(build.subprocess, 'run', fake)
    build.run_child(['python'], tmp_path, tmp_path/'log', 5)
    assert observed['cwd'] == tmp_path
    assert observed['env']['PYTHONPATH'] == str(tmp_path)
    assert observed['env']['PYTHONDONTWRITEBYTECODE'] == '1'


@pytest.mark.parametrize('fault', ['outside', 'loaded_tooling', 'outside_table', 'assignment'])
def test_worker_import_boundary(tmp_path, monkeypatch, fault):
    monkeypatch.setattr(worker.sys, 'modules', {name: module for name, module in worker.sys.modules.items()
                        if name != 'scripts.dempkg' and not name.startswith('scripts.dempkg.')})
    monkeypatch.setattr(worker.sys, 'meta_path', list(worker.sys.meta_path))
    modules = {name: SimpleNamespace(__name__=name, __file__=str(tmp_path/'module.py'))
               for name in ('dem', 'dem.db.seeds', 'scripts.import_packages', 'scripts.beta_base', 'fixture.table')}
    modules['fixture.table'].assign_public_releases = lambda session: None
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(worker.importlib, 'import_module', lambda name: modules[name])
    worker.checked_imports('fixture.table')
    if fault == 'outside': modules['dem'].__file__ = str(tmp_path.parent/'outside.py')
    elif fault == 'outside_table': modules['fixture.table'].__file__ = str(tmp_path.parent/'outside.py')
    elif fault == 'loaded_tooling': worker.sys.modules['scripts.dempkg.lockfile'] = object()
    else: modules['fixture.table'].assign_public_releases = None
    with pytest.raises(ValueError): worker.checked_imports('fixture.table')


def test_tooling_does_not_hardcode_foundation_names():
    for path in Path(build.__file__).parent.glob('*.py'):
        assert 'dem.public' not in path.read_text(encoding='utf-8'), path.name


def run_seed_boundary(tmp_path, action, *, weakened=False, tooling=True, legacy=False):
    tree = tmp_path / 'selected'
    for name in ('dem/__init__.py', 'dem/db/__init__.py', 'dem/db/seeds/__init__.py',
                 'scripts/__init__.py', 'scripts/import_packages.py', 'scripts/beta_base.py',
                 'scripts/dempkg/__init__.py', 'scripts/dempkg/lockfile.py'):
        if not tooling and name.startswith('scripts/dempkg/'):
            continue
        path = tree / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('', encoding='utf-8')
    (tree / 'table.py').write_text(
        'def assign_public_releases(session): pass\ndef seed():\n    ' + action + '\n', encoding='utf-8')
    script = (
        'import importlib.util\n'
        f'spec = importlib.util.spec_from_file_location("worker", {str(Path(worker.__file__).resolve())!r})\n'
        'worker = importlib.util.module_from_spec(spec)\nspec.loader.exec_module(worker)\n'
    )
    if legacy:
        script += ('worker.require(importlib.util.find_spec("scripts.dempkg") is None, '
                   '"tooling present")\n')
    script += 'table, paths = worker.checked_imports("table")\n'
    if weakened:
        script += ('worker.sys.meta_path.pop(0)\n'
                   'worker.check_no_tooling = lambda: None\n')
    script += 'table.seed()\nworker.check_no_tooling()\n'
    return subprocess.run([sys.executable, '-B', '-c', script], cwd=tree,
                          env={**os.environ, 'PYTHONPATH': str(tree)},
                          capture_output=True, text=True, timeout=20)


@pytest.mark.parametrize('action,rejected', [
    ('pass', False),
    ('import scripts.dempkg.lockfile', True),
    ('import sys; sys.modules["scripts.dempkg.lockfile"] = object()', True),
])
def test_seed_import_boundary_matrix(tmp_path, action, rejected):
    result = run_seed_boundary(tmp_path, action)
    assert (result.returncode != 0) == rejected, result.stderr
    if rejected:
        assert 'seed must not import scripts.dempkg' in result.stderr


def test_seed_import_boundary_mutation_is_detected(tmp_path):
    result = run_seed_boundary(tmp_path, 'import scripts.dempkg.lockfile', weakened=True)
    # The ordinary rejection assertion fails when both protections are removed.
    with pytest.raises(AssertionError):
        assert result.returncode != 0, result.stderr


@pytest.mark.parametrize('tooling,legacy,rejected', [
    (False, True, False), (False, False, False),
    (True, True, True), (True, False, False),
])
def test_old_new_tooling_presence_matrix(tmp_path, tooling, legacy, rejected):
    result = run_seed_boundary(tmp_path, 'pass', tooling=tooling, legacy=legacy)
    assert (result.returncode != 0) == rejected, result.stderr


@pytest.mark.parametrize('schema', [None, 3, True, '3', 3.0])
def test_describe_optional_schema_version(schema):
    rows = copy.deepcopy(TABLE)
    if schema is not None:
        for row in rows:
            row['schema_version'] = schema
    table = SimpleNamespace(PACKAGES=rows, PACKAGE_ENTITIES={
        row['phase']: {'package': row['key'], 'entities': {'symbol': [row['key']]}}
        for row in rows})
    if schema is None or type(schema) is int:
        result = worker.describe(table)
        assert set(result['catalog']) == {row['key'] for row in rows}
        assert result['packages'] == rows
        if schema is not None:
            assert result['runtime']['export_schema_version'] == schema
    else:
        with pytest.raises(ValueError, match='invalid package table rows'):
            worker.describe(table)


def test_describe_public_registry():
    from dem.db.seeds import public_packages
    result = worker.describe(public_packages)
    assert result['packages'] == list(public_packages.PACKAGES)
    assert result['runtime']['export_schema_version'] == public_packages.PACKAGES[0]['schema_version']
    assert set(result['catalog']) == {row['key'] for row in public_packages.PACKAGES}
    for row in public_packages.PACKAGES:
        target, closure = build.dependency_closure(result['packages'], row['name'])
        assert target == row
        assert set(closure) <= {package['name'] for package in public_packages.PACKAGES}


def test_worker_shared_variables_require_canonical_marker(engines):
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from dem.db.models import Symbol
    from dem.db.seed import seed_language
    from dem.services.shared_variable import ensure_shared_variable
    from dem.services.symbol import SymbolService
    from dem.types import SymbolTypeName

    with Session(engines()) as session:
        seed_language(session)
        service = SymbolService(session)
        kind = SymbolTypeName.FREE_TERM_VAR.value
        ordinary = service.register('ordinary', service.get_symbol_type_by_name(kind).id, 0)
        shared = ensure_shared_variable(session, 'shared', kind, 0)
        owners = worker.entity_owners(session, {'symbol': Symbol})
        assert ('symbol', ordinary.public_id) in owners
        assert ('symbol', shared.public_id) not in owners
        # An unmarked, unowned row still fails the exact catalog check.
        with pytest.raises(ValueError, match='outside catalog'):
            worker.check_rows({}, owners, set(), 1)
        assert session.scalar(select(Symbol).where(Symbol.id == shared.id)).release_id is None


def test_worker_shared_variable_filter_mutation(engines, monkeypatch):
    original = worker.entity_owners
    def weakened(session, models):
        return {identity: owner for identity, owner in original(session, models).items()
                if owner is not None}
    monkeypatch.setattr(worker, 'entity_owners', weakened)
    with pytest.raises(AssertionError):
        test_worker_shared_variables_require_canonical_marker(engines)
