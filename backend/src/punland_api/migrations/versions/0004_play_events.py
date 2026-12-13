"""Play events and feedback: what players do, where they get stuck, and what they tell us.

Revision ID: 0004
"""

import alembic.op as op
import sqlalchemy as sa
import sqlalchemy.dialects.postgresql as pg

revision = "0004"
down_revision = "0003"

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
DOC = sa.JSON().with_variant(pg.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "play_events",
        sa.Column("id", ID, primary_key=True, autoincrement=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("account", sa.Uuid(), nullable=False),
        sa.Column("site", sa.String(8), nullable=False),
        sa.Column("session", sa.String(40), nullable=False),
        sa.Column("game", sa.String(80), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("data", DOC, nullable=False),
    )
    op.create_index("play_events_kind_at", "play_events", ["kind", "at"])
    op.create_index("play_events_account_at", "play_events", ["account", "at"])
    op.create_index("play_events_at", "play_events", ["at"])
    op.create_table(
        "feedback",
        sa.Column("id", ID, primary_key=True, autoincrement=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("account", sa.Uuid(), nullable=False),
        sa.Column("site", sa.String(8), nullable=False),
        sa.Column("session", sa.String(40), nullable=False),
        sa.Column("game", sa.String(80), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("context", DOC, nullable=False),
    )
    op.create_index("feedback_at", "feedback", ["at"])


def downgrade() -> None:
    op.drop_table("feedback")
    op.drop_table("play_events")
