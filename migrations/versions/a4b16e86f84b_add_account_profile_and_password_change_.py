"""add account profile and password change limits

Revision ID: a4b16e86f84b
Revises: d8a85e40a546
Create Date: 2026-12-31 09:25:02.575388
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# Revision identifiers, used by Alembic.
revision: str = "a4b16e86f84b"
down_revision: str | Sequence[str] | None = "d8a85e40a546"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add account profile and password change security fields."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    existing_columns = {column["name"] for column in inspector.get_columns("users")}

    existing_constraints = {
        constraint["name"] for constraint in inspector.get_check_constraints("users")
    }

    # Add display name.
    if "display_name" not in existing_columns:
        op.add_column(
            "users",
            sa.Column(
                "display_name",
                sa.String(length=100),
                nullable=True,
            ),
        )

    # Add password change attempt counter.
    if "password_change_attempts" not in existing_columns:
        op.add_column(
            "users",
            sa.Column(
                "password_change_attempts",
                sa.Integer(),
                server_default=sa.text("0"),
                nullable=False,
            ),
        )

    # Add password change rate-limit window.
    if "password_change_window_started_at" not in existing_columns:
        op.add_column(
            "users",
            sa.Column(
                "password_change_window_started_at",
                sa.DateTime(timezone=True),
                nullable=True,
            ),
        )

    # Prevent negative password change attempt counts.
    if "ck_users_password_change_attempts" not in existing_constraints:
        op.create_check_constraint(
            "ck_users_password_change_attempts",
            "users",
            "password_change_attempts >= 0",
        )


def downgrade() -> None:
    """Remove account profile and password change security fields."""
    op.drop_constraint(
        "ck_users_password_change_attempts",
        "users",
        type_="check",
    )

    op.drop_column(
        "users",
        "password_change_window_started_at",
    )

    op.drop_column(
        "users",
        "password_change_attempts",
    )

    op.drop_column("users", "display_name")
