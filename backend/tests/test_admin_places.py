"""Place administration: editing rules, four-eyes workflow, publish checklist, opening hours, public effect."""

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from types import SimpleNamespace
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, Category, Place
from tests.api_helpers import api_client, category, login, staff_user

PLACES = "/api/v1/admin/places"


class Staff:
    """A signed-in API client plus its CSRF token."""

    def __init__(self, client: AsyncClient, csrf: str) -> None:
        self.client, self.csrf = client, csrf

    async def get(self, url: str, **kw: Any) -> Any:
        return await self.client.get(url, **kw)

    async def post(self, url: str, json: Any = None) -> Any:
        return await self.client.post(url, json=json, headers={"X-CSRF-Token": self.csrf})

    async def put(self, url: str, json: Any) -> Any:
        return await self.client.put(url, json=json, headers={"X-CSRF-Token": self.csrf})


@asynccontextmanager
async def team(db: AsyncSession, tmp_path: Any) -> AsyncIterator[dict[str, Any]]:
    """Editor, two approvers, someone with both roles, an admin, and an anonymous visitor."""
    roles = {
        "editor": ["editor"],
        "approver": ["approver"],
        "approver2": ["approver"],
        "both": ["editor", "approver"],
        "admin": ["admin"],
    }
    for name, codes in roles.items():
        await staff_user(db, f"{name}@example.org", codes)
    created = await category(db, "heritage", "Trashëgimi", "Heritage")
    # A plain value, not the ORM object: a failed request rolls back the session and expires ORM objects.
    out: dict[str, Any] = {"category": SimpleNamespace(id=created.id)}
    async with AsyncExitStack() as stack:
        for name in roles:
            client = await stack.enter_async_context(api_client(db, media_dir=str(tmp_path)))
            out[name] = Staff(client, await login(client, f"{name}@example.org"))
        out["public"] = await stack.enter_async_context(api_client(db, media_dir=str(tmp_path)))
        yield out


def payload(category_id: Any, **overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "category_id": str(category_id),
        "latitude": "42.380300",
        "longitude": "20.430800",
        "visit_duration_minutes": 45,
        "verification_source": "Municipal tourism office, checked 2026-11",
        "translations": {
            "sq": {"name": "Kulla e Provës", "short_description": "Kullë prove", "description": "Përshkrim i plotë."},
            "en": {"name": "Test Tower", "short_description": "A test tower", "description": "Full description."},
        },
    }
    data.update(overrides)
    return data


HOURS = {"mode": "regular", "weekly": [{"weekday": 0, "opens_at": "09:00", "closes_at": "17:00"}]}


async def ready_place(t: dict[str, Any]) -> str:
    """Creates a complete draft as the editor; returns its id."""
    created = await t["editor"].post(PLACES, payload(t["category"].id))
    assert created.status_code == 201, created.text
    place_id = created.json()["id"]
    assert (await t["editor"].put(f"{PLACES}/{place_id}/hours", HOURS)).status_code == 200
    return str(place_id)


async def published_place(t: dict[str, Any]) -> str:
    place_id = await ready_place(t)
    assert (await t["editor"].post(f"{PLACES}/{place_id}/submit")).status_code == 200
    assert (await t["approver"].post(f"{PLACES}/{place_id}/approve")).status_code == 200
    return place_id


def codes(issues: list[dict[str, Any]], severity: str = "blocking") -> set[str]:
    return {f"{i['code']}:{i['locale']}" if i["locale"] else i["code"] for i in issues if i["severity"] == severity}


# --- creating --------------------------------------------------------------------------------------------------


async def test_editor_creates_draft_with_generated_slug(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        body = {
            **payload(t["category"].id),
            "translations": {"sq": {"name": "Çarshia e Vjetër Ëë", "short_description": "x"}},
        }
        response = await t["editor"].post(PLACES, body)
    assert response.status_code == 201
    place = response.json()
    assert place["slug"] == "carshia-e-vjeter-ee"
    assert place["status"] == "draft"
    assert place["editable"] is True
    assert place["allowed_actions"] == ["submit"]
    assert codes(place["issues"]) == {"missing_translation:en", "missing_description:sq", "opening_hours_unknown"}
    log = (await db.scalars(select(AuditLog).where(AuditLog.action == "place.create"))).one()
    assert log.details == {"locales": ["sq"]}


async def test_generated_slugs_are_unique(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        first = (await t["editor"].post(PLACES, payload(t["category"].id))).json()
        second = (await t["editor"].post(PLACES, payload(t["category"].id))).json()
    assert (first["slug"], second["slug"]) == ("kulla-e-proves", "kulla-e-proves-2")


async def test_explicit_duplicate_slug_conflicts(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        await t["editor"].post(PLACES, payload(t["category"].id, slug="same"))
        response = await t["editor"].post(PLACES, payload(t["category"].id, slug="same"))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "slug_taken"


@pytest.mark.parametrize("who", ["approver", "admin"])
async def test_only_editors_create(db: AsyncSession, tmp_path: Any, who: str) -> None:
    async with team(db, tmp_path) as t:
        response = await t[who].post(PLACES, payload(t["category"].id))
    assert response.status_code == 403


@pytest.mark.parametrize(
    "override",
    [
        {"latitude": "95"},
        {"visit_duration_minutes": 0},
        {"website": "javascript:alert(1)"},
        {"is_free": True, "admission_fee": "2.00"},
        {"translations": {}},
        {"translations": {"de": {"name": "X", "short_description": "Y"}}},
    ],
)
async def test_create_validation(db: AsyncSession, tmp_path: Any, override: dict[str, Any]) -> None:
    async with team(db, tmp_path) as t:
        response = await t["editor"].post(PLACES, payload(t["category"].id, **override))
    assert response.status_code == 422


async def test_unknown_category_rejected(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        response = await t["editor"].post(PLACES, payload("00000000-0000-0000-0000-000000000000"))
    assert response.json()["error"]["code"] == "unknown_category"


async def test_coordinates_outside_gjakova_are_a_warning(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        place = (await t["editor"].post(PLACES, payload(t["category"].id, latitude="20.43", longitude="42.38"))).json()
    assert "outside_gjakova" in codes(place["issues"], "warning")


# --- workflow --------------------------------------------------------------------------------------------------


async def test_full_workflow_publishes_and_public_sees_it(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        slug = (await t["editor"].get(f"{PLACES}/{place_id}")).json()["slug"]
        assert (await t["public"].get(f"/api/v1/public/places/{slug}")).status_code == 404

        submitted = (await t["editor"].post(f"{PLACES}/{place_id}/submit")).json()
        assert submitted["status"] == "in_review"
        assert submitted["editable"] is False

        approved = (await t["approver"].post(f"{PLACES}/{place_id}/approve")).json()
        assert approved["status"] == "published"
        assert approved["approved_by"]["full_name"] == "Approver"
        assert approved["submitted_by"]["full_name"] == "Editor"
        assert approved["verified_at"] is not None
        assert approved["slug_locked"] is True

        public = await t["public"].get(f"/api/v1/public/places/{slug}", params={"lang": "en"})
    assert public.status_code == 200
    assert public.json()["name"] == "Test Tower"
    actions = (await db.scalars(select(AuditLog.action).where(AuditLog.entity_id.is_not(None)))).all()
    assert {"place.create", "place.hours", "place.submit", "place.approve"} <= set(actions)


async def test_submit_blocked_by_checklist(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        place_id = (await t["editor"].post(PLACES, payload(t["category"].id, verification_source=None))).json()["id"]
        response = await t["editor"].post(f"{PLACES}/{place_id}/submit")
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "publish_requirements"
    assert {d["code"] for d in error["details"]} == {"missing_verification_source", "opening_hours_unknown"}


async def test_nobody_approves_their_own_submission(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        created = await t["both"].post(PLACES, payload(t["category"].id))
        place_id = created.json()["id"]
        await t["both"].put(f"{PLACES}/{place_id}/hours", HOURS)
        submitted = (await t["both"].post(f"{PLACES}/{place_id}/submit")).json()
        assert "approve" not in submitted["allowed_actions"]
        own = await t["both"].post(f"{PLACES}/{place_id}/approve")
        other = await t["approver"].post(f"{PLACES}/{place_id}/approve")
    assert own.status_code == 422
    assert own.json()["error"]["code"] == "own_submission"
    assert other.status_code == 200


async def test_reject_requires_note_and_returns_to_editor(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        await t["editor"].post(f"{PLACES}/{place_id}/submit")
        assert (await t["approver"].post(f"{PLACES}/{place_id}/reject", {"note": " "})).json()["error"]["code"] == (
            "note_required"
        )
        rejected = (
            await t["approver"].post(f"{PLACES}/{place_id}/reject", {"note": "Check the opening hours."})
        ).json()
        editor_view = (await t["editor"].get(f"{PLACES}/{place_id}")).json()
    assert rejected["status"] == "draft"
    assert editor_view["review_note"] == "Check the opening hours."
    assert editor_view["editable"] is True


async def test_in_review_is_locked(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        await t["editor"].post(f"{PLACES}/{place_id}/submit")
        for who in ("editor", "approver"):
            response = await t[who].put(f"{PLACES}/{place_id}", payload(t["category"].id))
            assert response.status_code == 403
            assert response.json()["error"]["code"] == "locked_in_review"


@pytest.mark.parametrize(
    ("action", "who"),
    [("approve", "approver"), ("unpublish", "approver"), ("restore", "approver"), ("submit", "approver")],
)
async def test_invalid_or_unauthorised_transitions_on_draft(
    db: AsyncSession, tmp_path: Any, action: str, who: str
) -> None:
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        response = await t[who].post(f"{PLACES}/{place_id}/{action}")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_transition"


async def test_unknown_action_is_a_validation_error(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        assert (await t["approver"].post(f"{PLACES}/{place_id}/delete")).status_code == 422


# --- published places ----------------------------------------------------------------------------------------


async def test_published_place_editable_by_approver_only(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        place_id = await published_place(t)
        by_editor = await t["editor"].put(f"{PLACES}/{place_id}/hours", HOURS)
        new_hours = {"mode": "regular", "weekly": [{"weekday": 0, "opens_at": "10:00", "closes_at": "16:00"}]}
        by_approver = await t["approver"].put(f"{PLACES}/{place_id}/hours", new_hours)
        slug = by_approver.json()["slug"]
        public = (await t["public"].get(f"/api/v1/public/places/{slug}")).json()
    assert by_editor.status_code == 403
    assert by_editor.json()["error"]["code"] == "published_requires_approver"
    assert by_approver.status_code == 200
    assert public["opening_hours"]["weekly"][0]["opens_at"] == "10:00:00"  # live immediately
    assert (await db.scalars(select(AuditLog).where(AuditLog.action == "place.hours_published"))).one()


async def test_published_place_cannot_become_incomplete(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        place_id = await published_place(t)
        body = payload(t["category"].id)
        body["translations"]["en"] = None  # remove English
        response = await t["approver"].put(f"{PLACES}/{place_id}", body)
        after = (await t["approver"].get(f"{PLACES}/{place_id}")).json()
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "publish_requirements"
    assert set(after["translations"]) == {"sq", "en"}  # nothing changed


async def test_published_edit_is_audited_by_field(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        place_id = await published_place(t)
        body = payload(t["category"].id, phone="+383 390 000 000")
        body["translations"]["en"]["short_description"] = "Updated"
        assert (await t["approver"].put(f"{PLACES}/{place_id}", body)).status_code == 200
    log = (await db.scalars(select(AuditLog).where(AuditLog.action == "place.update_published"))).one()
    assert log.details == {"fields": ["phone", "translation.en.short_description"]}


async def test_slug_locked_after_first_publication(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        place_id = await published_place(t)
        await t["approver"].post(f"{PLACES}/{place_id}/unpublish")
        response = await t["editor"].put(f"{PLACES}/{place_id}", payload(t["category"].id, slug="new-address"))
    assert response.json()["error"]["code"] == "slug_locked"


async def test_unpublish_archive_restore(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        place_id = await published_place(t)
        slug = (await t["approver"].get(f"{PLACES}/{place_id}")).json()["slug"]
        assert (await t["approver"].post(f"{PLACES}/{place_id}/unpublish")).json()["status"] == "draft"
        assert (await t["public"].get(f"/api/v1/public/places/{slug}")).status_code == 404
        assert (await t["approver"].post(f"{PLACES}/{place_id}/archive")).json()["status"] == "archived"
        locked = await t["editor"].put(f"{PLACES}/{place_id}/hours", HOURS)
        assert locked.json()["error"]["code"] == "locked_archived"
        assert (await t["approver"].post(f"{PLACES}/{place_id}/restore")).json()["status"] == "draft"


# --- opening hours ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "hours",
    [
        {"mode": "regular", "weekly": []},
        {"mode": "always_open", "weekly": [{"weekday": 0, "opens_at": "09:00", "closes_at": "10:00"}]},
        {
            "mode": "regular",
            "weekly": [
                {"weekday": 1, "opens_at": "09:00", "closes_at": "13:00"},
                {"weekday": 1, "opens_at": "12:00", "closes_at": "18:00"},
            ],
        },
        {"mode": "regular", "weekly": [{"weekday": 1, "opens_at": "18:00", "closes_at": "09:00"}]},
        {"mode": "always_open", "exceptions": [{"date": "2026-12-25"}, {"date": "2026-12-25"}]},
        {"mode": "always_open", "exceptions": [{"date": "2026-12-24", "is_closed": False, "opens_at": "10:00"}]},
    ],
    ids=["regular-empty", "slots-without-regular", "overlap", "reversed", "duplicate-date", "half-open-exception"],
)
async def test_hours_validation(db: AsyncSession, tmp_path: Any, hours: dict[str, Any]) -> None:
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        response = await t["editor"].put(f"{PLACES}/{place_id}/hours", hours)
    assert response.status_code == 422


async def test_hours_replace_with_split_slots_and_exceptions(db: AsyncSession, tmp_path: Any) -> None:
    hours = {
        "mode": "regular",
        "weekly": [
            {"weekday": 2, "opens_at": "14:00", "closes_at": "18:00"},
            {"weekday": 2, "opens_at": "09:00", "closes_at": "12:00"},
        ],
        "exceptions": [{"date": "2026-12-25", "note": "Christmas"}],
    }
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        body = (await t["editor"].put(f"{PLACES}/{place_id}/hours", hours)).json()
    assert [s["opens_at"] for s in body["opening_hours"]["weekly"]] == ["09:00:00", "14:00:00"]
    assert body["opening_hours"]["exceptions"][0]["is_closed"] is True


# --- listing ---------------------------------------------------------------------------------------------------


async def test_admin_list_filters(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        await published_place(t)
        await t["editor"].post(PLACES, payload(t["category"].id, slug="draft-one"))
        everything = (await t["editor"].get(PLACES)).json()
        published = (await t["editor"].get(PLACES, params={"status": "published"})).json()
        search = (await t["approver"].get(PLACES, params={"q": "draft-one"})).json()
        forbidden = await t["admin"].get(PLACES)
    assert everything["total"] == 2
    assert [p["status"] for p in published["items"]] == ["published"]
    assert [p["slug"] for p in search["items"]] == ["draft-one"]
    assert published["items"][0]["name"] == "Kulla e Provës"
    assert forbidden.status_code == 403


async def test_categories_for_form(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        body = (await t["editor"].get("/api/v1/admin/categories")).json()
    assert {"slug": "heritage", "name_sq": "Trashëgimi", "name_en": "Heritage"}.items() <= body[0].items()
    assert await db.scalar(select(Category.id).where(Category.slug == "heritage")) is not None
    assert await db.scalar(select(Place.id)) is None
