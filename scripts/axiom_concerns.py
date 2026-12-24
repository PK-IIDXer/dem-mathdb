"""Check, load and draft reviewed axiom concerns.

Run as ``python -m scripts.axiom_concerns COMMAND``.  All rules live in
`dem.services.axiom_concern_sync`; this is only the entry point.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from sqlalchemy.orm import Session

from dem.services.axiom_concern_sync import (
    ConcernFileError,
    draft_from_proof,
    parse_registry,
    sync_registry,
)
from scripts.beta_base import CONCERNS_FILE, existing_engine, readonly_session


class _QuietParser(argparse.ArgumentParser):
    """argparse quotes rejected arguments, which may include a database URL.

    Subparsers take the class of their parent, so this covers them too.
    """
    def error(self, message):
        print("Invalid command-line arguments.", file=sys.stderr)
        sys.exit(2)


def check(path):
    entries = parse_registry(path.read_bytes())
    return {"ok": True, "created": [], "updated": [], "resolved": [],
            "unchanged": len(entries),
            "active": sum(entry.resolved_at is None for entry in entries)}


def apply(database_url, path, *, dry_run=False):
    """One transaction for the checks and the writes; a dry run rolls it back."""
    entries = parse_registry(path.read_bytes())
    engine = existing_engine(database_url)
    try:
        with Session(engine) as session:
            transaction = session.begin()
            result = sync_registry(session, entries)
            if dry_run:
                transaction.rollback()
            else:
                transaction.commit()
    finally:
        engine.dispose()
    output = {"ok": True, "created": list(result.created), "updated": list(result.updated),
              "resolved": list(result.resolved), "unchanged": result.unchanged,
              "active": result.active}
    if dry_run:
        output["dry_run"] = True
    return output


def draft(database_url, proof_public_id):
    """Read on a read-only snapshot, so the database cannot change."""
    engine = existing_engine(database_url)
    try:
        with readonly_session(engine) as session:
            return draft_from_proof(session, proof_public_id)
    finally:
        engine.dispose()


def main(argv=None):
    parser = _QuietParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    checking = commands.add_parser("check", help="check the file without a database")
    applying = commands.add_parser("apply", help="bring a database up to the file")
    applying.add_argument("--dry-run", action="store_true")
    drafting = commands.add_parser("draft", help="print an entry for a proof of falsum")
    drafting.add_argument("--from-proof", required=True, metavar="PUBLIC_ID")
    for command in (checking, applying):
        command.add_argument("--file", type=Path, default=CONCERNS_FILE)
    for command in (applying, drafting):
        command.add_argument("--database-url", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "draft":
            result = draft(args.database_url, args.from_proof)
            for axiom in result.axioms:
                print(f"{axiom.public_id}\t{axiom.namespace_name}\t{axiom.name}", file=sys.stderr)
            print(json.dumps(result.entry, ensure_ascii=False, indent=2))
            return 0
        if args.command == "check":
            output = check(args.file)
        else:
            output = apply(args.database_url, args.file, dry_run=args.dry_run)
    except ConcernFileError as exc:
        output = {"ok": False, "error": exc.code, "message": exc.message,
                  "public_ids": list(exc.public_ids)}
    except Exception as exc:
        # URLs/credentials and database-driver diagnostics must not be printed.
        output = {"ok": False, "error_type": type(exc).__name__}
    print(json.dumps(output, ensure_ascii=False))
    return 0 if output["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
