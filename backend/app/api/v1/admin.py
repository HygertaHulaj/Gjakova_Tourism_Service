"""Admin API for municipal staff. Every route requires a staff session; changes also require the CSRF header.

Content management (places, media, QR codes) is added in Phases 6 and 8.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.core.auth import (
    CSRF_COOKIE,
    CurrentStaff,
    StaffPrincipal,
    clear_session_cookies,
    require_permission,
    set_session_cookies,
)
from app.core.client_ip import client_ip
from app.core.dependencies import AppSettings, DbSession
from app.core.errors import AppError, RateLimitedError
from app.core.permissions import AUDIT_READ, USERS_MANAGE, permissions_for
from app.core.rate_limit import LoginLimiter
from app.schemas.admin import (
    AuditLogOut,
    ChangePasswordIn,
    LoginIn,
    PasswordResetIn,
    SessionOut,
    StaffOut,
    UserAdminOut,
    UserCreateIn,
    UserUpdateIn,
)
from app.schemas.common import ERROR_RESPONSES, ErrorResponse, Page
from app.services.auth_service import AuthService
from app.services.user_admin_service import UserAdminService, list_audit_logs

AUTH_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse, "description": "Not signed in or session ended"},
    403: {"model": ErrorResponse, "description": "Missing permission, CSRF check failed, or password change required"},
}
router = APIRouter(prefix="/admin", tags=["admin"], responses={**ERROR_RESPONSES, **AUTH_ERRORS})


def staff_out(staff: StaffPrincipal) -> StaffOut:
    user = staff.user
    return StaffOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        roles=sorted(user.role_codes),
        permissions=sorted(staff.permissions),
        must_change_password=user.must_change_password,
    )


# --- authentication ------------------------------------------------------------------------------------------


@router.post(
    "/auth/login",
    response_model=SessionOut,
    summary="Sign in (staff)",
    responses={429: {"model": ErrorResponse, "description": "Too many attempts"}},
)
async def login(
    body: LoginIn, request: Request, response: Response, db: DbSession, settings: AppSettings
) -> SessionOut:
    limiter: LoginLimiter = request.app.state.login_limiter
    ip = client_ip(request, settings.trusted_proxy_ips)
    wait = limiter.check(ip, body.email)
    if wait:
        raise RateLimitedError(
            "Too many sign-in attempts. Please wait and try again.",
            details={"retry_after_seconds": wait},
            headers={"Retry-After": str(wait)},
        )
    limiter.record_attempt(ip)

    auth = AuthService(db, settings)
    try:
        new = await auth.login(body.email, body.password, user_agent=request.headers.get("user-agent"))
    except AppError:
        limiter.record_failure(body.email)
        raise
    limiter.record_success(body.email)

    set_session_cookies(response, settings, new.token, new.csrf_token, new.session.expires_at)
    principal = StaffPrincipal(new.session.user, new.session, permissions_for(new.session.user.role_codes))
    return SessionOut(
        user=staff_out(principal), csrf_token=new.csrf_token, expires_at=auth.effective_expiry(new.session)
    )


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Sign out")
async def logout(staff: CurrentStaff, response: Response, db: DbSession, settings: AppSettings) -> Response:
    await AuthService(db, settings).logout(staff.session)
    response.status_code = status.HTTP_204_NO_CONTENT
    clear_session_cookies(response, settings)
    return response


@router.get("/auth/me", response_model=SessionOut, summary="Current staff member and session")
async def me(staff: CurrentStaff, request: Request, db: DbSession, settings: AppSettings) -> SessionOut:
    # The CSRF token is re-sent so a reloaded page can recover it without reading cookies.
    return SessionOut(
        user=staff_out(staff),
        csrf_token=request.cookies.get(CSRF_COOKIE, ""),
        expires_at=AuthService(db, settings).effective_expiry(staff.session),
    )


@router.post("/auth/password", status_code=status.HTTP_204_NO_CONTENT, summary="Change own password")
async def change_password(staff: CurrentStaff, body: ChangePasswordIn, db: DbSession, settings: AppSettings) -> None:
    """Allowed even while a temporary password is in force. Ends every other session of this user."""
    await AuthService(db, settings).change_password(staff.session, body.current_password, body.new_password)


# --- staff accounts ------------------------------------------------------------------------------------------

UsersManager = Annotated[StaffPrincipal, Depends(require_permission(USERS_MANAGE))]


@router.get("/users", response_model=list[UserAdminOut], summary="List staff accounts")
async def list_users(staff: UsersManager, db: DbSession, settings: AppSettings) -> list[UserAdminOut]:
    return await UserAdminService(db, settings, staff.user).list()


@router.post(
    "/users", response_model=UserAdminOut, status_code=status.HTTP_201_CREATED, summary="Create a staff account"
)
async def create_user(staff: UsersManager, body: UserCreateIn, db: DbSession, settings: AppSettings) -> UserAdminOut:
    """The new account must change the temporary password at first sign-in. Share it outside this system."""
    return await UserAdminService(db, settings, staff.user).create(body)


@router.patch("/users/{user_id}", response_model=UserAdminOut, summary="Update name, roles or active state")
async def update_user(
    staff: UsersManager, user_id: uuid.UUID, body: UserUpdateIn, db: DbSession, settings: AppSettings
) -> UserAdminOut:
    return await UserAdminService(db, settings, staff.user).update(user_id, body)


@router.post(
    "/users/{user_id}/password-reset", status_code=status.HTTP_204_NO_CONTENT, summary="Set a temporary password"
)
async def reset_password(
    staff: UsersManager, user_id: uuid.UUID, body: PasswordResetIn, db: DbSession, settings: AppSettings
) -> None:
    await UserAdminService(db, settings, staff.user).reset_password(user_id, body.temporary_password)


# --- audit log -----------------------------------------------------------------------------------------------


@router.get("/audit-logs", response_model=Page[AuditLogOut], summary="Audit log (newest first)")
async def audit_logs(
    staff: Annotated[StaffPrincipal, Depends(require_permission(AUDIT_READ))],
    db: DbSession,
    action: Annotated[str | None, Query(max_length=64)] = None,
    entity_type: Annotated[str | None, Query(max_length=64)] = None,
    entity_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> Page[AuditLogOut]:
    return await list_audit_logs(
        db, page=page, size=size, action=action, entity_type=entity_type, entity_id=entity_id, user_id=user_id
    )
