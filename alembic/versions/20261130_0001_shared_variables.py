"""Mark canonical shared variables and guard their database rows."""
from alembic import op
import sqlalchemy as sa

from dem.db.shared_variable_triggers import create_shared_variable_triggers, drop_shared_variable_triggers

revision = "20261130_0001"
down_revision = "20261019_0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "shared_variable",
        sa.Column("symbol_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["symbol_id"], ["symbol.id"], name=op.f("fk_shared_variable_symbol_id_symbol")),
        sa.PrimaryKeyConstraint("symbol_id", name=op.f("pk_shared_variable")),
    )
    create_shared_variable_triggers(op.get_bind())


def downgrade():
    drop_shared_variable_triggers(op.get_bind())
    op.drop_table("shared_variable")
