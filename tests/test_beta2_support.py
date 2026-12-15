"""Commit monitoring, clone teardown and pagination checks without the seed."""

import json
import os
import warnings
from types import SimpleNamespace

import pytest
from psycopg.errors import InvalidCatalogName
from sqlalchemy import create_engine, make_url
from sqlalchemy.exc import ProgrammingError

import beta2_support
import test_beta_tutorial as tutorial
from beta2_support import no_committed_writes
from conftest import PostgreSQLSeedSnapshotFactory


@pytest.fixture
def engine():
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE items (value INTEGER)")
            connection.exec_driver_sql("INSERT INTO items VALUES (1)")
        yield engine
    finally:
        engine.dispose()


def test_select_commit_is_allowed(engine):
    with no_committed_writes(engine), engine.begin() as connection:
        assert connection.exec_driver_sql("-- read only\nSELECT value FROM items").scalar_one() == 1


@pytest.mark.parametrize("close", [False, True])
def test_rollback_clears_writes(engine, close):
    with no_committed_writes(engine):
        with engine.connect() as connection:
            connection.exec_driver_sql("INSERT INTO items VALUES (2)")
            if not close:
                connection.rollback()
                connection.exec_driver_sql("SELECT 1")
                connection.commit()
        with engine.begin() as connection:
            assert connection.exec_driver_sql("SELECT value FROM items").scalar_one() == 1


@pytest.mark.parametrize("statement", [
    "INSERT INTO items VALUES (2)",
    "UPDATE items SET value = 2",
    "DELETE FROM items",
    "WITH new_value(value) AS (SELECT 2) INSERT INTO items SELECT value FROM new_value",
    " /* first */ -- second\n /* third */ insert INTO items VALUES (2)",
    "REPLACE INTO items VALUES (2)",
    "CREATE TABLE extra (value INTEGER)",
])
def test_commit_reports_the_statement(engine, statement):
    with pytest.raises(AssertionError) as caught:
        with no_committed_writes(engine), engine.begin() as connection:
            connection.exec_driver_sql("BEGIN")
            connection.exec_driver_sql(statement)
    assert repr(statement) in str(caught.value)


def test_sqlite_legacy_cte_write_can_commit_before_sqlalchemy_rollback(engine):
    statement = "WITH new_value(value) AS (SELECT 2) INSERT INTO items SELECT value FROM new_value"
    with pytest.raises(AssertionError, match="WITH new_value"):
        with no_committed_writes(engine), engine.connect() as connection:
            connection.exec_driver_sql(statement)
            connection.rollback()
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT max(value) FROM items").scalar_one() == 2


@pytest.mark.parametrize("exit_with_error", [False, True])
def test_listeners_are_removed(engine, exit_with_error):
    events = ("after_cursor_execute", "commit", "rollback")
    original = [tuple(getattr(engine.dispatch, name)) for name in events]
    if exit_with_error:
        with pytest.raises(RuntimeError, match="request error"):
            with no_committed_writes(engine):
                raise RuntimeError("request error")
    else:
        with no_committed_writes(engine):
            pass
    assert [tuple(getattr(engine.dispatch, name)) for name in events] == original


@pytest.fixture
def pg_factory(monkeypatch):
    monkeypatch.setattr(PostgreSQLSeedSnapshotFactory, '__post_init__', lambda self: None)
    factory = PostgreSQLSeedSnapshotFactory('0123456789abcdef0123', run_id='deadbeef', worker_id='gw0')
    databases = set()
    factory._database_exists = databases.__contains__
    factory._create_database = lambda name, template: databases.add(name)
    factory._drop_database = databases.remove
    factory._database_blockers = lambda name: []
    factory.admin_engine = SimpleNamespace(dispose=lambda: None)
    return factory


@pytest.mark.parametrize('drop_on_teardown,peak,dropped,remaining', [
    (True, 1, 5, 0),
    (False, 5, 0, 5),
], ids=['drop', 'retain-mutation'])
def test_worker_clone_metrics(pg_factory, tmp_path, monkeypatch, drop_on_teardown, peak, dropped, remaining):
    monkeypatch.setenv('DEM_TEST_PG_METRICS_DIR', str(tmp_path))
    pg_factory.template_build_metrics.append({'phase': 'public_core', 'seconds': 1.25})
    names = []
    for index in range(5):
        phase = f'beta2_{index}'
        names.append(pg_factory._worker_database(phase, 'template'))
        if drop_on_teardown:
            pg_factory.drop_worker_database(phase)

    live_before_close = sum(map(pg_factory._database_exists, names))
    pg_factory.close()
    (metrics_file,) = tmp_path.glob('*.json')
    metrics = json.loads(metrics_file.read_bytes())
    assert metrics == {
        'fingerprint': pg_factory.fingerprint,
        'run_id': pg_factory.run_id,
        'worker_id': pg_factory.worker_id,
        'pid': os.getpid(),
        'copy_count': 5,
        'copy_seconds': sum(copy['seconds'] for copy in pg_factory.clone_metrics),
        'copies': pg_factory.clone_metrics,
        'template_build_count': 1,
        'template_build_seconds': 1.25,
        'template_builds': pg_factory.template_build_metrics,
        'peak_worker_databases': peak,
        'dropped_worker_count': dropped,
        'active_worker_databases_at_close': remaining,
    }
    assert live_before_close == remaining
    assert not any(map(pg_factory._database_exists, names))


@pytest.mark.parametrize('wrapped', [False, True])
def test_worker_drop_missing_database_is_clean(pg_factory, monkeypatch, wrapped):
    name = pg_factory._worker_database('beta2', 'template')
    pg_factory._drop_database(name)

    def drop_missing(name):
        error = InvalidCatalogName(name)
        if wrapped:
            raise ProgrammingError('DROP DATABASE', None, error)
        raise error

    monkeypatch.setattr(pg_factory, '_drop_database', drop_missing)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        assert pg_factory.drop_worker_database('beta2')
        assert not pg_factory.drop_worker_database('beta2')
    assert caught == []
    assert pg_factory.worker_names == {}
    assert pg_factory.dropped_worker_count == 1


def test_worker_drop_failure_warns_and_retries_at_close(pg_factory, monkeypatch):
    monkeypatch.delenv('DEM_TEST_PG_METRICS_DIR', raising=False)
    name = pg_factory._worker_database('beta2', 'template')
    drop_database = pg_factory._drop_database
    attempts = []

    def drop_on_retry(database):
        attempts.append(database)
        if len(attempts) == 1:
            raise RuntimeError('database busy')
        drop_database(database)

    monkeypatch.setattr(pg_factory, '_drop_database', drop_on_retry)
    with pytest.warns(RuntimeWarning, match=r"worker database 'beta2' teardown: .*database busy"):
        assert not pg_factory.drop_worker_database('beta2')
    assert pg_factory.worker_names == {'beta2': name}
    assert pg_factory.dropped_worker_count == 0

    pg_factory.close()

    assert attempts == [name, name]
    assert pg_factory.worker_names == {}
    assert not pg_factory._database_exists(name)


def test_base_api_drops_clone_when_engine_creation_fails(pg_factory, monkeypatch):
    bind = SimpleNamespace(dialect=SimpleNamespace(name='postgresql'), url=make_url('postgresql://'))
    request = SimpleNamespace(module=SimpleNamespace(SEED_PHASE='public_core'))
    session = SimpleNamespace(get_bind=lambda: bind)
    factory = SimpleNamespace(postgresql=pg_factory)
    monkeypatch.setattr(pg_factory, 'get', lambda phase: 'template')

    def fail_create_engine(url):
        assert pg_factory._database_exists(url.database)
        raise RuntimeError('cannot create the engine')

    monkeypatch.setattr(beta2_support, 'create_engine', fail_create_engine)
    fixture = beta2_support.base_api.__wrapped__(request, session, factory, monkeypatch)
    with pytest.raises(RuntimeError, match='cannot create the engine'):
        next(fixture)

    assert pg_factory.worker_names == {}
    assert pg_factory.dropped_worker_count == 1
    assert not pg_factory._database_exists(pg_factory.clone_metrics[0]['database'])


@pytest.fixture
def paged_requests(monkeypatch):
    def install(path, *responses):
        pending = iter(responses)
        calls = []

        def request(method, current_path):
            assert method == 'GET'
            assert current_path == path or current_path.startswith(path + ('&' if '?' in path else '?'))
            calls.append(current_path)
            return next(pending)

        monkeypatch.setattr(tutorial, 'request', request)
        return calls

    return install


@pytest.mark.parametrize('path,next_path', [
    ('/theorems?limit=500', '/theorems?limit=500&cursor=NTAw%3D'),
    ('/theorems', '/theorems?cursor=NTAw%3D'),
])
def test_all_pages_follows_cursor(paged_requests, path, next_path):
    first, second = {'id': 500}, {'id': 573}
    calls = paged_requests(path, (200, [first], {b'X-NeXt-CuRsOr': b'NTAw='}), (200, [second], {}))
    assert tutorial.all_pages(path) == [first, second]
    assert calls == [path, next_path]


@pytest.mark.parametrize('surface,last_row,shown', [
    ('page', {'id': 573, 'name': 'tutorial-hidden'}, 573),
    ('page', {'id': 572, 'name': 'other theorem'}, 573),
    ('tags-page', {'id': 573, 'name': 'system:onboarding'}, 573),
], ids=['hidden-on-page-two', 'shown-missing', 'reserved-tag-on-page-two'])
def test_discovery_checks_later_pages(paged_requests, surface, last_row, shown):
    path = '/tags?limit=500' if surface == 'tags-page' else '/theorems?limit=500'
    calls = paged_requests(path, (200, [{'id': 500}], {b'x-next-cursor': b'NTAw='}), (200, [last_row], {}))
    example = dict(shown=shown, formula=1, axiom=1, shown_proof=1, note=1, system=1)
    with pytest.raises(AssertionError):
        tutorial.test_tutorial_discovery_surfaces(example, surface)
    assert calls == [path, path + '&cursor=NTAw%3D']


@pytest.mark.parametrize('second_page,max_pages,error', [
    ((200, [{'id': 2}], {b'x-next-cursor': b'MQ=='}), 3, 'repeated cursor'),
    ((200, [{'id': 1}], {}), 3, 'strictly increasing'),
    ((200, [{'id': 0}], {}), 3, 'strictly increasing'),
    ((503, [], {}), 3, '503'),
    ((200, [{'id': 2}], {}), 1, 'exceeded 1 pages'),
], ids=['cursor-loop', 'duplicate-id', 'decreasing-id', 'bad-status', 'page-limit'])
def test_all_pages_rejects_invalid_pagination(paged_requests, second_page, max_pages, error):
    path = '/theorems?limit=1'
    paged_requests(path, (200, [{'id': 1}], {b'x-next-cursor': b'MQ=='}), second_page)
    with pytest.raises(AssertionError, match=error):
        tutorial.all_pages(path, max_pages=max_pages)
