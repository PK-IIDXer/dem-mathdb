"""Read side of the reviewed axiom concerns.

A concern is a non-empty set of axioms under doubt; which proofs and theorems
rest on it is decided by `dem.services.axiom_impact`.  Reporting only: nothing
here feeds proof validation or axiom-system membership, and nothing writes.
Rows are written by `dem.services.axiom_concern_sync` alone.

`report()` reads the active concerns, then the verified proofs, then the
dependency graph.  A caller must load the proofs and theorems it is going to
answer about before asking for the report.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType

from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.models.axiom_concern import AxiomConcern, AxiomConcernMember
from dem.db.models.inference import Axiom
from dem.db.models.language import Namespace
from dem.services.axiom_impact import (
    ProofAxiomUsage,
    TheoremJudgement,
    judge_theorem,
    load_proof_axiom_usage,
    load_verified_proof_ids,
    matching_concerns,
    require_axiom_set,
)

_PINNED_REPORT = "dem.axiom_concern.pinned_report"


@dataclass(frozen=True)
class ConcernAxiom:
    id: int
    public_id: str
    name: str
    namespace_name: str


@dataclass(frozen=True)
class ActiveConcern:
    public_id: str
    title: str
    description: str | None
    source_url: str | None
    raised_at: datetime
    axioms: tuple[ConcernAxiom, ...]


@dataclass(frozen=True)
class ConcernReport:
    concerns: Mapping[str, frozenset[int]]  # public id -> axiom ids, list order
    verified: Mapping[int, tuple[int, ...]]
    usage: ProofAxiomUsage

    def for_proof(self, proof_id: int) -> tuple[str, ...]:
        """Concerns affecting one proof, whatever the proof's status."""
        return matching_concerns(self.usage.used(proof_id), self.concerns)

    def for_theorem(self, theorem_id: int) -> TheoremJudgement[str]:
        """How the theorem's verified proofs are affected."""
        return judge_theorem(self.verified.get(theorem_id, ()), self.usage, self.concerns)


EMPTY_REPORT = ConcernReport(
    MappingProxyType({}),
    MappingProxyType({}),
    ProofAxiomUsage(MappingProxyType({}), MappingProxyType({})),
)


class AxiomConcernService:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_active(self) -> tuple[ActiveConcern, ...]:
        """Unresolved concerns, oldest first, in one statement.

        The joins are outer so that a concern without members is seen and
        rejected (`axiom_impact.empty_set`) instead of silently left out.
        """
        rows = self._session.execute(
            select(
                AxiomConcern.public_id,
                AxiomConcern.title,
                AxiomConcern.description,
                AxiomConcern.source_url,
                AxiomConcern.raised_at,
                Axiom.id,
                Axiom.public_id,
                Axiom.name,
                Namespace.name,
            )
            .outerjoin(AxiomConcernMember, AxiomConcernMember.concern_id == AxiomConcern.id)
            .outerjoin(Axiom, Axiom.id == AxiomConcernMember.axiom_id)
            .outerjoin(Namespace, Namespace.id == Axiom.namespace_id)
            .where(AxiomConcern.resolved_at.is_(None))
            .order_by(AxiomConcern.raised_at, AxiomConcern.public_id, Axiom.id)
        )
        headers: dict[str, tuple] = {}
        members: dict[str, list[ConcernAxiom]] = {}
        for public_id, title, description, source_url, raised_at, *axiom in rows:
            headers[public_id] = (title, description, source_url, raised_at)
            found = members.setdefault(public_id, [])
            if axiom[0] is not None:
                found.append(ConcernAxiom(*axiom))
        for found in members.values():
            require_axiom_set(axiom.id for axiom in found)
        return tuple(
            ActiveConcern(public_id, *header, tuple(members[public_id]))
            for public_id, header in headers.items()
        )

    def report(self) -> ConcernReport:
        pinned = self._session.info.get(_PINNED_REPORT)
        if pinned is not None:
            return pinned
        concerns = {
            concern.public_id: require_axiom_set(axiom.id for axiom in concern.axioms)
            for concern in self.list_active()
        }
        if not concerns:
            return EMPTY_REPORT  # no graph read
        verified = load_verified_proof_ids(self._session)
        usage = load_proof_axiom_usage(self._session)
        return ConcernReport(concerns, verified, usage)


def pin_report(session: Session, report: ConcernReport | None = None) -> ConcernReport:
    """Make `report()` on this session return one fixed value until unpinned.

    For `scripts/public_api_data.py` only, whose whole capture runs on a single
    read-only REPEATABLE READ snapshot.  A request under READ COMMITTED must not
    pin: its reads would go stale.  Pass the returned value back to restore it
    after `session.info` has been cleared.
    """
    if report is None:
        report = AxiomConcernService(session).report()
    session.info[_PINNED_REPORT] = report
    return report


def unpin_report(session: Session) -> None:
    session.info.pop(_PINNED_REPORT, None)
