"""Staff authentication: login, cookies, CSRF, session lifetime, password changes, rate limiting."""

import json
from datetime import timedelta

import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CSRF_COOKIE, SESSION_COOKIE
from app.core.client_ip import client_ip
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import token_hash
from app.models import AuditLog, StaffSession, User
from app.services.auth_service import utcnow
from tests.api_helpers import STRONG_PASSWORD, api_client, login, staff_user

ME = "/api/v1/admin/auth/me"
LOGIN = "/api/v1/admin/auth/login"
LOGOUT = "/api/v1/admin/auth/logout"
PASSWORD = "/api/v1/admin/auth/password"
USERS = "/api/v1/admin/users"


async def actions(db: AsyncSession) -> list[str]:
    return list((await db.scalars(select(AuditLog.action).order_by(AuditLog.created_at))).all())


# --- login ---------------------------------------------------------------------------------------------------


async def test_login_sets_secure_cookie_pair(db: AsyncSession) -> None:
    await staff_user(db, "ana@example.org", ["editor"])
    async with api_client(db, cookie_secure=True) as client:
        response = await client.post(LOGIN, json={"email": "ana@example.org", "password": STRONG_PASSWORD})

    assert response.status_code == 200
    cookies = {c.split("=")[0]: c.lower() for c in response.headers.get_list("set-cookie")}
    session_cookie, csrf_cookie = cookies[SESSION_COOKIE], cookies[CSRF_COOKIE]
    for cookie in (session_cookie, csrf_cookie):
        assert "secure" in cookie
        assert "samesite=strict" in cookie
        assert "path=/api" in cookie
    assert "httponly" in session_cookie
    assert "httponly" not in csrf_cookie  # the frontend must be able to read it

    body = response.json()
    assert body["user"]["email"] == "ana@example.org"
    assert body["user"]["roles"] == ["editor"]
    assert body["user"]["permissions"] == ["events.edit", "media.manage", "places.edit"]
    assert body["csrf_token"]


async def test_tokens_are_stored_only_as_hashes(db: AsyncSession) -> None:
    await staff_user(db, "ana@example.org", ["editor"])
    async with api_client(db) as client:
        csrf = await login(client, "ana@example.org")
        token = client.cookies[SESSION_COOKIE]
    stored = (await db.scalars(select(StaffSession))).one()
    assert stored.token_hash == token_hash(token) != token
    assert stored.csrf_hash == token_hash(csrf) != csrf


async def test_login_is_case_insensitive_for_email(db: AsyncSession) -> None:
    await staff_user(db, "ana@example.org", ["editor"])
    async with api_client(db) as client:
        await login(client, "  ANA@Example.org ")


@pytest.mark.parametrize("case", ["wrong_password", "unknown_email", "inactive"])
async def test_failed_logins_look_identical(db: AsyncSession, case: str) -> None:
    await staff_user(db, "ana@example.org", ["editor"], active=case != "inactive")
    email = "nobody@example.org" if case == "unknown_email" else "ana@example.org"
    password = "Wrong-password-123" if case == "wrong_password" else STRONG_PASSWORD
    async with api_client(db) as client:
        response = await client.post(LOGIN, json={"email": email, "password": password})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"
    assert response.json()["error"]["message"] == "Invalid email or password."
    assert SESSION_COOKIE not in response.cookies
    log = (await db.scalars(select(AuditLog).where(AuditLog.action == "auth.login_failed"))).one()
    assert log.details == {"reason": case}


async def test_successful_login_is_audited_without_secrets(db: AsyncSession) -> None:
    user = await staff_user(db, "ana@example.org", ["editor"])
    async with api_client(db) as client:
        await login(client, "ana@example.org")
    log = (await db.scalars(select(AuditLog).where(AuditLog.action == "auth.login"))).one()
    assert log.user_id == user.id
    assert STRONG_PASSWORD not in json.dumps(log.details or {})
    await db.refresh(user)
    assert user.last_login_at is not None


# --- session -------------------------------------------------------------------------------------------------


async def test_me_requires_a_session(db: AsyncSession) -> None:
    async with api_client(db) as client:
        response = await client.get(ME)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


async def test_me_returns_user_and_csrf(db: AsyncSession) -> None:
    await staff_user(db, "ana@example.org", ["admin", "approver"])
    async with api_client(db) as client:
        csrf = await login(client, "ana@example.org")
        body = (await client.get(ME)).json()
    assert body["user"]["roles"] == ["admin", "approver"]
    assert body["csrf_token"] == csrf


async def test_forged_session_cookie_rejected(db: AsyncSession) -> None:
    async with api_client(db) as client:
        client.cookies.set(SESSION_COOKIE, "forged-token", path="/api")
        response = await client.get(ME)
    assert response.json()["error"]["code"] == "session_expired"


@pytest.mark.parametrize(
    ("field", "shift"),
    [("expires_at", timedelta(seconds=-1)), ("last_seen_at", timedelta(minutes=-61))],
    ids=["absolute_limit", "idle_limit"],
)
async def test_session_lifetime_limits(db: AsyncSession, field: str, shift: timedelta) -> None:
    await staff_user(db, "ana@example.org", ["editor"])
    async with api_client(db, session_idle_minutes=60) as client:
        await login(client, "ana@example.org")
        assert (await client.get(ME)).status_code == 200
        session = (await db.scalars(select(StaffSession))).one()
        now = utcnow()
        if field == "expires_at":
            session.created_at = now - timedelta(hours=2)
        setattr(session, field, now + shift)
        await db.flush()
        response = await client.get(ME)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "session_expired"


async def test_deactivated_user_loses_session_immediately(db: AsyncSession) -> None:
    user = await staff_user(db, "ana@example.org", ["editor"])
    async with api_client(db) as client:
        await login(client, "ana@example.org")
        await db.execute(update(User).where(User.id == user.id).values(is_active=False))
        await db.flush()
        db.expire_all()
        assert (await client.get(ME)).status_code == 401


async def test_activity_extends_idle_deadline(db: AsyncSession) -> None:
    await staff_user(db, "ana@example.org", ["editor"])
    async with api_client(db, session_idle_minutes=60) as client:
        await login(client, "ana@example.org")
        session = (await db.scalars(select(StaffSession))).one()
        session.last_seen_at = utcnow() - timedelta(minutes=50)
        await db.flush()
        assert (await client.get(ME)).status_code == 200
        await db.refresh(session)
    assert utcnow() - session.last_seen_at < timedelta(minutes=1)


# --- CSRF and logout -----------------------------------------------------------------------------------------


@pytest.mark.parametrize("header", [None, "", "wrong-token"])
async def test_state_changes_require_csrf_token(db: AsyncSession, header: str | None) -> None:
    await staff_user(db, "ana@example.org", ["editor"])
    async with api_client(db) as client:
        await login(client, "ana@example.org")
        headers = {} if header is None else {"X-CSRF-Token": header}
        response = await client.post(LOGOUT, headers=headers)
        still_signed_in = (await client.get(ME)).status_code
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"
    assert still_signed_in == 200


async def test_csrf_token_of_another_session_rejected(db: AsyncSession) -> None:
    await staff_user(db, "ana@example.org", ["editor"])
    await staff_user(db, "ben@example.org", ["editor"])
    async with api_client(db) as other:
        other_csrf = await login(other, "ben@example.org")
    async with api_client(db) as client:
        await login(client, "ana@example.org")
        response = await client.post(LOGOUT, headers={"X-CSRF-Token": other_csrf})
    assert response.status_code == 403


async def test_logout_revokes_session_and_clears_cookies(db: AsyncSession) -> None:
    await staff_user(db, "ana@example.org", ["editor"])
    async with api_client(db) as client:
        csrf = await login(client, "ana@example.org")
        token = client.cookies[SESSION_COOKIE]
        response = await client.post(LOGOUT, headers={"X-CSRF-Token": csrf})
        assert response.status_code == 204
        assert any(c.startswith(f"{SESSION_COOKIE}=") for c in response.headers.get_list("set-cookie"))
        # Even if the browser kept the old cookie, the session is gone server-side.
        client.cookies.set(SESSION_COOKIE, token, path="/api")
        assert (await client.get(ME)).status_code == 401
    assert (await db.scalars(select(StaffSession))).one().revoked_at is not None
    assert "auth.logout" in await actions(db)


# --- passwords -----------------------------------------------------------------------------------------------


async def test_temporary_password_blocks_everything_but_password_change(db: AsyncSession) -> None:
    await staff_user(db, "ana@example.org", ["admin"], must_change=True)
    new_password = "Another-strong-pass-77"
    async with api_client(db) as client:
        csrf = await login(client, "ana@example.org")
        me = (await client.get(ME)).json()
        blocked = await client.get(USERS)
        changed = await client.post(
            PASSWORD,
            json={"current_password": STRONG_PASSWORD, "new_password": new_password},
            headers={"X-CSRF-Token": csrf},
        )
        allowed = await client.get(USERS)
    assert me["user"]["must_change_password"] is True
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "password_change_required"
    assert changed.status_code == 204
    assert allowed.status_code == 200


async def test_password_change_ends_other_sessions_only(db: AsyncSession) -> None:
    await staff_user(db, "ana@example.org", ["editor"])
    async with api_client(db) as laptop, api_client(db) as phone:
        csrf = await login(laptop, "ana@example.org")
        await login(phone, "ana@example.org")
        response = await laptop.post(
            PASSWORD,
            json={"current_password": STRONG_PASSWORD, "new_password": "Brand-new-pass-2026"},
            headers={"X-CSRF-Token": csrf},
        )
        assert response.status_code == 204
        assert (await laptop.get(ME)).status_code == 200
        assert (await phone.get(ME)).status_code == 401
        laptop.cookies.clear()
        old = await laptop.post(LOGIN, json={"email": "ana@example.org", "password": STRONG_PASSWORD})
        new = await laptop.post(LOGIN, json={"email": "ana@example.org", "password": "Brand-new-pass-2026"})
    assert (old.status_code, new.status_code) == (401, 200)
    assert "auth.password_change" in await actions(db)


@pytest.mark.parametrize(
    ("current", "new", "code"),
    [
        ("Wrong-current-pass-1", "Brand-new-pass-2026", "wrong_current_password"),
        (STRONG_PASSWORD, STRONG_PASSWORD, "password_unchanged"),
        (STRONG_PASSWORD, "short1!", "weak_password"),
        (STRONG_PASSWORD, "my-name-is-ana-2026", "weak_password"),  # contains the email's local part
        (STRONG_PASSWORD, "aaaaaaaaaaaaaaaa", "weak_password"),
        (STRONG_PASSWORD, "é" * 40, "weak_password"),  # > 72 bytes for bcrypt
    ],
)
async def test_password_change_rules(db: AsyncSession, current: str, new: str, code: str) -> None:
    await staff_user(db, "ana@example.org", ["editor"])
    async with api_client(db) as client:
        csrf = await login(client, "ana@example.org")
        response = await client.post(
            PASSWORD, json={"current_password": current, "new_password": new}, headers={"X-CSRF-Token": csrf}
        )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code
    assert new not in response.text  # never echoed


async def test_password_is_stored_hashed(db: AsyncSession) -> None:
    user = await staff_user(db, "ana@example.org", ["editor"])
    assert user.password_hash.startswith("$2")
    assert STRONG_PASSWORD not in user.password_hash


# --- rate limiting -------------------------------------------------------------------------------------------


async def test_account_locked_after_repeated_failures(db: AsyncSession) -> None:
    await staff_user(db, "ana@example.org", ["editor"])
    async with api_client(db, login_failures_per_email=3) as client:
        for _ in range(3):
            assert (await client.post(LOGIN, json={"email": "ana@example.org", "password": "x"})).status_code == 401
        locked = await client.post(LOGIN, json={"email": "ANA@example.org", "password": STRONG_PASSWORD})
    assert locked.status_code == 429
    assert locked.json()["error"]["code"] == "rate_limited"
    assert int(locked.headers["retry-after"]) > 0


async def test_unknown_email_locks_the_same_way(db: AsyncSession) -> None:
    """Lock-out must not reveal whether an account exists."""
    async with api_client(db, login_failures_per_email=2) as client:
        statuses = [
            (await client.post(LOGIN, json={"email": "ghost@example.org", "password": "x"})).status_code
            for _ in range(3)
        ]
    assert statuses == [401, 401, 429]


async def test_successful_login_resets_failure_count(db: AsyncSession) -> None:
    await staff_user(db, "ana@example.org", ["editor"])
    async with api_client(db, login_failures_per_email=2) as client:
        await client.post(LOGIN, json={"email": "ana@example.org", "password": "x"})
        await login(client, "ana@example.org")
        await client.post(LOGIN, json={"email": "ana@example.org", "password": "x"})
        assert (await client.post(LOGIN, json={"email": "ana@example.org", "password": STRONG_PASSWORD})).is_success


async def test_per_ip_limit(db: AsyncSession) -> None:
    async with api_client(db, login_attempts_per_ip_per_minute=3) as client:
        statuses = [
            (await client.post(LOGIN, json={"email": f"user{i}@example.org", "password": "x"})).status_code
            for i in range(4)
        ]
    assert statuses == [401, 401, 401, 429]


def test_sliding_window_limiter() -> None:
    limiter = SlidingWindowLimiter(limit=2, window_seconds=60)
    assert limiter.retry_after("k") is None
    limiter.hit("k")
    limiter.hit("k")
    assert limiter.retry_after("k") is not None
    assert limiter.retry_after("other") is None
    limiter.reset("k")
    assert limiter.retry_after("k") is None


class _FakeRequest:
    def __init__(self, peer: str, forwarded: str | None = None) -> None:
        self.client = type("C", (), {"host": peer})()
        self.headers = {"x-forwarded-for": forwarded} if forwarded else {}


@pytest.mark.parametrize(
    ("peer", "forwarded", "trusted", "expected"),
    [
        ("203.0.113.5", "1.2.3.4", [], "203.0.113.5"),  # untrusted peer: header ignored
        ("172.30.0.10", "198.51.100.7", ["172.30.0.10"], "198.51.100.7"),  # nginx: header used
        ("172.30.0.10", "6.6.6.6, 198.51.100.7", ["172.30.0.10"], "198.51.100.7"),  # spoofed left part ignored
        ("172.30.0.10", None, ["172.30.0.10"], "172.30.0.10"),
    ],
)
def test_client_ip(peer: str, forwarded: str | None, trusted: list[str], expected: str) -> None:
    assert client_ip(_FakeRequest(peer, forwarded), trusted) == expected  # type: ignore[arg-type]
