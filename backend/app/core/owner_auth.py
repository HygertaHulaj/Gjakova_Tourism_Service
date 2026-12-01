"""Authenticate future owner routes with a separate cookie and session-bound CSRF."""

from typing import Annotated

from fastapi import Depends, Request

from app.core.auth import CSRF_HEADER, SAFE_METHODS
from app.core.dependencies import AppSettings, DbSession
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import tokens_match
from app.models import OwnerSession
from app.services.owner_auth import OwnerAuthService

OWNER_SESSION_COOKIE = "sn_owner_session"


async def get_owner(request: Request, db: DbSession, settings: AppSettings) -> OwnerSession:
    token = request.cookies.get(OWNER_SESSION_COOKIE)
    if not token:
        raise UnauthorizedError("Please sign in.", code="not_authenticated")
    session = await OwnerAuthService(db, settings).authenticate(token)
    if session is None:
        raise UnauthorizedError("Your session has ended. Please sign in again.", code="session_expired")
    if request.method not in SAFE_METHODS:
        csrf = request.headers.get(CSRF_HEADER, "")
        if not csrf or not tokens_match(csrf, session.csrf_hash):
            raise ForbiddenError("Security check failed. Reload the page and try again.", code="csrf_failed")
    return session


CurrentOwner = Annotated[OwnerSession, Depends(get_owner)]
