"""Heritage storytelling, festivals and the staff import (visitor-facing parts expose approved content only)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.events import PublicEvent
from app.schemas.knowledge import Highlight

Timing = Literal["upcoming", "ongoing", "past"]


class StorySectionOut(BaseModel):
    section: str = Field(description="history, architecture, exhibitions, crafts, artifacts, textiles, household")
    locale: str = Field(description="Language of this section (may differ from the request if not translated)")
    title: str
    body: str
    highlights: list[Highlight]
    source_label: str
    source_url: str | None
    source_pages: str | None
    approved_at: datetime | None


class PlaceHeritageOut(BaseModel):
    place_slug: str
    sections: list[StorySectionOut] = Field(description="Approved sections only, in display order; may be empty")


class FestivalOverviewOut(BaseModel):
    locale: str
    title: str
    body: str
    highlights: list[Highlight]
    source_label: str
    source_url: str | None
    approved_at: datetime | None


class FestivalEventOut(PublicEvent):
    timing: Timing = Field(description="Relative to now: upcoming, ongoing or past")


class FestivalOut(BaseModel):
    series: str
    overview: FestivalOverviewOut | None
    events: list[FestivalEventOut] = Field(description="Published editions and sessions, earliest first")


class FestivalSummaryOut(BaseModel):
    series: str
    title: str
    summary: str
    upcoming_events: int


class HeritageImportIn(BaseModel):
    scopes: list[Literal["places", "museum", "festival"]] = Field(
        default=["museum", "festival"], min_length=1, max_length=3
    )
    place_slug: str | None = Field(default=None, max_length=120, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    dry_run: bool = False


class HeritageImportOut(BaseModel):
    place_slug: str | None
    place_ambiguous: bool
    created: list[str]
    linked: list[str]
    unchanged: list[str]
    kept_changed: list[str] = Field(description="Existing documents that differ from the source; never overwritten")
    places_created: list[str] = Field(default_factory=list, description="New DRAFT pilot places (slugs)")
    places_existing: list[str] = Field(default_factory=list, description="Slug already in use: left untouched")
    places_skipped: list[str] = Field(default_factory=list, description="Category missing on this installation")
    dry_run: bool
