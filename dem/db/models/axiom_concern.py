from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from dem.db.base import Base
from dem.identity import new_public_id


class AxiomConcern(Base):
    """A reviewed doubt about a non-empty set of axioms; NULL resolved_at = active."""

    __tablename__ = "axiom_concern"
    __table_args__ = (
        CheckConstraint("btrim(title) <> ''", name="title_not_blank"),
        CheckConstraint(
            "source_url IS NULL OR source_url ~ '^https?://'", name="source_url_http"
        ),
        CheckConstraint(
            "resolved_at IS NULL OR resolved_at >= raised_at", name="resolved_after_raised"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(
        Text, nullable=False, unique=True, default=new_public_id
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text)
    raised_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AxiomConcernMember(Base):
    __tablename__ = "axiom_concern_member"

    concern_id: Mapped[int] = mapped_column(
        ForeignKey("axiom_concern.id", ondelete="CASCADE"), primary_key=True
    )
    axiom_id: Mapped[int] = mapped_column(
        ForeignKey("axiom.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
