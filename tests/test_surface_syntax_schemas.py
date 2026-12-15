"""Surface syntax rules that need only the shared logical schemas."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from dem.services.formula import FormulaService
from dem.services.symbol import SymbolService
from dem.types import Token, SymbolTypeName
from demlang import parse_convenience, parse_core, print_dss
from demlang.match import match_formula


SEED_PHASE = "public_core"


@pytest.mark.parametrize(
    ("text", "canonical"),
    (
        ("φ → ψ → χ", "φ → ψ → χ"),
        ("φ ∧ ψ ∧ χ", "φ ∧ ψ ∧ χ"),
        ("φ ∨ ψ ∧ χ", "φ ∨ (ψ ∧ χ)"),
    ),
)
def test_logical_infix_reading_and_printing_are_unchanged(
    seeded_session: Session,
    text: str,
    canonical: str,
) -> None:
    table = FormulaService(seeded_session).surface_symbol_table()

    core = parse_core(text, table)
    convenience = parse_convenience(text, table)

    assert core == convenience
    assert print_dss(core, table) == canonical



def test_truncated_higher_arity_pattern_is_not_a_match(
    seeded_session: Session,
) -> None:
    symbols = SymbolService(seeded_session)
    formulas = FormulaService(seeded_session)
    kind = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value)
    phi2 = symbols.register("pattern_binary", kind.id, 2)
    x = symbols.get_by_name("x")
    phi = symbols.get_by_name("φ")
    pattern = [Token(symbol_id=phi2.id), Token(symbol_id=x.id)]
    target = [Token(symbol_id=phi.id)]
    meta = formulas._load_symbol_meta([*pattern, *target])
    assert match_formula(pattern, target, meta) is None
