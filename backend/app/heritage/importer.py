"""Idempotent import of the reviewed heritage drafts into existing knowledge documents.

Rules (municipal approval is never bypassed):
* Every document is created as a DRAFT by the staff member running the import. Nobody approves their own document,
  so publication needs a second person with `places.review` (existing knowledge workflow).
* Each draft has a stable `import_key`. Running the import again never creates a duplicate and never overwrites a
  document that already exists, whatever its status: editors' changes and approved texts are kept. Differences
  from the source are only reported, for an editor to review.
* The museum place is reused, never created: an explicitly named slug, else a known slug, else a single place whose
  name mentions the Ethnographic Museum. Without a match, sections are imported unlinked and the editor links
  them once the museum place (with verified coordinates) exists; a later import fills in the missing link only.
* The festival overview is linked to its series slug. No event sessions are created: the source publishes no dated
  programme (see app.heritage.content).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Literal

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.heritage import content, pilot
from app.knowledge.indexer import reindex_document
from app.models import Category, KnowledgeDocument, Place, PlaceTranslation
from app.models.enums import ContentStatus, OpeningHoursMode
from app.models.knowledge import DocumentStatus
from app.services.audit import record_audit

Scope = Literal["places", "museum", "festival"]


@dataclass
class ImportReport:
    place_slug: str | None = None
    place_ambiguous: bool = False
    created: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    linked: list[str] = field(default_factory=list)
    kept_changed: list[str] = field(default_factory=list)  # exists, differs from source: left for review
    places_created: list[str] = field(default_factory=list)  # new DRAFT pilot places (slugs)
    places_existing: list[str] = field(default_factory=list)  # slug already used: left untouched
    places_skipped: list[str] = field(default_factory=list)  # category missing on this installation
    dry_run: bool = False


@dataclass(frozen=True)
class Draft:
    import_key: str
    title: str
    locale: str
    body: str
    source_label: str
    source_url: str | None
    section: str
    series_slug: str | None
    source_pages: str | None
    rights_note: str
    highlights: list[dict[str, str | None]]
    sort_order: int


def _items(text: content.Text) -> list[dict[str, str | None]]:
    return [{"title": i.title, "detail": i.detail, "pages": i.pages} for i in text.highlights]


def museum_drafts() -> list[Draft]:
    return [
        Draft(
            import_key=f"{content.MUSEUM_KEY}:{section.key}:{locale}",
            title=text.title,
            locale=locale,
            body=text.body,
            source_label=content.CATALOGUE_SOURCE[locale],
            source_url=None,
            section=section.key,
            series_slug=None,
            source_pages=section.pages,
            rights_note=content.CATALOGUE_RIGHTS,
            highlights=_items(text),
            sort_order=section.order,
        )
        for section in content.MUSEUM_SECTIONS
        for locale, text in section.texts.items()
    ]


def festival_drafts() -> list[Draft]:
    return [
        Draft(
            import_key=f"{content.FESTIVAL_SERIES}:festival:{locale}",
            title=text.title,
            locale=locale,
            body=text.body,
            source_label=content.FESTIVAL_SOURCE[locale],
            source_url=content.FESTIVAL_SOURCE_URL,
            section="festival",
            series_slug=content.FESTIVAL_SERIES,
            source_pages=None,
            rights_note=content.FESTIVAL_RIGHTS,
            highlights=_items(text),
            sort_order=0,
        )
        for locale, text in content.FESTIVAL_TEXTS.items()
    ]


async def find_museum_place(db: AsyncSession, slug: str | None) -> tuple[Place | None, bool]:
    """(place, ambiguous). An explicit slug must exist; otherwise known slugs, then a unique name match."""
    if slug:
        place = await db.scalar(select(Place).where(Place.slug == slug))
        if place is None:
            raise LookupError(f"No place with slug '{slug}'.")
        return place, False
    for candidate in content.MUSEUM_PLACE_SLUGS:
        place = await db.scalar(select(Place).where(Place.slug == candidate))
        if place is not None:
            return place, False
    name = func.lower(PlaceTranslation.name)
    ids = list(
        await db.scalars(
            select(Place.id)
            .join(PlaceTranslation, PlaceTranslation.place_id == Place.id)
            .where(Place.is_demo.is_(False), or_(*(name.contains(h) for h in content.MUSEUM_NAME_HINTS)))
            .distinct()
        )
    )
    if len(ids) == 1:
        return await db.get(Place, ids[0]), False
    return None, len(ids) > 1


def _differs(document: KnowledgeDocument, draft: Draft) -> bool:
    return (
        any(
            getattr(document, name) != getattr(draft, name)
            for name in ("title", "body", "source_label", "source_url", "section", "series_slug", "source_pages")
        )
        or (document.highlights or []) != draft.highlights
    )


async def import_pilot_places(db: AsyncSession, user_id: uuid.UUID, report: ImportReport) -> None:
    """Creates the pilot places as DRAFTS. An existing slug is never touched (its record, QR codes and history are
    preserved); differences are for editors to review in the place editor."""
    for spec in pilot.PILOT_PLACES:
        if await db.scalar(select(Place.id).where(Place.slug == spec.slug)):
            report.places_existing.append(spec.slug)
            continue
        category = await db.scalar(select(Category).where(Category.slug == spec.category))
        if category is None:
            report.places_skipped.append(spec.slug)
            continue
        report.places_created.append(spec.slug)
        if report.dry_run:
            continue
        db.add(
            Place(
                slug=spec.slug,
                category_id=category.id,
                latitude=spec.latitude,
                longitude=spec.longitude,
                visit_duration_minutes=spec.visit_minutes,
                opening_hours_mode=OpeningHoursMode.UNKNOWN,  # never assumed; blocks publication until provided
                status=ContentStatus.DRAFT,
                is_demo=False,
                verification_source=spec.verification_source,
                created_by_id=user_id,
                updated_by_id=user_id,
                translations=[
                    PlaceTranslation(locale=locale, **text.__dict__)
                    for locale, text in (("sq", spec.sq), ("en", spec.en))
                ],
            )
        )
    if not report.dry_run:
        await db.flush()


async def import_heritage(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    scopes: tuple[Scope, ...] = ("museum", "festival"),
    place_slug: str | None = None,
    dry_run: bool = False,
) -> ImportReport:
    report = ImportReport(dry_run=dry_run)
    place: Place | None = None
    if "places" in scopes:
        await import_pilot_places(db, user_id, report)
    if "museum" in scopes:
        place, report.place_ambiguous = await find_museum_place(db, place_slug)
        report.place_slug = place.slug if place else None

    drafts: list[tuple[Draft, uuid.UUID | None]] = []
    if "museum" in scopes:
        drafts += [(d, place.id if place else None) for d in museum_drafts()]
    if "festival" in scopes:
        drafts += [(d, None) for d in festival_drafts()]

    for draft, link in drafts:
        existing = await db.scalar(select(KnowledgeDocument).where(KnowledgeDocument.import_key == draft.import_key))
        if existing is None:
            report.created.append(draft.import_key)
            if not dry_run:
                db.add(
                    KnowledgeDocument(
                        **draft.__dict__,
                        place_id=link,
                        status=DocumentStatus.DRAFT,
                        created_by_id=user_id,
                        updated_by_id=user_id,
                    )
                )
            continue
        if link and existing.place_id is None:
            # Only the missing museum link is filled in; the text itself is left alone.
            report.linked.append(draft.import_key)
            if not dry_run:
                existing.place_id = link
                if existing.status == DocumentStatus.APPROVED:  # visible content changed: needs a fresh approval
                    existing.status = DocumentStatus.DRAFT
                    existing.approved_by_id = existing.approved_at = None
                    await reindex_document(db, existing)
                existing.updated_by_id = user_id
        if _differs(existing, draft):
            report.kept_changed.append(draft.import_key)
        elif draft.import_key not in report.linked:
            report.unchanged.append(draft.import_key)

    if not dry_run:
        await db.flush()
        record_audit(
            db,
            action="knowledge.heritage_import",
            entity_type="knowledge_document",
            user_id=user_id,
            details={
                "scopes": list(scopes),
                "place_slug": report.place_slug,
                "created": len(report.created),
                "linked": len(report.linked),
                "kept_changed": len(report.kept_changed),
                "places_created": report.places_created,
            },
        )
        await db.commit()
    return report
