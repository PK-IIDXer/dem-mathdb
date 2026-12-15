"""Register Lean-checked statements inside the audited B-2 write boundary."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import MetaData, create_engine, exists, select
from sqlalchemy.orm import Session

from dem.db.models import (
    AuthoringProvenance,
    ImportRecord,
    Symbol,
    SymbolType,
    Theorem,
    TheoremPremise,
)
from dem.services.formula import FormulaService
from dem.services.theorem import TheoremService
from dem.types import SymbolTypeName, Token

from scripts.leanimport.axioms import validate_axioms
from scripts.leanimport.mapping import load as load_mapping

DEFAULT_MAPPING = Path(__file__).resolve().parents[2] / "leanimport/mapping/mathlib-v4.33.1.json"


def _current_checks(checks: dict[str, Any], mapping_path: Path) -> None:
    from scripts.leanimport.translator import VERSION

    if checks.get("translator_version") != VERSION:
        raise ValueError("checks use an obsolete translator version; rerun Lean checks")
    if checks.get("mapping_hash") != load_mapping(mapping_path).content_hash:
        raise ValueError("checks use a different mapping; rerun Lean checks")

NAMESPACE = "dem.lean.mathlib"
_INSERT_ONLY = frozenset(
    {
        "theorem",
        "formula",
        "formula_token",
        "import_record",
        "authoring_provenance",
        "namespace",
    }
)
_ALLOWED_TABLES = _INSERT_ONLY | {"symbol"}


class WriteBoundaryError(RuntimeError):
    """The importer changed validation data or exceeded its column boundary."""


@dataclass(frozen=True)
class Result:
    theorem_id: int
    created: bool
    formula_id: int


DatabaseSnapshot = dict[str, dict[tuple[Any, ...], dict[str, Any]]]


def _source_attribution(
    source: dict[str, Any],
    mathlib_root: Path | None,
    lean_root: Path | None,
) -> tuple[str | None, str | None, str]:
    copyright_text = source.get("copyright")
    authors = source.get("authors")
    origin = source.get("upstream_origin")
    source_path = str(source["file"])
    source_root = (
        mathlib_root
        if source_path.startswith("Mathlib/")
        else lean_root
        if source_path.startswith(("Init/", "Lean/"))
        else None
    )
    if source_root is not None and (not copyright_text or not authors):
        root = source_root.resolve()
        source_file = (root / str(source["file"])).resolve()
        if root not in source_file.parents:
            raise ValueError(f"source file escapes source root: {source['file']}")
        header = (
            source_file.read_text(encoding="utf-8")[:8192]
            if source_file.is_file()
            else ""
        )
        comment = re.match(r"\s*/-(.*?)-/", header, flags=re.DOTALL)
        body = comment.group(1) if comment else ""
        lines = [line.strip() for line in body.splitlines()]
        if not copyright_text:
            notices = [line for line in lines if line.startswith("Copyright ")]
            copyright_text = "\n".join(notices) or None
        if not authors:
            author_line = next((line for line in lines if line.startswith("Authors:")), None)
            authors = author_line.removeprefix("Authors:").strip() if author_line else None
    if origin is None:
        origin = "human" if copyright_text or authors else "unknown"
    return copyright_text, authors, str(origin)


def _source_package(
    source: dict[str, Any], checks: dict[str, Any]
) -> tuple[str, str, str]:
    source_path = str(source["file"])
    if source_path.startswith("Mathlib/"):
        return (
            "mathlib",
            "v4.33.1",
            "0df444a360eaa60ab8c11dca51a86af692955474",
        )
    if source_path.startswith(("Init/", "Lean/")):
        match = re.search(r"\bcommit ([0-9a-f]{40})\b", str(checks["toolchain"]))
        if match is None:
            raise ValueError("Lean source attribution requires the toolchain commit")
        return "lean", "v4.33.1", match.group(1)
    raise ValueError(f"no source package mapping for {source_path}")


def snapshot_database(session: Session) -> DatabaseSnapshot:
    """Capture every table visible in the session's target schema.

    Reflection and row reads deliberately share the Session connection.  Using
    the Engine here would let PostgreSQL open a second connection which cannot
    see the uncommitted writes inside ``begin_nested()``.
    """
    connection = session.connection()
    metadata = MetaData()
    metadata.reflect(bind=connection)
    snapshot: DatabaseSnapshot = {}
    for table in metadata.sorted_tables:
        primary = [column.name for column in table.primary_key.columns]
        if not primary:
            raise WriteBoundaryError(f"table {table.name} has no primary key")
        rows = session.execute(select(table)).mappings()
        snapshot[table.name] = {
            tuple(row[name] for name in primary): dict(row) for row in rows
        }
    return snapshot


def assert_write_boundary(before: DatabaseSnapshot, after: DatabaseSnapshot) -> None:
    """Prove that the complete database diff is within the approved operations."""
    if before.keys() != after.keys():
        raise WriteBoundaryError("the database schema changed during import")
    for table in before:
        old, new = before[table], after[table]
        if old == new:
            continue
        if table not in _ALLOWED_TABLES:
            raise WriteBoundaryError(f"write outside importer boundary: {table}")
        if old.keys() - new.keys():
            raise WriteBoundaryError(f"DELETE is forbidden during import: {table}")
        common = old.keys() & new.keys()
        if table in _INSERT_ONLY and any(old[key] != new[key] for key in common):
            raise WriteBoundaryError(f"UPDATE is forbidden during import: {table}")
        if table == "symbol":
            for key in common:
                differing = {
                    column
                    for column in old[key]
                    if old[key][column] != new[key][column]
                }
                if differing - {"usage_count"}:
                    raise WriteBoundaryError(
                        "symbol UPDATE is restricted to usage_count: "
                        f"{sorted(differing)}"
                    )
            if new.keys() - old.keys():
                raise WriteBoundaryError("INSERT into symbol is forbidden during import")

    inserted_theorems = after["theorem"].keys() - before["theorem"].keys()
    if any(after["theorem"][key]["status"] != "conjecture" for key in inserted_theorems):
        raise WriteBoundaryError("imported theorem must have conjecture status")

    inserted_namespaces = after["namespace"].keys() - before["namespace"].keys()
    allowed_namespaces = {"dem", "dem.lean", NAMESPACE}
    actual_namespaces = {
        after["namespace"][key]["name"] for key in inserted_namespaces
    }
    if not actual_namespaces <= allowed_namespaces:
        raise WriteBoundaryError(
            f"unexpected namespace created: {sorted(actual_namespaces - allowed_namespaces)}"
        )

    inserted_provenance = (
        after["authoring_provenance"].keys()
        - before["authoring_provenance"].keys()
    )
    if any(
        after["authoring_provenance"][key]["via"] != "import"
        for key in inserted_provenance
    ):
        raise WriteBoundaryError("import provenance must use via='import'")


def _tokens(session: Session, node: dict[str, Any]) -> list[Token]:
    ids = {
        public_id: symbol_id
        for public_id, symbol_id in session.execute(select(Symbol.public_id, Symbol.id))
    }
    schemas: dict[int, list[int]] = {}
    statement = (
        select(Symbol)
        .join(SymbolType)
        .where(SymbolType.name == SymbolTypeName.FREE_PROP_VAR.value)
        .order_by(Symbol.id)
    )
    for symbol in session.scalars(statement):
        schemas.setdefault(symbol.arity, []).append(symbol.id)

    tokens: list[Token] = []

    def walk(item: dict[str, Any]) -> None:
        kind = item["kind"]
        if kind == "bound":
            tokens.append(Token(de_bruijn_index=int(item["index"])))
            return
        if kind == "schema":
            arity, ordinal = int(item["arity"]), int(item["ordinal"])
            if arity not in schemas or ordinal >= len(schemas[arity]):
                raise ValueError(
                    f"no schema variable arity={arity} ordinal={ordinal}"
                )
            tokens.append(Token(symbol_id=schemas[arity][ordinal]))
            for child in item.get("children", []):
                walk(child)
            return
        public_id = item["public_id"]
        if public_id not in ids:
            raise ValueError(f"mapping public ID absent from database: {public_id}")
        tokens.append(Token(symbol_id=ids[public_id]))
        if kind in ("forall", "exists"):
            walk(item["body"])
        else:
            for child in item.get("children", []):
                walk(child)

    walk(node)
    return tokens


def import_checked(
    session: Session,
    source: dict[str, Any],
    translation: dict[str, Any],
    checks: dict[str, Any],
    *,
    accepted_by: str,
    mathlib_root: Path | None = None,
    lean_root: Path | None = None,
    mapping_path: Path = DEFAULT_MAPPING,
) -> Result:
    """Import exactly one D6-approved statement and audit the entire DB diff."""
    if checks.get("model") != "passed" or checks.get("roundtrip") != "passed":
        raise ValueError("both Lean checks must pass")
    if not translation.get("accepted") or not translation.get("formula"):
        raise ValueError("rejected translation cannot be imported")
    _current_checks(checks, mapping_path)

    validate_axioms(source)
    before = snapshot_database(session)
    with session.begin_nested():
        formulas = FormulaService(session, authoring_via="import")
        formula = formulas.register(
            _tokens(session, translation["formula"]),
            remarks="Lean import canonical form",
        )
        no_premises = ~exists(
            select(TheoremPremise.theorem_id).where(
                TheoremPremise.theorem_id == Theorem.id
            )
        )
        theorem = session.scalar(
            select(Theorem).where(
                Theorem.conclusion_formula_id == formula.id,
                no_premises,
            )
        )
        created = theorem is None
        if theorem is None:
            theorem = TheoremService(session, authoring_via=None).register(
                str(source["name"]),
                formula.id,
                namespace=NAMESPACE,
                public_id_key=f"{NAMESPACE}::{source['name']}",
            )
            session.add(
                AuthoringProvenance(
                    entity_kind="theorem",
                    entity_id=str(theorem.id),
                    via="import",
                    accepted_by=accepted_by,
                )
            )

        copyright_text, authors, upstream_origin = _source_attribution(
            source, mathlib_root, lean_root
        )
        library, library_version, library_commit = _source_package(source, checks)
        record = ImportRecord(
            theorem_id=theorem.id,
            source_system="lean4",
            source_system_version="v4.33.1",
            library=library,
            library_version=library_version,
            library_commit=library_commit,
            declaration=str(source["name"]),
            module=str(source["module"]),
            file=str(source["file"]),
            line=int(source["line"]),
            source_statement=str(source["statement"]),
            source_statement_hash=str(source["source_statement_hash"]),
            universe_params=int(source["universe_params"]),
            source_axioms=json.dumps(source["axioms"], ensure_ascii=False),
            translator_version=str(checks["translator_version"]),
            mapping_table_version=str(checks["mapping_hash"]),
            prop_encoding=json.dumps(translation["prop_encoding"], ensure_ascii=False),
            check_model="passed",
            check_roundtrip="passed",
            check_toolchain=str(checks["toolchain"]),
            check_artifact_hash=str(checks["artifact_hash"]),
            checked_at=datetime.now(timezone.utc),
            license="Apache-2.0",
            copyright=copyright_text,
            authors=authors,
            upstream_origin=upstream_origin,
            retrieved_at=datetime.now(timezone.utc),
        )
        session.add(record)
        session.flush()
        after = snapshot_database(session)
        assert_write_boundary(before, after)
    return Result(theorem.id, created, formula.id)


def import_all(
    session: Session,
    translations: dict[str, Any],
    check_record: dict[str, Any],
    *,
    accepted_by: str,
    mathlib_root: Path | None = None,
    lean_root: Path | None = None,
    mapping_path: Path = DEFAULT_MAPPING,
) -> dict[str, Any]:
    """Import every accepted row only after both per-statement Lean files passed."""
    outcomes = {
        row["name"]: bool(row["passed"])
        for row in check_record["checks"]
    }
    if not outcomes.get("KModel.lean") or not outcomes.get("KRoundtrip.lean"):
        raise ValueError("the statement K-model and K-roundtrip files must both pass")
    expected_hash = check_record["statements"]["translations_hash"]
    actual_hash = hashlib.sha256(
        json.dumps(
            translations,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    if actual_hash != expected_hash:
        raise ValueError("translations do not match the checked artifact")
    accepted_names = {
        row["source"]["name"]
        for row in translations["rows"]
        if row["translation"]["accepted"]
    }
    checked_names = {
        row["declaration"] for row in check_record["statements"]["statements"]
    }
    if accepted_names != checked_names:
        raise ValueError("accepted declarations do not match statement checks")
    generated = check_record["generated"]
    _current_checks({"translator_version": translations.get("translator_version"),
                     "mapping_hash": generated.get("mapping_hash")}, mapping_path)
    statement_files = check_record["statements"]["files"]
    artifact_hash = hashlib.sha256(
        "".join(
            statement_files[name]
            for name in ("KModel.lean", "KRoundtrip.lean")
        ).encode()
    ).hexdigest()
    checks = {
        "model": "passed",
        "roundtrip": "passed",
        "mapping_hash": generated["mapping_hash"],
        "translator_version": translations["translator_version"],
        "toolchain": check_record["toolchain"]["lean"],
        "artifact_hash": artifact_hash,
    }
    imported = []
    rejected = []
    for row in translations["rows"]:
        source, translation = row["source"], row["translation"]
        if not translation["accepted"]:
            rejected.append(
                {
                    "sample_id": source["sample_id"],
                    "declaration": source.get("name"),
                    "reason": translation["rejection_reason"],
                    "missing_constants": translation["missing_constants"],
                }
            )
            continue
        result = import_checked(
            session,
            source,
            translation,
            checks,
            accepted_by=accepted_by,
            mathlib_root=mathlib_root,
            lean_root=lean_root,
            mapping_path=mapping_path,
        )
        imported.append(
            {
                "sample_id": source["sample_id"],
                "declaration": source["name"],
                "theorem_id": result.theorem_id,
                "created": result.created,
            }
        )
    session.commit()
    return {"imported": imported, "rejected": rejected}


def _database_url(database_url: str | None) -> str:
    if not database_url:
        raise ValueError("a PostgreSQL --database-url is required")
    from sqlalchemy.engine import make_url

    parsed = make_url(database_url)
    if parsed.get_backend_name() != "postgresql":
        raise ValueError(
            f"Only PostgreSQL databases are supported (got {parsed.get_backend_name()!r})"
        )
    if parsed.drivername == "postgresql":
        parsed = parsed.set(drivername="postgresql+psycopg")
    return parsed.render_as_string(hide_password=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        required=True,
        help="PostgreSQL SQLAlchemy database URL",
    )
    parser.add_argument("--translations", required=True, type=Path)
    parser.add_argument("--checks", required=True, type=Path)
    parser.add_argument("--mapping", type=Path, default=DEFAULT_MAPPING)
    parser.add_argument("--accepted-by", required=True)
    parser.add_argument(
        "--mathlib-root",
        type=Path,
        help="Mathlib checkout root used to read per-file copyright and author headers",
    )
    parser.add_argument(
        "--lean-root",
        type=Path,
        help="Lean source root containing Init/ and Lean/ for core declarations",
    )
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    database_url = _database_url(args.database_url)
    engine = create_engine(database_url)
    with Session(engine) as session:
        result = import_all(
            session,
            json.loads(args.translations.read_text(encoding="utf-8")),
            json.loads(args.checks.read_text(encoding="utf-8")),
            accepted_by=args.accepted_by,
            mathlib_root=args.mathlib_root,
            lean_root=args.lean_root,
            mapping_path=args.mapping,
        )
    engine.dispose()
    args.out.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{len(result['imported'])} imported; {len(result['rejected'])} rejected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
