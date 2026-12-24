"""Test helper for axiom concerns (not a test module).

Rows are added through the ORM so that states the sync module refuses (no
member, a defining axiom) stay reachable for the read side.
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from dem.db.models import AxiomConcern, AxiomConcernMember
from dem.db.models.inference import Axiom

RAISED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)


def add_concern(
    session: Session,
    axioms: Iterable[Axiom],
    *,
    title: str = "t",
    raised_at: datetime = RAISED_AT,
    resolved_at: datetime | None = None,
    description: str | None = None,
    source_url: str | None = None,
    public_id: str | None = None,
) -> str:
    concern = AxiomConcern(
        title=title,
        raised_at=raised_at,
        resolved_at=resolved_at,
        description=description,
        source_url=source_url,
        public_id=public_id,  # None takes the model default
    )
    session.add(concern)
    session.flush()
    session.add_all(
        AxiomConcernMember(concern_id=concern.id, axiom_id=axiom.id) for axiom in axioms
    )
    session.flush()
    return concern.public_id
