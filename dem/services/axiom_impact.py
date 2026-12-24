"""Which recorded proofs and theorems rest on a given set of axioms.

A concern is a non-empty set of axiom ids; a proof is affected when it uses
every axiom in the set.  Reporting only: nothing here feeds proof validation or
axiom-system membership.  Dependencies come from dem/services/used_axioms.py
alone (docs/design/kernel/trust-boundary.md §5 rule 5).

Read the verified proofs (`load_verified_proof_ids()`) before the dependency
graph (`load_proof_axiom_usage()`).  Under PostgreSQL's default READ COMMITTED
every statement sees a newer state, so in the reverse order a proof verified
between the two reads would look like a proof that uses no axiom.
"""
from __future__ import annotations

from collections.abc import Collection, Hashable, Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.models.theorem import Proof
from dem.errors import ValidationError
from dem.services.used_axioms import (
    load_definition_axioms,
    load_proof_edges,
    used_axiom_ids_by_proof,
)

TheoremImpact = Literal["none", "some_proofs", "all_proofs"]


@dataclass(frozen=True)
class ProofAxiomUsage:
    """Non-defining axioms per proof. An absent proof uses none."""

    used_axiom_ids: Mapping[int, frozenset[int]]  # transitive closure
    direct_axiom_ids: Mapping[int, frozenset[int]]  # cited by the proof's own steps

    def used(self, proof_id: int) -> frozenset[int]:
        return self.used_axiom_ids.get(proof_id, frozenset())

    def direct(self, proof_id: int) -> frozenset[int]:
        return self.direct_axiom_ids.get(proof_id, frozenset())


@dataclass(frozen=True)
class TheoremJudgement[K: Hashable]:
    impact: TheoremImpact
    verified_proof_count: int
    affected_proof_ids: tuple[int, ...]  # order of the input proofs
    concern_keys: tuple[K, ...]  # order of the input concerns


def require_axiom_set(axiom_ids: Iterable[int]) -> frozenset[int]:
    """The ids as a set; an empty set would match every proof, so reject it."""
    result = frozenset(axiom_ids)
    if not result:
        raise ValidationError("an axiom set must not be empty", code="axiom_impact.empty_set")
    return result


def affects(concern: frozenset[int], used: frozenset[int]) -> bool:
    """Whether a proof using `used` rests on every axiom of the concern."""
    return require_axiom_set(concern) <= used


def matching_concerns[K: Hashable](
    used: frozenset[int], concerns: Mapping[K, frozenset[int]]
) -> tuple[K, ...]:
    """Keys of the concerns that affect one proof, whatever the proof's status."""
    return tuple(key for key, concern in concerns.items() if affects(concern, used))


def classify_theorem(verified_count: int, affected_count: int) -> TheoremImpact:
    if not 0 <= affected_count <= verified_count:
        raise ValueError(
            f"affected proof count {affected_count} is outside 0..{verified_count}"
        )
    # A theorem without verified proofs has lost nothing.
    if affected_count == 0:
        return "none"
    if affected_count == verified_count:
        return "all_proofs"
    return "some_proofs"


def judge_theorem[K: Hashable](
    verified_proof_ids: Collection[int],
    usage: ProofAxiomUsage,
    concerns: Mapping[K, frozenset[int]],
) -> TheoremJudgement[K]:
    """Judge each verified proof on its own; no axiom has to be shared by all."""
    affected: list[int] = []
    matched: set[K] = set()
    for proof_id in verified_proof_ids:
        keys = matching_concerns(usage.used(proof_id), concerns)
        if keys:
            affected.append(proof_id)
            matched.update(keys)
    return TheoremJudgement(
        classify_theorem(len(verified_proof_ids), len(affected)),
        len(verified_proof_ids),
        tuple(affected),
        tuple(key for key in concerns if key in matched),
    )


def load_verified_proof_ids(session: Session) -> dict[int, tuple[int, ...]]:
    """theorem id -> ids of its verified proofs; other theorems are absent.

    Call this before `load_proof_axiom_usage()` (see the module docstring).
    """
    grouped: dict[int, list[int]] = {}
    rows = session.execute(
        select(Proof.theorem_id, Proof.id)
        .where(Proof.status == "verified")
        .order_by(Proof.id)
    )
    for theorem_id, proof_id in rows:
        grouped.setdefault(theorem_id, []).append(proof_id)
    return {theorem_id: tuple(proof_ids) for theorem_id, proof_ids in grouped.items()}


def load_proof_axiom_usage(session: Session) -> ProofAxiomUsage:
    """Closure and direct citations of every proof, defining axioms removed.

    Call this after `load_verified_proof_ids()` (see the module docstring).
    A `DefinitionIntegrityError` is left to propagate: damaged data must not
    produce a partial answer.
    """
    edges = load_proof_edges(session)
    definition_axioms = load_definition_axioms(session)
    closures = used_axiom_ids_by_proof(edges, definition_axioms)
    drop = definition_axioms.drop_defining
    return ProofAxiomUsage(
        {proof_id: drop(ids) for proof_id, ids in closures.items()},
        {proof_id: drop(ids) for proof_id, ids in edges.direct_axiom_ids.items()},
    )
