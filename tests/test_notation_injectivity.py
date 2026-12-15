"""Verify the complete seed and upgrade display metadata without changing logic."""
from collections import defaultdict
import hashlib

from sqlalchemy import func, inspect, select

from dem.db.models import PackageRelease
from dem.db.models.language import FormulaToken, SharedVariable, Symbol
from dem.db.seeds import refresh_symbol_display
from dem.db.seeds._notation import validate_display_shapes
from dem.services.formula import FormulaService
from dem.services.symbol import SymbolService, symbol_shape
from dem.types import SymbolTypeName, Token

def collisions(session):
    groups = defaultdict(list)
    for symbol in session.scalars(select(Symbol)):
        groups[symbol_shape(symbol)].append(symbol.name)
    return [names for names in groups.values() if len(names) > 1]


def test_seeded_symbol_usage_counts_match_formula_tokens(fresh_seeded_session):
    session = fresh_seeded_session
    symbols = SymbolService(session)
    implication = symbols.get_by_role("implication")
    proposition_type = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value)
    probe = symbols.register("usage_count_probe", proposition_type.id, 0)

    # Give the cache a real pending increment on a mutable seed symbol.
    FormulaService(session).register([Token(implication.id), Token(probe.id), Token(probe.id)])

    token_counts = dict(
        session.execute(
            select(
                FormulaToken.symbol_id,
                func.count(func.distinct(FormulaToken.formula_id)),
            )
            .where(FormulaToken.symbol_id.is_not(None))
            .group_by(FormulaToken.symbol_id)
        ).all()
    )
    expected = {symbol_id: token_counts.get(symbol_id, 0) for symbol_id in session.scalars(select(Symbol.id))}
    shared_ids = set(session.scalars(select(SharedVariable.symbol_id)))
    assert any(expected[symbol_id] > 0 for symbol_id in shared_ids)

    visible_counts = {symbol.id: count for symbol, count in symbols.list_with_usage()}
    stored_counts = dict(session.execute(
        select(Symbol.id, Symbol.usage_count)
        .outerjoin(SharedVariable, SharedVariable.symbol_id == Symbol.id)
        .outerjoin(PackageRelease, PackageRelease.id == Symbol.release_id)
        .where(SharedVariable.symbol_id.is_(None), PackageRelease.published_at.is_(None))
    ).all())
    assert implication.id in stored_counts
    assert stored_counts == {symbol_id: expected[symbol_id] for symbol_id in stored_counts}
    assert visible_counts == expected


def logical_digest(session):
    digest = hashlib.sha256()
    connection = session.connection()
    inspector = inspect(connection)
    quote = connection.dialect.identifier_preparer.quote
    for table in ("formula", "formula_token", "proof", "proof_step",
                  "proof_step_arg", "proof_step_subst_term", "proof_step_subst_prop",
                  "proof_step_subst_prop_param"):
        primary_key = inspector.get_pk_constraint(table)["constrained_columns"]
        assert primary_key
        order_by = ", ".join(quote(column) for column in primary_key)
        query = f"SELECT * FROM {quote(table)} ORDER BY {order_by}"
        for row in connection.exec_driver_sql(query):
            digest.update(repr(tuple(row)).encode())
    return digest.hexdigest()


def test_complete_seed_has_no_display_collisions(seeded_session):
    assert not collisions(seeded_session)
    validate_display_shapes(seeded_session)



import pytest

@pytest.fixture
def ported_session(seed_snapshot_factory):
    import os
    with seed_snapshot_factory.session("public_demo", os.environ.get("DEM_TEST_DATABASE", "sqlite")) as session:
        yield session

def test_published_symbol_usage_counts_match_formula_tokens(ported_session):
    from dem.services.package import publish_release
    releases = list(ported_session.scalars(select(PackageRelease).order_by(PackageRelease.id)))
    assert releases
    for release in releases:
        publish_release(ported_session, release.id)
    assert all(release.published_at is not None for release in releases)
    expected = dict(ported_session.execute(
        select(FormulaToken.symbol_id, func.count(func.distinct(FormulaToken.formula_id)))
        .where(FormulaToken.symbol_id.is_not(None))
        .group_by(FormulaToken.symbol_id)
    ).all())
    actual = {
        symbol.id: count
        for symbol, count in SymbolService(ported_session).list_with_usage()
    }
    symbol_ids = set(ported_session.scalars(select(Symbol.id)))
    assert actual == {symbol_id: expected.get(symbol_id, 0) for symbol_id in symbol_ids}
