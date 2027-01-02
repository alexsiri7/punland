"""Delete the games from before sign-in that no account claimed (#1137).

They are keyed by anonymous ids that browsers made up, which prove nothing about who asks.
Accounts' ids are UUIDv5s (auth.Account) and the anonymous ones are not: the 13th hex digit is the
version. SQLite stores ids without dashes, Postgres prints them with.

Keep this file in any revert of the change it came with: without it, a database already at 0005
can't be migrated and saves answer 503.

Revision ID: 0005
"""

import alembic.op as op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    for table in ("conversations", "saves"):
        op.execute(
            f"DELETE FROM {table} "  # noqa: S608 (the two names above)
            "WHERE substr(replace(CAST(player_id AS text), '-', ''), 13, 1) <> '5'"
        )


def downgrade() -> None:
    """The deleted rows can't be restored."""
