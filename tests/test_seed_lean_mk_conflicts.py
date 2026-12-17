"""Conflicting MK packages start at exactly the vocabulary parent phase."""
import pytest
from sqlalchemy import func, select
from dem.db.models import Axiom, Theorem, Proof
from dem.db.seeds._lean_kit import LeanKit
from dem.db.seeds.lean_mk import CLASS_COMPREHENSION, MK_NAMESPACE, seed_lean_mk
from dem.services.axiom import AxiomService

SEED_PHASE = "lean_vocabulary"


def test_seed_rejects_same_mk_axiom_name_with_different_formula(fresh_seeded_session):
    s = fresh_seeded_session
    kit = LeanKit(s)
    AxiomService(s).register(CLASS_COMPREHENSION, kit.f('⊥').id, namespace=MK_NAMESPACE)
    before = tuple(s.scalar(select(func.count()).select_from(m)) for m in (Axiom, Theorem, Proof))
    with pytest.raises(ValueError, match='different formula'): seed_lean_mk(s)
    assert tuple(s.scalar(select(func.count()).select_from(m)) for m in (Axiom, Theorem, Proof)) == before
