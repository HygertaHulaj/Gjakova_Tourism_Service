"""qr scan counter (Phase 8): anonymous aggregate scans per QR code

Revision ID: 7f21a1e412f8
Revises: 2599d7eba1d7
Create Date: 2026-11-14 21:27:38.727886
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7f21a1e412f8"
down_revision: str | Sequence[str] | None = "2599d7eba1d7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("qr_codes", sa.Column("scan_count", sa.Integer(), server_default="0", nullable=False))
    op.add_column("qr_codes", sa.Column("last_scanned_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("qr_codes", "last_scanned_at")
    op.drop_column("qr_codes", "scan_count")
