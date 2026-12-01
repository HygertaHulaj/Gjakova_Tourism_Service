"""Builds the knowledge index from published places and approved documents (ADR-41).

Place facts (hours, prices, address, accessibility, contact) are written into the "visit" chunk from the
structured fields, word for word, so whatever the assistant can quote is exactly what the place page shows.

Reindexing is explicit and cheap (a few rows per place): every service that changes place or document content
calls `reindex_place` / `reindex_document` before committing, and `rebuild_all` recreates everything.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.knowledge.text import split_document, split_paragraphs
from app.models import Category, KnowledgeChunk, KnowledgeDocument, Place, PlaceTranslation
from app.models.enums import SUPPORTED_LOCALES, ContentStatus, OpeningHoursMode, WheelchairAccess
from app.models.knowledge import ChunkKind, DocumentStatus
from app.repositories.public_content import managed_place

DASH = chr(0x2013)  # en dash, as on the place pages
WEEKDAYS = {
    "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
    "sq": ("e hënë", "e martë", "e mërkurë", "e enjte", "e premte", "e shtunë", "e diel"),
}
ACCESS = {
    "en": {"yes": "yes", "limited": "limited", "no": "no", "unknown": "not confirmed"},
    "sq": {"yes": "po", "limited": "e kufizuar", "no": "jo", "unknown": "e pakonfirmuar"},
}
LABELS: dict[str, dict[str, str]] = {
    "en": {
        "hours": "Opening hours",
        "always": "Open at all times.",
        "open_access": "Open access, no staffed opening hours.",
        "unknown": "Opening hours are not known.",
        "appointment": "Visits by appointment only.",
        "closed_other": "Closed on other days.",
        "special": "Special closures and holidays are listed on the place page.",
        "entry": "Entry",
        "free": "free",
        "adult": "adults",
        "no_price": "Entry price not known.",
        "address": "Address",
        "wheelchair": "Wheelchair access",
        "visit": "Typical visit",
        "minutes": "minutes",
        "phone": "Phone",
        "email": "E-mail",
        "website": "Website",
        "practical": "practical information",
        "history": "history",
        "valid": "valid",
    },
    "sq": {
        "hours": "Orari",
        "always": "Hapur gjithmonë.",
        "open_access": "E hapur, pa orar të caktuar.",
        "unknown": "Orari nuk dihet.",
        "appointment": "Vizita vetëm me termin.",
        "closed_other": "Mbyllur ditët e tjera.",
        "special": "Mbylljet e veçanta dhe festat shënohen në faqen e vendit.",
        "entry": "Hyrja",
        "free": "falas",
        "adult": "të rriturit",
        "no_price": "Çmimi i hyrjes nuk dihet.",
        "address": "Adresa",
        "wheelchair": "Qasja me karrige me rrota",
        "visit": "Vizita e zakonshme",
        "minutes": "minuta",
        "phone": "Telefoni",
        "email": "E-mail",
        "website": "Uebfaqja",
        "practical": "informata praktike",
        "history": "historia",
        "valid": "vlen",
    },
}


def _hhmm(value: object) -> str:
    return value.strftime("%H:%M")  # type: ignore[attr-defined]


def hours_text(place: Place, locale: str) -> str:
    label = LABELS[locale]
    mode = place.opening_hours_mode
    if mode == OpeningHoursMode.ALWAYS_OPEN:
        return f"{label['hours']}: {label['always']}"
    if mode == OpeningHoursMode.OPEN_ACCESS:
        return f"{label['hours']}: {label['open_access']}"
    if mode == OpeningHoursMode.BY_APPOINTMENT:
        return f"{label['hours']}: {label['appointment']}"
    if mode == OpeningHoursMode.UNKNOWN or not place.opening_hours:
        return f"{label['hours']}: {label['unknown']}"
    days: dict[int, list[str]] = {}
    for slot in sorted(place.opening_hours, key=lambda h: (h.weekday, h.opens_at)):
        text = f"{_hhmm(slot.opens_at)}{DASH}{_hhmm(slot.closes_at)}"
        if slot.valid_from or slot.valid_to:
            start = slot.valid_from.isoformat() if slot.valid_from else "…"
            end = slot.valid_to.isoformat() if slot.valid_to else "…"
            text += f" ({label['valid']} {start}{DASH}{end})"
        days.setdefault(slot.weekday, []).append(text)
    week = "; ".join(f"{WEEKDAYS[locale][day]} {', '.join(times)}" for day, times in sorted(days.items()))
    closed = f" {label['closed_other']}" if len(days) < 7 else ""
    return f"{label['hours']}: {week}.{closed}"


def visit_text(place: Place, text: PlaceTranslation, locale: str) -> str:
    label = LABELS[locale]
    lines = [hours_text(place, locale)]
    if text.opening_notes:
        lines.append(text.opening_notes)
    lines.append(label["special"])
    if place.is_free:
        entry = f"{label['entry']}: {label['free']}."
    elif place.admission_fee is not None:
        entry = f"{label['entry']}: {place.admission_fee:.2f} {place.currency} ({label['adult']})."
    else:
        entry = label["no_price"]
    lines.append(entry + (f" {text.price_notes}" if text.price_notes else ""))
    if text.address:
        lines.append(f"{label['address']}: {text.address}.")
    access = ACCESS[locale][WheelchairAccess(place.wheelchair_access).value]
    lines.append(
        f"{label['wheelchair']}: {access}." + (f" {text.accessibility_notes}" if text.accessibility_notes else "")
    )
    lines.append(f"{label['visit']}: {place.visit_duration_minutes} {label['minutes']}.")
    for key, value in (("phone", place.phone), ("email", place.email), ("website", place.website)):
        if value:
            lines.append(f"{label[key]}: {value}")
    return "\n".join(lines)


def place_chunks(place: Place, category_names: dict[str, str]) -> list[KnowledgeChunk]:
    """All chunks of one published place, in every language it has."""
    chunks: list[KnowledgeChunk] = []
    for text in place.translations:
        if text.locale not in SUPPORTED_LOCALES:
            continue
        locale, label = text.locale, LABELS[text.locale]
        category = category_names.get(locale, "")

        def add(kind: ChunkKind, position: int, title: str, content: str, locale: str = locale) -> None:
            chunks.append(
                KnowledgeChunk(
                    place_id=place.id,
                    locale=locale,
                    kind=kind,
                    position=position,
                    title=title,
                    content=content,
                    is_demo=place.is_demo,
                )
            )

        overview = "\n\n".join(
            p for p in (f"{text.name} ({category}). {text.short_description}", text.description) if p
        )
        for i, piece in enumerate(split_paragraphs(overview)):
            add(ChunkKind.OVERVIEW, i, text.name, piece)
        if text.history:
            for i, piece in enumerate(split_paragraphs(text.history)):
                add(ChunkKind.HISTORY, i, f"{text.name} ({category}): {label['history']}", piece)
        add(ChunkKind.VISIT, 0, f"{text.name} ({category}): {label['practical']}", visit_text(place, text, locale))
    return chunks


def document_chunks(document: KnowledgeDocument) -> list[KnowledgeChunk]:
    return [
        KnowledgeChunk(
            document_id=document.id,
            locale=document.locale,
            kind=ChunkKind.DOCUMENT,
            position=i,
            title=f"{document.title}: {heading}" if heading else document.title,
            content=piece,
            is_demo=document.is_demo,
        )
        for i, (heading, piece) in enumerate(split_document(document.body))
    ]


def _category_names(place: Place) -> dict[str, str]:
    names = {t.locale: t.name for t in place.category.translations}
    return {loc: names.get(loc) or names.get("sq") or place.category.slug for loc in SUPPORTED_LOCALES}


async def _load_places(db: AsyncSession, place_ids: Iterable[uuid.UUID] | None) -> list[Place]:
    query = (
        select(Place)
        .where(~managed_place(Place.id))
        .options(
            selectinload(Place.translations),
            selectinload(Place.opening_hours),
            selectinload(Place.category).selectinload(Category.translations),
        )
    )
    if place_ids is not None:
        query = query.where(Place.id.in_(list(place_ids)))
    return list((await db.scalars(query.execution_options(populate_existing=True))).unique().all())


async def reindex_place(db: AsyncSession, place_id: uuid.UUID) -> int:
    """Replaces the place's chunks: none unless it is published. Call before committing a content change."""
    await db.flush()
    await db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.place_id == place_id))
    places = await _load_places(db, [place_id])
    if not places or places[0].status != ContentStatus.PUBLISHED:
        return 0
    chunks = place_chunks(places[0], _category_names(places[0]))
    db.add_all(chunks)
    await db.flush()
    return len(chunks)


async def reindex_document(db: AsyncSession, document: KnowledgeDocument) -> int:
    await db.flush()
    await db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document.id))
    if document.status != DocumentStatus.APPROVED:
        return 0
    if document.place_id is not None and await db.scalar(
        select(managed_place(KnowledgeDocument.place_id)).where(KnowledgeDocument.id == document.id)
    ):
        return 0
    chunks = document_chunks(document)
    db.add_all(chunks)
    await db.flush()
    return len(chunks)


async def rebuild_all(db: AsyncSession) -> dict[str, int]:
    """Drops and recreates the whole index (does not commit)."""
    await db.flush()
    await db.execute(delete(KnowledgeChunk))
    counts = {"places": 0, "documents": 0, "chunks": 0}
    for place in await _load_places(db, None):
        if place.status != ContentStatus.PUBLISHED:
            continue
        chunks = place_chunks(place, _category_names(place))
        db.add_all(chunks)
        counts["places"] += 1
        counts["chunks"] += len(chunks)
    documents = await db.scalars(
        select(KnowledgeDocument).where(
            KnowledgeDocument.status == DocumentStatus.APPROVED, ~managed_place(KnowledgeDocument.place_id)
        )
    )
    for document in documents:
        chunks = document_chunks(document)
        db.add_all(chunks)
        counts["documents"] += 1
        counts["chunks"] += len(chunks)
    await db.flush()
    return counts
