"""Tier A guards on definitional axioms and definitions.

Deleting a definition must not silently delete or orphan its defining axiom, and
the columns that decide which axioms a proof rests on must stay fixed.
"""

from dataclasses import dataclass

import pytest
from psycopg.errors import ForeignKeyViolation
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from dem.db import triggers
from dem.db.models import Axiom, Definition
from dem.db.seed import seed_inference_rules, seed_language
from dem.services.definition import DefinitionService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.symbol import SymbolService
from dem.services.theorem import TheoremService
from dem.types import AxiomStepInput, PredicateDefinitionInput, SymbolTypeName, Token

DELETE_MESSAGE = "a definition with a defining axiom cannot be deleted"
CITED_MESSAGE = "an axiom cited by a verified proof cannot be deleted"
CLASSIFICATION_MESSAGE = "axiom definitional classification is immutable"
SEMANTICS_MESSAGE = "definition semantics are immutable"


def _define(session, name, variable_id, body_id):
    definition = DefinitionService(session).register(
        PredicateDefinitionInput(name, (variable_id,), body_id)
    )
    return session.scalars(select(Axiom).where(Axiom.definition_id == definition.id)).one()


def _reflexivity(session):
    """A term variable and the formula ``x = x`` used as a definition body."""
    symbols = SymbolService(session)
    term = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value)
    x = symbols.register("delete-x", term.id, 0)
    eq = symbols.get_by_role("equality")
    body = FormulaService(session).register(
        [Token(symbol_id=i) for i in (eq.id, x.id, x.id)]
    )
    return x.id, body.id


def _verified_use(session, theorem_id, axiom_id):
    proofs = ProofService(session)
    proof = proofs.create_proof(theorem_id)
    proofs.add_step(proof.id, AxiomStepInput(axiom_id))
    proofs.validate(proof.id)
    return proof


def predicate_rows(session):
    """Two defining axioms, only the first cited by a verified proof."""
    variable_id, body_id = _reflexivity(session)
    cited = _define(session, "delete-cited", variable_id, body_id)
    unused = _define(session, "delete-unused", variable_id, body_id)
    theorem = TheoremService(session).register("delete-use", cited.formula_id)
    proof = _verified_use(session, theorem.id, cited.id)
    return cited, unused, proof


def _bare_symbol(session, name, type_name=SymbolTypeName.PREDICATE):
    symbols = SymbolService(session)
    kind = symbols.get_symbol_type_by_name(type_name.value)
    return symbols.register(name, kind.id, 0)


def _bare_definition(session, name, *, kind="predicate", type_name=SymbolTypeName.PREDICATE,
                     proof_id=None):
    """A definition row without a defining axiom, written below the service layer."""
    symbol = _bare_symbol(session, name, type_name)
    definition = Definition(
        namespace_id=symbol.namespace_id, name=symbol.name, new_symbol_id=symbol.id,
        kind=kind, existence_uniqueness_proof_id=proof_id,
    )
    session.add(definition)
    session.flush()
    return definition


def exercise_definition_deletes(session):
    cited, unused, _ = predicate_rows(session)
    delete = text("DELETE FROM definition WHERE id = :id")
    for axiom in (cited, unused):
        with pytest.raises(IntegrityError, match=DELETE_MESSAGE), session.begin_nested():
            session.execute(delete, {"id": axiom.definition_id})
    with pytest.raises(IntegrityError, match=CITED_MESSAGE), session.begin_nested():
        session.execute(text("DELETE FROM axiom WHERE id = :id"), {"id": cited.id})
    assert session.execute(
        text("UPDATE definition SET remarks = 'edited' WHERE id = :id"),
        {"id": cited.definition_id},
    ).rowcount == 1
    # Ordered removal is allowed. Also check an independently created bare row.
    assert session.execute(text("DELETE FROM axiom WHERE id = :id"), {"id": unused.id}).rowcount == 1
    assert session.execute(delete, {"id": unused.definition_id}).rowcount == 1
    bare = _bare_definition(session, "delete-bare")
    assert session.execute(delete, {"id": bare.id}).rowcount == 1


@pytest.fixture
def session(pg_empty_session):
    seed_language(pg_empty_session)
    seed_inference_rules(pg_empty_session)
    return pg_empty_session


@dataclass(frozen=True)
class Rows:
    cited_axiom: int
    cited_definition: int
    unused_axiom: int
    unused_definition: int
    draft_axiom: int
    bare_definition: int
    described_definition: int
    other_proof: int
    spare_symbol: int
    spare_name: str


@pytest.fixture
def rows(session):
    cited, unused, proof = predicate_rows(session)
    variable_id, body_id = _reflexivity_ids(session, cited)
    draft_axiom = _define(session, "delete-draft-cited", variable_id, body_id)
    theorem = TheoremService(session).register("delete-draft-use", draft_axiom.formula_id)
    proofs = ProofService(session)
    draft = proofs.create_proof(theorem.id)
    proofs.add_step(draft.id, AxiomStepInput(draft_axiom.id))
    bare = _bare_definition(session, "delete-bare-target")
    described = _bare_definition(
        session, "delete-described", kind="function_desc",
        type_name=SymbolTypeName.FUNCTION, proof_id=proof.id,
    )
    other_proof = _verified_use(session, proof.theorem_id, cited.id)
    spare = _bare_symbol(session, "delete-spare")
    session.flush()
    return Rows(
        cited.id, cited.definition_id, unused.id, unused.definition_id,
        draft_axiom.id, bare.id, described.id, other_proof.id, spare.id, spare.name,
    )


def _reflexivity_ids(session, cited):
    """Reuse the body variable and formula that ``predicate_rows`` registered."""
    symbols = SymbolService(session)
    x = symbols.get_by_name("delete-x")
    eq = symbols.get_by_role("equality")
    body = FormulaService(session).register(
        [Token(symbol_id=i) for i in (eq.id, x.id, x.id)]
    )
    return x.id, body.id


# name: (trigger, SQL, parameters from Rows, exact message)
PROBES = {
    "axiom_origin_kind": (
        "axiom_definition_immutable_update",
        "UPDATE axiom SET origin_kind = 'primitive' WHERE id = :id",
        lambda r: {"id": r.cited_axiom},
        CLASSIFICATION_MESSAGE,
    ),
    "axiom_to_primitive": (
        "axiom_definition_immutable_update",
        "UPDATE axiom SET origin_kind = 'primitive', definition_id = NULL WHERE id = :id",
        lambda r: {"id": r.cited_axiom},
        CLASSIFICATION_MESSAGE,
    ),
    "axiom_repointed": (
        "axiom_definition_immutable_update",
        "UPDATE axiom SET definition_id = :target WHERE id = :id",
        lambda r: {"id": r.cited_axiom, "target": r.bare_definition},
        CLASSIFICATION_MESSAGE,
    ),
    "axiom_delete_cited": (
        "axiom_no_delete_referenced",
        "DELETE FROM axiom WHERE id = :id",
        lambda r: {"id": r.cited_axiom},
        CITED_MESSAGE,
    ),
    "definition_kind": (
        "definition_semantics_immutable_update",
        "UPDATE definition SET kind = 'function' WHERE id = :id",
        lambda r: {"id": r.cited_definition},
        SEMANTICS_MESSAGE,
    ),
    "definition_symbol": (
        "definition_semantics_immutable_update",
        "UPDATE definition SET new_symbol_id = :symbol, name = :name WHERE id = :id",
        lambda r: {"id": r.cited_definition, "symbol": r.spare_symbol, "name": r.spare_name},
        SEMANTICS_MESSAGE,
    ),
    "definition_existence_proof": (
        "definition_semantics_immutable_update",
        "UPDATE definition SET existence_uniqueness_proof_id = :proof WHERE id = :id",
        lambda r: {"id": r.described_definition, "proof": r.other_proof},
        SEMANTICS_MESSAGE,
    ),
    "definition_requires_existence": (
        "definition_semantics_immutable_update",
        "UPDATE definition SET requires_existence_proof = NOT requires_existence_proof "
        "WHERE id = :id",
        lambda r: {"id": r.cited_definition},
        SEMANTICS_MESSAGE,
    ),
    "definition_requires_uniqueness": (
        "definition_semantics_immutable_update",
        "UPDATE definition SET requires_uniqueness_proof = NOT requires_uniqueness_proof "
        "WHERE id = :id",
        lambda r: {"id": r.cited_definition},
        SEMANTICS_MESSAGE,
    ),
    "definition_delete_uncited": (
        "definition_no_delete_referenced",
        "DELETE FROM definition WHERE id = :id",
        lambda r: {"id": r.unused_definition},
        DELETE_MESSAGE,
    ),
}


def _assert_rejected(session, rows, probe):
    _, sql, params, message = PROBES[probe]
    # Always roll back, so that a wrongly accepted write cannot leak into
    # the assertions that follow.
    savepoint = session.begin_nested()
    try:
        with pytest.raises(IntegrityError, match=message):
            session.execute(text(sql), params(rows))
    finally:
        savepoint.rollback()


def _drop_foreign_key(session, table, referenced):
    names = list(session.scalars(text(
        "SELECT conname FROM pg_constraint WHERE contype = 'f' "
        "AND conrelid = CAST(:table AS regclass) "
        "AND confrelid = CAST(:referenced AS regclass)"
    ), {"table": table, "referenced": referenced}))
    assert names, (table, referenced)
    # PostgreSQL refuses DDL while a deferred constraint trigger is pending.
    session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
    for name in names:
        session.execute(text(f'ALTER TABLE {table} DROP CONSTRAINT "{name}"'))
    session.execute(text("SET CONSTRAINTS ALL DEFERRED"))


@pytest.mark.parametrize("probe", PROBES)
def test_guard_rejects_and_dropping_it_is_detected(session, rows, probe):
    _assert_rejected(session, rows, probe)
    trigger, sql, params, _ = PROBES[probe]
    table = next(s.table for s in triggers.TIER_A_TRIGGER_SPECS if s.name == trigger)
    mutated = session.begin_nested()
    try:
        session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
        session.execute(text(f"DROP TRIGGER {trigger} ON {table}"))
        # A CHECK or foreign key may still refuse the write; that must not
        # masquerade as the guard.
        with pytest.raises((AssertionError, pytest.fail.Exception)):
            _assert_rejected(session, rows, probe)
        if probe == "axiom_delete_cited":
            _drop_foreign_key(session, "proof_step", "axiom")
        if probe != "axiom_origin_kind":  # also refused by the CHECK constraint
            assert session.execute(text(sql), params(rows)).rowcount == 1
    finally:
        mutated.rollback()
    _assert_rejected(session, rows, probe)


CONDITION_MUTATIONS = {
    "axiom_origin_kind": "NEW.origin_kind IS DISTINCT FROM OLD.origin_kind",
    "axiom_repointed": "NEW.definition_id IS DISTINCT FROM OLD.definition_id",
    "axiom_delete_cited": (
        "proof_step.axiom_id = OLD.id AND proof.status = 'verified'"
    ),
    "definition_kind": "NEW.kind IS DISTINCT FROM OLD.kind",
    "definition_symbol": "NEW.new_symbol_id IS DISTINCT FROM OLD.new_symbol_id",
    "definition_existence_proof": (
        "NEW.existence_uniqueness_proof_id IS DISTINCT FROM OLD.existence_uniqueness_proof_id"
    ),
    "definition_requires_existence": (
        "NEW.requires_existence_proof IS DISTINCT FROM OLD.requires_existence_proof"
    ),
    "definition_requires_uniqueness": (
        "NEW.requires_uniqueness_proof IS DISTINCT FROM OLD.requires_uniqueness_proof"
    ),
    "definition_delete_uncited": (
        "EXISTS (SELECT 1 FROM axiom WHERE axiom.definition_id = OLD.id)"
    ),
}


@pytest.mark.parametrize("probe", CONDITION_MUTATIONS)
def test_weakening_each_guard_condition_is_detected(session, rows, probe):
    condition = CONDITION_MUTATIONS[probe]
    original = triggers._POSTGRES_FUNCTION
    assert original.count(condition) == 1
    weakened = original.replace(condition, "FALSE")
    assert weakened != original
    mutated = session.begin_nested()
    try:
        session.connection().exec_driver_sql(weakened)
        with pytest.raises((AssertionError, pytest.fail.Exception)):
            _assert_rejected(session, rows, probe)
    finally:
        mutated.rollback()
    _assert_rejected(session, rows, probe)


def test_non_semantic_edits_and_ordered_removal_stay_accepted(session, rows):
    accepted = (
        ("UPDATE axiom SET remarks = 'r', description = 'd' WHERE id = :id", rows.cited_axiom),
        ("UPDATE axiom SET origin_kind = origin_kind, definition_id = definition_id "
         "WHERE id = :id", rows.cited_axiom),
        ("UPDATE definition SET remarks = 'r', description = 'd' WHERE id = :id",
         rows.cited_definition),
        ("UPDATE definition SET kind = kind, new_symbol_id = new_symbol_id, "
         "existence_uniqueness_proof_id = existence_uniqueness_proof_id, "
         "requires_existence_proof = requires_existence_proof, "
         "requires_uniqueness_proof = requires_uniqueness_proof WHERE id = :id",
         rows.described_definition),
        ("DELETE FROM axiom WHERE id = :id", rows.unused_axiom),
        ("DELETE FROM definition WHERE id = :id", rows.unused_definition),
        ("DELETE FROM definition WHERE id = :id", rows.bare_definition),
    )
    for sql, row_id in accepted:
        assert session.execute(text(sql), {"id": row_id}).rowcount == 1, sql


def test_axiom_cited_only_by_a_draft_is_still_held_by_its_foreign_key(session, rows):
    with pytest.raises(IntegrityError) as caught, session.begin_nested():
        session.execute(text("DELETE FROM axiom WHERE id = :id"), {"id": rows.draft_axiom})
    assert isinstance(caught.value.orig, ForeignKeyViolation)


def test_delete_guards_hold_without_foreign_keys(session):
    _drop_foreign_key(session, "proof_step", "axiom")
    _drop_foreign_key(session, "axiom", "definition")
    exercise_definition_deletes(session)
