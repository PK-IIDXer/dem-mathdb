"""Adversarial formula matching, independent of the expensive seed cascade."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dem.db.engine import make_engine
from dem.db.models import Base
from dem.db.models.language import Formula
from dem.db.seed import seed_inference_rules, seed_language
from dem.db.seeds._lean_logic_interface import LOGIC_AXIOMS, resolve_logic_axioms
from dem.db.seeds.hilbert import seed_hilbert_core
from dem.errors import ValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.symbol import SymbolService
from dem.types import Token
from lean_logic_fixture import seed_alternate_logic


@pytest.fixture(scope="module")
def logical_basis(seed_snapshot_factory):
    with seed_snapshot_factory.empty_database_url() as url:
        engine = make_engine(url)
        Base.metadata.create_all(engine)
        try:
            with Session(engine) as session:
                seed_language(session)
                seed_inference_rules(session)
                seed_hilbert_core(session)
                candidates = seed_alternate_logic(session)
                session.commit()
                yield session, candidates
        finally:
            engine.dispose()


def test_matrix_accepts_renamed_basis_and_extra_axioms(logical_basis):
    session, candidates = logical_basis
    expected_ids = {axiom.id for axiom in candidates}
    formulas = FormulaService(session)
    tokens, _ = formulas.parse_text("⊥ → ⊥")
    extra = AxiomService(session).register(
        "unrelated", formulas.register(tokens).id, namespace="test.extra.logic",
    )
    result = resolve_logic_axioms(session, [extra, *reversed(candidates)])
    assert set(result) == set(LOGIC_AXIOMS)
    assert set(result.values()) == expected_ids
    # A candidate collection is a set of axioms, so repeating the very same
    # row does not introduce a second distinct axiom.
    assert resolve_logic_axioms(session, candidates * 2) == result


@pytest.mark.parametrize("role", LOGIC_AXIOMS)
@pytest.mark.parametrize("damage", ("missing", "duplicate", "altered"))
def test_matrix_rejects_missing_duplicate_or_altered(logical_basis, role, damage):
    session, candidates = logical_basis
    resolved = resolve_logic_axioms(session, candidates)
    target = next(a for a in candidates if a.id == resolved[role])
    with session.begin_nested() as transaction:
        modified = [a for a in candidates if a.id != target.id]
        if damage != "missing":
            formula_id = target.formula_id
            if damage == "altered":
                # Same name, changed statement: even identity matching is
                # insufficient. K's altered statement is ψ → φ → ψ.
                formulas = FormulaService(session)
                text = "ψ → φ → ψ" if role == "K" else f"({LOGIC_AXIOMS[role]}) → ⊥"
                tokens, _ = formulas.parse_text(text)
                formula_id = formulas.register(tokens).id
            replacement = AxiomService(session).register(
                target.name, formula_id, namespace="test.damaged.logic",
            )
            modified.append(replacement)
            if damage == "duplicate":
                modified.append(target)
        with pytest.raises(ValidationError, match=repr(role)):
            resolve_logic_axioms(session, modified)
        # No changes from this case may leak into the next matrix cell.
        transaction.rollback()


def test_resolver_is_read_only_when_expected_formula_is_absent(seed_snapshot_factory):
    with seed_snapshot_factory.empty_database_url() as url:
        engine = make_engine(url)
        Base.metadata.create_all(engine)
        try:
            with Session(engine) as session:
                seed_language(session)
                seed_inference_rules(session)
                seed_hilbert_core(session)
                candidates = seed_alternate_logic(session)
                candidates = [a for a in candidates if a.name != "schema-0"]
                session.commit()
                before = session.scalar(select(func.count(Formula.id)))
                session.connection().exec_driver_sql("SET TRANSACTION READ ONLY")
                with pytest.raises(ValidationError, match="bottom_elim"):
                    resolve_logic_axioms(session, candidates)
                assert session.scalar(select(func.count(Formula.id))) == before
        finally:
            engine.dispose()


def test_resolver_rejects_swapped_axioms_despite_pending_public_ids(logical_basis):
    """Dirty ORM identities cannot redefine the 22 persisted logical roles."""
    session, _ = logical_basis
    symbols, formulas = SymbolService(session), FormulaService(session)
    conjunction, disjunction = symbols.get_by_name("∧"), symbols.get_by_name("∨")
    original_ids = conjunction.public_id, disjunction.public_id
    permutation = {conjunction.id: disjunction.id, disjunction.id: conjunction.id}
    transaction = session.begin_nested()
    try:
        candidates = []
        for role, text in LOGIC_AXIOMS.items():
            tokens, _ = formulas.parse_text(text)
            swapped = [Token(symbol_id=permutation.get(t.symbol_id, t.symbol_id))
                       if t.symbol_id is not None else t for t in tokens]
            candidates.append(AxiomService(session).register(
                f"swapped-{role}", formulas.register(swapped).id,
                namespace="test.pending.identities",
            ))
        session.flush()
        conjunction.public_id, disjunction.public_id = reversed(original_ids)
        with pytest.raises(ValidationError, match="and_intro"):
            resolve_logic_axioms(session, candidates)
    finally:
        conjunction.public_id, disjunction.public_id = original_ids
        transaction.rollback()
