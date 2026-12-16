"""Beta admin lifecycle/plumbing failure-injection tests on public_demo (B-PG3 / SR-D15)."""
import pytest
from sqlalchemy import Engine, event, text

from scripts.beta_admin import AdminError

from beta_admin_support import (  # noqa: F401
    bootstrap,
    live_engine,
    operator,
    pg_bin,
    snapshot_dump,
    tags,
    user_write,
)

SEED_PHASE = "public_demo"


@pytest.mark.parametrize("stage", ["after_validation", "after_first_rename", "after_swap", "before_drop_old"])
def test_failed_base_rebuild_preserves_original(operator, stage):
    admin = operator
    bootstrap(admin)
    reference = admin._reference_path.read_bytes()
    before = admin.execute("status")

    def fail(at):
        if at == stage:
            raise RuntimeError("injected base failure")

    admin.hook = fail
    with pytest.raises(RuntimeError):
        admin.execute("build-base")
    assert admin._reference_path.read_bytes() == reference
    after = admin.execute("status")
    for kind in ("base", "live"):
        assert after["databases"][kind]["marker"] == before["databases"][kind]["marker"]


def test_prepare_validation_failure_removes_next_and_flag(operator, monkeypatch):
    from scripts import beta_admin

    admin = operator
    bootstrap(admin)
    user_write(admin, "preserve-prepare-failure")

    monkeypatch.setattr(beta_admin.beta_base, "verify", lambda *args, **kwargs: {"ok": False, "checks": {}})
    with pytest.raises(AdminError, match="verification failed"):
        admin.execute("reset prepare")
    assert "preserve-prepare-failure" in tags(admin) and not admin._flag.exists()
    with admin._operation():
        assert admin._info(admin.names.name("live_next")) is None

    def replace_flag_and_reject(*args, **kwargs):
        admin._flag.write_text("external-maintenance-token", encoding="utf-8")
        return {"ok": False, "checks": {}}

    monkeypatch.setattr(beta_admin.beta_base, "verify", replace_flag_and_reject)
    with pytest.raises(AdminError, match="maintenance marker was replaced"):
        admin.execute("reset prepare")
    assert admin._flag.read_text(encoding="utf-8") == "external-maintenance-token"
    admin._flag.unlink()
    with admin._operation():
        assert admin._info(admin.names.name("live_next")) is None


def test_failed_permission_probe_stops_preparation(operator):
    admin = operator
    bootstrap(admin)
    # Legacy privileges must also roll back if permission setup fails halfway.
    with admin._operation():
        admin.control.exec_driver_sql(f"GRANT TEMPORARY ON DATABASE {admin._database(admin.names.name('live'))} TO {admin._quote(admin.settings.app)}")

    def database_acl():
        engine = live_engine(admin)
        try:
            with engine.connect() as connection:
                return connection.scalar(text("SELECT datacl::text FROM pg_database WHERE datname=current_database()"))
        finally:
            engine.dispose()

    previous_acl = database_acl()

    def fail_grant(connection, cursor, statement, parameters, context, many):
        if statement.startswith("GRANT USAGE ON SCHEMA public"):
            raise RuntimeError("injected grant failure")

    event.listen(Engine, "before_cursor_execute", fail_grant)
    try:
        with pytest.raises(RuntimeError, match="grant failure"), admin._operation():
            admin._grant(admin.names.name("live"))
    finally:
        event.remove(Engine, "before_cursor_execute", fail_grant)
    assert database_acl() == previous_acl
    user_write(admin, "preserve-permission-failure")
    admin.permission_probe = lambda name: {"ok": False}
    with pytest.raises(AdminError, match="permission verification"):
        admin.execute("reset prepare")
    assert "preserve-permission-failure" in tags(admin) and not admin._flag.exists()


@pytest.mark.parametrize("stage", ["after_first_rename", "after_swap", "before_drop_old", "dump"])
def test_swap_failure_preserves_live_and_status(operator, stage, monkeypatch):
    admin = operator
    bootstrap(admin)
    user_write(admin, "preserve-swap-failure")
    old_status = admin.settings.status_file.read_bytes()
    old_marker = admin.execute("status")["databases"]["live"]["marker"]
    admin.execute("reset prepare")
    if stage == "dump":
        monkeypatch.setattr(admin, "_utility", lambda *args: (_ for _ in ()).throw(AdminError("injected pg_dump failure")))
    else:
        admin.hook = lambda at: (_ for _ in ()).throw(RuntimeError("injected swap failure")) if at == stage else None
    with pytest.raises((RuntimeError, AdminError)):
        admin.execute("reset swap")
    assert "preserve-swap-failure" in tags(admin)
    assert admin.execute("status")["databases"]["live"]["marker"] == old_marker
    assert admin.settings.status_file.read_bytes() == old_status
    assert admin._flag.exists()
    admin.execute("reset finish")
    with admin._operation():
        assert admin._info(admin.names.name("live_old")) is None and admin._info(admin.names.name("live_next")) is None


def test_wrong_marker_refuses_every_write(operator):
    admin = operator
    bootstrap(admin)
    with admin._operation():
        name = admin.names.name("live_next")
        admin._create(name, "dem-beta:live:" + "a" * 40 + ":2026-01-01T00:00:00+00:00")
        admin._comment(name, "some-other-application")
    original = admin._reference_path.read_bytes()
    try:
        with pytest.raises(AdminError, match="marker"):
            admin.execute("reset prepare")
        assert not admin._flag.exists() and admin._reference_path.read_bytes() == original
    finally:
        with admin.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            connection.exec_driver_sql(f"COMMENT ON DATABASE {admin._quote(name)} IS 'dem-beta:live:{'a'*40}:2026-01-01T00:00:00+00:00'")


def test_active_api_connection_prevents_swap(operator):
    admin = operator
    bootstrap(admin)
    user_write(admin, "preserve-active-api")
    admin.execute("reset prepare")
    engine = live_engine(admin)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
            with pytest.raises(AdminError, match="API connections"):
                admin.execute("reset swap")
        assert "preserve-active-api" in tags(admin)
        with admin._operation():
            assert admin._info(admin.names.name("live_next")) is None
        admin.execute("reset finish")
        admin.execute("reset prepare")
        assert admin.execute("reset swap")["swapped"]
        admin.execute("reset finish")
    finally:
        engine.dispose()


def test_backup_retention_only_removes_tool_filenames(operator):
    admin = operator
    bootstrap(admin)
    directory = admin.settings.backup_dir
    directory.mkdir(exist_ok=True)
    for index in range(8):
        (directory / f"dem-beta-backup-20260101T00000000000{index}Z-12345678.dump").write_bytes(b"old test dump")
    unrelated = directory / "important.dump"
    unrelated.write_bytes(b"keep")
    admin.execute("backup")
    assert len(admin._backup_files("backup")) == 7 and unrelated.read_bytes() == b"keep"
    admin.execute("reset prepare")
    admin.execute("reset swap")
    admin.execute("reset finish")
    assert len(admin._backup_files("preswap")) == 1
