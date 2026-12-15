from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.models.inference import AxiomSystem


def mark_comparison_system(session: Session, names: Iterable[str], rank: int) -> None:
    """Put a seeded system in the default comparison at ``rank``.

    Display data only: it chooses which ``is-valid-in-system`` checks the
    theorem panel shows, never what a proof is valid in.  Each foundation's
    seed marks its own systems, so the choice travels with the foundation's
    data.  A missing system is left alone; an unchanged rank writes nothing,
    so a completed layer stays a no-op.
    """
    system = session.scalar(
        select(AxiomSystem).where(AxiomSystem.name.in_(tuple(names))).order_by(AxiomSystem.id)
    )
    if system is not None and system.comparison_rank != rank:
        system.comparison_rank = rank
        session.flush()
