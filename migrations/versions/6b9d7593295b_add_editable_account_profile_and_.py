"""add editable account profile and password change limits

Revision ID: 6b9d7593295b
Revises: 3106a31a3bbb
Create Date: 2026-12-30 12:06:27.896883

"""
from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = '6b9d7593295b'
down_revision: str | Sequence[str] | None = '3106a31a3bbb'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""


def downgrade() -> None:
    """Downgrade schema."""
