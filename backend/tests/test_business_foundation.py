"""Database and service boundaries for the Phase B business foundation."""

import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import Request

from app.core.auth import SESSION_COOKIE, StaffPrincipal
from app.core.config import Settings
from app.core.errors import BusinessRuleError, ConflictError, ForbiddenError, NotFoundError, UnauthorizedError
from app.core.owner_auth import OWNER_SESSION_COOKIE, get_owner
from app.core.permissions import permissions_for
from app.core.security import token_hash
from app.models import Business, BusinessReviewConflict, BusinessSubmission, OwnerAccountToken, Role, User, user_roles
from app.schemas.owner_auth import OwnerRegistrationIn
from app.services.auth_service import AuthService, utcnow
from app.services.business_access import owned_business, owned_submission, require_business_review, require_event_review
from app.services.owner_auth import OwnerAuthService
from app.services.storage import get_private_storage
from tests.api_helpers import STRONG_PASSWORD, api_client, staff_user


def settings() -> Settings:
    return Settings(environment="test", bcrypt_rounds=4)


def registration(email: str = "trader@example.org") -> OwnerRegistrationIn:
    return OwnerRegistrationIn(email=email, full_name="Business Owner", password=STRONG_PASSWORD)


@pytest.mark.parametrize("field", ["roles", "account_kind", "is_active", "email_verified_at", "approved_at"])
def test_registration_rejects_protected_fields(field: str) -> None:
    with pytest.raises(ValidationError, match="Extra inputs"):
        OwnerRegistrationIn.model_validate({**registration().model_dump(), field: "staff"})


async def test_staff_owner_isolation(db: AsyncSession) -> None:
    admin = await staff_user(db, "administrator@example.org", ["admin"])
    staff_auth = AuthService(db, settings())
    staff_session = await staff_auth.login(admin.email, STRONG_PASSWORD, user_agent=None)
    auth = OwnerAuthService(db, settings())
    owner = await auth.register(registration(" TRADER@example.org "))
    assert owner.email == "trader@example.org"
    assert owner.account_kind == "owner"
    assert owner.email_verified_at is None
    assert owner.role_codes == set()
    assert owner.password_hash != STRONG_PASSWORD
    owner_session = await auth.login(owner.email, STRONG_PASSWORD)
    assert owner_session.session.token_hash == token_hash(owner_session.token)
    assert owner_session.session.csrf_hash == token_hash(owner_session.csrf_token)
    assert await staff_auth.authenticate(owner_session.token) is None
    assert await auth.authenticate(staff_session.token) is None
    assert await staff_auth.authenticate(staff_session.token) is not None
    with pytest.raises(UnauthorizedError, match="Invalid email or password"):
        await staff_auth.login(owner.email, STRONG_PASSWORD, user_agent=None)
    with pytest.raises(UnauthorizedError, match="Invalid email or password"):
        await auth.login(admin.email, STRONG_PASSWORD)
    with pytest.raises(ConflictError):
        await auth.register(registration(admin.email))
    await db.commit()

    owner_id, owner_email = owner.id, owner.email
    async with api_client(db) as client:
        client.cookies.set(SESSION_COOKIE, staff_session.token)
        headers = {"X-CSRF-Token": staff_session.csrf_token}
        response = await client.get("/api/v1/admin/users")
        assert response.status_code == 200
        assert str(owner_id) not in response.text
        response = await client.patch(f"/api/v1/admin/users/{owner_id}", json={"roles": ["admin"]}, headers=headers)
        assert response.status_code == 404
        response = await client.post(
            "/api/v1/admin/users",
            json={
                "email": owner_email,
                "full_name": "Existing Owner",
                "roles": ["admin"],
                "temporary_password": STRONG_PASSWORD,
            },
            headers=headers,
        )
        assert response.status_code == 409

    role_id = await db.scalar(select(Role.id).where(Role.code == "admin"))
    with pytest.raises(IntegrityError):
        async with db.begin_nested():
            await db.execute(insert(user_roles).values(user_id=owner_id, role_id=role_id))
    with pytest.raises(IntegrityError):
        async with db.begin_nested():
            await db.execute(update(User).where(User.id == owner_id).values(account_kind="staff"))


def owner_request(cookie: str, token: str, csrf: str = "", method: str = "POST") -> Request:
    return Request(
        {
            "type": "http",
            "method": method,
            "headers": [(b"cookie", f"{cookie}={token}".encode()), (b"x-csrf-token", csrf.encode())],
        }
    )


async def test_owner_csrf_logout_and_session_expiry(db: AsyncSession) -> None:
    config = settings()
    auth = OwnerAuthService(db, config)
    owner = await auth.register(registration())
    session = await auth.login(owner.email, STRONG_PASSWORD)
    with pytest.raises(UnauthorizedError):
        await get_owner(owner_request(SESSION_COOKIE, session.token), db, config)
    for csrf in ("", "another-session"):
        with pytest.raises(ForbiddenError):
            await get_owner(owner_request(OWNER_SESSION_COOKIE, session.token, csrf), db, config)
    assert await get_owner(owner_request(OWNER_SESSION_COOKIE, session.token, session.csrf_token), db, config)
    assert await get_owner(owner_request(OWNER_SESSION_COOKIE, session.token, method="GET"), db, config)
    await auth.logout(session.session)
    assert await auth.authenticate(session.token) is None
    expired = await auth.login(owner.email, STRONG_PASSWORD)
    expired.session.last_seen_at = utcnow() - timedelta(minutes=config.session_idle_minutes + 1)
    await db.commit()
    assert await auth.authenticate(expired.token) is None


async def test_owner_tokens_are_hashed_single_use_expiring_and_purpose_bound(db: AsyncSession) -> None:
    auth = OwnerAuthService(db, settings())
    owner = await auth.register(registration())
    old = await auth.issue_token(owner.email, "verify_email")
    verification = await auth.issue_token(owner.email, "verify_email")
    assert old and verification and old != verification
    row = await db.scalar(select(OwnerAccountToken).where(OwnerAccountToken.token_hash == token_hash(verification)))
    assert row is not None
    assert row.token_hash != verification
    with pytest.raises(BusinessRuleError, match="invalid or has expired"):
        await auth.reset_password(verification, STRONG_PASSWORD)
    with pytest.raises(BusinessRuleError, match="invalid or has expired"):
        await auth.verify_email(old)
    await auth.verify_email(verification)
    assert owner.email_verified_at is not None
    with pytest.raises(BusinessRuleError, match="invalid or has expired"):
        await auth.verify_email(verification)
    assert await auth.issue_token(owner.email, "verify_email") is None

    session = await auth.login(owner.email, STRONG_PASSWORD)
    reset = await auth.issue_token(owner.email, "reset_password")
    assert reset
    replacement = STRONG_PASSWORD + "changed"
    await auth.reset_password(reset, replacement)
    assert await auth.authenticate(session.token) is None
    with pytest.raises(BusinessRuleError, match="invalid or has expired"):
        await auth.reset_password(reset, STRONG_PASSWORD)
    with pytest.raises(UnauthorizedError):
        await auth.login(owner.email, STRONG_PASSWORD)
    assert await auth.login(owner.email, replacement)

    expired = await auth.issue_token(owner.email, "reset_password")
    assert expired
    past = utcnow() - timedelta(hours=2)
    await db.execute(
        update(OwnerAccountToken)
        .where(OwnerAccountToken.token_hash == token_hash(expired))
        .values(created_at=past, expires_at=past + timedelta(minutes=30))
    )
    with pytest.raises(BusinessRuleError, match="invalid or has expired"):
        await auth.reset_password(expired, STRONG_PASSWORD)


async def test_ownership_permissions_known_conflict_and_production_gate(db: AsyncSession) -> None:
    config = settings()
    auth = OwnerAuthService(db, config)
    owner = await auth.register(registration())
    other = await auth.register(registration("other@example.org"))
    owner_session = (await auth.login(owner.email, STRONG_PASSWORD)).session
    other_session = (await auth.login(other.email, STRONG_PASSWORD)).session
    business = Business(owner_id=owner.id)
    db.add(business)
    await db.flush()
    submission = BusinessSubmission(business_id=business.id)
    db.add(submission)
    await db.flush()
    assert await owned_business(db, owner_session, business.id) == business
    assert await owned_submission(db, owner_session, submission.id) == submission
    with pytest.raises(NotFoundError):
        await owned_business(db, other_session, business.id)
    with pytest.raises(NotFoundError):
        await owned_submission(db, other_session, submission.id)

    staff_auth = AuthService(db, config)

    async def principal(email: str, roles: list[str]) -> StaffPrincipal:
        user = await staff_user(db, email, roles)
        session = await staff_auth.login(email, STRONG_PASSWORD, user_agent=None)
        return StaffPrincipal(user, session.session, permissions_for(user.role_codes))

    reviewer = await principal("reviewer@example.org", ["editor", "approver"])
    editor = await principal("editor@example.org", ["editor", "admin"])
    await require_business_review(db, config, reviewer, business, ())
    require_event_review(reviewer, ())
    with pytest.raises(ForbiddenError, match="permission"):
        await require_business_review(db, config, editor, business, ())
    with pytest.raises(ForbiddenError, match="Another officer"):
        await require_business_review(db, config, reviewer, business, {reviewer.user.id})
    with pytest.raises(ForbiddenError, match="Another officer"):
        require_event_review(reviewer, {reviewer.user.id})
    production = config.model_copy(update={"environment": "production"})
    assert not production.business_registration_number_required
    with pytest.raises(ForbiddenError, match="disabled"):
        await OwnerAuthService(db, production).register(registration("production@example.org"))
    with pytest.raises(ForbiddenError, match="disabled"):
        await require_business_review(db, production, reviewer, business, ())
    db.add(BusinessReviewConflict(owner_id=owner.id, staff_id=reviewer.user.id))
    await db.flush()
    with pytest.raises(ForbiddenError, match="Another officer"):
        await require_business_review(db, config, reviewer, business, ())


async def test_private_storage_has_no_public_route_and_rejects_escape(db: AsyncSession, tmp_path: Path) -> None:
    public_root = tmp_path / "public"
    private_root = tmp_path / "private"
    config = settings().model_copy(update={"media_dir": str(public_root), "private_media_dir": str(private_root)})
    storage = get_private_storage(config)
    key = f"{uuid.uuid4()}/image.webp"
    storage.save(key, b"draft bytes")
    assert storage.read(key) == b"draft bytes"
    assert not (public_root / key).exists()
    with pytest.raises(ValueError, match="escapes"):
        storage.read("../public/file")
    with pytest.raises(ValueError, match="disjoint"):
        get_private_storage(config.model_copy(update={"private_media_dir": str(public_root / "secrets")}))
    async with api_client(db, media_dir=str(public_root), private_media_dir=str(private_root)) as client:
        assert (await client.get(f"/media/{key}")).status_code == 404
