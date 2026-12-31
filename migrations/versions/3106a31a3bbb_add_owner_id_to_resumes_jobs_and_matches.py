"""add owner_id to resumes jobs and matches

Revision ID: 3106a31a3bbb
Revises: be506e21c722
Create Date: 2026-12-26 22:37:01.007578

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

TABLES = ("resumes", "jobs", "matches")
# revision identifiers, used by Alembic.
revision: str = '3106a31a3bbb'
down_revision: str | Sequence[str] | None = 'be506e21c722'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    for table in TABLES:
        op.add_column(
            table,
            sa.Column(
                "owner_id",
                sa.Uuid(),
                nullable=True,
            ),
        )

        op.create_foreign_key(
            f"fk_{table}_owner_id_users",
            table,
            "users",
            ["owner_id"],
            ["id"],
            ondelete="RESTRICT",
        )

        op.create_index(
            f"ix_{table}_owner_id",
            table,
            ["owner_id"],
            unique=False,
        )



def downgrade() -> None:
    """Downgrade schema."""
    for table in reversed(TABLES):
        op.drop_constraint(
            f"fk_{table}_owner_id_users",
            table,
            type_="foreignkey",
        )

        op.drop_index(
            f"ix_{table}_owner_id",
            table_name=table,
        )

        op.drop_column(table, "owner_id")
