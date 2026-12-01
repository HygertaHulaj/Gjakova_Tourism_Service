"""Guided tours: staff editing and the approved public version."""

import uuid
from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Locale = Literal["sq", "en"]
TourAction = Literal["submit", "approve", "return", "archive", "restore"]


class TourText(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(min_length=1, max_length=400)
    description: str | None = Field(default=None, max_length=10000)


class TourStopIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    place_id: uuid.UUID | None = None
    name_sq: str = Field(min_length=1, max_length=200)
    name_en: str = Field(min_length=1, max_length=200)
    location_sq: str | None = Field(default=None, max_length=400)
    location_en: str | None = Field(default=None, max_length=400)
    highlights_sq: str | None = Field(default=None, max_length=4000)
    highlights_en: str | None = Field(default=None, max_length=4000)
    start_minute: int | None = Field(default=None, ge=0, le=1440)
    planned_minutes: int | None = Field(default=None, gt=0, le=600)
    outside_city: bool = False
    missing_info: str | None = Field(default=None, max_length=2000)


class TourIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(ge=1, description="The revision being edited (stale edits are refused)")
    min_minutes: int | None = Field(default=None, gt=0, le=1440)
    max_minutes: int | None = Field(default=None, gt=0, le=1440)
    translations: dict[Locale, TourText] = Field(min_length=1)
    stops: list[TourStopIn] = Field(max_length=40)

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.min_minutes and self.max_minutes and self.max_minutes < self.min_minutes:
            raise ValueError("The maximum duration must not be shorter than the minimum.")
        starts = [s.start_minute for s in self.stops if s.start_minute is not None]
        if starts != sorted(starts):
            raise ValueError("Stop start times must follow the stop order.")
        return self


class TourActionIn(BaseModel):
    revision: int = Field(ge=1)
    note: str | None = Field(default=None, max_length=2000)


class TourStopOut(TourStopIn):
    id: uuid.UUID
    position: int
    place_slug: str | None
    place_status: str | None


class TourIssue(BaseModel):
    code: str
    severity: Literal["blocking", "warning"]
    stop: int | None = None


class AdminTourOut(BaseModel):
    id: uuid.UUID
    slug: str
    status: str
    revision: int
    published_revision: int | None
    has_unpublished_changes: bool
    min_minutes: int | None
    max_minutes: int | None
    translations: dict[str, TourText]
    stops: list[TourStopOut]
    issues: list[TourIssue]
    review_note: str | None
    allowed_actions: list[str]
    updated_at: datetime
    published_at: datetime | None


class AdminTourSummary(BaseModel):
    id: uuid.UUID
    slug: str
    status: str
    title: str
    stops: int
    stops_missing_place: int
    has_unpublished_changes: bool
    updated_at: datetime


# --- visitor ---------------------------------------------------------------------------------------------------


class PublicStopPlace(BaseModel):
    slug: str
    name: str
    short_description: str
    latitude: float
    longitude: float
    thumbnail: str | None
    has_heritage: bool
    is_demo: bool


class PublicStop(BaseModel):
    position: int
    name: str
    location: str | None
    highlights: str | None
    start_minute: int | None
    planned_minutes: int | None
    gap_before_minutes: int = Field(description="Official transition time before this stop, beyond the walk")
    outside_city: bool
    place: PublicStopPlace | None = Field(description="Null while the stop has no published, verified place")
    pending_information: bool = Field(description="The Municipality is still completing this stop's information")


class PublicTourSummary(BaseModel):
    slug: str
    title: str
    summary: str
    min_minutes: int | None
    max_minutes: int | None
    stops: int
    available_stops: int


class PublicTour(PublicTourSummary):
    locale: str
    description: str | None
    stop_list: list[PublicStop]
    published_at: datetime | None
