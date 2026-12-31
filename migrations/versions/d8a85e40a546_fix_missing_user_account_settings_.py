"""fix missing user account settings columns

Revision ID: d8a85e40a546
Revises: 6b9d7593295b
Create Date: 2026-12-30 12:20:13.726960

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'd8a85e40a546'
down_revision: str | Sequence[str] | None = '6b9d7593295b'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add missing account settings columns."""

    op.add_column(
        "users",
        sa.Column(
            "display_name",
            sa.String(length=100),
            nullable=True,
        ),
    )

    op.add_column(
        "users",
        sa.Column(
            "password_change_attempts",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )

    op.add_column(
        "users",
        sa.Column(
            "password_change_window_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.create_check_constraint(
        "ck_users_password_change_attempts",
        "users",
        "password_change_attempts >= 0",
    )


def downgrade() -> None:
    """Remove account settings columns."""

    op.drop_constraint(
        "ck_users_password_change_attempts",
        "users",
        type_="check",
    )

    op.drop_column("users", "password_change_window_started_at")
    op.drop_column("users", "password_change_attempts")
    op.drop_column("users", "display_name")
