"""Business owner registration, session and profile endpoints."""

from fastapi import APIRouter, Depends, Request, Response

from app.core.auth import SAFE_METHODS
from app.core.client_ip import client_ip
from app.core.dependencies import AppSettings, DbSession, RequestLocale
from app.core.errors import ConflictError, ForbiddenError, RateLimitedError, UnauthorizedError
from app.core.owner_auth import OWNER_SESSION_COOKIE, CurrentOwner
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import token_hash, tokens_match
from app.models import OwnerSession
from app.models.owner_auth import OwnerTokenPurpose
from app.schemas.owner_auth import (
    OwnerEmailIn,
    OwnerLoginIn,
    OwnerProfile,
    OwnerProfileWrite,
    OwnerRegistrationIn,
    OwnerResetIn,
    OwnerSessionOut,
    OwnerTokenIn,
)
from app.services.owner_auth import OwnerAuthService
from app.services.owner_mail import deliver_owner_token

OWNER_CSRF_COOKIE = "sn_owner_csrf"
OWNER_COOKIE_PATH = "/api/v1/owner"


async def owner_access(request: Request, settings: AppSettings) -> None:
    if not settings.business_workflow_enabled:
        raise ForbiddenError("Business onboarding is disabled.", code="business_workflow_disabled")
    if request.method in SAFE_METHODS:
        return
    origin = request.headers.get("origin")
    if request.headers.get("sec-fetch-site") == "cross-site" or (
        origin and origin not in [settings.public_base_url, *settings.cors_origins]
    ):
        raise ForbiddenError("This request must come from the tourism site.", code="invalid_origin")


router = APIRouter(prefix="/owner", tags=["owner"], dependencies=[Depends(owner_access)])


def throttle(limiter: SlidingWindowLimiter, key: str) -> None:
    if wait := limiter.retry_after(key):
        raise RateLimitedError("Too many attempts. Try again later.", headers={"Retry-After": str(wait)})
    limiter.hit(key)


def limit_auth(request: Request, settings: AppSettings, action: str, email: str | None = None) -> None:
    throttle(request.app.state.owner_ip_limiter, client_ip(request, settings.trusted_proxy_ips))
    if email:
        throttle(request.app.state.owner_email_limiter, f"{action}:{token_hash(email)}")


async def send_link(
    auth: OwnerAuthService, settings: AppSettings, email: str, locale: RequestLocale, purpose: OwnerTokenPurpose
) -> None:
    if secret := await auth.issue_token(email, purpose):
        await deliver_owner_token(settings, email, locale, purpose, secret)


@router.post("/auth/register", status_code=202)
async def register(
    body: OwnerRegistrationIn, request: Request, db: DbSession, settings: AppSettings, locale: RequestLocale
) -> None:
    limit_auth(request, settings, "register", body.email)
    auth = OwnerAuthService(db, settings)
    try:
        await auth.register(body)
    except ConflictError:
        return  # Same response for an existing owner or staff email.
    await send_link(auth, settings, body.email, locale, "verify_email")


@router.post("/auth/verification/resend", status_code=202)
async def resend(
    body: OwnerEmailIn, request: Request, db: DbSession, settings: AppSettings, locale: RequestLocale
) -> None:
    limit_auth(request, settings, "verify", body.email)
    await send_link(OwnerAuthService(db, settings), settings, body.email, locale, "verify_email")


@router.post("/auth/verification/confirm", status_code=204)
async def verify(body: OwnerTokenIn, request: Request, db: DbSession, settings: AppSettings) -> None:
    limit_auth(request, settings, "confirm")
    await OwnerAuthService(db, settings).verify_email(body.token)


@router.post("/auth/password/forgot", status_code=202)
async def forgot(
    body: OwnerEmailIn, request: Request, db: DbSession, settings: AppSettings, locale: RequestLocale
) -> None:
    limit_auth(request, settings, "forgot", body.email)
    await send_link(OwnerAuthService(db, settings), settings, body.email, locale, "reset_password")


@router.post("/auth/password/reset", status_code=204)
async def reset(body: OwnerResetIn, request: Request, db: DbSession, settings: AppSettings) -> None:
    limit_auth(request, settings, "reset")
    await OwnerAuthService(db, settings).reset_password(body.token, body.password)


def session_out(session: OwnerSession, token: str) -> OwnerSessionOut:
    return OwnerSessionOut(
        user=OwnerProfile.model_validate(session.user), csrf_token=token, expires_at=session.expires_at
    )


@router.post("/auth/login")
async def login(
    body: OwnerLoginIn, request: Request, response: Response, db: DbSession, settings: AppSettings
) -> OwnerSessionOut:
    limit_auth(request, settings, "login", body.email)
    new = await OwnerAuthService(db, settings).login(body.email, body.password)
    for name, value in ((OWNER_SESSION_COOKIE, new.token), (OWNER_CSRF_COOKIE, new.csrf_token)):
        response.set_cookie(
            name,
            value,
            expires=new.session.expires_at,
            httponly=True,
            secure=settings.cookie_secure,
            samesite="strict",
            path=OWNER_COOKIE_PATH,
        )
    return session_out(new.session, new.csrf_token)


@router.get("/auth/me")
async def me(owner: CurrentOwner, request: Request) -> OwnerSessionOut:
    csrf = request.cookies.get(OWNER_CSRF_COOKIE, "")
    if not csrf or not tokens_match(csrf, owner.csrf_hash):
        raise UnauthorizedError("Please sign in again.", code="session_expired")
    return session_out(owner, csrf)


@router.post("/auth/logout", status_code=204)
async def logout(owner: CurrentOwner, db: DbSession, settings: AppSettings) -> Response:
    await OwnerAuthService(db, settings).logout(owner)
    response = Response(status_code=204)
    for name in (OWNER_SESSION_COOKIE, OWNER_CSRF_COOKIE):
        response.delete_cookie(
            name, path=OWNER_COOKIE_PATH, httponly=True, secure=settings.cookie_secure, samesite="strict"
        )
    return response


@router.patch("/profile")
async def update_profile(body: OwnerProfileWrite, owner: CurrentOwner, db: DbSession) -> OwnerProfile:
    owner.user.full_name = body.full_name
    owner.user.phone = body.phone or None
    await db.commit()
    return OwnerProfile.model_validate(owner.user)
