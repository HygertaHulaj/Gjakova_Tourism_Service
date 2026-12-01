"""Trip planner request and response (ADR-12, ADR-39)."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.events import Category

SLUG = r"^[a-z0-9]+(-[a-z0-9]+)*$"
Pace = Literal["relaxed", "normal", "quick"]
ExclusionReason = Literal[
    "accessibility", "hours_unknown", "by_appointment", "closed", "does_not_fit", "not_enough_time"
]
EventExclusionReason = Literal[
    "accessibility",
    "outside_visit",
    "late_arrival",
    "not_enough_time",
    "no_attendance_window",
    "does_not_fit",
    "candidate_limit",
]
Warning = Literal["estimated_travel", "demo_content", "no_stops", "start_point_approximate"]


class StartCentre(BaseModel):
    type: Literal["centre"] = "centre"


class StartLocation(BaseModel):
    type: Literal["location"]
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class StartPlace(BaseModel):
    type: Literal["place"]
    slug: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=120)


Start = Annotated[StartCentre | StartLocation | StartPlace, Field(discriminator="type")]


class PlanRequest(BaseModel):
    minutes: int = Field(ge=30, le=720, description="Available time")
    categories: list[Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=80)]] = Field(
        default_factory=list, max_length=20, description="Interests; empty = all categories"
    )
    start: Start = Field(default_factory=StartCentre)
    start_at: datetime | None = Field(
        default=None, description="When the visit starts (with time zone). Default: now. Up to 60 days ahead."
    )
    pace: Pace = "normal"
    mode: Literal["walking"] = "walking"
    wheelchair: bool = Field(default=False, description="Only places confirmed as wheelchair accessible")
    include_events: bool = False
    event_categories: list[Category] = Field(default_factory=list, max_length=9)
    places: list[Annotated[str, Field(pattern=SLUG, max_length=120)]] = Field(
        default_factory=list,
        max_length=8,
        description="Places the visitor saved to their itinerary: tried first, whatever the interests filter",
    )
    events: list[Annotated[str, Field(pattern=SLUG, max_length=120)]] = Field(
        default_factory=list,
        max_length=8,
        description="Saved events (requires include_events): tried first, whatever the event category filter",
    )

    @model_validator(mode="after")
    def _saved_events_need_event_planning(self) -> "PlanRequest":
        if self.events and not self.include_events:
            raise ValueError("Saved events need include_events.")
        return self


class PlanPlace(BaseModel):
    slug: str
    name: str
    category: str
    latitude: float
    longitude: float
    thumbnail: str | None
    is_demo: bool


class PlanLeg(BaseModel):
    minutes: int
    meters: int
    estimated: bool = Field(description="True: straight-line estimate; false: verified or routed walking time")
    routed: bool = Field(default=False, description="Measured along mapped walkable ways (OpenStreetMap)")


class ScheduledStop(BaseModel):
    order: int
    travel: PlanLeg = Field(description="Getting here from the start point or the previous stop")
    arrive_at: datetime
    visit_start_at: datetime
    depart_at: datetime
    closes_at: datetime = Field(description="When the opening period used for this visit ends")


class PlanStop(ScheduledStop):
    place: PlanPlace
    wait_minutes: int
    visit_minutes: int


class TypedPlaceStop(ScheduledStop):
    type: Literal["place"] = "place"
    id: str
    place: PlanPlace
    wait_minutes: float
    visit_minutes: int


class PlanEvent(BaseModel):
    slug: str
    title: str
    category: Category
    venue: str
    latitude: float
    longitude: float
    start_at: datetime
    end_at: datetime
    timezone: str
    attendance: Literal["fixed", "flexible"]
    detail_url: str
    is_demo: bool


class EventStop(ScheduledStop):
    type: Literal["event"] = "event"
    id: str
    event: PlanEvent
    wait_minutes: float
    visit_minutes: float


class Excluded(BaseModel):
    slug: str
    name: str
    reason: ExclusionReason


class ExcludedEvent(BaseModel):
    type: Literal["event"] = "event"
    id: str
    slug: str
    name: str
    reason: EventExclusionReason


class PlanAssumptions(BaseModel):
    timezone: str
    pace: Pace
    visit_time_factor: float
    walking_meters_per_minute: int
    detour_factor: float
    start_label: Literal["centre", "location", "place"]
    start_latitude: float
    start_longitude: float


class PlanSummary(BaseModel):
    locale: str
    start_at: datetime
    end_at: datetime = Field(description="When the last visit ends (or the start time if nothing fits)")
    budget_minutes: int
    warnings: list[Warning]
    assumptions: PlanAssumptions


class PlanOut(PlanSummary):
    used_minutes: int
    unused_minutes: int
    stops: list[PlanStop]
    excluded: list[Excluded]


class EventPlanOut(PlanSummary):
    include_events: Literal[True]
    used_minutes: float
    unused_minutes: float
    stops: list[Annotated[TypedPlaceStop | EventStop, Field(discriminator="type")]]
    excluded: list[ExcludedEvent | Excluded]


# --- AI narrative (Phase 13, ADR-42) ---


class NarrativeStopOut(BaseModel):
    slug: str
    text: str


class NarrativeOut(BaseModel):
    intro: str
    stops: list[NarrativeStopOut] = Field(description="One text per plan stop, in plan order")
    closing: str


class PlanNarrativeOut(BaseModel):
    plan: EventPlanOut | PlanOut = Field(description="The plan the text belongs to (recomputed on the server)")
    narrative: NarrativeOut | None
    notice: Literal["ai_off", "ai_unavailable", "unverified", "no_stops", "events_enabled"] | None = Field(
        description="Why there is no text: AI switched off, AI not answering or over its limit, text failed the "
        "checks, or the plan has no stops"
    )


class FeaturesOut(BaseModel):
    ai: bool = Field(description="AI-written texts (assistant answers, plan descriptions) can be requested")
