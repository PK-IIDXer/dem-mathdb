"""Record reviewed concerns about sets of axioms.

Revision ID: 20261224_0001
Revises: 20261222_0001
Create Date: 2026-12-24

Rows are written only by ``scripts/axiom_concerns.py`` from the reviewed
registry file; this migration loads none.  Downgrading drops the rows, which
can be registered again from that file.
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20261224_0001"
down_revision = "20261222_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "axiom_concern",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("public_id", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("raised_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("btrim(title) <> ''", name=op.f("ck_axiom_concern_title_not_blank")),
        sa.CheckConstraint(
            "source_url IS NULL OR source_url ~ '^https?://'",
            name=op.f("ck_axiom_concern_source_url_http"),
        ),
        sa.CheckConstraint(
            "resolved_at IS NULL OR resolved_at >= raised_at",
            name=op.f("ck_axiom_concern_resolved_after_raised"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_axiom_concern")),
        sa.UniqueConstraint("public_id", name=op.f("uq_axiom_concern_public_id")),
    )
    op.create_table(
        "axiom_concern_member",
        sa.Column("concern_id", sa.Integer(), nullable=False),
        sa.Column("axiom_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["concern_id"], ["axiom_concern.id"], ondelete="CASCADE",
            name=op.f("fk_axiom_concern_member_concern_id_axiom_concern"),
        ),
        sa.ForeignKeyConstraint(
            ["axiom_id"], ["axiom.id"], ondelete="RESTRICT",
            name=op.f("fk_axiom_concern_member_axiom_id_axiom"),
        ),
        sa.PrimaryKeyConstraint("concern_id", "axiom_id", name=op.f("pk_axiom_concern_member")),
    )
    op.create_index(
        op.f("ix_axiom_concern_member_axiom_id"), "axiom_concern_member", ["axiom_id"]
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_axiom_concern_member_axiom_id"), table_name="axiom_concern_member")
    op.drop_table("axiom_concern_member")
    op.drop_table("axiom_concern")
