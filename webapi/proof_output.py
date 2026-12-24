"""The one projection of proofs onto responses."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy.orm import Session

from dem.db.models.theorem import Proof
from dem.services.axiom_concern import AxiomConcernService, ConcernReport
from webapi.schemas import ProofOut


def proof_outputs(
    session: Session, proofs: Iterable[Proof], *, report: ConcernReport | None = None
) -> list[ProofOut]:
    """Every status is judged alike, drafts and rejected proofs included.

    `report`, if given, must have been taken after `proofs` were loaded.
    """
    items = list(proofs)
    if not items:
        return []
    if report is None:
        report = AxiomConcernService(session).report()
    return [
        ProofOut(
            **{name: getattr(proof, name)
               for name in ProofOut.model_fields if name != "concern_ids"},
            concern_ids=list(report.for_proof(proof.id)),
        )
        for proof in items
    ]


def proof_output(
    session: Session, proof: Proof, *, report: ConcernReport | None = None
) -> ProofOut:
    return proof_outputs(session, [proof], report=report)[0]
