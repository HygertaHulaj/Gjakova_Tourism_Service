"""QR code schemas (public resolver and admin management)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import ContentStatus

QRResolution = Literal["active", "inactive", "unavailable"]
QRTargetState = Literal["live", "inactive", "no_place", "place_not_public"]


class QRResolveOut(BaseModel):
    code: str
    status: QRResolution = Field(
        description="active: open place_slug · inactive: the code was switched off · unavailable: the place is not "
        "published right now. The reason behind 'unavailable' is not disclosed."
    )
    place_slug: str | None


class QRPlaceRef(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    status: ContentStatus


class QRCodeOut(BaseModel):
    id: uuid.UUID
    code: str
    url: str = Field(description="The exact address encoded in the QR image")
    label: str | None
    is_active: bool
    is_demo: bool
    place: QRPlaceRef | None
    target_state: QRTargetState = Field(description="What a visitor scanning the code sees right now")
    installed_at: datetime | None
    deactivated_at: datetime | None
    scan_count: int
    last_scanned_at: datetime | None
    created_at: datetime


class QRListOut(BaseModel):
    base_url: str
    printable: bool = Field(description="False while the site address is not the final https domain: do not print")
    items: list[QRCodeOut]


class QRCreateIn(BaseModel):
    place_id: uuid.UUID | None = None
    label: str | None = Field(default=None, max_length=200)


class QRUpdateIn(BaseModel):
    place_id: uuid.UUID | None = None
    label: str | None = Field(default=None, max_length=200)
    is_active: bool | None = None
    installed_at: datetime | None = None


class QRPlaceOption(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    status: ContentStatus
