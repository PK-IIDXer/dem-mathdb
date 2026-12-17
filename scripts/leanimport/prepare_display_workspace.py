"""Populate a PostgreSQL workspace from checked Lean import artifacts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from scripts.leanimport.importer import _database_url, import_all
from scripts.leanimport.rebuild import rebuild_imported


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", required=True)
    parser.add_argument("--translations", required=True, type=Path)
    parser.add_argument("--checks", required=True, type=Path)
    parser.add_argument("--mathlib-root", required=True, type=Path)
    parser.add_argument("--lean-root", required=True, type=Path)
    parser.add_argument("--accepted-by", default="local-display-demo")
    parser.add_argument("--summary", required=True, type=Path)
    args = parser.parse_args()

    url = _database_url(args.database_url)
    engine = create_engine(url)
    try:
        with Session(engine) as session:
            imported = import_all(
                session,
                json.loads(args.translations.read_text(encoding="utf-8")),
                json.loads(args.checks.read_text(encoding="utf-8")),
                accepted_by=args.accepted_by,
                mathlib_root=args.mathlib_root,
                lean_root=args.lean_root,
            )
        with Session(engine) as session, session.begin():
            rebuilt = rebuild_imported(session)
    finally:
        engine.dispose()

    safe_url = make_url(url).render_as_string(hide_password=True)
    payload = {
        "database": safe_url,
        "imported": imported["imported"],
        "rejected_count": len(imported["rejected"]),
        "rebuilt": [
            {
                "declaration": item.declaration,
                "proof_id": item.proof_id,
                "status": item.status,
                "lean_axioms": item.lean_axioms,
                "used_axioms": item.used_axioms,
                "valid_in_system": item.valid_in_system,
            }
            for item in rebuilt
        ],
    }
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"updated {safe_url}: {len(imported['imported'])} imports, {len(rebuilt)} proofs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
