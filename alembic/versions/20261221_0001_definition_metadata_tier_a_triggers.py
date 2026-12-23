"""Freeze axiom definitional classification, definition semantics, and cited axioms.

Revision ID: 20261221_0001
Revises: 20261130_0001
"""

from __future__ import annotations

from alembic import op

from dem.db.triggers import (
    DEFINITION_METADATA_TIER_A_TRIGGER_SPECS,
    create_definition_metadata_tier_a_triggers,
    drop_tier_a_trigger_specs,
)


revision = "20261221_0001"
down_revision = "20261130_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    create_definition_metadata_tier_a_triggers(op.get_bind())


def downgrade() -> None:
    drop_tier_a_trigger_specs(
        op.get_bind(), DEFINITION_METADATA_TIER_A_TRIGGER_SPECS
    )
