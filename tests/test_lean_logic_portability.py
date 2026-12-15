"""The Lean branch must survive a basis with unrelated axiom identities."""

import os

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dem.db.engine import make_engine
from dem.db.models import Axiom, Definition, Formula, Namespace, Proof, ProofStep, Theorem
from dem.db.models.theorem import TheoremPremise
from dem.db.seeds._lean_logic_interface import resolve_logic_axioms
from dem.db.seeds.lean_foundation import (
    LEAN_FOUNDATION, LEAN_FOUNDATION_WITHOUT_CHOICE, ZF_AXIOM_NAMES,
)
from dem.db.seeds.zf import ZF_NAMESPACE
from dem.services.axiom import AxiomService
from dem.services.proof import ProofService
from lean_logic_fixture import (
    ALTERNATE_NAMESPACE, assert_only_lean_theorem_citations, seed_alternate_lean_foundation,
)


SEED_PHASE = "lean_vocabulary"
LEAN = "dem.lean.foundation"


@pytest.fixture(scope="module")
def formal_lean_reference(seed_snapshot_factory):
    database = os.environ.get("DEM_TEST_DATABASE", "sqlite")
    with seed_snapshot_factory.session("public_core", database) as session:
        from lean_logic_fixture import seed_alternate_logic, seed_lean_primitives
        from dem.db.seeds.lean_foundation import seed_lean_foundation
        from dem.db.seeds.lean_vocabulary import seed_lean_vocabulary
        seed_lean_primitives(session)
        seed_lean_foundation(session, seed_alternate_logic(
            session, "test.lean.reference.logic", "test.reference.birth",
            name_prefix="ref-schema",
        ))
        seed_lean_vocabulary(session)
        yield session


def _statements(session):
    result = {}
    for model, column in (
        (Axiom, Axiom.formula_id),
        (Definition, Definition.display_formula_id),
        (Theorem, Theorem.conclusion_formula_id),
    ):
        result[model.__tablename__] = dict(session.execute(
            select(model.name, Formula.hash).join(Namespace, model.namespace_id == Namespace.id)
            .outerjoin(Formula, column == Formula.id).where(Namespace.name.in_((LEAN, ZF_NAMESPACE)) if model is Axiom else Namespace.name == LEAN)
        ).all())
    result["premises"] = list(session.execute(
        select(Theorem.name, TheoremPremise.ord, Formula.hash)
        .join(Namespace, Theorem.namespace_id == Namespace.id)
        .join(TheoremPremise, TheoremPremise.theorem_id == Theorem.id)
        .join(Formula, Formula.id == TheoremPremise.formula_id)
        .where(Namespace.name == LEAN).order_by(Theorem.name, TheoremPremise.ord)
    ).all())
    return result


def _members(session, name):
    service = AxiomService(session)
    return service.list_system_members(service.get_system_by_name(name).id)


def test_same_statements_and_system_member_hashes(seeded_session, formal_lean_reference):
    actual = _statements(seeded_session)
    assert actual == _statements(formal_lean_reference)
    assert len(actual["theorem"]) == 50
    for name in (LEAN_FOUNDATION_WITHOUT_CHOICE, LEAN_FOUNDATION):
        members = _members(seeded_session, name)
        reference = _members(formal_lean_reference, name)
        assert {a.formula.hash for a in members} == {a.formula.hash for a in reference}
        assert len(members) == len(reference)
    alt = [a for a in _members(seeded_session, LEAN_FOUNDATION_WITHOUT_CHOICE)
           if a.namespace.name == ALTERNATE_NAMESPACE]
    # 1 schema-forall-elim (overriding the t-based public_core axiom) + 14 ALTERNATE_SCHEMAS.
    assert len(alt) == 15
    original = _members(formal_lean_reference, LEAN_FOUNDATION_WITHOUT_CHOICE)
    for axiom in alt:
        counterpart = next(a for a in original if a.formula.hash == axiom.formula.hash)
        assert axiom.name != counterpart.name
        assert axiom.public_id != counterpart.public_id
        assert axiom.namespace.name != counterpart.namespace.name


def test_every_proof_is_verified_and_revalidates(seeded_session):
    proofs = list(seeded_session.scalars(
        select(Proof).join(Theorem, Proof.theorem_id == Theorem.id)
        .join(Namespace, Theorem.namespace_id == Namespace.id).where(Namespace.name == LEAN)
    ))
    assert len(proofs) == 50
    service = ProofService(seeded_session)
    system = AxiomService(seeded_session).get_system_by_name(LEAN_FOUNDATION_WITHOUT_CHOICE)
    for proof in proofs:
        assert proof.status == "verified"
        assert proof.theorem.status == "proven"
        service.validate(proof.id)
        assert service.is_valid_in_system(proof.id, system.id)


def test_all_theorem_steps_cite_only_lean_namespace(seeded_session):
    assert_only_lean_theorem_citations(seeded_session)


def test_alternate_traps_are_verified_and_have_permuted_premises(seeded_session):
    expected = {"存在除去": ("∃ x. φ¹(x)", "∀ x. (φ¹(x) → ψ)"),
                "選言除去": ("φ ∨ ψ", "ψ → χ", "φ → χ")}
    from dem.services.formula import FormulaService, compute_hash

    formulas = FormulaService(seeded_session)
    for name, texts in expected.items():
        theorem = seeded_session.scalar(select(Theorem).join(Namespace).where(
            Namespace.name == ALTERNATE_NAMESPACE, Theorem.name == name,
        ))
        assert theorem is not None
        hashes = []
        for text in texts:
            tokens, _ = formulas.parse_text(text)
            from dem.services.symbol import SymbolService
            symbols = SymbolService(seeded_session)
            hashes.append(compute_hash(tokens, {t.symbol_id: symbols.get(t.symbol_id).public_id
                                                for t in tokens if t.symbol_id is not None}))
        assert list(seeded_session.scalars(
            select(Formula.hash).join(TheoremPremise).where(TheoremPremise.theorem_id == theorem.id)
            .order_by(TheoremPremise.ord)
        )) == hashes
        proof = seeded_session.scalar(select(Proof).where(Proof.theorem_id == theorem.id))
        assert proof.status == "verified"


def test_resolver_accepts_only_the_given_set_without_writes(seeded_session):
    basis = [a for a in _members(seeded_session, LEAN_FOUNDATION_WITHOUT_CHOICE)
             if a.name not in ZF_AXIOM_NAMES]
    before = seeded_session.scalar(select(func.count(Formula.id)))
    assert set(resolve_logic_axioms(seeded_session, basis).values()) == {a.id for a in basis}
    assert seeded_session.scalar(select(func.count(Formula.id))) == before


def test_alternate_foundation_completion_is_idempotent(fresh_seeded_session):
    counts = lambda: tuple(fresh_seeded_session.scalar(select(func.count()).select_from(m))
                           for m in (Axiom, Definition, Theorem, Proof, ProofStep, Formula))
    before = counts()
    seed_alternate_lean_foundation(fresh_seeded_session)
    assert counts() == before
