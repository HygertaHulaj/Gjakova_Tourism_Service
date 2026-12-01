"""Owner proposal input and private read models."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.models.business import SubmissionStatus
from app.models.enums import OpeningHoursMode, WheelchairAccess
from app.schemas.admin import EMAIL_PATTERN
from app.schemas.admin_places import CategoryOption, OpeningHoursIn

Email = Annotated[str, StringConstraints(max_length=254, pattern=EMAIL_PATTERN)]
MAX_PHOTOS = 8


class OwnerInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, hide_input_in_errors=True)


class BusinessText(OwnerInput):
    short_description: str = Field(default="", max_length=300)
    description: str = Field(default="", max_length=10000)
    accessibility: str = Field(default="", max_length=1000)
    services: str = Field(default="", max_length=2000)
    price_notes: str = Field(default="", max_length=500)


class BusinessPhoto(OwnerInput):
    id: uuid.UUID
    credit: str = Field(default="", max_length=200)
    rights_confirmed: bool = False


class BusinessDraft(OwnerInput):
    name: str = Field(default="", max_length=200)
    category_id: uuid.UUID | None = None
    sq: BusinessText = Field(default_factory=BusinessText)
    en: BusinessText = Field(default_factory=BusinessText)
    address: str = Field(default="", max_length=300)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    phone: str = Field(default="", max_length=40)
    public_email: Email | None = None
    website: str = Field(default="", max_length=500)
    hours: OpeningHoursIn = Field(default_factory=lambda: OpeningHoursIn(mode=OpeningHoursMode.UNKNOWN))
    wheelchair_access: WheelchairAccess = WheelchairAccess.UNKNOWN
    registration_identifier: str = Field(default="", max_length=150)
    owner_declaration: bool = False
    photos: list[BusinessPhoto] = Field(default_factory=list, max_length=MAX_PHOTOS)
    primary_photo_id: uuid.UUID | None = None

    @field_validator("website")
    @classmethod
    def safe_website(cls, value: str) -> str:
        if value:
            from pydantic import HttpUrl, TypeAdapter

            url = TypeAdapter(HttpUrl).validate_python(value)
            if url.username or url.password:
                raise ValueError("Website URLs cannot contain credentials.")
        return value


class ExpectedRevision(OwnerInput):
    revision: int = Field(ge=1)


class BusinessWrite(ExpectedRevision):
    draft: BusinessDraft


class BusinessOptions(BaseModel):
    categories: list[CategoryOption]
    registration_number_required: bool
    max_image_bytes: int
    max_photos: int


class SubmissionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    status: SubmissionStatus
    revision: int
    submitted_at: datetime | None
    owner_feedback: str | None
    updated_at: datetime


class SubmissionVersion(BaseModel):
    id: uuid.UUID
    revision: int
    created_at: datetime
    draft: BusinessDraft


class SubmissionDetail(SubmissionSummary):
    draft: BusinessDraft
    history: list[SubmissionVersion]


class BusinessSummary(BaseModel):
    id: uuid.UUID
    name: str
    latest: SubmissionSummary | None
    has_approved_listing: bool


class BusinessDetail(BusinessSummary):
    submissions: list[SubmissionSummary]
    approved: SubmissionVersion | None
