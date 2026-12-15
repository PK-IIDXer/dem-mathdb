"""Build a table-selected package twice inside a separate public runtime."""
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from .lockfile import read_lock_v2, to_v1
from .repository import DempkgError
from .scratch_db import planned_scratch_url, resolve_scratch_admin_url, temporary_postgres_database


def require(condition, message):
    if not condition:
        raise DempkgError(message)


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def tree_digest(tree):
    digest = hashlib.sha256()
    for path in sorted(tree.rglob('*')):
        relative = path.relative_to(tree)
        if {'__pycache__', '.pytest_cache'} & set(relative.parts):
            continue
        require(not path.is_symlink(), f"symlink in selected tree: {relative}")
        if path.is_file():
            name = relative.as_posix().encode('utf-8')
            digest.update(len(name).to_bytes(8, 'big'))
            digest.update(name)
            digest.update(bytes.fromhex(sha256(path)))
    return digest.hexdigest()


def dependency_closure(packages, name):
    by_name = {row['name']: row for row in packages}
    by_key = {row['key']: row for row in packages}
    require(name in by_name, f"package not in table: {name}")
    require(len(by_key) == len(packages) == len(by_name), "duplicate package table identity")
    active, closure = set(), {}
    def visit(row):
        require(row['key'] not in active, "cyclic package table")
        active.add(row['key'])
        for key in row['depends']:
            require(key in by_key, f"unknown dependency key: {key}")
            dependency = by_key[key]
            visit(dependency)
            closure[dependency['name']] = dependency['version']
        active.remove(row['key'])
    visit(by_name[name])
    return by_name[name], dict(sorted(closure.items()))


def check_closure(lock, closure):
    require(set(lock['packages']) == set(closure), "lock packages differ from dependency closure")
    for name, version in closure.items():
        require(lock['packages'][name]['version'] == version, f"table/lock version mismatch: {name}")


def select_archives(directory, packages):
    files = {}
    if directory is not None:
        require(directory.is_dir(), "archive directory does not exist")
        for path in sorted(directory.glob('*.dempkg')):
            files.setdefault(sha256(path), path)
    selected = {}
    for name, pin in packages.items():
        require(pin['sha256'] in files, f"no archive matching pinned SHA-256: {name}")
        selected[name] = files[pin['sha256']]
    return selected


def check_archive(name, pin, info, lock):
    manifest = info['manifest']
    require((manifest['package'], manifest['version']) == (name, pin['version']),
            f"archive manifest identity mismatch: {name}")
    require({'dem_runtime': manifest['dem_runtime'], 'export_schema_version': manifest['schema_version']} == lock['runtime'],
            f"archive runtime mismatch: {name}")
    for dependency, version in info['pins'].items():
        require(dependency in lock['packages'] and lock['packages'][dependency]['version'] == version,
                f"archive dependency pin mismatch: {name} -> {dependency}")


def check_install(report, lock):
    require(report.get('status') == 'passed', "install report did not pass")
    rows = report.get('releases', [])
    expected = {(name, pin['version'], pin['sha256']) for name, pin in lock['packages'].items()}
    actual = {(r['package'], r['version'], r['content_digest']) for r in rows}
    require(len(rows) == len(expected) and actual == expected, "installed release set or digest differs from lock")


def check_repeat(first, second):
    require(first.read_bytes() == second.read_bytes(), "two build archives differ")


def check_tree(before, after):
    require(before == after, "selected tree changed during build")


def run_child(command, tree, log, timeout):
    env = {**os.environ, 'PYTHONPATH': str(tree), 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONIOENCODING': 'utf-8'}
    record = {'command': [str(part) for part in command], 'cwd': str(tree), 'timeout': timeout}
    start = time.perf_counter()
    with log.open('w', encoding='utf-8') as stream:
        try:
            child = subprocess.run(command, cwd=tree, env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=timeout)
            record['exit_code'] = child.returncode
        except subprocess.TimeoutExpired:
            record.update(exit_code=None, timed_out=True)
    record['seconds'] = time.perf_counter() - start
    return record


def build_package(args):
    output, tree = args.output.resolve(), args.tree.resolve()
    # Never write even a failure report into an existing destination.
    require(not output.exists(), "output already exists")
    require(not output.is_relative_to(tree), "output must be outside selected tree")
    require((tree/'dem').is_dir() and (tree/'scripts/import_packages.py').is_file(), "invalid selected tree")
    require(math.isfinite(args.child_timeout) and args.child_timeout > 0, "child timeout must be positive and finite")
    report = {'ok': False, 'arguments': {key: str(value) if isinstance(value, Path) else value for key, value in vars(args).items()},
              'tree': str(tree), 'children': [], 'runs': [], 'stage': 'input'}
    output.mkdir(parents=True, exist_ok=False)
    def save(): write_json(output/'result.json', report)
    worker_dir = output/'worker'
    worker_dir.mkdir()
    worker = worker_dir/'tree_worker.py'
    shutil.copyfile(Path(__file__).with_name('tree_worker.py'), worker)
    def child(label, command):
        record = run_child(command, tree, output/(label+'.log'), args.child_timeout)
        report['children'].append(record)
        save()
        return record
    def call(mode, label, *options, result_path=None):
        destination = result_path if result_path is not None else output/(label+'.json')
        command = [sys.executable, '-X', 'utf8', worker, mode, '--package-table', args.package_table,
                   '--result', destination, *options]
        record = child(label, command)
        value = json.loads(destination.read_text(encoding='utf-8')) if destination.exists() else {}
        if record['exit_code'] != 0 or not value.get('ok'):
            report['worker_failure'] = value
            raise DempkgError(f"worker {mode} failed: {value.get('error', 'see child log')}")
        return value
    try:
        report['stage'] = 'describe'
        described = call('describe', 'describe')
        report['description'] = described
        spec, closure = dependency_closure(described['packages'], args.package)
        read_lock_v2({'schema_version': 2, 'runtime': described['runtime'], 'packages': {
            row['name']: {'version': row['version'], 'sha256': '0'*64} for row in described['packages']}})
        report.update(package=spec, dependency_closure=closure)
        report['stage'] = 'lock'
        require(args.lock is not None or not closure, "dependencies require a v2 lock")
        lock = read_lock_v2(args.lock) if args.lock is not None else {
            'schema_version': 2, 'runtime': described['runtime'], 'packages': {}}
        check_closure(lock, closure)
        require(lock['runtime'] == described['runtime'], "lock runtime differs from selected tree")
        write_json(output/'input.lock', lock)
        report['stage'] = 'archives'
        selected = select_archives(args.archives, lock['packages'])
        staged = output/'checked-deps'
        staged.mkdir()
        copies = {}
        for name, source in selected.items():
            destination = staged/(lock['packages'][name]['sha256']+'.dempkg')
            shutil.copyfile(source, destination)
            require(sha256(destination) == lock['packages'][name]['sha256'], f"archive changed while copying: {name}")
            copies[name] = destination
        if copies:
            inspection = call('inspect-archive', 'inspect', *copies.values())
            infos = {Path(row['path']).resolve(): row for row in inspection['archives']}
            for name, destination in copies.items():
                check_archive(name, lock['packages'][name], infos[destination], lock)
        report['selected_archives'] = {name: {'source': str(selected[name]), 'copy': str(path), 'sha256': sha256(path)}
                                       for name, path in copies.items()}
        scratch_admin_url = resolve_scratch_admin_url(getattr(args, 'scratch_admin_url', None))
        report['tree_hash'] = tree_digest(tree)
        report['planned_children'] = []
        for number in (1, 2):
            run = output/f'run-{number}'
            planned_url = planned_scratch_url(scratch_admin_url, f'dempkg_build_{number}_ephemeral')
            if closure:
                report['planned_children'].append([str(sys.executable), '-X', 'utf8', '-m', 'scripts.import_packages',
                    'reconstruct', str(run/'v1.lock'), '--archives', str(run/'deps'), '--database-url', planned_url, '--report', str(run/'install.json')])
            report['planned_children'].append([str(sys.executable), '-X', 'utf8', str(worker), 'seed', '--package-table', args.package_table,
                '--key', spec['key'], '--database-url', planned_url, '--lock', str(output/'input.lock'), '--result', str(run/'worker.json')])
        if args.prepare_only:
            report.update(ok=True, stage='prepared', prepared_only=True)
            save()
            return report
        for number in (1, 2):
            report['stage'] = f'run-{number}'
            run = output/f'run-{number}'
            run.mkdir()
            deps = run/'deps'
            deps.mkdir()
            for name, source in copies.items():
                destination = deps/source.name
                shutil.copyfile(source, destination)
                require(sha256(destination) == lock['packages'][name]['sha256'], f"dependency copy digest mismatch: {name}")
            write_json(run/'v1.lock', to_v1(lock))
            with temporary_postgres_database(scratch_admin_url, prefix=f'dempkg_build_{number}_') as url:
                if closure:
                    install_command = [
                        str(sys.executable), '-X', 'utf8', '-m', 'scripts.import_packages',
                        'reconstruct', str(run/'v1.lock'), '--archives', str(run/'deps'),
                        '--database-url', url, '--report', str(run/'install.json'),
                    ]
                    installed = child(f'install-{number}', install_command)
                    require(installed['exit_code'] == 0, "public importer rejected dependencies; see install log")
                    installation = json.loads((run/'install.json').read_text(encoding='utf-8'))
                    check_install(installation, lock)
                else:
                    installation = {'status': 'passed', 'releases': [], 'skipped': 'no dependencies; worker migrates empty database'}
                    write_json(run/'install.json', installation)
                outcome = call('seed', f'seed-{number}', '--database-url', url,
                               '--key', spec['key'], '--lock', output/'input.lock', result_path=run/'worker.json')
            report['runs'].append({'install': installation, 'seed': outcome})
            save()
        report['stage'] = 'repeat'
        first, second = [Path(run['seed']['target']['path']) for run in report['runs']]
        if first.read_bytes() != second.read_bytes():
            report['archive_difference'] = call('diff', 'difference', first, second)['difference']
        check_repeat(first, second)
        check_tree(report['tree_hash'], tree_digest(tree))
        destination = output/f"{spec['name']}@{spec['version']}.dempkg"
        shutil.copyfile(first, destination)
        digest = sha256(destination)
        result_lock = {**lock, 'packages': {**lock['packages'], spec['name']: {'version': spec['version'], 'sha256': digest}}}
        read_lock_v2(result_lock)
        write_json(output/'closure.lock', result_lock)
        report.update(ok=True, stage='complete', archive=str(destination), sha256=digest,
                      repeat_equal=True, tree_unchanged=True, closure_lock=str(output/'closure.lock'))
    except Exception as exc:
        report.update(ok=False, error=str(exc), error_type=type(exc).__name__)
    save()
    return report
