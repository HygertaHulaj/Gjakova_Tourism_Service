"""one 3d model per place (Phase 9): partial unique index on place_media

Revision ID: b81b70abfc50
Revises: 7f21a1e412f8
Create Date: 2026-11-14 21:38:37.918169
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b81b70abfc50"
down_revision: str | Sequence[str] | None = "7f21a1e412f8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "uq_place_media_one_model",
        "place_media",
        ["place_id"],
        unique=True,
        postgresql_where=sa.text("kind = 'model_3d'"),
    )


def downgrade() -> None:
    op.drop_index("uq_place_media_one_model", table_name="place_media", postgresql_where=sa.text("kind = 'model_3d'"))
