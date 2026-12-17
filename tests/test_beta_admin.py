"""Full-corpus PostgreSQL lifecycle tests (build/reset/backup/restore/tampered dump)."""
import json
from datetime import datetime, timezone
import subprocess
import sys

import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from dem.db.models import PackageRelease
from dem.db.package_triggers import create_published_triggers
from scripts import beta_base
from scripts.beta_admin import AdminError, BetaAdmin, Names, next_reset

from beta_admin_support import (  # noqa: F401
    ADMIN_URL,
    bootstrap,
    live_engine,
    operator,
    pg_bin,
    snapshot_dump,
    tags,
    user_write,
)
from beta_fixture import base_phase

SEED_PHASE = base_phase()


def test_build_reset_backup_restore_and_readonly_status(operator, tmp_path):
    admin = operator
    bootstrap(admin)
    before = admin.execute("status")
    assert not before["databases"]["base"]["allow_connections"]
    assert before["databases"]["live"]["published_releases"] == before["databases"]["base"]["published_releases"]
    user_write(admin, "before-backup")
    admin.execute("backup")
    dump = admin._backup_files("backup")[-1]
    user_write(admin, "after-backup")
    assert admin.execute("restore", file=dump)["mode"] == "restore"
    admin.execute("reset finish")
    assert "before-backup" in tags(admin) and "after-backup" not in tags(admin)
    reference = json.loads(admin._reference_path.read_text())
    engine = live_engine(admin)
    try:
        assert beta_base.verify(engine, live_releases=reference["releases"])["ok"]
        assert not beta_base.verify(engine)["checks"]["ownership"]["ok"]
        statements = []
        event.listen(admin.engine, "before_cursor_execute", lambda c, cursor, s, p, ctx, many: statements.append(s))
        state = admin.execute("status")
        assert state["latest_backup"] == dump.name and state["reset"]["next_reset_at"]
        assert not any(s.lstrip().split()[0] in {"CREATE", "ALTER", "DROP", "INSERT", "UPDATE", "DELETE"} for s in statements)
        reference_path = tmp_path / "base.json"
        reference_path.write_text(json.dumps(reference))
        result = subprocess.run([sys.executable, "-m", "scripts.beta_base", "verify", "--database-url", engine.url.render_as_string(hide_password=False), "--live", "--base-json", str(reference_path)], capture_output=True, text=True, timeout=180)
        assert result.returncode == 0 and json.loads(result.stdout)["ok"]
    finally:
        engine.dispose()
    admin.execute("reset prepare")
    admin.execute("reset swap")
    admin.execute("reset finish")
    assert "before-backup" not in tags(admin)


def test_disabled_beta_does_nothing(operator, monkeypatch):
    admin = operator
    monkeypatch.delenv("DEM_BETA")
    with pytest.raises(AdminError, match="DEM_BETA"):
        admin.execute("build-base")
    assert not admin.settings.state_dir.exists() and not admin.settings.flag_dir.exists()
    monkeypatch.setenv("DEM_BETA", "1")


def test_tampered_dump_with_forged_digest_never_becomes_live(operator):
    admin = operator
    bootstrap(admin)
    with admin._operation():
        engine = admin._data_engine(admin.names.name("live"))
        try:
            with engine.begin() as connection:
                connection.exec_driver_sql("DROP TRIGGER published_theorem_update ON theorem")
                connection.exec_driver_sql("DROP TRIGGER published_package_release_update ON package_release")
                connection.exec_driver_sql("UPDATE theorem SET description='tampered backup' WHERE id=(SELECT MIN(id) FROM theorem)")
            with Session(engine) as session, session.begin():
                for rid, digest in beta_base.archive_digests(session).items():
                    session.get(PackageRelease, rid).content_digest = digest
            with engine.begin() as connection:
                # Lifecycle fixture uses one local role for owner and app. Its
                # app ACL reset also removed TRIGGER from that same role; only
                # this deliberate tampering helper grants it back to rebuild
                # the original guards before exporting the adversarial dump.
                connection.exec_driver_sql(f"GRANT TRIGGER ON ALL TABLES IN SCHEMA public TO {admin._quote(admin.settings.owner)}")
                create_published_triggers(connection)
            assert beta_base.verify(engine)["ok"]
        finally:
            engine.dispose()
        dump = admin._dump(admin.names.name("live"), "backup", 7)
    admin.execute("reset prepare")
    admin.execute("reset swap")
    admin.execute("reset finish")
    user_write(admin, "must-survive-rejected-restore")
    with pytest.raises(AdminError, match="verification failed|differs"):
        admin.execute("restore", file=dump)
    assert "must-survive-rejected-restore" in tags(admin) and not admin._flag.exists()


def test_names_schedule_and_cli_secret_redaction(operator, monkeypatch, capsys):
    from dataclasses import replace
    with pytest.raises(AdminError, match="unsupported connection overrides"):
        BetaAdmin(replace(operator.settings, admin_url=ADMIN_URL + "?dbname=unrelated_database"))
    with pytest.raises(AdminError):
        Names("postgres")
    with pytest.raises(AdminError):
        operator._database("unrelated_database")
    with monkeypatch.context() as scoped:
        scoped.setattr(operator, "url", operator.url.set(password="test-only-sentinel"))
        scoped.setattr(operator, "_require", lambda name: None)
        for app in (False, True):
            engine = operator._data_engine(operator.names.name("live"), app=app)
            assert engine.url.password is None
            engine.dispose()
    now = datetime(2026, 10, 25, 20, tzinfo=timezone.utc)
    assert next_reset(now, "Mon 04:00 Asia/Tokyo") == "2026-11-01T19:00:00+00:00"
    assert next_reset(datetime(2026, 11, 1, 5, 15, tzinfo=timezone.utc), "Sun 01:30 America/New_York") == "2026-11-01T05:30:00+00:00"
    assert next_reset(datetime(2026, 11, 1, 6, 15, tzinfo=timezone.utc), "Sun 01:30 America/New_York") == "2026-11-08T06:30:00+00:00"
    with pytest.raises(AdminError, match="does not exist"):
        next_reset(datetime(2026, 3, 7, tzinfo=timezone.utc), "Sun 02:30 America/New_York")
    from scripts.beta_admin import main
    monkeypatch.delenv("DEM_BETA")
    monkeypatch.setenv("DEM_BETA_ADMIN_DATABASE_URL", "postgresql://secret:do-not-print" + "@host/postgres")
    assert main(["status"]) == 1
    output = capsys.readouterr().out
    assert "secret" not in output and "do-not-print" not in output
    monkeypatch.setenv("DEM_BETA", "1")


def test_real_role_permissions_require_createrole(operator):
    with operator.engine.connect() as connection:
        privileged = connection.scalar(text("SELECT rolsuper OR rolcreaterole FROM pg_roles WHERE rolname=current_user"))
    if not privileged:
        pytest.skip("dem_dev has no CREATEROLE/SUPERUSER; role creation, timeouts and actual API-role DDL denials require staging")
    pytest.skip("Local role/authentication changes are excluded; run production role and permission probes in staging")
