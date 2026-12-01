"""Public (visitor-facing) response schemas. Only published, visitor-relevant fields; no workflow internals."""

from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import OpeningHoursMode, WheelchairAccess

LocationKind = Literal["attraction", "business"]


class CategoryRef(BaseModel):
    slug: str
    name: str


class CategoryOut(CategoryRef):
    icon: str | None
    place_count: int = Field(ge=0, description="Published places in this category")


class ImageOut(BaseModel):
    urls: dict[str, str] = Field(description="WebP variants by size: sm (480px), md (960px), lg (1600px)")
    width: int | None
    height: int | None
    alt: str = Field(description="Alternative text in the requested language (empty if none was written)")
    caption: str | None
    credit: str | None


class PlaceSummary(BaseModel):
    slug: str
    kind: LocationKind = "attraction"
    locale: str = Field(description="Language of the text fields")
    name: str
    short_description: str
    category: CategoryRef
    latitude: float
    longitude: float
    visit_duration_minutes: int
    is_free: bool
    admission_fee: Decimal | None
    currency: str
    wheelchair_access: WheelchairAccess
    is_demo: bool = Field(description="Development data, not real tourism information")
    image: ImageOut | None = Field(description="Cover photo, if one with confirmed usage rights exists")
    has_model_3d: bool = Field(default=False, description="An interactive 3D model is available")


class WeeklyHours(BaseModel):
    weekday: int = Field(ge=0, le=6, description="0 = Monday ... 6 = Sunday")
    opens_at: time
    closes_at: time


class HoursException(BaseModel):
    date: date
    is_closed: bool
    opens_at: time | None
    closes_at: time | None
    note: str | None


class OpeningHoursOut(BaseModel):
    mode: OpeningHoursMode
    timezone: str
    weekly: list[WeeklyHours] = Field(description="Schedule valid today (seasonal rows outside today are omitted)")
    exceptions: list[HoursException] = Field(description="Date-specific changes in the coming 30 days")
    notes: str | None


class MapMarker(BaseModel):
    """Everything the map needs for a marker and its preview card, in one small object."""

    slug: str
    kind: LocationKind = "attraction"
    name: str
    short_description: str
    category: CategoryRef
    category_icon: str | None
    latitude: float
    longitude: float
    visit_duration_minutes: int
    is_free: bool
    wheelchair_access: WheelchairAccess
    is_demo: bool
    thumbnail: str | None = Field(description="URL of the small (480 px) cover photo, if any")
    thumbnail_alt: str
    has_model_3d: bool = Field(default=False, description="An interactive 3D model is available")
    has_heritage: bool = Field(default=False, description="Approved heritage storytelling sections exist")


class Model3DOut(BaseModel):
    url: str = Field(description="Self-contained binary glTF 2.0 (.glb)")
    size_bytes: int = Field(description="Shown to visitors before they choose to download it")
    alt: str = Field(description="Description of the model for screen readers, in the requested language")
    caption: str | None
    credit: str | None
    is_placeholder: bool = Field(description="A stand-in, not the real landmark (must be labelled as such)")


class NearbyPlace(BaseModel):
    slug: str
    name: str
    category: CategoryRef
    kind: LocationKind = "attraction"
    distance_meters: int = Field(description="Straight-line distance, not a walking route")
    image: ImageOut | None


class PlaceDetail(PlaceSummary):
    description: str | None
    history: str | None
    address: str | None
    price_notes: str | None
    accessibility_notes: str | None
    phone: str | None
    email: str | None
    website: str | None
    opening_hours: OpeningHoursOut
    images: list[ImageOut] = Field(description="Photos with confirmed usage rights, cover first")
    model_3d: Model3DOut | None = Field(description="Interactive 3D model, if one with confirmed rights exists")
    nearby: list[NearbyPlace] = Field(description="Up to 4 published places within 3 km, closest first")
    services: str | None = None
    has_heritage: bool = Field(default=False, description="Approved heritage storytelling sections exist")
    verified_at: datetime | None
    updated_at: datetime
