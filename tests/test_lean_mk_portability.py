"""MK's portable mathematics is independent of the selected logical basis."""
import os
import pytest
from sqlalchemy import select
from dem.db.models import Axiom, Formula, Namespace, Proof, Theorem
from dem.db.models.theorem import TheoremPremise
from dem.db.seeds.lean_mk import MK_NAMESPACE
from dem.services.proof import ProofService

SEED_PHASE = 'lean_mk'


@pytest.fixture(scope='module')
def formal_mk_reference(seed_snapshot_factory):
    with seed_snapshot_factory.session('public_core', os.environ.get('DEM_TEST_DATABASE', 'sqlite')) as session:
        from lean_logic_fixture import seed_alternate_logic, seed_lean_primitives
        from dem.db.seeds.lean_foundation import seed_lean_foundation
        from dem.db.seeds.lean_vocabulary import seed_lean_vocabulary
        seed_lean_primitives(session)
        seed_lean_foundation(session, seed_alternate_logic(
            session, "test.lean.reference.logic", "test.reference.birth",
        ))
        seed_lean_vocabulary(session)
        from dem.db.seeds.lean_mk import seed_lean_mk
        seed_lean_mk(session)
        yield session


def test_mk_portable_hashes_and_all_proofs_match(seeded_session, formal_mk_reference):
    def hashes(s):
        return {model.__tablename__: dict(s.execute(select(model.name, Formula.hash)
            .join(Namespace, model.namespace_id == Namespace.id).join(Formula, col == Formula.id)
            .where(Namespace.name == MK_NAMESPACE)).all()) for model,col in (
            (Axiom,Axiom.formula_id),(Theorem,Theorem.conclusion_formula_id))}
    assert hashes(seeded_session) == hashes(formal_mk_reference)
    assert len(hashes(seeded_session)['theorem']) == 12
    def premises(s):
        return list(s.execute(select(Theorem.name, TheoremPremise.ord, Formula.hash)
            .join(Namespace, Theorem.namespace_id == Namespace.id)
            .join(TheoremPremise, TheoremPremise.theorem_id == Theorem.id)
            .join(Formula, Formula.id == TheoremPremise.formula_id)
            .where(Namespace.name == MK_NAMESPACE).order_by(Theorem.name, TheoremPremise.ord)).all())
    assert premises(seeded_session) == premises(formal_mk_reference)
    service = ProofService(seeded_session)
    for proof in seeded_session.scalars(select(Proof).join(Theorem, Theorem.id == Proof.theorem_id)
            .join(Namespace, Theorem.namespace_id == Namespace.id).where(Namespace.name == MK_NAMESPACE)):
        assert proof.status == 'verified'
        service.validate(proof.id)
