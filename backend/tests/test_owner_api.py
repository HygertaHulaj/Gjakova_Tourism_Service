"""Phase C HTTP flows on PostgreSQL with a filesystem-only mail outbox."""

from datetime import timedelta
from email import policy
from email.parser import BytesParser
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import pytest
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import ServiceUnavailableError
from app.core.security import token_hash
from app.models import Business, BusinessSubmission, BusinessSubmissionVersion, OwnerAccountToken, Place, User
from app.services.auth_service import utcnow
from app.services.owner_mail import deliver_owner_token
from tests.api_helpers import STRONG_PASSWORD, api_client, category, staff_user

ROOT = "/api/v1/owner"
AUTH = ROOT + "/auth"
EMAIL = "artisan@example.org"


async def test_owner_smtp_sends_verification_after_starttls(tmp_path: Path) -> None:
    settings = Settings(
        environment="development",
        smtp_host="smtp.example.org",
        smtp_user="sender@example.org",
        smtp_pass="test-app-password",
        private_media_dir=str(tmp_path),
    )
    with patch("app.services.owner_mail.smtplib.SMTP") as smtp:
        await deliver_owner_token(settings, EMAIL, "en", "verify_email", "synthetic-token")
    smtp.assert_called_once_with("smtp.example.org", 587, timeout=10)
    client = smtp.return_value.__enter__.return_value
    assert [call[0] for call in client.method_calls] == ["starttls", "login", "send_message"]
    message = client.send_message.call_args.args[0]
    assert message["From"] == "sender@example.org"
    assert message["To"] == EMAIL
    assert "/en/business/verify-email#token=synthetic-token" in message.get_content()
    assert not (tmp_path / "owner-outbox").exists()


async def test_owner_smtp_failure_hides_provider_response() -> None:
    settings = Settings(
        environment="development",
        smtp_host="smtp.example.org",
        smtp_user="sender@example.org",
        smtp_pass="test-app-password",
    )
    with (
        patch("app.services.owner_mail.smtplib.SMTP", side_effect=OSError("private SMTP diagnostic")),
        pytest.raises(ServiceUnavailableError, match="temporarily unavailable"),
    ):
        await deliver_owner_token(settings, EMAIL, "en", "reset_password", "synthetic-token")


def photo() -> bytes:
    output = BytesIO()
    Image.new("RGB", (440, 400), "darkgreen").save(output, format="PNG")
    return output.getvalue()


def outbox_link(root: Path, expected: str) -> str:
    for path in (root / "owner-outbox").glob("*.eml"):
        mail = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
        body = mail.get_body()
        assert body
        link = next(line for line in body.get_content().splitlines() if line.startswith("http"))
        if expected in link:
            return link
    raise AssertionError(f"Expected local delivery for {expected}")


def secret(link: str) -> str:
    return parse_qs(urlsplit(link).fragment)["token"][0]


async def register(client: AsyncClient, email: str = EMAIL, locale: str = "sq") -> None:
    reply = await client.post(
        AUTH + "/register",
        params={"lang": locale},
        json={
            "email": email,
            "password": STRONG_PASSWORD,
            "full_name": "Owner Example",
        },
    )
    assert reply.status_code == 202, reply.text
    assert reply.headers["cache-control"] == "no-store"


async def login(client: AsyncClient, email: str = EMAIL, password: str = STRONG_PASSWORD) -> dict[str, str]:
    reply = await client.post(AUTH + "/login", json={"email": email, "password": password})
    assert reply.status_code == 200, reply.text
    cookies = reply.headers.get_list("set-cookie")
    assert len(cookies) == 2
    assert all("HttpOnly" in c and "SameSite=strict" in c and "Path=/api/v1/owner" in c for c in cookies)
    return {"X-CSRF-Token": reply.json()["csrf_token"]}


async def test_registration_verification_profile_logout_and_staff_isolation(db: AsyncSession, tmp_path: Path) -> None:
    await staff_user(db, "existing-staff@example.org", ["admin"])
    async with api_client(db, private_media_dir=str(tmp_path)) as owner:
        await register(owner, "  ARTISAN@example.org ")
        await register(owner, EMAIL)
        await register(owner, "existing-staff@example.org")
        assert len(list((tmp_path / "owner-outbox").glob("*.eml"))) == 1
        assert await db.scalar(select(func.count()).select_from(User).where(User.email == EMAIL)) == 1
        link = outbox_link(tmp_path, "/sq/business/verify-email")
        assert urlsplit(link).query == ""
        token = secret(link)
        headers = await login(owner)
        assert (await owner.get("/api/v1/admin/auth/me")).status_code == 401
        assert (
            await owner.post("/api/v1/admin/auth/login", json={"email": EMAIL, "password": STRONG_PASSWORD})
        ).status_code == 401
        assert (await owner.get(AUTH + "/me")).json()["user"]["email_verified_at"] is None
        assert (await owner.post(AUTH + "/verification/confirm", json={"token": token})).status_code == 204
        assert (await owner.post(AUTH + "/verification/confirm", json={"token": token})).json()["error"][
            "code"
        ] == "invalid_owner_token"
        assert (await owner.get(AUTH + "/me")).json()["user"]["email_verified_at"] is not None
        profile = {"full_name": "Verified Owner", "phone": "+383 44 555 011"}
        assert (await owner.patch(ROOT + "/profile", json=profile)).status_code == 403
        saved = await owner.patch(ROOT + "/profile", json=profile, headers=headers)
        assert saved.status_code == 200
        assert saved.json()["full_name"] == profile["full_name"]
        assert (
            await owner.patch(ROOT + "/profile", json={**profile, "account_kind": "staff"}, headers=headers)
        ).status_code == 422
        assert (await owner.post(AUTH + "/logout")).status_code == 403
        assert (await owner.post(AUTH + "/logout", headers=headers)).status_code == 204
        assert (await owner.get(AUTH + "/me")).status_code == 401
    async with api_client(db, private_media_dir=str(tmp_path)) as staff:
        response = await staff.post(
            "/api/v1/admin/auth/login", json={"email": "existing-staff@example.org", "password": STRONG_PASSWORD}
        )
        assert response.status_code == 200
        assert (await staff.get(AUTH + "/me")).status_code == 401
        assert (
            await staff.post(AUTH + "/login", json={"email": "existing-staff@example.org", "password": STRONG_PASSWORD})
        ).status_code == 401
        assert (await staff.get("/api/v1/admin/auth/me")).status_code == 200


async def test_recovery_expiry_restart_and_mail_privacy(db: AsyncSession, tmp_path: Path) -> None:
    async with api_client(db, private_media_dir=str(tmp_path)) as client:
        await register(client, locale="en")
        headers = await login(client)
        await client.post(AUTH + "/password/forgot", params={"lang": "en"}, json={"email": EMAIL})
        reset = secret(outbox_link(tmp_path, "/en/business/reset-password"))
        past = utcnow() - timedelta(hours=2)
        await db.execute(
            update(OwnerAccountToken)
            .where(OwnerAccountToken.token_hash == token_hash(reset))
            .values(created_at=past, expires_at=past + timedelta(minutes=30))
        )
        await db.commit()
        new_password = STRONG_PASSWORD + "New"
        assert (
            await client.post(AUTH + "/password/reset", json={"token": reset, "password": new_password})
        ).status_code == 422
        assert (
            await client.post(AUTH + "/password/forgot", params={"lang": "sq"}, json={"email": EMAIL})
        ).status_code == 202
        fresh = secret(outbox_link(tmp_path, "/sq/business/reset-password"))
        assert fresh != reset
        assert (
            await client.post(AUTH + "/password/reset", json={"token": fresh, "password": new_password})
        ).status_code == 204
        assert (
            await client.post(AUTH + "/password/reset", json={"token": fresh, "password": new_password})
        ).status_code == 422
        assert (await client.get(AUTH + "/me")).status_code == 401
        assert (await client.post(AUTH + "/logout", headers=headers)).status_code == 401
        assert (
            await client.post(AUTH + "/login", json={"email": EMAIL, "password": STRONG_PASSWORD})
        ).status_code == 401
        await login(client, password=new_password)
        outbox = next((tmp_path / "owner-outbox").glob("*.eml"))
        assert (await client.get("/media/owner-outbox/" + outbox.name)).status_code == 404
        for _ in range(5):
            await client.post(AUTH + "/password/forgot", json={"email": "unknown@example.org"})
        limited = await client.post(AUTH + "/password/forgot", json={"email": "UNKNOWN@example.org"})
        assert limited.status_code == 429
        assert int(limited.headers["retry-after"]) > 0


async def test_draft_images_submission_return_and_snapshot_history(db: AsyncSession, tmp_path: Path) -> None:
    cat = await category(db, "artisan", "Zanate", "Crafts")
    category_id = str(cat.id)
    await db.commit()
    async with api_client(db, private_media_dir=str(tmp_path), business_category_slugs=["artisan"]) as client:
        await register(client)
        headers = await login(client)
        options = (await client.get(ROOT + "/business-options")).json()
        assert options["categories"] == [
            {"id": category_id, "slug": "artisan", "name_sq": "Zanate", "name_en": "Crafts"}
        ]
        assert not options["registration_number_required"]
        assert (await client.post(ROOT + "/businesses")).status_code == 403
        created = await client.post(ROOT + "/businesses", headers=headers)
        assert created.status_code == 201, created.text
        request = created.json()
        request_id, business_id = request["id"], request["business_id"]
        url = ROOT + "/submissions/" + request_id
        submit_url = url + "/submit"
        assert request["revision"] == 1 and request["status"] == "draft"
        assert (await client.post(submit_url, json={"revision": 1}, headers=headers)).json()["error"][
            "code"
        ] == "owner_email_unverified"
        token = secret(outbox_link(tmp_path, "/sq/business/verify-email"))
        assert (await client.post(AUTH + "/verification/confirm", json={"token": token})).status_code == 204
        incomplete = await client.post(submit_url, json={"revision": 1}, headers=headers)
        assert incomplete.json()["error"]["code"] == "incomplete_business_submission"
        assert {"sq", "en", "location", "photos", "declaration"} <= set(incomplete.json()["error"]["details"])
        private = url + "/assets"
        bad = await client.post(private, params={"revision": 1}, content=b"%PDF attachment", headers=headers)
        assert bad.status_code == 422
        assert bad.json()["error"]["code"] == "invalid_image"
        assert (await client.post(private, params={"revision": 1}, content=photo())).status_code == 403
        upload = await client.post(private, params={"revision": 1}, content=photo(), headers=headers)
        assert upload.status_code == 201, upload.text
        current = upload.json()
        photo_id = current["draft"]["primary_photo_id"]
        image_url = private + "/" + photo_id
        img = await client.get(image_url)
        assert img.status_code == 200 and img.headers["content-type"] == "image/webp"
        assert img.headers["cache-control"] == "no-store"
        assert img.content.startswith(b"RIFF")
        static_url = f"/media/owner-assets/{business_id}/{photo_id}/md.webp"
        assert (await client.get(static_url)).status_code == 404
        draft = current["draft"]
        draft.update(
            name="Phase C Private Shop",
            category_id=category_id,
            address="Test address",
            latitude=42.38,
            longitude=20.43,
            phone="+383 44 555 012",
            public_email="public@example.org",
            website="https://example.org",
            owner_declaration=True,
        )
        draft["hours"] = {
            "mode": "regular",
            "weekly": [{"weekday": 0, "opens_at": "09:00", "closes_at": "17:00"}],
            "exceptions": [],
        }
        draft["sq"].update(short_description="Punëtori", description="Punëtori artizanale.", services="Punime me dorë")
        draft["en"].update(short_description="Workshop", description="An artisan workshop.", services="Handmade crafts")
        draft["photos"][0].update(credit="Owner photo", rights_confirmed=True)
        assert (await client.put(url, json={"revision": 1, "draft": draft}, headers=headers)).status_code == 409
        forged = await client.put(
            url, json={"revision": current["revision"], "draft": {**draft, "status": "approved"}}, headers=headers
        )
        assert forged.status_code == 422
        edited = await client.put(url, json={"revision": current["revision"], "draft": draft}, headers=headers)
        assert edited.status_code == 200, edited.text
        revision = edited.json()["revision"]
        sent = await client.post(submit_url, json={"revision": revision}, headers=headers)
        assert sent.status_code == 200, sent.text
        initial = sent.json()
        assert initial["status"] == "submitted" and len(initial["history"]) == 1
        assert initial["history"][0]["draft"]["sq"]["description"] == draft["sq"]["description"]
        assert initial["history"][0]["draft"]["en"]["description"] == draft["en"]["description"]
        assert (
            await client.put(url, json={"revision": initial["revision"], "draft": draft}, headers=headers)
        ).status_code == 409
        assert (
            await client.delete(image_url, params={"revision": initial["revision"]}, headers=headers)
        ).status_code == 409
        assert not (await client.get("/api/v1/public/places", params={"q": draft["name"]})).json()["items"]
        assert (await client.get(ROOT + "/businesses/" + business_id)).json()["approved"] is None
        assert await db.scalar(select(Business.place_id).where(Business.id == business_id)) is None
        assert await db.scalar(select(Place.id).where(Place.slug == "phase-c-private-shop")) is None
        with pytest.raises(IntegrityError):
            async with db.begin_nested():
                await db.execute(update(BusinessSubmissionVersion).values(schema_version=2))

        # A fixture represents a future officer action. Phase C exposes no decision endpoint.
        await db.execute(
            update(BusinessSubmission)
            .where(BusinessSubmission.id == request_id)
            .values(status="returned", owner_feedback="Correct the address", revision=initial["revision"] + 1)
        )
        await db.commit()
        returned = (await client.get(url)).json()
        assert returned["status"] == "returned" and returned["owner_feedback"] == "Correct the address"
        draft["address"] = "Updated test address"
        corrected = await client.put(url, json={"revision": returned["revision"], "draft": draft}, headers=headers)
        assert corrected.status_code == 200, corrected.text
        resent = await client.post(submit_url, json={"revision": corrected.json()["revision"]}, headers=headers)
        assert resent.status_code == 200, resent.text
        assert [item["draft"]["address"] for item in resent.json()["history"]] == [draft["address"], "Test address"]
        assert (await client.get(ROOT + "/businesses")).json()["total"] == 1
        assert (
            await client.post(ROOT + "/businesses/" + business_id + "/submissions", headers=headers)
        ).status_code == 409

    async with api_client(db, private_media_dir=str(tmp_path)) as stranger:
        assert (await stranger.get(image_url)).status_code == 401
        await register(stranger, "other@example.org")
        foreign = await login(stranger, "other@example.org")
        assert (await stranger.get(ROOT + "/businesses")).json()["total"] == 0
        assert (await stranger.get(ROOT + "/businesses/" + business_id)).status_code == 404
        assert (await stranger.get(url)).status_code == 404
        assert (await stranger.put(url, headers=foreign, json={"revision": 1, "draft": draft})).status_code == 404
        assert (await stranger.get(image_url)).status_code == 404
        assert (
            await stranger.post(private, params={"revision": 1}, content=photo(), headers=foreign)
        ).status_code == 404


async def test_cross_site_auth_requests_are_rejected(db: AsyncSession, tmp_path: Path) -> None:
    async with api_client(db, private_media_dir=str(tmp_path)) as client:
        response = await client.post(
            AUTH + "/register",
            headers={"Origin": "https://unrelated.example"},
            json={"email": EMAIL, "full_name": "Owner Name", "password": STRONG_PASSWORD},
        )
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "invalid_origin"
        assert not (tmp_path / "owner-outbox").exists()
