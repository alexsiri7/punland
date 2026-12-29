"""Drops the games from before sign-in that no account claimed (accounts spec).

An account's rows are under a UUIDv5 (auth.Account), the browsers' old anonymous ids were UUIDv4s:
the 13th hex digit is the version. The two databases write a UUID with and without its dashes.

Revision ID: 0005
"""

import alembic.op as op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    op.execute(
        "DELETE FROM conversations"
        " WHERE substr(replace(CAST(player_id AS text), '-', ''), 13, 1) <> '5'"
    )
    op.execute(
        "DELETE FROM saves WHERE substr(replace(CAST(player_id AS text), '-', ''), 13, 1) <> '5'"
    )


def downgrade() -> None:
    """The deleted games can't be brought back."""
