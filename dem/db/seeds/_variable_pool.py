"""Helpers for canonical shared variables in the public seed."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.models.language import SharedVariable, Symbol
from dem.identity import DEFAULT_NAMESPACE_NAME, public_id_from_key
from dem.services.shared_variable import ensure_shared_variable
from dem.services.symbol import SymbolService
from dem.types import SymbolTypeName


def variable_name(name: str) -> str:
    return name


def ensure_variable(session: Session, name: str) -> Symbol:
    return ensure_shared_variable(session, name, SymbolTypeName.FREE_TERM_VAR.value, 0)


def get_variable(session: Session, name: str) -> Symbol:
    public_id = public_id_from_key("symbol", f"{DEFAULT_NAMESPACE_NAME}::{name}")
    row = session.scalar(select(Symbol).where(Symbol.public_id == public_id))
    if row is None or session.get(SharedVariable, row.id) is None:
        raise ValueError(f"shared variable {name!r} has not been seeded")
    return row


class SeedSymbolService(SymbolService):
    """Exact-name symbol service retained for seed-builder compatibility."""
