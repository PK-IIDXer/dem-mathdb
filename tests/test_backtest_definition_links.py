"""The independent checker refuses inconsistent definition links.

It reads the database with its own SQL, so it needs its own fail-closed checks.
"""

import re

import pytest
from sqlalchemy import create_engine

from scripts.backtest.dem_db import BacktestError, DefinitionJustification, DemDatabase

METHODS = ("definition_derived_axiom_ids", "definition_justifications")
MISSING_PROOF = "definition 'D' justification proof 102 is missing or not verified"


def _build(url, damage):
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            for statement in (
                "create table definition(id integer, name text, kind text, "
                "existence_uniqueness_proof_id integer)",
                "create table proof(id integer, theorem_id integer, status text)",
                "create table axiom(id integer, definition_id integer, origin_kind text)",
                "insert into definition values (1, 'D', 'function_desc', 102)",
                "insert into proof values (102, 2, 'verified')",
                "insert into axiom values (10, 1, 'definition_derived')",
                *damage,
            ):
                connection.exec_driver_sql(statement)
    finally:
        engine.dispose()


def test_consistent_links_are_accepted(seed_snapshot_factory):
    with seed_snapshot_factory.empty_database_url() as url:
        _build(url, ())
        with DemDatabase(url) as db:
            assert db.definition_derived_axiom_ids() == frozenset({10})
            assert db.definition_justifications() == {
                10: DefinitionJustification("D", 102, 2)
            }


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize(("damage", "message"), [
    ("delete from definition", "axiom 10 names missing definition 1"),
    ("delete from proof", MISSING_PROOF),
    ("update proof set status = 'draft'", MISSING_PROOF),
    ("update proof set status = null", MISSING_PROOF),
    ("update axiom set origin_kind = 'primitive'",
     "axiom 10 has definition_id 1 but origin_kind 'primitive'"),
    ("update axiom set origin_kind = null",
     "axiom 10 has definition_id 1 but origin_kind None"),
    ("update definition set existence_uniqueness_proof_id = null",
     "definition 'D' of kind 'function_desc' (axiom 10) has no justification proof"),
    ("update definition set kind = 'predicate'",
     "definition 'D' of kind 'predicate' (axiom 10) names justification proof 102"),
    ("update definition set kind = null, existence_uniqueness_proof_id = null",
     "definition 'D' of kind None (axiom 10) has no justification proof"),
])
def test_invalid_definition_links(seed_snapshot_factory, method, damage, message):
    with seed_snapshot_factory.empty_database_url() as url:
        _build(url, (damage,))
        with DemDatabase(url) as db, pytest.raises(BacktestError, match=re.escape(message)):
            getattr(db, method)()
