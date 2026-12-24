"""The only writer of axiom concerns.

A reviewed registry file is the source of truth; its Git history is the record
of who approved what.  `parse_registry()` checks the file alone,
`sync_registry()` brings a database up to it, and `draft_from_proof()` prints
one entry to start from.  Nothing here is reachable from the web API, and
nothing feeds proof validation.

A concern is never removed.  It ends only by gaining `resolved_at`, so a row
that the file no longer lists is an error: a removed item cannot be told apart
from a slip, an old copy of the file or a database of another environment.

This module does not know where the file is; `scripts/` decides that.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from dem.db.models.axiom_concern import AxiomConcern, AxiomConcernMember
from dem.db.models.inference import Axiom
from dem.db.models.language import FormulaToken, Namespace, Symbol, SymbolType
from dem.db.models.theorem import Proof, Theorem, TheoremPremise
from dem.identity import DEFAULT_NAMESPACE_NAME
from dem.services.used_axioms import (
    is_defining_axiom,
    load_definition_axioms,
    used_axiom_ids_for_proof,
)
from dem.types import SymbolTypeName

_SCHEMA_VERSION = 1
_FILE_KEYS = frozenset({"schema_version", "concerns"})
_ENTRY_KEYS = frozenset({
    "public_id", "title", "description", "source_url",
    "raised_at", "resolved_at", "axiom_public_ids",
})
_TITLE_LIMIT = 200
_DESCRIPTION_LIMIT = 10_000
_URL_LIMIT = 2048
_TIMESTAMP = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|[+-]\d{2}:\d{2})", re.ASCII
)
# Control characters, lone surrogates and the Unicode line/paragraph separators.
_FORBIDDEN_CATEGORIES = frozenset({"Cc", "Cs", "Zl", "Zp"})
_LINE_CHARACTERS = frozenset("\n\r\t")
_FALSUM_NAME = "⊥"


class ConcernFileError(ValueError):
    """Rejected registry content or an unsafe change. Messages carry no DB URL."""

    def __init__(self, code: str, message: str, public_ids: Sequence[str] = ()) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.public_ids = tuple(public_ids)


@dataclass(frozen=True)
class ConcernEntry:
    public_id: str
    title: str
    description: str | None
    source_url: str | None
    raised_at: datetime
    resolved_at: datetime | None
    axiom_public_ids: frozenset[str]


@dataclass(frozen=True)
class SyncResult:
    created: tuple[str, ...]
    updated: tuple[str, ...]
    resolved: tuple[str, ...]
    unchanged: int
    active: int


@dataclass(frozen=True)
class DraftAxiom:
    public_id: str
    namespace_name: str
    name: str


@dataclass(frozen=True)
class ConcernDraft:
    entry: Mapping[str, object]  # one registry item, not yet acceptable: no title
    axioms: tuple[DraftAxiom, ...]  # in the order of entry["axiom_public_ids"]


# --- the file -------------------------------------------------------------


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ConcernFileError("invalid_json", "duplicate key in a JSON object")
    return result


def _reject_constant(name: str) -> None:
    raise ConcernFileError("invalid_json", f"{name} is not allowed")


def _load_json(data: bytes) -> object:
    try:
        return json.loads(
            data.decode("utf-8"),
            object_pairs_hook=_unique_keys,
            parse_constant=_reject_constant,
        )
    except ConcernFileError:
        raise
    except (ValueError, RecursionError) as exc:
        raise ConcernFileError("invalid_json", "the file is not UTF-8 JSON") from exc


def _require_object(value: object, keys: frozenset[str], where: str) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != keys:
        raise ConcernFileError(
            "invalid_schema", f"{where} must be an object with exactly the keys {sorted(keys)}"
        )
    return value


def _require_string(value: object, key: str, *, optional: bool = False) -> str | None:
    if value is None and optional:
        return None
    if not isinstance(value, str):
        kind = "a string or null" if optional else "a string"
        raise ConcernFileError("invalid_schema", f"{key} must be {kind}")
    return value


def _has_forbidden(value: str, allowed: frozenset[str] = frozenset()) -> bool:
    return any(
        char not in allowed and unicodedata.category(char) in _FORBIDDEN_CATEGORIES
        for char in value
    )


def _public_id(value: object, key: str) -> str:
    value = _require_string(value, key)
    try:
        canonical = str(UUID(value))
    except ValueError:
        canonical = None
    if value != canonical:
        raise ConcernFileError("invalid_public_id", f"{key} must be a canonical lowercase UUID")
    return value


def _title(value: object) -> str:
    value = _require_string(value, "title")
    if not 1 <= len(value) <= _TITLE_LIMIT or value != value.strip() or _has_forbidden(value):
        raise ConcernFileError(
            "invalid_title",
            f"title must be 1-{_TITLE_LIMIT} characters on one line, without outer spaces",
        )
    return value


def _description(value: object) -> str | None:
    value = _require_string(value, "description", optional=True)
    if value is None:
        return None
    if (
        len(value) > _DESCRIPTION_LIMIT
        or not value.strip()
        or _has_forbidden(value, _LINE_CHARACTERS)
    ):
        raise ConcernFileError(
            "invalid_description",
            f"description must be null or 1-{_DESCRIPTION_LIMIT} characters of text",
        )
    return value


def _is_http_url(value: str) -> bool:
    if len(value) > _URL_LIMIT or not value.startswith(("http://", "https://")):
        return False
    # Checked before urlsplit(), which silently strips tabs and newlines.
    if _has_forbidden(value) or "\\" in value or any(char.isspace() for char in value):
        return False
    try:
        parts = urlsplit(value)
        parts.port  # raises ValueError for a malformed or out-of-range port
    except ValueError:
        return False
    return bool(parts.hostname) and "@" not in parts.netloc


def _source_url(value: object) -> str | None:
    value = _require_string(value, "source_url", optional=True)
    if value is not None and not _is_http_url(value):
        raise ConcernFileError(
            "invalid_source_url", "source_url must be null or an http(s) URL without credentials"
        )
    return value


def _timestamp(value: object, key: str, now: datetime, *, optional: bool = False) -> datetime | None:
    value = _require_string(value, key, optional=optional)
    if value is None:
        return None
    try:
        if not _TIMESTAMP.fullmatch(value):
            raise ValueError(value)
        parsed = datetime.fromisoformat(value).astimezone(timezone.utc)
    except (ValueError, OverflowError) as exc:
        raise ConcernFileError(
            "invalid_timestamp", f"{key} must be an ISO 8601 date and time with a time zone"
        ) from exc
    # NULL resolved_at means active, so a future date would end a warning early.
    if parsed > now:
        raise ConcernFileError("invalid_timestamp", f"{key} must not be in the future")
    return parsed


def _axiom_set(value: object) -> frozenset[str]:
    if not isinstance(value, list):
        raise ConcernFileError("invalid_schema", "axiom_public_ids must be an array")
    ids = [_public_id(item, "axiom_public_ids") for item in value]
    if not ids:
        raise ConcernFileError("empty_axiom_set", "a concern needs at least one axiom")
    if len(set(ids)) != len(ids):
        raise ConcernFileError("duplicate_axiom", "a concern names an axiom twice")
    return frozenset(ids)


def _entry(item: object, now: datetime) -> ConcernEntry:
    item = _require_object(item, _ENTRY_KEYS, "a concern")
    entry = ConcernEntry(
        public_id=_public_id(item["public_id"], "public_id"),
        title=_title(item["title"]),
        description=_description(item["description"]),
        source_url=_source_url(item["source_url"]),
        raised_at=_timestamp(item["raised_at"], "raised_at", now),
        resolved_at=_timestamp(item["resolved_at"], "resolved_at", now, optional=True),
        axiom_public_ids=_axiom_set(item["axiom_public_ids"]),
    )
    if entry.resolved_at is not None and entry.resolved_at < entry.raised_at:
        raise ConcernFileError(
            "invalid_timestamp", "resolved_at is before raised_at", [entry.public_id]
        )
    return entry


def parse_registry(data: bytes, *, now: datetime | None = None) -> tuple[ConcernEntry, ...]:
    """Every entry of the registry file, or `ConcernFileError` for the whole file."""
    now = now or datetime.now(timezone.utc)
    document = _require_object(_load_json(data), _FILE_KEYS, "the file")
    version = document["schema_version"]
    if type(version) is not int or version != _SCHEMA_VERSION:
        raise ConcernFileError("invalid_schema", f"schema_version must be {_SCHEMA_VERSION}")
    if not isinstance(document["concerns"], list):
        raise ConcernFileError("invalid_schema", "concerns must be an array")
    entries: dict[str, ConcernEntry] = {}
    for item in document["concerns"]:
        entry = _entry(item, now)
        if entry.public_id in entries:
            raise ConcernFileError(
                "duplicate_public_id", "two concerns have one public_id", [entry.public_id]
            )
        entries[entry.public_id] = entry
    return tuple(entries.values())


# --- synchronisation ------------------------------------------------------


def _require_axioms(session: Session, entries: Sequence[ConcernEntry]) -> dict[str, int]:
    """public id -> id of every axiom the file names, resolved concerns included."""
    if any(not entry.axiom_public_ids for entry in entries):
        raise ConcernFileError("empty_axiom_set", "a concern needs at least one axiom")
    wanted = sorted({public_id for entry in entries for public_id in entry.axiom_public_ids})
    if not wanted:
        return {}
    found = {
        axiom.public_id: axiom
        for axiom in session.scalars(select(Axiom).where(Axiom.public_id.in_(wanted)))
    }
    missing = [public_id for public_id in wanted if public_id not in found]
    if missing:
        raise ConcernFileError("axiom_not_found", "no axiom has these public ids", missing)
    defining = [public_id for public_id in wanted if is_defining_axiom(found[public_id])]
    if defining:
        raise ConcernFileError(
            "defining_axiom", "a defining axiom cannot be a concern", defining
        )
    return {public_id: axiom.id for public_id, axiom in found.items()}


def _reject_history_changes(
    entries: Sequence[ConcernEntry],
    rows: Mapping[str, AxiomConcern],
    members: Mapping[int, frozenset[int]],
    axiom_ids: Mapping[str, int],
) -> None:
    listed = {entry.public_id for entry in entries}
    missing = sorted(public_id for public_id in rows if public_id not in listed)
    if missing:
        raise ConcernFileError(
            "missing_from_file",
            "recorded concerns are not in the file; set resolved_at instead of removing them",
            missing,
        )
    for entry in entries:
        row = rows.get(entry.public_id)
        if row is None:
            continue
        wanted = frozenset(axiom_ids[public_id] for public_id in entry.axiom_public_ids)
        if wanted != members.get(row.id, frozenset()):
            raise ConcernFileError(
                "axioms_changed",
                "the axioms of a concern cannot change; resolve it and add a new one",
                [entry.public_id],
            )
        if entry.raised_at != row.raised_at:
            raise ConcernFileError(
                "raised_at_changed", "raised_at cannot change", [entry.public_id]
            )
        if row.resolved_at is not None and entry.resolved_at != row.resolved_at:
            raise ConcernFileError(
                "resolution_changed",
                "a resolution cannot be changed or withdrawn; add a new concern",
                [entry.public_id],
            )


def sync_registry(session: Session, entries: Sequence[ConcernEntry]) -> SyncResult:
    """Bring the database up to the file. The caller owns the transaction.

    Every difference is judged before the first write, so a rejected file
    changes nothing even if the caller commits.
    """
    # Serialises concurrent runs; ordinary reads continue.
    session.execute(text("LOCK TABLE axiom_concern IN SHARE ROW EXCLUSIVE MODE"))
    rows = {
        row.public_id: row
        for row in session.scalars(
            select(AxiomConcern).execution_options(populate_existing=True)
        )
    }
    members: dict[int, set[int]] = {}
    for concern_id, axiom_id in session.execute(
        select(AxiomConcernMember.concern_id, AxiomConcernMember.axiom_id)
    ):
        members.setdefault(concern_id, set()).add(axiom_id)
    axiom_ids = _require_axioms(session, entries)
    _reject_history_changes(
        entries,
        rows,
        {concern_id: frozenset(ids) for concern_id, ids in members.items()},
        axiom_ids,
    )

    created: list[tuple[ConcernEntry, AxiomConcern]] = []
    updated: list[str] = []
    resolved: list[str] = []
    unchanged = 0
    for entry in entries:
        row = rows.get(entry.public_id)
        if row is None:
            row = AxiomConcern(
                public_id=entry.public_id,
                title=entry.title,
                description=entry.description,
                source_url=entry.source_url,
                raised_at=entry.raised_at,
                resolved_at=entry.resolved_at,
            )
            session.add(row)
            created.append((entry, row))
            continue
        changed = False
        for name in ("title", "description", "source_url"):
            if getattr(row, name) != getattr(entry, name):
                setattr(row, name, getattr(entry, name))
                changed = True
        if changed:
            updated.append(entry.public_id)
        if row.resolved_at is None and entry.resolved_at is not None:
            row.resolved_at = entry.resolved_at
            resolved.append(entry.public_id)
        elif not changed:
            unchanged += 1
    session.flush()
    session.add_all(
        AxiomConcernMember(concern_id=row.id, axiom_id=axiom_ids[public_id])
        for entry, row in created
        for public_id in sorted(entry.axiom_public_ids)
    )
    session.flush()
    return SyncResult(
        created=tuple(entry.public_id for entry, _ in created),
        updated=tuple(updated),
        resolved=tuple(resolved),
        unchanged=unchanged,
        active=sum(entry.resolved_at is None for entry in entries),
    )


# --- a draft from a proof of falsum ----------------------------------------


def _core_falsum_id(session: Session) -> int:
    """The logical core's `⊥`.

    No symbol role names it, and `is_primitive` alone is not enough: the API
    can register primitive symbols.  All five conditions have to hold.
    """
    symbol_id = session.scalar(
        select(Symbol.id)
        .join(Namespace, Namespace.id == Symbol.namespace_id)
        .join(SymbolType, SymbolType.id == Symbol.symbol_type_id)
        .where(
            Namespace.name == DEFAULT_NAMESPACE_NAME,
            Symbol.name == _FALSUM_NAME,
            Symbol.is_primitive,
            SymbolType.name == SymbolTypeName.LOGICAL.value,
            Symbol.arity == 0,
        )
    )
    if symbol_id is None:
        raise ConcernFileError("falsum_not_found", "the logical core has no falsum symbol")
    return symbol_id


def _require_falsum_conclusion(session: Session, theorem: Theorem) -> None:
    falsum_id = _core_falsum_id(session)
    tokens = session.execute(
        select(FormulaToken.symbol_id, FormulaToken.de_bruijn_index)
        .where(FormulaToken.formula_id == theorem.conclusion_formula_id)
        .limit(2)
    ).all()
    if theorem.conclusion_formula.token_count != 1 or [tuple(t) for t in tokens] != [
        (falsum_id, None)
    ]:
        raise ConcernFileError(
            "conclusion_not_falsum", "the conclusion of the proof is not the core falsum"
        )


def draft_from_proof(
    session: Session, proof_public_id: str, *, now: datetime | None = None
) -> ConcernDraft:
    """One registry item naming every axiom a verified proof of `⊥` uses.

    Reads only.  The title is left empty on purpose, and the set is what the
    proof used, not necessarily a smallest inconsistent one: a person fills in
    the one and narrows the other.
    """
    try:
        canonical = str(UUID(proof_public_id))
    except ValueError:
        canonical = None
    proof = (
        session.scalar(select(Proof).where(Proof.public_id == proof_public_id))
        if proof_public_id == canonical
        else None
    )
    if proof is None:
        raise ConcernFileError("proof_not_found", "no proof has this public id")
    if proof.status != "verified":
        raise ConcernFileError("proof_not_verified", "the proof is not verified")
    if session.scalar(
        select(func.count()).select_from(TheoremPremise)
        .where(TheoremPremise.theorem_id == proof.theorem_id)
    ):
        raise ConcernFileError("proof_has_premises", "the theorem of the proof has premises")
    _require_falsum_conclusion(session, proof.theorem)

    used = used_axiom_ids_for_proof(session, proof.id)
    used = load_definition_axioms(session, used).drop_defining(used)
    if not used:
        raise ConcernFileError(
            "proof_uses_no_axiom",
            "登録せず、検証系の不具合として調査する "
            "(the proof derives falsum without using any axiom)",
        )
    axioms = tuple(
        DraftAxiom(public_id, namespace_name, name)
        for public_id, namespace_name, name in session.execute(
            select(Axiom.public_id, Namespace.name, Axiom.name)
            .join(Namespace, Namespace.id == Axiom.namespace_id)
            .where(Axiom.id.in_(used))
        )
    )
    axioms = tuple(sorted(axioms, key=lambda axiom: axiom.public_id))
    raised_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    entry = {
        "public_id": str(uuid4()),
        "title": "",
        "description": None,
        "source_url": None,
        "raised_at": raised_at.replace(microsecond=0, tzinfo=None).isoformat() + "Z",
        "resolved_at": None,
        "axiom_public_ids": [axiom.public_id for axiom in axioms],
    }
    return ConcernDraft(entry, axioms)
