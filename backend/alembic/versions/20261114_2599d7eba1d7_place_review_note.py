"""place review note (Phase 6): approver feedback when a submission is sent back

Revision ID: 2599d7eba1d7
Revises: fdcf3f8fcfa4
Create Date: 2026-11-14 17:52:01.265911
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "2599d7eba1d7"
down_revision: str | Sequence[str] | None = "fdcf3f8fcfa4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("places", sa.Column("review_note", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("places", "review_note")
