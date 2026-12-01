"""Admin schemas for places, opening hours, media and the editorial workflow."""

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from itertools import pairwise
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.enums import ContentStatus, OpeningHoursMode, WheelchairAccess

Locale = Literal["sq", "en"]
SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"


def _blank_to_none(value: object) -> object:
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


class TranslationIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    short_description: str = Field(min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=20_000)
    history: str | None = Field(default=None, max_length=20_000)
    address: str | None = Field(default=None, max_length=300)
    price_notes: str | None = Field(default=None, max_length=500)
    accessibility_notes: str | None = Field(default=None, max_length=1000)
    opening_notes: str | None = Field(default=None, max_length=500)

    @field_validator("*", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return _blank_to_none(value)


class PlaceBase(BaseModel):
    category_id: uuid.UUID
    latitude: Decimal = Field(ge=-90, le=90, max_digits=9, decimal_places=6)
    longitude: Decimal = Field(ge=-180, le=180, max_digits=9, decimal_places=6)
    visit_duration_minutes: int = Field(ge=5, le=600)
    phone: str | None = Field(default=None, max_length=40, pattern=r"^\+?[0-9 ()/-]{5,40}$")
    email: str | None = Field(default=None, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
    website: str | None = Field(default=None, max_length=500, pattern=r"^https?://\S+$")
    is_free: bool = False
    admission_fee: Decimal | None = Field(default=None, ge=0, max_digits=8, decimal_places=2)
    wheelchair_access: WheelchairAccess = WheelchairAccess.UNKNOWN
    verification_source: str | None = Field(default=None, max_length=500)

    @field_validator("phone", "email", "website", "verification_source", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return _blank_to_none(value)

    @model_validator(mode="after")
    def _free_has_no_fee(self) -> "PlaceBase":
        if self.is_free and self.admission_fee:
            raise ValueError("A free place cannot have an admission fee.")
        return self


class PlaceCreateIn(PlaceBase):
    slug: str | None = Field(default=None, max_length=120, pattern=SLUG_PATTERN)
    translations: dict[Locale, TranslationIn] = Field(min_length=1)


class PlaceUpdateIn(PlaceBase):
    slug: str | None = Field(default=None, max_length=120, pattern=SLUG_PATTERN)
    # A locale mapped to null removes that translation.
    translations: dict[Locale, TranslationIn | None] = Field(default_factory=dict)


class WeeklyHoursIn(BaseModel):
    weekday: int = Field(ge=0, le=6)
    opens_at: time
    closes_at: time
    valid_from: date | None = None
    valid_to: date | None = None

    @model_validator(mode="after")
    def _order(self) -> "WeeklyHoursIn":
        if self.closes_at <= self.opens_at:
            raise ValueError("Closing time must be after opening time (opening past midnight is not supported).")
        if self.valid_from and self.valid_to and self.valid_to < self.valid_from:
            raise ValueError("'Valid to' must not be before 'valid from'.")
        return self


class HoursExceptionIn(BaseModel):
    date: date
    is_closed: bool = True
    opens_at: time | None = None
    closes_at: time | None = None
    note: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _consistent(self) -> "HoursExceptionIn":
        if self.is_closed:
            self.opens_at = self.closes_at = None
        elif not (self.opens_at and self.closes_at and self.closes_at > self.opens_at):
            raise ValueError("Special opening hours need an opening time before the closing time.")
        return self


class OpeningHoursIn(BaseModel):
    mode: OpeningHoursMode
    weekly: list[WeeklyHoursIn] = Field(default_factory=list, max_length=70)
    exceptions: list[HoursExceptionIn] = Field(default_factory=list, max_length=366)

    @model_validator(mode="after")
    def _consistent(self) -> "OpeningHoursIn":
        if self.mode == OpeningHoursMode.REGULAR and not self.weekly:
            raise ValueError("Regular opening hours need at least one weekly time slot.")
        if self.mode != OpeningHoursMode.REGULAR and self.weekly:
            raise ValueError("Weekly time slots are only used with regular opening hours.")
        # No overlapping slots on the same weekday with the same validity period.
        groups: dict[tuple[int, date | None, date | None], list[WeeklyHoursIn]] = {}
        for slot in self.weekly:
            groups.setdefault((slot.weekday, slot.valid_from, slot.valid_to), []).append(slot)
        for slots in groups.values():
            slots.sort(key=lambda s: s.opens_at)
            for earlier, later in pairwise(slots):
                if later.opens_at < earlier.closes_at:
                    raise ValueError("Time slots on the same day overlap.")
        dates = [e.date for e in self.exceptions]
        if len(dates) != len(set(dates)):
            raise ValueError("Each special date can appear only once.")
        return self


class WorkflowIn(BaseModel):
    note: str | None = Field(default=None, max_length=2000)


class MediaUpdateIn(BaseModel):
    alt_text: dict[Locale, str] | None = None
    caption: dict[Locale, str] | None = None
    credit: str | None = Field(default=None, max_length=200)
    license: str | None = Field(default=None, max_length=100)
    rights_confirmed: bool | None = None
    is_primary: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=10_000)

    @field_validator("alt_text", "caption")
    @classmethod
    def _limit(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is None:
            return None
        cleaned = {k: v.strip() for k, v in value.items() if v and v.strip()}
        if any(len(v) > 300 for v in cleaned.values()):
            raise ValueError("Keep alt text and captions under 300 characters.")
        return cleaned


# --- responses -------------------------------------------------------------------------------------------------


class CategoryOption(BaseModel):
    id: uuid.UUID
    slug: str
    name_sq: str
    name_en: str


class Issue(BaseModel):
    code: str
    severity: Literal["blocking", "warning"]
    locale: str | None = None


class MediaAdminOut(BaseModel):
    id: uuid.UUID
    kind: str
    urls: dict[str, str]
    size_bytes: int
    width: int | None
    height: int | None
    is_primary: bool
    sort_order: int
    alt_text: dict[str, Any]
    caption: dict[str, Any]
    credit: str | None
    license: str | None
    rights_confirmed: bool
    original_filename: str | None
    is_demo: bool


class WeeklyHoursOut(WeeklyHoursIn):
    pass


class HoursExceptionOut(BaseModel):
    date: date
    is_closed: bool
    opens_at: time | None
    closes_at: time | None
    note: str | None


class OpeningHoursAdminOut(BaseModel):
    mode: OpeningHoursMode
    weekly: list[WeeklyHoursOut]
    exceptions: list[HoursExceptionOut]


class PersonRef(BaseModel):
    id: uuid.UUID
    full_name: str


class PlaceAdminSummary(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    category: str
    status: ContentStatus
    is_demo: bool
    has_photo: bool
    updated_at: datetime
    submitted_at: datetime | None
    published_at: datetime | None


class PlaceAdminDetail(BaseModel):
    id: uuid.UUID
    slug: str
    slug_locked: bool = Field(description="True once the place has been published (shared links must keep working)")
    category_id: uuid.UUID
    latitude: Decimal
    longitude: Decimal
    visit_duration_minutes: int
    phone: str | None
    email: str | None
    website: str | None
    is_free: bool
    admission_fee: Decimal | None
    currency: str
    wheelchair_access: WheelchairAccess
    verification_source: str | None
    verified_at: datetime | None
    status: ContentStatus
    is_demo: bool
    review_note: str | None
    submitted_at: datetime | None
    submitted_by: PersonRef | None
    approved_at: datetime | None
    approved_by: PersonRef | None
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    translations: dict[str, TranslationIn]
    opening_hours: OpeningHoursAdminOut
    media: list[MediaAdminOut]
    issues: list[Issue]
    editable: bool = Field(description="Whether the current user may change content now")
    media_editable: bool
    allowed_actions: list[str]
