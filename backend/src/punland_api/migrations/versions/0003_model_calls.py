"""Model calls: the day's counts of AI calls, kept across restarts and deploys.

Revision ID: 0003
"""

import alembic.op as op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.create_table(
        "model_calls",
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("calls", sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("model_calls")
