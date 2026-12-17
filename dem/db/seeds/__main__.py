"""Build the public A-only seed in PostgreSQL ``DEM_DATABASE_URL``."""

from __future__ import annotations

import os

from dem.api import DemApi
from dem.db.seeds import seed_all


def _database_url() -> str:
    url = os.environ.get("DEM_DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("DEM_DATABASE_URL is required and must be a PostgreSQL URL")
    return url


def main() -> None:
    api = DemApi.from_url(_database_url())
    try:
        with api.transaction() as dem:
            summary = seed_all(dem.session)
    finally:
        api.engine.dispose()

    print(
        "Seeded the public A-only database: "
        f"{len(summary.axiom_names)} axioms, "
        f"{len(summary.axiom_system_names)} axiom systems, "
        f"{len(summary.theorem_names)} theorems."
    )


if __name__ == "__main__":
    main()
