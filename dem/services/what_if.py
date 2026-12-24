"""What would be lost if some axioms were not used: a read-only simulation."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.models.inference import Axiom
from dem.db.models.theorem import Theorem
from dem.errors import NotFoundError, ValidationError
from dem.services.axiom_impact import (
    judge_theorem,
    load_proof_axiom_usage,
    load_verified_proof_ids,
    require_axiom_set,
)
from dem.services.system_tags import visible_theorem_clause
from dem.services.used_axioms import is_defining_axiom


@dataclass(frozen=True)
class AffectedTheorem:
    theorem_id: int
    impact: Literal["some_proofs", "all_proofs"]
    verified_proof_count: int
    affected_proof_count: int
    direct_axiom_ids: tuple[int, ...]  # order of WhatIfResult.without
    indirect_axiom_ids: tuple[int, ...]  # same order, disjoint from direct

    @property
    def cites_directly(self) -> bool:
        return bool(self.direct_axiom_ids)


@dataclass(frozen=True)
class WhatIfResult:
    without: tuple[Axiom, ...]  # duplicates removed, input order
    verified_proof_count: int
    affected_proof_count: int
    all_proofs_count: int  # theorem counts
    some_proofs_count: int
    none_count: int
    affected: tuple[AffectedTheorem, ...]  # ascending theorem_id

    @property
    def direct_theorem_count(self) -> int:
        return sum(row.cites_directly for row in self.affected)


class WhatIfService:
    def __init__(self, session: Session) -> None:
        self._session = session

    def without_axioms(
        self,
        axiom_public_ids: Sequence[str],
        *,
        hidden_tags: frozenset[str] = frozenset(),
    ) -> WhatIfResult:
        """Theorems whose verified proofs use any one of the given axioms.

        Theorems carrying a hidden tag are left out of the counts and the list
        alike, but their proofs stay in the dependency graph.
        """
        axioms = self._resolve(axiom_public_ids)
        stmt = select(Theorem.id).order_by(Theorem.id)
        if hidden_tags:
            stmt = stmt.where(visible_theorem_clause(Theorem.id, hidden_tags))
        theorem_ids = list(self._session.scalars(stmt))
        # Verified proofs first, then the graph: see dem/services/axiom_impact.py.
        verified = load_verified_proof_ids(self._session)
        usage = load_proof_axiom_usage(self._session)
        # One concern per axiom: a single set of all of them would mean "a proof
        # using all of them" instead of "a proof using any of them".
        concerns = {axiom.id: require_axiom_set({axiom.id}) for axiom in axioms}

        verified_count = 0
        affected_count = 0
        theorem_counts = {"all_proofs": 0, "some_proofs": 0, "none": 0}
        affected: list[AffectedTheorem] = []
        for theorem_id in theorem_ids:
            proof_ids = verified.get(theorem_id, ())
            judgement = judge_theorem(proof_ids, usage, concerns)
            verified_count += judgement.verified_proof_count
            affected_count += len(judgement.affected_proof_ids)
            theorem_counts[judgement.impact] += 1
            if judgement.impact == "none":
                continue
            direct = set().union(*(usage.direct(proof_id) for proof_id in proof_ids))
            used = set().union(*(usage.used(proof_id) for proof_id in proof_ids))
            affected.append(
                AffectedTheorem(
                    theorem_id,
                    judgement.impact,
                    judgement.verified_proof_count,
                    len(judgement.affected_proof_ids),
                    tuple(axiom.id for axiom in axioms if axiom.id in direct),
                    tuple(
                        axiom.id for axiom in axioms
                        if axiom.id in used and axiom.id not in direct
                    ),
                )
            )
        return WhatIfResult(
            without=axioms,
            verified_proof_count=verified_count,
            affected_proof_count=affected_count,
            all_proofs_count=theorem_counts["all_proofs"],
            some_proofs_count=theorem_counts["some_proofs"],
            none_count=theorem_counts["none"],
            affected=tuple(affected),
        )

    def _resolve(self, axiom_public_ids: Sequence[str]) -> tuple[Axiom, ...]:
        """All the requested axioms, or an error: dropping some would answer
        a different question."""
        if not axiom_public_ids or any(not value.strip() for value in axiom_public_ids):
            raise ValidationError(
                "at least one axiom public id is required", code="what_if.axioms_required"
            )
        requested = list(dict.fromkeys(axiom_public_ids))
        # PostgreSQL cannot take a NUL character; no stored id contains one.
        searchable = [value for value in requested if "\x00" not in value]
        found = {
            axiom.public_id: axiom
            for axiom in self._session.scalars(
                select(Axiom).where(Axiom.public_id.in_(searchable))
            )
        }
        missing = [value for value in requested if value not in found]
        if missing:
            raise NotFoundError(
                "Axiom", missing[0], code="what_if.axiom_not_found",
                details={"public_ids": missing},
            )
        # A defining axiom is never counted as used, so accepting one would
        # always answer "nothing is affected".
        defining = [value for value in requested if is_defining_axiom(found[value])]
        if defining:
            raise ValidationError(
                "defining axioms cannot be selected", code="what_if.defining_axiom",
                details={"public_ids": defining},
            )
        return tuple(found[value] for value in requested)
