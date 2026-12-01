"""Labelled demo tour on the DEVELOPMENT site (http://localhost:5180), at the owner's request (29 Nov 2026).

Makes the pilot tour, the official City Tour, museum story and QR link work at the one development address, while keeping every
existing account and record. Safe to run again (idempotent). Never runs in production.

What it changes, and how it stays honest:
* The four pilot places become DEMO DATA (`is_demo`: "Demo data" badge and sample-information banner). The
  Municipality has not supplied opening hours, so they get "always open" with a visible DEMO note, and an empty
  description is filled with the sourced review text from app/heritage/pilot.py.
* Publication goes through the real workflow: `editor.dev` submits, the different account `approver.dev`
  approves (the publish checklist runs as usual). The imported museum and festival drafts are approved by
  `approver.dev` too. A QR code for the museum is created by `dev.admin` if the museum has none.

Before any real launch: real opening hours, the "is_demo" flag removed by an administrator, and municipal review.
A database backup was taken before the first run (backups/dev-before-single-address-*.dump).
"""

import asyncio

from app.core.auth import StaffPrincipal
from app.core.config import get_settings
from app.core.permissions import permissions_for
from app.db.session import get_engine, get_sessionmaker
from app.heritage.pilot import PILOT_PLACES
from app.knowledge.documents import KnowledgeDocumentService
from app.models import KnowledgeDocument, Place, QRCode, Tour, User
from app.models.enums import ContentStatus, OpeningHoursMode
from app.models.knowledge import DocumentStatus
from app.schemas.qr import QRCreateIn
from app.services.place_admin_service import PlaceAdminService
from app.services.qr_service import QRAdminService
from app.services.tours import TourService
from sqlalchemy import select

NOTE = {
    "sq": "DEMO: orari i vërtetë nuk është dhënë ende nga Komuna.",
    "en": "DEMO: the Municipality has not yet provided the real opening hours.",
}
MUSEUM = "muzeu-etnografik-gjakove"
CITY_TOUR = "zbulo-zemren-e-gjakoves"


async def staff(db, email: str) -> StaffPrincipal:  # type: ignore[no-untyped-def]
    user = await db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active:
        raise SystemExit(f"Missing active staff account {email}.")
    return StaffPrincipal(user=user, session=None, permissions=permissions_for(user.role_codes))  # type: ignore[arg-type]


async def main() -> None:
    settings = get_settings()
    if settings.environment == "production" or settings.public_base_url != "http://localhost:5180":
        raise SystemExit("This demo setup is only for the development site at http://localhost:5180.")
    async with get_sessionmaker()() as db:
        editor = await staff(db, "editor.dev@stacknova.test")
        approver = await staff(db, "approver.dev@stacknova.test")
        admin = await staff(db, "dev.admin@stacknova.test")

        for spec in PILOT_PLACES:
            place = await db.scalar(select(Place).where(Place.slug == spec.slug))
            if place is None:
                print(f"  {spec.slug}: missing (run the pilot import first)")
                continue
            if place.status == ContentStatus.PUBLISHED:
                print(f"  {spec.slug}: already published")
                continue
            if place.status == ContentStatus.DRAFT:
                place.is_demo = True
                place.opening_hours_mode = OpeningHoursMode.ALWAYS_OPEN
                for text in place.translations:
                    text.opening_notes = NOTE[text.locale]
                    source = spec.sq if text.locale == "sq" else spec.en
                    text.description = text.description or source.description
                await db.commit()
                await PlaceAdminService(db, settings, editor).transition(place.id, "submit", None)
            await PlaceAdminService(db, settings, approver).transition(place.id, "approve", None)
            print(f"  {spec.slug}: published as demo data (submitted by editor.dev, approved by approver.dev)")

        documents = KnowledgeDocumentService(db, approver)
        drafts = list(
            await db.scalars(
                select(KnowledgeDocument.id).where(
                    KnowledgeDocument.import_key.is_not(None), KnowledgeDocument.status == DocumentStatus.DRAFT
                )
            )
        )
        for document_id in drafts:
            await documents.transition(document_id, "approve")
        print(f"  heritage and festival texts approved: {len(drafts)}")

        museum = await db.scalar(select(Place).where(Place.slug == MUSEUM))
        code = museum and await db.scalar(select(QRCode.code).where(QRCode.place_id == museum.id))
        if museum and not code:
            code = (await QRAdminService(db, settings, admin).create(QRCreateIn(place_id=museum.id, label="Museum demo"))).code
        print(f"  museum QR link: http://localhost:5180/q/{code}")

        # The official City Tour (imported as a draft from the municipal material): submitted by editor.dev and
        # approved by approver.dev through the normal four-eyes workflow. Stops without a verified place stay
        # listed as "information still being completed".
        tour = await db.scalar(select(Tour).where(Tour.slug == CITY_TOUR))
        if tour is None:
            print(f"  {CITY_TOUR}: missing (run the municipal import first)")
        elif tour.status == "published":
            print(f"  {CITY_TOUR}: already published")
        else:
            if tour.status == "draft":
                await TourService(db, settings, editor).transition(tour.id, "submit", tour.revision, None)
                await db.refresh(tour)
            if tour.status == "in_review":
                await TourService(db, settings, approver).transition(tour.id, "approve", tour.revision, None)
            print(f"  {CITY_TOUR}: published (submitted by editor.dev, approved by approver.dev)")
    await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
