"""Canonical unowned variables shared across schema 3 releases."""
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError

from dem.db.models.definition import Definition
from dem.db.models.language import SharedVariable, Symbol, SymbolAlias, SymbolRole
from dem.errors import ConflictError
from dem.identity import DEFAULT_NAMESPACE_NAME, public_id_from_key
from dem.types import SymbolTypeName


FREE_VARIABLE_TYPES = (SymbolTypeName.FREE_TERM_VAR.value, SymbolTypeName.FREE_PROP_VAR.value)
DEFAULT_ARCHIVE_SCHEMA = 2
SUPPORTED_ARCHIVE_SCHEMAS = frozenset({2, 3})
SHARED_VARIABLE_SCHEMA = 3

_DISPLAY_FIELDS = {
    "is_primitive": False,
    "notation_kind": "prefix",
    "precedence": None,
    "latex_template": None,
    "remarks": None,
}


def release_archive_schema(manifest):
    version = manifest.get("schema_version", DEFAULT_ARCHIVE_SCHEMA)
    if type(version) is not int or version not in SUPPORTED_ARCHIVE_SCHEMAS:
        raise ValueError("unsupported schema_version")
    return version


def has_shared_variable_key(row):
    """Check V1 through V3 independently of ownership and display metadata."""
    if row["symbol_type"] not in FREE_VARIABLE_TYPES:
        return False
    if row["namespace"] != DEFAULT_NAMESPACE_NAME or not isinstance(row["name"], str):
        return False
    try:
        expected = public_id_from_key("symbol", f"{DEFAULT_NAMESPACE_NAME}::{row['name']}")
    except ValueError:
        return False
    return row["public_id"] == expected


def canonical_shared_variable(name, symbol_type_name, arity):
    if symbol_type_name not in FREE_VARIABLE_TYPES:
        raise ValueError("shared variable requires a free variable symbol type")
    if not _valid_arity(symbol_type_name, arity):
        raise ValueError("invalid shared variable arity")
    return {
        "public_id": public_id_from_key("symbol", f"{DEFAULT_NAMESPACE_NAME}::{name}"),
        "name": name, "symbol_type": symbol_type_name, "arity": arity,
        "namespace": DEFAULT_NAMESPACE_NAME, **_DISPLAY_FIELDS,
    }


def symbol_archive_row(symbol):
    return {
        "public_id": symbol.public_id, "name": symbol.name,
        "symbol_type": symbol.symbol_type.name, "arity": symbol.arity,
        "namespace": symbol.namespace.name,
        **{field: getattr(symbol, field) for field in _DISPLAY_FIELDS},
    }


def _valid_arity(symbol_type_name, arity):
    return (type(arity) is int and arity >= 0
            and (symbol_type_name != SymbolTypeName.FREE_TERM_VAR.value or arity == 0))


def is_canonical_shared_variable_row(row):
    return (
        has_shared_variable_key(row)
        and _valid_arity(row["symbol_type"], row["arity"])
        and row["is_primitive"] is False
        and all(row[field] == expected for field, expected in _DISPLAY_FIELDS.items())
    )


def is_shared_variable(session, symbol):
    if not is_canonical_shared_variable_row(symbol_archive_row(symbol)) or symbol.release_id is not None:
        return False
    related = (SymbolAlias.symbol_id, SymbolRole.symbol_id, Definition.new_symbol_id)
    return not session.scalar(select(or_(*(
        select(column).where(column == symbol.id).exists() for column in related
    ))))


def mark_shared_variable(session, symbol):
    """Mark an existing canonical row; the caller owns the transaction."""
    if session.get_bind().dialect.name == "postgresql":
        session.execute(select(Symbol.id).where(Symbol.id == symbol.id).with_for_update(key_share=True))
        session.refresh(symbol)
    if not is_shared_variable(session, symbol):
        raise ValueError("symbol is not a canonical unowned shared variable")
    if session.get(SharedVariable, symbol.id) is None:
        dialect = session.get_bind().dialect.name
        if dialect == "postgresql":
            from sqlalchemy.dialects.postgresql import insert
        else:
            from sqlalchemy.dialects.sqlite import insert
        session.execute(insert(SharedVariable).values(symbol_id=symbol.id)
                        .on_conflict_do_nothing(index_elements=[SharedVariable.symbol_id]))
    return symbol


def ensure_shared_variable(session, name, symbol_type_name, arity):
    """Find or register the canonical symbol by public identity and mark it."""
    from dem.services.symbol import SymbolService

    expected = canonical_shared_variable(name, symbol_type_name, arity)
    query = select(Symbol).where(Symbol.public_id == expected["public_id"])
    symbol = session.scalar(query)
    if symbol is None:
        service = SymbolService(session)
        kind = service.get_symbol_type_by_name(symbol_type_name)
        if session.get_bind().dialect.name == "sqlite":
            # In legacy SQLite transaction mode a lone savepoint could commit
            # the symbol before its marker has been written.
            symbol = service.register(name, kind.id, arity, register_builtin_aliases=False)
        else:
            try:
                with session.begin_nested():
                    symbol = service.register(name, kind.id, arity, register_builtin_aliases=False)
            except (ConflictError, IntegrityError):
                symbol = session.scalar(query)
                if symbol is None:
                    raise
    if symbol_archive_row(symbol) != expected:
        raise ValueError("shared variable symbol does not match its canonical row")
    return mark_shared_variable(session, symbol)
