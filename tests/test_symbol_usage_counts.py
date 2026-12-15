"""Stored usage counts agree with distinct formula-token references."""
from sqlalchemy import func, select
from dem.db.models.language import FormulaToken, Symbol
from dem.services.formula import flush_pending_symbol_usage_counts, symbol_is_published
from dem.services.symbol import SymbolService
SEED_PHASE = "public_core"


def test_seeded_symbol_usage_counts_match_formula_tokens(seeded_session):
    flush_pending_symbol_usage_counts(seeded_session)
    expected = dict(
        seeded_session.execute(
            select(
                FormulaToken.symbol_id,
                func.count(func.distinct(FormulaToken.formula_id)),
            )
            .where(FormulaToken.symbol_id.is_not(None))
            .group_by(FormulaToken.symbol_id)
        ).all()
    )
    actual = {
        symbol.id: symbol.usage_count
        for symbol in seeded_session.scalars(select(Symbol).where(~symbol_is_published()))
    }
    assert actual
    assert actual == {symbol_id: expected.get(symbol_id, 0) for symbol_id in actual}
    visible = {symbol.id: count for symbol, count in SymbolService(seeded_session).list_with_usage()}
    assert visible == {symbol_id: expected.get(symbol_id, 0) for symbol_id in visible}
