"""Municipal event workflow, visibility, assets and time semantics."""

from datetime import timedelta
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.events import EventWrite
from app.services.auth_service import utcnow
from tests.api_helpers import api_client, login, staff_user


def event_data() -> dict:
    start = utcnow() + timedelta(days=1)
    return {
        "category": "workshop",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=2)).isoformat(),
        "venue": "Old bazaar",
        "latitude": 42.38,
        "longitude": 20.43,
        "organizer": "Synthetic workshop team",
        "verification_source": "Internal synthetic source",
        "free": True,
        "translations": {
            "sq": {"title": "Punetori", "summary": "Prove", "description": "Detaje"},
            "en": {"title": "Workshop", "summary": "Synthetic sample", "description": "Details"},
        },
    }


def test_explicit_time_offsets_and_attendance_are_validated() -> None:
    data = event_data()
    with pytest.raises(ValidationError):
        EventWrite.model_validate({**data, "start_at": "2026-03-29T02:30:00"})
    with pytest.raises(ValidationError):
        EventWrite.model_validate({**data, "start_at": "2026-03-29T02:30:00+01:00"})
    with pytest.raises(ValidationError):
        EventWrite.model_validate({**data, "attendance": "flexible"})
    assert EventWrite.model_validate({**data, "attendance": "flexible", "visit_minutes": 30}).visit_minutes == 30


async def test_event_review_publication_and_cancellation(db: AsyncSession, tmp_path: Path) -> None:
    await staff_user(db, "event-editor@example.org", ["editor", "approver"])
    await staff_user(db, "event-reviewer@example.org", ["approver"])
    await db.commit()
    admin = "/api/v1/admin/events"
    public = "/api/v1/public/events"
    async with api_client(db, private_media_dir=str(tmp_path)) as client:
        assert (await client.get(admin)).status_code == 401
        csrf = await login(client, "event-editor@example.org")

        async def step(url, action, revision, **extra):
            return await client.post(
                url + "/actions/" + action, json={"revision": revision, **extra}, headers={"X-CSRF-Token": csrf}
            )

        data = event_data()
        assert (await client.post(admin, json=data)).json()["error"]["code"] == "csrf_failed"
        reply = await client.post(admin, json=data, headers={"X-CSRF-Token": csrf})
        assert reply.status_code == 201, reply.text
        item = reply.json()
        url = admin + "/" + item["id"]
        assert (await client.get(admin, params={"q": "Punetori", "status": "draft", "category": "workshop"})).json()[0][
            "id"
        ] == item["id"]
        assert (await client.get(admin, params={"q": "%"})).json() == []
        asset = BytesIO()
        Image.new("RGB", (400, 400)).save(asset, format="PNG")
        upload = await client.post(
            url + "/assets",
            params={"revision": item["revision"], "credit": "Fixture", "rights_confirmed": True},
            content=asset.getvalue(),
            headers={"X-CSRF-Token": csrf},
        )
        assert upload.status_code == 201, upload.text
        asset_id = upload.json()["images"][0]["id"]
        assert (await client.get(public + "/assets/" + asset_id)).status_code == 404
        submitted = await step(url, "submit", upload.json()["revision"])
        assert submitted.status_code == 200, submitted.text
        revision = submitted.json()["revision"]
        assert (
            await client.put(url, json={**data, "revision": revision}, headers={"X-CSRF-Token": csrf})
        ).status_code == 409
        assert (await step(url, "begin-review", revision)).status_code == 403
        csrf = await login(client, "event-reviewer@example.org")
        assert (await client.post(admin, json=data, headers={"X-CSRF-Token": csrf})).status_code == 403
        in_review = await step(url, "begin-review", revision)
        assert in_review.status_code == 200, in_review.text
        revision = in_review.json()["revision"]
        assert (await step(url, "reject", revision)).status_code == 422
        assert (await step(url, "approve", revision - 1)).status_code == 409
        assert not (await client.get(public)).json()
        approved = await step(url, "approve", revision)
        assert approved.status_code == 200, approved.text
        revision = approved.json()["revision"]
        details = await client.get(public + "/" + item["slug"], params={"lang": "sq"})
        assert details.json()["title"] == "Punetori"
        assert "Internal synthetic source" not in details.text
        assert (await client.get(public + "/assets/" + asset_id)).headers["cache-control"] == "no-store"
        assert (await client.get(public + "/map", params={"category": "workshop", "lang": "en"})).json()[0][
            "title"
        ] == "Workshop"
        assert not (await client.get(public, params={"from": "2099-01-01"})).json()
        csrf = await login(client, "event-editor@example.org")
        revised = await step(url, "revise", revision)
        assert revised.status_code == 200, revised.text
        revision = revised.json()["revision"]
        assert (await client.get(public + "/" + item["slug"], params={"lang": "en"})).status_code == 200
        csrf = await login(client, "event-reviewer@example.org")
        cancelled = await step(url, "cancel", revision, note="Venue closed")
        assert cancelled.status_code == 200, cancelled.text
        assert cancelled.json()["history"][0]["note"] == "Venue closed"
        assert (await client.get(public + "/" + item["slug"])).status_code == 404
        assert (await client.get(public + "/assets/" + asset_id)).status_code == 404


async def test_events_ongoing_past_return_reject_and_unpublish(db: AsyncSession) -> None:
    await staff_user(db, "event-editor@example.org", ["editor"])
    await staff_user(db, "event-reviewer@example.org", ["approver"])
    await db.commit()
    admin = "/api/v1/admin/events"
    public = "/api/v1/public/events"
    editor = "event-editor@example.org"
    reviewer = "event-reviewer@example.org"
    async with api_client(db) as client:

        async def create(data: dict) -> dict:
            csrf = await login(client, editor)
            response = await client.post(admin, json=data, headers={"X-CSRF-Token": csrf})
            assert response.status_code == 201, response.text
            return response.json()

        async def action(item: dict, action: str, account: str, note: str | None = None) -> dict:
            csrf = await login(client, account)
            response = await client.post(
                f"{admin}/{item['id']}/actions/{action}",
                json={"revision": item["revision"], "note": note},
                headers={"X-CSRF-Token": csrf},
            )
            assert response.status_code == 200, response.text
            return response.json()

        async def submit_for_review(item: dict) -> dict:
            return await action(await action(item, "submit", editor), "begin-review", reviewer)

        now = utcnow()
        data = event_data()
        ongoing = await create(
            {
                **data,
                "start_at": (now - timedelta(hours=1)).isoformat(),
                "end_at": (now + timedelta(hours=1)).isoformat(),
            }
        )
        returned = await action(await submit_for_review(ongoing), "return", reviewer, "Check the schedule.")
        revised = await action(returned, "revise", editor)
        approved = await action(await submit_for_review(revised), "approve", reviewer)
        assert approved["published_version"] == 2
        revision = await action(approved, "revise", editor)
        revision = await action(await submit_for_review(revision), "reject", reviewer, "Keep approved details.")
        assert revision["published_version"] == 2

        past = await create(
            {
                **data,
                "parent_event_id": ongoing["id"],
                "start_at": (now - timedelta(hours=3)).isoformat(),
                "end_at": (now - timedelta(hours=2)).isoformat(),
            }
        )
        await action(await submit_for_review(past), "approve", reviewer)
        past_url = f"{public}/{past['slug']}"
        assert (await client.get(past_url)).json()["parent_slug"] == ongoing["slug"]
        assert [row["slug"] for row in (await client.get(public)).json()] == [ongoing["slug"]]
        await action(revision, "unpublish", reviewer, "No longer listed.")
        assert (await client.get(public + "/map")).json() == []
        assert (await client.get(past_url)).json()["parent_slug"] is None
