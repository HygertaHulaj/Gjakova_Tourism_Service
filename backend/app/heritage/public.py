"""Visitor reads of approved heritage sections and festivals. Drafts and archived documents never appear."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import ColumnElement, and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.models import Event, EventRevision, KnowledgeDocument
from app.models.knowledge import HERITAGE_SECTIONS, DocumentStatus
from app.repositories import public_content as repo
from app.schemas.events import Locale
from app.schemas.heritage import (
    FestivalEventOut,
    FestivalOut,
    FestivalOverviewOut,
    FestivalSummaryOut,
    PlaceHeritageOut,
    StorySectionOut,
    Timing,
)
from app.schemas.knowledge import Highlight
from app.services.auth_service import utcnow
from app.services.events import EventService, public_query


def _approved(settings: Settings) -> ColumnElement[bool]:
    condition = KnowledgeDocument.status == DocumentStatus.APPROVED
    if not settings.demo_content_visible:
        condition = and_(condition, KnowledgeDocument.is_demo.is_(False))
    return condition


def _pick(documents: Sequence[KnowledgeDocument], locale: str) -> KnowledgeDocument:
    """The requested language if approved in it, otherwise the other language (labelled by `locale`)."""
    return next((d for d in documents if d.locale == locale), documents[0])


def _highlights(document: KnowledgeDocument) -> list[Highlight]:
    return [Highlight.model_validate(h) for h in document.highlights or []]


async def heritage_place_ids(db: AsyncSession, settings: Settings, place_ids: list[uuid.UUID]) -> set[uuid.UUID]:
    """Which of these places have at least one approved heritage section."""
    if not place_ids:
        return set()
    rows = await db.scalars(
        select(KnowledgeDocument.place_id)
        .where(
            _approved(settings),
            KnowledgeDocument.place_id.in_(place_ids),
            KnowledgeDocument.section.in_(HERITAGE_SECTIONS),
        )
        .distinct()
    )
    return {r for r in rows if r is not None}


async def place_heritage(db: AsyncSession, settings: Settings, slug: str, locale: str) -> PlaceHeritageOut:
    row = await repo.get_place(db, slug, locale=locale, include_demo=settings.demo_content_visible)
    if row is None:
        raise NotFoundError("Place not found.", code="place_not_found")
    documents = list(
        await db.scalars(
            select(KnowledgeDocument)
            .where(
                _approved(settings),
                KnowledgeDocument.place_id == row.place.id,
                KnowledgeDocument.section.in_(HERITAGE_SECTIONS),
            )
            .order_by(KnowledgeDocument.sort_order, KnowledgeDocument.section, KnowledgeDocument.locale)
        )
    )
    by_section: dict[str, list[KnowledgeDocument]] = {}
    for document in documents:
        by_section.setdefault(document.section or "", []).append(document)
    sections = []
    for group in by_section.values():
        chosen = _pick(group, locale)
        sections.append(
            StorySectionOut(
                section=chosen.section or "",
                locale=chosen.locale,
                title=chosen.title,
                body=chosen.body,
                highlights=_highlights(chosen),
                source_label=chosen.source_label,
                source_url=chosen.source_url,
                source_pages=chosen.source_pages,
                approved_at=chosen.approved_at,
            )
        )
    return PlaceHeritageOut(place_slug=row.place.slug, sections=sections)


def timing(start_at: datetime, end_at: datetime, now: datetime) -> Timing:
    if end_at <= now:
        return "past"
    return "ongoing" if start_at <= now else "upcoming"


async def _overviews(db: AsyncSession, settings: Settings, series: str | None = None) -> list[KnowledgeDocument]:
    query = select(KnowledgeDocument).where(_approved(settings), KnowledgeDocument.section == "festival")
    if series:
        query = query.where(KnowledgeDocument.series_slug == series)
    return list(await db.scalars(query.order_by(KnowledgeDocument.series_slug, KnowledgeDocument.locale)))


async def festival(db: AsyncSession, settings: Settings, series: str, locale: Locale) -> FestivalOut:
    overviews = await _overviews(db, settings, series)
    query = public_query(settings).where(EventRevision.series == series).order_by(EventRevision.start_at, Event.slug)
    rows = (await db.execute(query)).all()
    if not overviews and not rows:
        raise NotFoundError("Festival not found.", code="festival_not_found")
    now = utcnow()
    service = EventService(db, settings)
    events = []
    for event, version in rows:
        try:
            item = await service.public_item(event, version, locale)
        except NotFoundError:  # not translated into this language
            continue
        events.append(FestivalEventOut(**item.model_dump(), timing=timing(version.start_at, version.end_at, now)))
    overview = None
    if overviews:
        chosen = _pick(overviews, locale)
        overview = FestivalOverviewOut(
            locale=chosen.locale,
            title=chosen.title,
            body=chosen.body,
            highlights=_highlights(chosen),
            source_label=chosen.source_label,
            source_url=chosen.source_url,
            approved_at=chosen.approved_at,
        )
    return FestivalOut(series=series, overview=overview, events=events)


async def festivals(db: AsyncSession, settings: Settings, locale: Locale) -> list[FestivalSummaryOut]:
    grouped: dict[str, list[KnowledgeDocument]] = {}
    for document in await _overviews(db, settings):
        grouped.setdefault(document.series_slug or "", []).append(document)
    if not grouped:
        return []
    upcoming = (
        public_query(settings)
        .with_only_columns(EventRevision.series, func.count())
        .where(EventRevision.series.in_(list(grouped)), EventRevision.end_at > utcnow())
        .group_by(EventRevision.series)
    )
    counts: dict[str | None, int] = {series: count for series, count in (await db.execute(upcoming)).all()}
    out = []
    for series, documents in sorted(grouped.items()):
        chosen = _pick(documents, locale)
        out.append(
            FestivalSummaryOut(
                series=series,
                title=chosen.title,
                summary=chosen.body.split("\n\n", 1)[0][:300],
                upcoming_events=counts.get(series, 0),
            )
        )
    return out
