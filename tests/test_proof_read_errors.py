"""Proof read errors and empty drafts need only the shared logical layer."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dem.api import DemServices
from dem.db.models import Proof, ProofStep
from dem.errors import NotFoundError
from webapi.routers.proofs import list_proof_formulas, list_proof_steps


SEED_PHASE = "public_demo"


def test_bulk_read_reports_an_unknown_proof(fresh_seeded_session: Session) -> None:
    """Without the existence check this would return an empty list, not a 404."""
    dem = DemServices(fresh_seeded_session)
    missing = (fresh_seeded_session.scalar(select(func.max(Proof.id))) or 0) + 1

    with pytest.raises(NotFoundError):
        list_proof_formulas(missing, dem)


def test_empty_and_unknown_proofs(fresh_seeded_session):
    dem = DemServices(fresh_seeded_session)
    source = fresh_seeded_session.scalar(select(Proof).limit(1))
    theorem = dem.theorems.register(
        "empty display theorem", source.theorem.conclusion_formula_id,
        namespace="test.proof-steps",
    )
    empty = dem.proofs.create_proof(theorem_id=theorem.id, name="empty display test")
    assert list_proof_steps(empty.id, dem) == []
    missing = fresh_seeded_session.scalar(select(func.max(Proof.id))) + 1
    with pytest.raises(NotFoundError):
        list_proof_steps(missing, dem)
