"""Staff authentication and authorization dependencies.

Transport (ADR-28):
  * `sn_session` — opaque session token. httpOnly, Secure, SameSite=Strict, Path=/api. JavaScript can't read it.
  * `sn_csrf`    — the session's CSRF token, readable by the frontend (same attributes but not httpOnly).
  * Every state-changing request (POST/PUT/PATCH/DELETE) must send the CSRF token in `X-CSRF-Token`. It is
    compared with the hash stored on the session (synchronizer token), so a cross-site page can neither read nor
    forge it.

Authorization: routes declare permissions with `require_permission(...)`; roles are mapped to permissions in
app/core/permissions.py. The frontend may hide buttons, but the backend checks every request.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from fastapi import Depends, Request, Response

from app.core.config import Settings
from app.core.dependencies import AppSettings, DbSession
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.permissions import permissions_for
from app.core.security import tokens_match
from app.models import StaffSession, User
from app.services.auth_service import AuthService

SESSION_COOKIE = "sn_session"
CSRF_COOKIE = "sn_csrf"
CSRF_HEADER = "X-CSRF-Token"
COOKIE_PATH = "/api"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


@dataclass(frozen=True)
class StaffPrincipal:
    user: User
    session: StaffSession
    permissions: frozenset[str]

    def can(self, *codes: str) -> bool:
        return set(codes) <= self.permissions


def set_session_cookies(response: Response, settings: Settings, token: str, csrf: str, expires_at: datetime) -> None:
    for name, value, http_only in ((SESSION_COOKIE, token, True), (CSRF_COOKIE, csrf, False)):
        response.set_cookie(
            name,
            value,
            expires=expires_at,
            path=COOKIE_PATH,
            secure=settings.cookie_secure,
            httponly=http_only,
            samesite="strict",
        )


def clear_session_cookies(response: Response, settings: Settings) -> None:
    for name, http_only in ((SESSION_COOKIE, True), (CSRF_COOKIE, False)):
        response.delete_cookie(
            name, path=COOKIE_PATH, secure=settings.cookie_secure, httponly=http_only, samesite="strict"
        )


async def get_staff(request: Request, db: DbSession, settings: AppSettings) -> StaffPrincipal:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise UnauthorizedError("Please sign in.", code="not_authenticated")
    session = await AuthService(db, settings).authenticate(token)
    if session is None:
        raise UnauthorizedError("Your session has ended. Please sign in again.", code="session_expired")
    if request.method not in SAFE_METHODS:
        csrf = request.headers.get(CSRF_HEADER, "")
        if not csrf or not tokens_match(csrf, session.csrf_hash):
            raise ForbiddenError("Security check failed. Reload the page and try again.", code="csrf_failed")
    return StaffPrincipal(session.user, session, permissions_for(session.user.role_codes))


CurrentStaff = Annotated[StaffPrincipal, Depends(get_staff)]


def require_permission(*codes: str) -> Callable[..., Awaitable[StaffPrincipal]]:
    """Signed-in staff who changed their temporary password and hold ALL of `codes` (none = any staff)."""

    async def guard(staff: CurrentStaff) -> StaffPrincipal:
        if staff.user.must_change_password:
            raise ForbiddenError("Change your temporary password first.", code="password_change_required")
        if not staff.can(*codes):
            raise ForbiddenError("You do not have permission to do this.", code="insufficient_permission")
        return staff

    return guard


def require_any_permission(*codes: str) -> Callable[..., Awaitable[StaffPrincipal]]:
    """Signed-in staff (temporary password already changed) holding AT LEAST ONE of `codes`."""

    async def guard(staff: CurrentStaff) -> StaffPrincipal:
        if staff.user.must_change_password:
            raise ForbiddenError("Change your temporary password first.", code="password_change_required")
        if not set(codes) & staff.permissions:
            raise ForbiddenError("You do not have permission to do this.", code="insufficient_permission")
        return staff

    return guard
