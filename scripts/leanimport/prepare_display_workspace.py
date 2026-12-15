"""Create a displayable SQLite workspace from checked Lean import artifacts."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from scripts.leanimport.importer import import_all
from scripts.leanimport.rebuild import rebuild_imported


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-db", required=True, type=Path)
    parser.add_argument("--output-db", required=True, type=Path)
    parser.add_argument("--translations", required=True, type=Path)
    parser.add_argument("--checks", required=True, type=Path)
    parser.add_argument("--mathlib-root", required=True, type=Path)
    parser.add_argument("--lean-root", required=True, type=Path)
    parser.add_argument("--accepted-by", default="local-display-demo")
    parser.add_argument("--summary", required=True, type=Path)
    args = parser.parse_args()

    if args.output_db.exists():
        raise FileExistsError(f"refusing to overwrite {args.output_db}")
    args.output_db.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.base_db, args.output_db)

    engine = create_engine(f"sqlite+pysqlite:///{args.output_db.resolve().as_posix()}")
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
    except Exception:
        engine.dispose()
        args.output_db.unlink(missing_ok=True)
        raise
    else:
        engine.dispose()

    payload = {
        "database": str(args.output_db.resolve()),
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
    print(f"created {args.output_db}: {len(imported['imported'])} imports, {len(rebuilt)} proofs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
