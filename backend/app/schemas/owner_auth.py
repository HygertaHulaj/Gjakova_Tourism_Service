"""Inputs and private read models for owner authentication."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.admin import EMAIL_PATTERN


class OwnerEmailIn(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True, str_strip_whitespace=True)

    email: str = Field(max_length=254, pattern=EMAIL_PATTERN)

    @field_validator("email", mode="before")
    @classmethod
    def normalize(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class OwnerRegistrationIn(OwnerEmailIn):
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=1, max_length=200, repr=False)


class OwnerLoginIn(OwnerEmailIn):
    password: str = Field(min_length=1, max_length=200, repr=False)


class OwnerTokenIn(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$", repr=False)


class OwnerResetIn(OwnerTokenIn):
    password: str = Field(min_length=1, max_length=200, repr=False)


class OwnerProfileWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: str = Field(min_length=2, max_length=200)
    phone: str | None = Field(default=None, max_length=40)


class OwnerProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    email_verified_at: datetime | None


class OwnerSessionOut(BaseModel):
    user: OwnerProfile
    csrf_token: str
    expires_at: datetime
