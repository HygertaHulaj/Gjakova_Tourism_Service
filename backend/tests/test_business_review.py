"""Municipal review API, public withdrawal and independent PostgreSQL transaction coverage."""

import asyncio
import uuid
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import asyncpg
import pytest
from alembic import command
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.auth import StaffPrincipal
from app.core.config import Settings
from app.core.errors import ConflictError
from app.core.permissions import permissions_for
from app.models import (
    AuditLog,
    Business,
    BusinessAsset,
    BusinessReviewConflict,
    BusinessReviewDecision,
    BusinessSubmission,
    BusinessSubmissionVersion,
    BusinessVersionContributor,
    Place,
    QRCode,
    User,
)
from app.schemas.business_review import ReviewWrite
from app.schemas.owner_business import BusinessDraft
from app.services.auth_service import AuthService, utcnow
from app.services.business_review import BusinessReviewService
from app.services.owner_business import asset_prefix
from app.services.storage import get_private_storage
from tests.api_helpers import STRONG_PASSWORD, api_client, category, login, place, staff_user
from tests.conftest import TEST_DATABASE_URL, alembic_config

QUEUE = "/api/v1/admin/business-requests"
LISTINGS = "/api/v1/admin/businesses"
PUBLIC = "/api/v1/public"


def settings(root: Path) -> Settings:
    return Settings(environment="test", bcrypt_rounds=4, private_media_dir=str(root))


async def seed(
    db: AsyncSession, config: Settings, suffix: str = "review"
) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID, str, uuid.UUID]:
    cat = await category(db, f"crafts-{suffix}", "Zanate", "Crafts")
    owner = User(
        email=f"{suffix}@example.org",
        full_name="Private Owner",
        account_kind="owner",
        email_verified_at=utcnow(),
        password_hash="unused",
    )
    db.add(owner)
    await db.flush()
    business = Business(owner_id=owner.id)
    db.add(business)
    await db.flush()
    asset = BusinessAsset(id=uuid.uuid4(), business_id=business.id, width=400, height=400)
    db.add(asset)
    for variant in ("sm", "md", "lg"):
        get_private_storage(config).save(f"{asset_prefix(business.id, asset.id)}/{variant}.webp", b"synthetic webp")
    data = BusinessDraft.model_validate(
        {
            "name": f"Punëtori {suffix}",
            "category_id": cat.id,
            "sq": {"short_description": "Zanate", "description": "Punëtori", "services": "Punime artizanale"},
            "en": {"short_description": "Crafts", "description": "Workshop", "services": "Handmade crafts"},
            "latitude": 42.38,
            "longitude": 20.43,
            "address": "Main square",
            "phone": "555-0100",
            "public_email": "public@example.org",
            "website": "https://craft.example",
            "hours": {"mode": "always_open"},
            "registration_identifier": "private-id",
            "owner_declaration": True,
            "photos": [{"id": asset.id, "rights_confirmed": True, "credit": "Test photographer"}],
            "primary_photo_id": asset.id,
        }
    )
    draft = data.model_dump(mode="json")
    request = BusinessSubmission(
        business_id=business.id, category_id=cat.id, status="submitted", revision=2, submitted_at=utcnow(), draft=draft
    )
    db.add(request)
    await db.flush()
    version = BusinessSubmissionVersion(
        submission_id=request.id, revision=2, payload=draft, owner_contact={"email": owner.email}
    )
    db.add(version)
    await db.flush()
    return business.id, request.id, asset.id, owner.email, version.id


async def action(client: AsyncClient, url: str, name: str, revision: int, csrf: str, **extra):
    return await client.post(
        f"{url}/actions/{name}",
        headers={"X-CSRF-Token": csrf},
        json={
            "revision": revision,
            "conflict_attested": True,
            **extra,
        },
    )


async def test_municipal_lifecycle_and_immediate_withdrawal(db: AsyncSession, tmp_path: Path) -> None:
    bid, rid, asset, owner_email, _ = await seed(db, settings(tmp_path))
    reviewer = await staff_user(db, "reviewer@example.org", ["approver"])
    reviewer_id = reviewer.id
    await staff_user(db, "editor@example.org", ["editor"])
    other = await category(db, "duplicate-review", "Tjetër", "Other")
    await place(
        db, other, "near-existing-place", sq="Punëtori review", en="Nearby workshop", website="https://craft.example"
    )
    await db.commit()
    url = f"{QUEUE}/{rid}"
    listing = f"{LISTINGS}/{bid}"
    async with api_client(db, private_media_dir=str(tmp_path)) as client:
        assert (await client.get(QUEUE)).status_code == 401
        editor_csrf = await login(client, "editor@example.org")
        assert (await client.get(QUEUE)).status_code == 403
        assert (await action(client, url, "approve", 2, editor_csrf)).status_code == 403
        csrf = await login(client, "reviewer@example.org")
        pending = await client.get(QUEUE, params={"status": "pending", "q": "punetori"})
        assert pending.status_code == 200, pending.text
        assert pending.json()["items"][0]["id"] == str(rid)
        assert (await client.get(QUEUE + "/counts")).json()["pending"] == 1
        detail = (await client.get(url)).json()
        assert detail["owner_contact"]["email"] == owner_email
        assert {"name", "website", "nearby"} <= set(detail["duplicates"][0]["signals"])
        assert (await client.get(f"{url}/assets/{asset}")).headers["cache-control"] == "no-store"
        assert (await client.get(f"{PUBLIC}/business-assets/{asset}")).status_code == 404
        began = await action(client, url, "begin-review", 2, csrf)
        assert began.status_code == 200, began.text
        assert began.json()["status"] == "under_review"
        assert (await action(client, url, "begin-review", 2, csrf)).status_code == 409
        assert (await action(client, url, "return", 3, csrf)).status_code == 422
        assert (await action(client, url, "reject", 3, csrf)).status_code == 422
        assert (await action(client, url, "approve", 3, csrf)).status_code == 422
        approved = await action(
            client, url, "approve", 3, csrf, verification_reference="Private reference", visit_duration_minutes=20
        )
        assert approved.status_code == 200, approved.text
        slug = approved.json()["listing"]["slug"]
        published = await client.get(f"{PUBLIC}/places/{slug}", params={"lang": "en"})
        assert published.status_code == 200, published.text
        assert published.json()["description"] == "Workshop"
        assert published.headers["cache-control"] == "no-store"
        assert "Private reference" not in published.text and owner_email not in published.text
        image_url = published.json()["images"][0]["urls"]["md"]
        assert (await client.get(image_url)).status_code == 200
        place_id = await db.scalar(select(Place.id).where(Place.slug == slug))
        db.add(QRCode(code="bxz234", place_id=place_id))
        await db.commit()
        assert (await client.get(f"{PUBLIC}/qr/bxz234")).json()["status"] == "active"
        assert (
            await client.post(f"/api/v1/admin/places/{place_id}/unpublish", headers={"X-CSRF-Token": csrf})
        ).status_code == 403

        original = await db.get(Business, bid)
        first = await db.get(BusinessSubmission, rid)
        assert original and first
        next_payload = {**first.draft, "name": "Proposed change"}
        change = BusinessSubmission(
            business_id=bid,
            category_id=first.category_id,
            status="submitted",
            revision=2,
            draft=next_payload,
            base_version_id=original.approved_version_id,
            submitted_at=utcnow(),
        )
        db.add(change)
        await db.flush()
        new_id = change.id
        db.add(
            BusinessSubmissionVersion(
                submission_id=new_id, revision=2, payload=next_payload, owner_contact={"email": owner_email}
            )
        )
        await db.commit()
        other_url = f"{QUEUE}/{new_id}"
        assert (await action(client, other_url, "begin-review", 2, csrf)).status_code == 200
        rejected = await action(client, other_url, "reject", 3, csrf, note="Please supply accurate details")
        assert rejected.status_code == 200, rejected.text
        assert rejected.json()["changed_fields"] == ["name"]
        assert (await client.get(f"{PUBLIC}/places/{slug}")).json()["name"] == "Punëtori review"
        assert (await client.get(PUBLIC + "/places", params={"q": "Proposed change"})).json()["total"] == 0

        suspended = await action(client, listing, "suspend", 2, csrf, note="Temporarily closed")
        assert suspended.status_code == 200, suspended.text
        assert (await client.get(f"{PUBLIC}/places/{slug}")).status_code == 404
        assert (await client.get(image_url)).status_code == 404
        assert all(row["slug"] != slug for row in (await client.get(PUBLIC + "/map")).json())
        assert (await client.get(f"{PUBLIC}/qr/bxz234")).json()["status"] == "unavailable"
        plan = await client.post(PUBLIC + "/plan", json={"minutes": 60, "start": {"type": "place", "slug": slug}})
        assert plan.status_code == 404, plan.text
        restored = await action(client, listing, "restore", 3, csrf, note="Reopened")
        assert restored.status_code == 200, restored.text
        assert (await client.get(image_url)).status_code == 200
        assert (await action(client, listing, "unpublish", 4, csrf, note="Withdrawn")).status_code == 200
        assert (await client.get(image_url)).status_code == 404
        decisions = (await client.get(listing)).json()["decisions"]
        assert {row["action"] for row in decisions} == {
            "begin-review",
            "approve",
            "reject",
            "suspend",
            "restore",
            "unpublish",
        }
        assert all(row["reviewer_id"] == str(reviewer_id) for row in decisions)
        assert (
            await db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action.like("business.%"))) == 7
        )
        with pytest.raises(IntegrityError):
            async with db.begin_nested():
                await db.execute(update(BusinessReviewDecision).values(note="Altered"))


async def test_recorded_conflicts_and_owner_cannot_review(db: AsyncSession, tmp_path: Path) -> None:
    from app.schemas.owner_auth import OwnerRegistrationIn
    from app.services.owner_auth import OwnerAuthService

    _, rid, _, email, version = await seed(db, settings(tmp_path), "conflict")
    staff = await staff_user(db, "conflicted@example.org", ["approver"])
    staff_id = staff.id
    independent = await staff_user(db, "independent@example.org", ["approver"])
    independent_id = independent.id
    owner_id = await db.scalar(select(User.id).where(User.email == email))
    db.add(BusinessReviewConflict(owner_id=owner_id, staff_id=staff_id))
    db.add(BusinessVersionContributor(version_id=version, staff_id=independent_id))
    await OwnerAuthService(db, settings(tmp_path)).register(
        OwnerRegistrationIn(email="another-owner@example.org", full_name="Example Owner", password=STRONG_PASSWORD)
    )
    async with api_client(db, private_media_dir=str(tmp_path)) as client:
        for email in ("conflicted@example.org", "independent@example.org"):
            csrf = await login(client, email)
            blocked = await action(client, f"{QUEUE}/{rid}", "begin-review", 2, csrf)
            assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "review_conflict"
    async with api_client(db, private_media_dir=str(tmp_path)) as client:
        signed = await client.post(
            "/api/v1/owner/auth/login", json={"email": "another-owner@example.org", "password": STRONG_PASSWORD}
        )
        assert signed.status_code == 200
        blocked = await action(client, f"{QUEUE}/{rid}", "approve", 2, signed.json()["csrf_token"])
        assert blocked.status_code == 401


async def test_independent_transactions_cannot_approve_twice(database: None, tmp_path: Path) -> None:
    config = settings(tmp_path)
    url = urlparse(TEST_DATABASE_URL)
    name = "stacknova_concurrency_" + uuid.uuid4().hex[:14]
    admin_dsn = urlunparse(url._replace(path="/postgres", scheme="postgresql"))
    test_dsn = urlunparse(url._replace(path="/" + name))
    connection = await asyncpg.connect(admin_dsn)
    try:
        await connection.execute(f'CREATE DATABASE "{name}"')
    finally:
        await connection.close()
    migration = alembic_config()
    migration.set_main_option("sqlalchemy.url", test_dsn.replace("%", "%%"))
    await asyncio.to_thread(command.upgrade, migration, "head")
    engine = create_async_engine(test_dsn)
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    try:
        async with factory() as db:
            bid, rid, _, _, _ = await seed(db, config, "concurrent")
            request = await db.get(BusinessSubmission, rid)
            assert request
            request.status, request.revision = "under_review", 3
            for email in ("one-reviewer@example.org", "two-reviewer@example.org"):
                await staff_user(db, email, ["approver"])
            await db.commit()

        async def approve(email: str) -> str:
            async with factory() as db:
                session = await AuthService(db, config).login(email, STRONG_PASSWORD, user_agent=None)
                staff = StaffPrincipal(
                    session.session.user, session.session, permissions_for(session.session.user.role_codes)
                )
                try:
                    await BusinessReviewService(db, config, staff).review(
                        rid,
                        "approve",
                        ReviewWrite(
                            revision=3,
                            conflict_attested=True,
                            verification_reference="Synthetic reference",
                            visit_duration_minutes=30,
                        ),
                    )
                    return "approved"
                except ConflictError:
                    await db.rollback()
                    return "stale"

        assert sorted(
            await asyncio.gather(approve("one-reviewer@example.org"), approve("two-reviewer@example.org"))
        ) == ["approved", "stale"]
        async with factory() as db:
            assert await db.scalar(select(func.count()).select_from(Place).where(Place.slug.endswith(bid.hex))) == 1
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(BusinessReviewDecision)
                    .where(BusinessReviewDecision.business_id == bid)
                )
                == 1
            )
    finally:
        await engine.dispose()
        connection = await asyncpg.connect(admin_dsn)
        try:
            await connection.execute(f'DROP DATABASE "{name}"')
        finally:
            await connection.close()


async def test_return_review_frozen_version_and_second_approval(db: AsyncSession, tmp_path: Path) -> None:
    bid, rid, _, email, _ = await seed(db, settings(tmp_path), "repeat")
    other_bid, other_rid, _, _, _ = await seed(db, settings(tmp_path), "candidate")
    assert other_bid != bid
    await staff_user(db, "updates@example.org", ["approver"])
    await db.commit()
    url = f"{QUEUE}/{rid}"
    async with api_client(db, private_media_dir=str(tmp_path)) as client:
        csrf = await login(client, "updates@example.org")
        before = (await client.get(url)).json()
        duplicate = next(row for row in before["duplicates"] if row["request_id"] == str(other_rid))
        assert "registration_identifier" in duplicate["signals"]
        assert "private-id" not in str(before["duplicates"])
        assert (await action(client, url, "begin-review", 2, csrf)).status_code == 200
        returned = await action(client, url, "return", 3, csrf, note="Please confirm the address")
        assert returned.status_code == 200
        assert returned.json()["status"] == "returned"
        proposal = await db.get(BusinessSubmission, rid)
        assert proposal and proposal.owner_feedback == "Please confirm the address"
        # Fixture for the independently tested owner resubmission endpoint.
        proposal.draft = {**proposal.draft, "address": "New square"}
        proposal.status = "submitted"
        proposal.revision = 5
        db.add(
            BusinessSubmissionVersion(
                submission_id=rid, revision=5, payload=proposal.draft, owner_contact={"email": email}
            )
        )
        await db.commit()
        assert (await action(client, url, "begin-review", 5, csrf)).status_code == 200
        approved = await action(
            client, url, "approve", 6, csrf, verification_reference="Source", visit_duration_minutes=20
        )
        assert approved.status_code == 200, approved.text
        listing = approved.json()["listing"]
        assert len(approved.json()["versions"]) == 2
        business = await db.get(Business, bid)
        assert business and business.approved_version_id
        original_place = business.place_id
        edited = {**proposal.draft, "name": "Renamed workshop", "latitude": 42.4}
        change = BusinessSubmission(
            business_id=bid,
            category_id=proposal.category_id,
            base_version_id=business.approved_version_id,
            status="submitted",
            revision=2,
            draft=edited,
            submitted_at=utcnow(),
        )
        db.add(change)
        await db.flush()
        new_id = change.id
        db.add(
            BusinessSubmissionVersion(submission_id=new_id, revision=2, payload=edited, owner_contact={"email": email})
        )
        await db.commit()
        target = f"{QUEUE}/{new_id}"
        assert (await action(client, target, "begin-review", 2, csrf)).status_code == 200
        updated = await action(
            client, target, "approve", 3, csrf, verification_reference="New source", visit_duration_minutes=25
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["listing"]["slug"] == listing["slug"]
        detail = (await client.get(PUBLIC + "/places/" + listing["slug"])).json()
        assert detail["name"] == "Renamed workshop"
        assert detail["latitude"] == 42.4
        assert await db.scalar(select(Business.place_id).where(Business.id == bid)) == original_place
        assert await db.scalar(select(func.count()).select_from(Place).where(Place.slug.endswith(bid.hex))) == 1
