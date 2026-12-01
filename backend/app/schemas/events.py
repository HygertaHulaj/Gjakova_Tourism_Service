"""Validated editorial inputs for scheduled events."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import WheelchairAccess

Locale = Literal["sq", "en"]
Category = Literal[
    "festival", "exhibition", "museum", "tradition", "concert", "community", "workshop", "market", "seasonal"
]
Action = Literal["revise", "submit", "begin-review", "approve", "return", "reject", "unpublish", "cancel"]


class EventInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EventText(EventInput):
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(min_length=1, max_length=300)
    description: str = Field(min_length=1, max_length=10000)
    accessibility_notes: str | None = Field(default=None, max_length=1000)


class AttendanceWindow(EventInput):
    start_at: AwareDatetime
    end_at: AwareDatetime


class EventWrite(EventInput):
    revision: int = Field(default=1, ge=1)
    category: Category
    start_at: AwareDatetime
    end_at: AwareDatetime
    timezone: str = Field(default="Europe/Belgrade", max_length=80)
    venue: str = Field(min_length=1, max_length=200)
    parent_event_id: uuid.UUID | None = None
    place_id: uuid.UUID | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    organizer: str = Field(min_length=1, max_length=200)
    contact: str | None = Field(default=None, max_length=254)
    accessibility: WheelchairAccess = WheelchairAccess.UNKNOWN
    free: bool = False
    price: Decimal | None = Field(default=None, ge=0, max_digits=8, decimal_places=2)
    verification_source: str = Field(default="", max_length=500)
    attendance: Literal["fixed", "flexible"] = "fixed"
    visit_minutes: int | None = Field(default=None, ge=5, le=720)
    windows: list[AttendanceWindow] = Field(default_factory=list, max_length=60)
    translations: dict[Locale, EventText] = Field(min_length=1)
    is_demo: bool = False
    series: str | None = Field(
        default=None,
        max_length=120,
        pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$",
        description="Festival series slug, e.g. ditet-e-nentorit (links the event to its festival page)",
    )

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("Choose a valid IANA time zone.") from None
        return value

    @model_validator(mode="after")
    def check_schedule(self) -> Self:
        zone = ZoneInfo(self.timezone)
        previous = self.start_at.astimezone(UTC)
        end = self.end_at.astimezone(UTC)
        if end <= previous:
            raise ValueError("End must be after start.")
        for instant in (self.start_at, self.end_at, *(dt for w in self.windows for dt in (w.start_at, w.end_at))):
            if instant.utcoffset() != timedelta(0) and instant.utcoffset() != instant.astimezone(zone).utcoffset():
                raise ValueError("Date offset does not match the event time zone. UTC is also accepted.")
        if self.free and self.price is not None:
            raise ValueError("A free event cannot have a ticket price.")
        if self.place_id is None and (self.latitude is None or self.longitude is None):
            raise ValueError("Provide a place reference or venue coordinates.")
        if self.attendance == "fixed" and (self.windows or self.visit_minutes is not None):
            raise ValueError("Attendance windows and visit duration are for flexible events.")
        if self.attendance == "flexible":
            if self.visit_minutes is None or end - previous < timedelta(minutes=self.visit_minutes):
                raise ValueError("A flexible event requires a feasible visit duration.")
            for window in self.windows:
                start, finish = window.start_at.astimezone(UTC), window.end_at.astimezone(UTC)
                if start < previous or finish > end or finish - start < timedelta(minutes=self.visit_minutes):
                    raise ValueError("Attendance windows must be ordered, separate and within the event.")
                previous = finish
        return self


class ActionWrite(EventInput):
    revision: int = Field(ge=1)
    note: str | None = Field(default=None, max_length=2000)


class EventPhotoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    credit: str
    rights_confirmed: bool


class PublicEvent(BaseModel):
    slug: str
    locale: Locale
    title: str
    summary: str
    description: str
    accessibility_notes: str | None
    category: Category
    start_at: datetime
    end_at: datetime
    timezone: str
    venue: str
    place_slug: str | None
    parent_slug: str | None
    latitude: float
    longitude: float
    organizer: str
    contact: str | None
    accessibility: str
    free: bool
    price: Decimal | None
    attendance: Literal["fixed", "flexible"]
    visit_minutes: int | None
    windows: list[AttendanceWindow]
    is_demo: bool
    images: list[EventPhotoOut]
    series: str | None = None
