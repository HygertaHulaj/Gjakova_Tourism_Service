"""Role-based access, staff account administration, audit log, and the admin bootstrap script."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import BusinessRuleError
from app.core.permissions import PERMISSION_CODES, ROLE_PERMISSIONS, permissions_for
from app.models import AuditLog, StaffSession, User
from app.schemas.admin import UserUpdateIn
from app.scripts import create_admin as bootstrap
from app.services.user_admin_service import UserAdminService
from tests.api_helpers import STRONG_PASSWORD, api_client, login, staff_user

USERS = "/api/v1/admin/users"
AUDIT = "/api/v1/admin/audit-logs"
ME = "/api/v1/admin/auth/me"
TEMP = "Temporary-pass-2026!"


@pytest.fixture
async def admin_client(db: AsyncSession) -> AsyncIterator[tuple[object, str]]:
    await staff_user(db, "admin@example.org", ["admin"])
    async with api_client(db) as client:
        csrf = await login(client, "admin@example.org")
        yield client, csrf


# --- permission model ----------------------------------------------------------------------------------------


def test_every_role_permission_is_defined() -> None:
    for permissions in ROLE_PERMISSIONS.values():
        assert permissions <= PERMISSION_CODES


def test_permissions_for_roles() -> None:
    assert permissions_for({"editor"}) == {"places.edit", "media.manage", "events.edit"}
    assert permissions_for({"editor", "approver"}) == {
        "places.edit",
        "media.manage",
        "places.review",
        "events.edit",
        "events.review",
        "businesses.review",
    }
    assert "places.review" not in permissions_for({"admin"})  # separation of duties
    assert permissions_for({"unknown"}) == frozenset()


@pytest.mark.parametrize(
    ("roles", "path", "expected"),
    [
        (["editor"], USERS, 403),
        (["approver"], USERS, 403),
        (["editor", "approver"], AUDIT, 403),
        (["admin"], USERS, 200),
        (["admin"], AUDIT, 200),
    ],
)
async def test_route_permissions(db: AsyncSession, roles: list[str], path: str, expected: int) -> None:
    await staff_user(db, "someone@example.org", roles)
    async with api_client(db) as client:
        await login(client, "someone@example.org")
        response = await client.get(path)
    assert response.status_code == expected
    if expected == 403:
        assert response.json()["error"]["code"] == "insufficient_permission"


async def test_admin_routes_reject_anonymous_requests(db: AsyncSession) -> None:
    async with api_client(db) as client:
        for path in (USERS, AUDIT, ME):
            assert (await client.get(path)).status_code == 401


async def test_public_api_needs_no_session(db: AsyncSession) -> None:
    async with api_client(db) as client:
        assert (await client.get("/api/v1/public/categories")).status_code == 200


# --- creating accounts ---------------------------------------------------------------------------------------


async def test_create_user_with_temporary_password(db: AsyncSession, admin_client: tuple) -> None:
    client, csrf = admin_client
    response = await client.post(
        USERS,
        json={"email": " New.Editor@Example.org ", "full_name": "New Editor", "roles": ["editor"],
              "temporary_password": TEMP},
        headers={"X-CSRF-Token": csrf},
    )  # fmt: skip
    assert response.status_code == 201
    body = response.json()
    assert (body["email"], body["roles"], body["must_change_password"]) == ("new.editor@example.org", ["editor"], True)
    assert TEMP not in response.text
    log = (await db.scalars(select(AuditLog).where(AuditLog.action == "user.create"))).one()
    assert log.details == {"roles": ["editor"]}

    async with api_client(db) as newcomer:
        await login(newcomer, "new.editor@example.org", TEMP)
        assert (await newcomer.get(ME)).json()["user"]["must_change_password"] is True


@pytest.mark.parametrize(
    ("payload", "status", "code"),
    [
        ({"email": "ADMIN@example.org"}, 409, "email_taken"),
        ({"temporary_password": "short"}, 422, "weak_password"),
        ({"roles": ["superuser"]}, 422, "validation_error"),
        ({"roles": []}, 422, "validation_error"),
        ({"email": "not-an-email"}, 422, "validation_error"),
    ],
)
async def test_create_user_validation(
    db: AsyncSession, admin_client: tuple, payload: dict[str, object], status: int, code: str
) -> None:
    client, csrf = admin_client
    data = {"email": "x@example.org", "full_name": "X Person", "roles": ["editor"], "temporary_password": TEMP}
    response = await client.post(USERS, json={**data, **payload}, headers={"X-CSRF-Token": csrf})
    assert response.status_code == status
    assert response.json()["error"]["code"] == code


async def test_create_user_requires_csrf(db: AsyncSession, admin_client: tuple) -> None:
    client, _ = admin_client
    data = {"email": "x@example.org", "full_name": "X Person", "roles": ["editor"], "temporary_password": TEMP}
    assert (await client.post(USERS, json=data)).status_code == 403
    assert await db.scalar(select(User).where(User.email == "x@example.org")) is None


# --- updating accounts ---------------------------------------------------------------------------------------


async def test_role_change_applies_to_existing_session(db: AsyncSession, admin_client: tuple) -> None:
    client, csrf = admin_client
    editor = await staff_user(db, "ed@example.org", ["editor"])
    async with api_client(db) as ed:
        await login(ed, "ed@example.org")
        assert (await ed.get(ME)).json()["user"]["permissions"] == ["events.edit", "media.manage", "places.edit"]
        response = await client.patch(
            f"{USERS}/{editor.id}", json={"roles": ["approver"]}, headers={"X-CSRF-Token": csrf}
        )
        assert response.status_code == 200
        assert (await ed.get(ME)).json()["user"]["permissions"] == [
            "businesses.review",
            "events.review",
            "places.review",
        ]
    log = (await db.scalars(select(AuditLog).where(AuditLog.action == "user.update"))).one()
    assert log.details == {"roles": {"from": ["editor"], "to": ["approver"]}}


async def test_deactivation_ends_sessions(db: AsyncSession, admin_client: tuple) -> None:
    client, csrf = admin_client
    editor = await staff_user(db, "ed@example.org", ["editor"])
    async with api_client(db) as ed:
        await login(ed, "ed@example.org")
        await client.patch(f"{USERS}/{editor.id}", json={"is_active": False}, headers={"X-CSRF-Token": csrf})
        assert (await ed.get(ME)).status_code == 401
        retry = await ed.post("/api/v1/admin/auth/login", json={"email": "ed@example.org", "password": STRONG_PASSWORD})
    assert retry.status_code == 401
    sessions = (await db.scalars(select(StaffSession).where(StaffSession.user_id == editor.id))).all()
    assert all(s.revoked_at is not None for s in sessions)


@pytest.mark.parametrize("payload", [{"is_active": False}, {"roles": ["editor"]}])
async def test_admin_cannot_lock_themselves_out(db: AsyncSession, admin_client: tuple, payload: dict) -> None:
    client, csrf = admin_client
    me = (await client.get(ME)).json()["user"]
    response = await client.patch(f"{USERS}/{me['id']}", json=payload, headers={"X-CSRF-Token": csrf})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "self_lockout"


async def test_last_active_admin_is_protected(db: AsyncSession) -> None:
    """Defence in depth at the service level (via the API the actor is always an admin themselves)."""
    only_admin = await staff_user(db, "only-admin@example.org", ["admin"])
    actor = await staff_user(db, "actor@example.org", ["editor"])
    service = UserAdminService(db, Settings(environment="test", bcrypt_rounds=4), actor)
    with pytest.raises(BusinessRuleError) as excinfo:
        await service.update(only_admin.id, UserUpdateIn(is_active=False))
    assert excinfo.value.code == "last_admin"
    await db.rollback()


async def test_unknown_user_404(db: AsyncSession, admin_client: tuple) -> None:
    client, csrf = admin_client
    response = await client.patch(
        f"{USERS}/00000000-0000-0000-0000-000000000000", json={"full_name": "Nobody"}, headers={"X-CSRF-Token": csrf}
    )
    assert response.status_code == 404


# --- password reset ------------------------------------------------------------------------------------------


async def test_password_reset(db: AsyncSession, admin_client: tuple) -> None:
    client, csrf = admin_client
    editor = await staff_user(db, "ed@example.org", ["editor"])
    async with api_client(db) as ed:
        await login(ed, "ed@example.org")
        response = await client.post(
            f"{USERS}/{editor.id}/password-reset", json={"temporary_password": TEMP}, headers={"X-CSRF-Token": csrf}
        )
        assert response.status_code == 204
        assert (await ed.get(ME)).status_code == 401
        ed.cookies.clear()
        await login(ed, "ed@example.org", TEMP)
        assert (await ed.get(ME)).json()["user"]["must_change_password"] is True


async def test_cannot_reset_own_password_via_admin_route(db: AsyncSession, admin_client: tuple) -> None:
    client, csrf = admin_client
    me = (await client.get(ME)).json()["user"]
    response = await client.post(
        f"{USERS}/{me['id']}/password-reset", json={"temporary_password": TEMP}, headers={"X-CSRF-Token": csrf}
    )
    assert response.json()["error"]["code"] == "use_change_password"


# --- audit log -----------------------------------------------------------------------------------------------


async def test_audit_log_listing_and_filters(db: AsyncSession, admin_client: tuple) -> None:
    client, csrf = admin_client
    await client.post(
        USERS,
        json={"email": "a1@example.org", "full_name": "A One", "roles": ["editor"], "temporary_password": TEMP},
        headers={"X-CSRF-Token": csrf},
    )
    everything = (await client.get(AUDIT)).json()
    creates = (await client.get(AUDIT, params={"action": "user.create"})).json()

    assert [i["action"] for i in everything["items"]][:2] == ["user.create", "auth.login"]  # newest first
    assert creates["total"] == 1
    assert creates["items"][0]["user_email"] == "admin@example.org"
    assert TEMP not in json.dumps(everything) and STRONG_PASSWORD not in json.dumps(everything)


# --- bootstrap script ----------------------------------------------------------------------------------------


async def test_create_admin_script(db: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    @asynccontextmanager
    async def _session() -> AsyncIterator[AsyncSession]:
        yield db

    monkeypatch.setattr(bootstrap, "get_sessionmaker", lambda: _session)
    monkeypatch.setattr(bootstrap, "get_settings", lambda: Settings(environment="test", bcrypt_rounds=4))

    assert await bootstrap.create_admin("First.Admin@example.org", "First Admin", TEMP) == "created"
    user = await db.scalar(select(User).where(User.email == "first.admin@example.org"))
    assert user is not None
    assert user.role_codes == {"admin"}
    assert user.must_change_password is True

    # Running it again recovers the account (e.g. forgotten password) instead of failing.
    assert await bootstrap.create_admin("first.admin@example.org", "First Admin", "Recovered-pass-2026") == "updated"
    actions = (await db.scalars(select(AuditLog.action).where(AuditLog.entity_id == user.id))).all()
    assert set(actions) == {"user.bootstrap_admin_created", "user.bootstrap_admin_updated"}


def test_create_admin_rejects_weak_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(bootstrap.ENV_PASSWORD, "weak")
    with pytest.raises(SystemExit, match="Password rejected"):
        bootstrap.read_password("admin@example.org")
