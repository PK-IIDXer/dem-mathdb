"""Exercise the API image's nonempty migration round trip on PostgreSQL."""
from pathlib import Path
import runpy

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine


def test_api_image_nonempty_migration_roundtrip(seed_snapshot_factory, monkeypatch):
    repository = Path(__file__).resolve().parents[1]
    fixture = runpy.run_path(str(repository / ".github/scripts/migration_roundtrip.py"))
    with seed_snapshot_factory.empty_database_url() as url:
        monkeypatch.setenv("DEM_DATABASE_URL", url)
        config = Config(str(repository / "alembic.ini"))
        config.set_main_option("script_location", str(repository / "alembic"))

        def check(action):
            engine = create_engine(url)
            try:
                with engine.begin() as connection:
                    fixture[action](connection)
            finally:
                engine.dispose()

        command.upgrade(config, "20260910_0001")
        check("seed")
        command.upgrade(config, "head")
        check("check_head")
        command.downgrade(config, "20260910_0001")
        check("check_base")
        command.upgrade(config, "head")
        check("check_head")
