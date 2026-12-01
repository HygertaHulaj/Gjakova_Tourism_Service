"""Location QR codes (ADR-8).

A printed code encodes `https://<domain>/q/<code>`. The code is permanent; the place it points to and its active
flag can change, so content stays editable without reprinting. Deleting a place keeps the code (place_id becomes
NULL) so a sign in the street never turns into a broken link: the visitor gets a friendly page instead.
"""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class QRCode(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "qr_codes"
    __table_args__ = (
        # Unambiguous characters only (no 0/O, 1/l/I) so codes can also be typed from a damaged sign.
        CheckConstraint("code ~ '^[23456789abcdefghjkmnpqrstuvwxyz]{6,12}$'", name="code_format"),
    )

    code: Mapped[str] = mapped_column(String(12), unique=True, nullable=False)
    place_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("places.id", ondelete="SET NULL"), index=True)
    label: Mapped[str | None] = mapped_column(String(200))  # internal, e.g. "Entrance sign, north gate"
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    installed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # physical installation
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Anonymous, aggregate usage for the pilot evaluation. No IP address, device or visitor is ever recorded.
    scan_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
