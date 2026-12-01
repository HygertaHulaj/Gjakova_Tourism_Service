"""Admin (staff) schemas: authentication, user management, audit log."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

RoleCode = Literal["admin", "editor", "approver"]

# Pragmatic address check (the mail server is the real validator). Avoids an extra dependency.
EMAIL_PATTERN = r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$"


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=200)


class StaffOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    roles: list[str]
    permissions: list[str]
    must_change_password: bool


class SessionOut(BaseModel):
    user: StaffOut
    csrf_token: str = Field(description="Send as X-CSRF-Token on every POST/PUT/PATCH/DELETE")
    expires_at: datetime = Field(description="When the session ends if it stays active (idle or absolute limit)")


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=1, max_length=200)


class UserCreateIn(BaseModel):
    email: str = Field(max_length=254, pattern=EMAIL_PATTERN)
    full_name: str = Field(min_length=2, max_length=200)
    roles: list[RoleCode] = Field(min_length=1)
    temporary_password: str = Field(min_length=1, max_length=200)

    @field_validator("email", mode="before")  # before the pattern check, so surrounding spaces are tolerated
    @classmethod
    def _normalize_email(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("full_name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        return value.strip()


class UserUpdateIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    roles: list[RoleCode] | None = Field(default=None, min_length=1)
    is_active: bool | None = None


class PasswordResetIn(BaseModel):
    temporary_password: str = Field(min_length=1, max_length=200)


class UserAdminOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    roles: list[str]
    is_active: bool
    must_change_password: bool
    last_login_at: datetime | None
    created_at: datetime


class AuditLogOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    action: str
    entity_type: str
    entity_id: uuid.UUID | None
    user_id: uuid.UUID | None
    user_email: str | None
    details: dict[str, Any] | None
