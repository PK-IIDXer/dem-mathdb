"""Surface syntax rules that need only the shared logical layer."""

from __future__ import annotations

import re

import pytest
from sqlalchemy.orm import Session

from dem.services.formula import FormulaService
from dem.services.symbol import SymbolService
from dem.types import Token
from demlang import DemlangSyntaxError, parse_convenience, parse_core, print_dss


SEED_PHASE = "public_core"


def test_printer_avoids_shadowing(seeded_session: Session) -> None:
    symbols = SymbolService(seeded_session)
    table = FormulaService(seeded_session).surface_symbol_table()
    universal = symbols.get_by_role("universal_quantifier")
    equality = symbols.get_by_role("equality")
    free_x = symbols.get_by_name("x")
    tokens = [
        Token(symbol_id=universal.id),
        Token(symbol_id=equality.id),
        Token(de_bruijn_index=0),
        Token(symbol_id=free_x.id),
    ]

    rendered = print_dss(tokens, table)
    assert rendered.startswith(f"{universal.name} x′.")
    assert parse_core(rendered, table) == tokens


def test_max_binder_depth_15_renders(seeded_session: Session) -> None:
    symbols = SymbolService(seeded_session)
    table = FormulaService(seeded_session).surface_symbol_table()
    universal = symbols.get_by_role("universal_quantifier")
    equality = symbols.get_by_role("equality")
    tokens = [Token(symbol_id=universal.id) for _ in range(15)] + [
        Token(symbol_id=equality.id),
        Token(de_bruijn_index=0),
        Token(de_bruijn_index=14),
    ]

    rendered = print_dss(tokens, table)
    assert parse_core(rendered, table) == tokens
    binder_names = re.findall(r"\S+ ([^.\s]+)\.", rendered)
    formula_names = {
        table.get(token.symbol_id or 0).name for token in tokens if token.is_symbol
    }
    assert not (set(binder_names) & formula_names)
    assert len(binder_names) == 15
    assert len(set(binder_names)) == len(binder_names)


def test_parse_errors_carry_position(seeded_session: Session) -> None:
    table = FormulaService(seeded_session).surface_symbol_table()
    with pytest.raises(DemlangSyntaxError) as caught:
        parse_core("(unknown", table)
    assert caught.value.position == 1

    with pytest.raises(DemlangSyntaxError) as typed:
        parse_core("x → x", table)
    assert typed.value.position == 2
