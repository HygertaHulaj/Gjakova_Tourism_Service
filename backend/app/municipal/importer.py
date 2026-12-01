"""Idempotent import of the municipal material of 25 November 2026 (app.municipal.sources_2026_11_25).

Rules (municipal review is never bypassed):
* Sources (documents and photographs) are registered once by key, with their SHA-256. Rights start as "unreviewed".
* A missing destination is created as a DRAFT with the official coordinates, texts and visit conditions.
* An existing place is never overwritten. Its differing texts and coordinates become review items. The only values
  replaced are placeholders: unknown opening hours or the clearly labelled "DEMO:" hours of the development site;
  the official visit conditions replace them, and the change is audited and recorded as a resolved review item.
* Photographs go through the normal media pipeline (validation, WebP variants 480/960/1600 px, metadata removed)
  with usage rights NOT confirmed, so visitors cannot see them until a reviewer confirms the rights. The original
  stays in the source folder; its SHA-256 makes re-runs idempotent and a perceptual hash flags near-duplicates.
"""

from __future__ import annotations

import hashlib
import math
import uuid
from dataclasses import dataclass, field
from datetime import time
from decimal import Decimal
from pathlib import Path

from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import StaffPrincipal
from app.core.config import Settings
from app.models import (
    Category,
    ContentReviewItem,
    ContentSource,
    OpeningHours,
    Place,
    PlaceMedia,
    PlaceTranslation,
    Tour,
    TourStop,
    TourTranslation,
)
from app.models.enums import ContentStatus, MediaKind, OpeningHoursMode
from app.municipal import sources_2026_11_25 as src
from app.municipal import tours_2026_11_25 as official
from app.services.audit import record_audit
from app.services.auth_service import utcnow
from app.services.media_service import MediaService

DUPLICATE_DISTANCE = 10  # dHash bits; ≤ 10 of 64 means "visually very similar"
COORDINATE_TOLERANCE_M = 3.0


@dataclass
class MunicipalReport:
    sources_created: list[str] = field(default_factory=list)
    places_created: list[str] = field(default_factory=list)
    places_existing: list[str] = field(default_factory=list)
    hours_applied: list[str] = field(default_factory=list)
    photos_imported: list[str] = field(default_factory=list)
    photos_present: list[str] = field(default_factory=list)
    photos_missing: list[str] = field(default_factory=list)
    review_items_created: list[str] = field(default_factory=list)
    near_duplicates: list[tuple[str, str, int]] = field(default_factory=list)
    tours_created: list[str] = field(default_factory=list)
    tours_existing: list[str] = field(default_factory=list)
    dry_run: bool = False


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dhash(data: bytes) -> str:
    """64-bit difference hash: robust to resizing, recompression and small colour edits."""
    import io

    with Image.open(io.BytesIO(data)) as image:
        grey = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        pixels = list(grey.getdata())
    bits = 0
    for row in range(8):
        for col in range(8):
            bits = (bits << 1) | int(pixels[row * 9 + col] > pixels[row * 9 + col + 1])
    return f"{bits:016x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def metres_between(lat1: Decimal, lng1: Decimal, lat2: Decimal, lng2: Decimal) -> float:
    dy = (float(lat2) - float(lat1)) * 111_320
    dx = (float(lng2) - float(lng1)) * 111_320 * math.cos(math.radians(float(lat1)))
    return math.hypot(dx, dy)


def is_placeholder_hours(place: Place) -> bool:
    if place.opening_hours_mode == OpeningHoursMode.UNKNOWN:
        return True
    return any((t.opening_notes or "").startswith("DEMO:") for t in place.translations)


class MunicipalImporter:
    def __init__(
        self,
        db: AsyncSession,
        settings: Settings,
        editor: StaffPrincipal,
        approver: StaffPrincipal | None,
        source_dir: Path | None,
        *,
        dry_run: bool = False,
    ) -> None:
        self.db, self.settings, self.editor, self.approver = db, settings, editor, approver
        self.source_dir = source_dir
        self.report = MunicipalReport(dry_run=dry_run)
        self.sources: dict[str, ContentSource] = {}

    # --- sources --------------------------------------------------------------------------------------------------
    async def _source(self, key: str, **values: object) -> ContentSource:
        existing = await self.db.scalar(select(ContentSource).where(ContentSource.key == key))
        if existing is not None:
            return existing
        self.report.sources_created.append(key)
        source = ContentSource(key=key, provider=src.PROVIDER, received_on=src.RECEIVED, **values)
        if not self.report.dry_run:
            self.db.add(source)
            await self.db.flush()
        return source

    def _read(self, folder: str, filename: str) -> bytes | None:
        if self.source_dir is None:
            return None
        path = self.source_dir / folder / filename
        return path.read_bytes() if path.is_file() else None

    async def _review(self, key: str, **values: object) -> None:
        if await self.db.scalar(select(ContentReviewItem.id).where(ContentReviewItem.key == key)):
            return
        self.report.review_items_created.append(key)
        if not self.report.dry_run:
            self.db.add(ContentReviewItem(key=key, **values))

    # --- places ---------------------------------------------------------------------------------------------------
    def _apply_hours(self, place: Place, spec: src.Destination) -> None:
        place.opening_hours_mode = OpeningHoursMode(spec.hours.mode)
        place.opening_hours.clear()
        if spec.hours.daily:
            opens, closes = (time.fromisoformat(v) for v in spec.hours.daily)
            place.opening_hours.extend(OpeningHours(weekday=d, opens_at=opens, closes_at=closes) for d in range(7))
        for text in place.translations:
            source = spec.sq if text.locale == "sq" else spec.en
            text.opening_notes = source.opening_notes

    async def _create_place(self, spec: src.Destination, document: ContentSource) -> Place | None:
        category = await self.db.scalar(select(Category).where(Category.slug == spec.category))
        if category is None:
            await self._review(
                f"municipal-2026-11-25:{spec.slug}:category",
                source_id=document.id, kind="missing", field="category",
                message=f"Category “{spec.category}” does not exist; the place “{spec.slug}” was not created.",
            )  # fmt: skip
            return None
        self.report.places_created.append(spec.slug)
        if self.report.dry_run:
            return None
        place = Place(
            slug=spec.slug,
            category_id=category.id,
            latitude=spec.latitude,
            longitude=spec.longitude,
            visit_duration_minutes=spec.visit_minutes,
            status=ContentStatus.DRAFT,
            is_demo=False,
            verification_source=(
                f"Municipality of Gjakova, “{src.PILOT_DOC}” (received {src.RECEIVED:%d.%m.%Y}); location: official "
                f"link {spec.maps_link}. English text is a StackNova translation awaiting review. Visit duration "
                f"{spec.visit_minutes} min is an editorial estimate."
            )[:500],
            created_by_id=self.editor.user.id,
            updated_by_id=self.editor.user.id,
            translations=[
                PlaceTranslation(locale=locale, **text.__dict__) for locale, text in (("sq", spec.sq), ("en", spec.en))
            ],
        )
        self.db.add(place)
        await self.db.flush()
        await self.db.refresh(place, ["opening_hours", "translations"])
        self._apply_hours(place, spec)
        await self._review(
            f"municipal-2026-11-25:{spec.slug}:translation",
            source_id=document.id, place_id=place.id, kind="translation", field="en",
            message="The English text is a StackNova translation of the Albanian municipal text; please review.",
        )  # fmt: skip
        record_audit(
            self.db, action="municipal_import.place_created", entity_type="place", entity_id=place.id,
            user_id=self.editor.user.id, details={"slug": spec.slug, "source": src.PILOT_DOC},
        )  # fmt: skip
        return place

    async def _compare_existing(self, place: Place, spec: src.Destination, document: ContentSource) -> None:
        self.report.places_existing.append(spec.slug)
        distance = metres_between(place.latitude, place.longitude, spec.latitude, spec.longitude)
        if distance > COORDINATE_TOLERANCE_M:
            await self._review(
                f"municipal-2026-11-25:{spec.slug}:coordinates",
                source_id=document.id, place_id=place.id, kind="proposal", field="coordinates",
                message=f"The official location link ({spec.maps_link}) is {distance:.0f} m from the stored point.",
                current_value=f"{place.latitude}, {place.longitude}",
                proposed_value=f"{spec.latitude}, {spec.longitude}",
            )  # fmt: skip
        for text in place.translations:
            source = spec.sq if text.locale == "sq" else spec.en
            if (text.description or "").strip() != source.description:
                await self._review(
                    f"municipal-2026-11-25:{spec.slug}:description:{text.locale}",
                    source_id=document.id, place_id=place.id, kind="proposal", field=f"description.{text.locale}",
                    message="The municipal document describes this place differently from the stored text."
                    + (" (English: StackNova translation.)" if text.locale == "en" else ""),
                    current_value=text.description, proposed_value=source.description,
                )  # fmt: skip
        if is_placeholder_hours(place):
            if not self.report.dry_run:
                before = place.opening_hours_mode.value
                self._apply_hours(place, spec)
                place.updated_at = utcnow()
                record_audit(
                    self.db, action="municipal_import.hours_applied", entity_type="place", entity_id=place.id,
                    user_id=self.editor.user.id,
                    details={"from": before, "to": spec.hours.mode, "source": src.PILOT_DOC},
                )  # fmt: skip
                await self._review(
                    f"municipal-2026-11-25:{spec.slug}:hours-applied",
                    source_id=document.id, place_id=place.id, kind="proposal", field="opening_hours",
                    message="Placeholder hours replaced by the official visit conditions.",
                    current_value=before, proposed_value=spec.hours.mode, status="resolved",
                    resolved_by_id=self.editor.user.id, resolved_at=utcnow(),
                    resolution_note="Applied automatically: the previous value was a placeholder.",
                )  # fmt: skip
            self.report.hours_applied.append(spec.slug)
        elif place.opening_hours_mode.value != spec.hours.mode:
            await self._review(
                f"municipal-2026-11-25:{spec.slug}:hours",
                source_id=document.id, place_id=place.id, kind="proposal", field="opening_hours",
                message="The official visit conditions differ from the reviewed hours; not changed automatically.",
                current_value=place.opening_hours_mode.value, proposed_value=spec.hours.mode,
            )  # fmt: skip

    # --- photographs ----------------------------------------------------------------------------------------------
    async def _photos(self, place: Place | None, spec: src.Destination) -> list[tuple[str, str]]:
        hashes: list[tuple[str, str]] = []
        for photo in spec.photos:
            data = self._read("photos", photo.filename)
            if data is None:
                self.report.photos_missing.append(photo.filename)
                continue
            digest = sha256_of(data)
            hashes.append((photo.filename, dhash(data)))
            source = await self._source(
                f"municipal-2026-11-25:photo:{digest}", kind="photo", title=f"{spec.en.name}: {photo.alt_en}"[:300],
                filename=photo.filename, sha256=digest,
                notes="Received from the Municipality; publication rights not yet confirmed.",
            )  # fmt: skip
            if place is None:
                self.report.photos_imported.append(photo.filename)  # dry run or place not created
                continue
            present = await self.db.scalar(
                select(PlaceMedia.id).where(PlaceMedia.place_id == place.id, PlaceMedia.content_sha256 == digest)
            )
            if present:
                self.report.photos_present.append(photo.filename)
                continue
            self.report.photos_imported.append(photo.filename)
            if self.report.dry_run:
                continue
            staff = {ContentStatus.DRAFT: self.editor, ContentStatus.PUBLISHED: self.approver}.get(place.status)
            if staff is None:
                self.report.photos_missing.append(
                    f"{photo.filename} (place is {place.status.value}: "
                    "needs a draft, or an approver for a published place)"
                )
                continue
            await MediaService(self.db, self.settings, staff).upload(
                place.id, data, filename=photo.filename, alt_sq=photo.alt_sq, alt_en=photo.alt_en,
                credit=src.CREDIT, license=None, rights_confirmed=False,
            )  # fmt: skip
            media = await self.db.scalar(
                select(PlaceMedia)
                .where(PlaceMedia.place_id == place.id, PlaceMedia.kind == MediaKind.IMAGE)
                .order_by(PlaceMedia.created_at.desc(), PlaceMedia.sort_order.desc())
                .limit(1)
            )
            if media is not None:
                media.content_sha256, media.perceptual_hash, media.source_id = digest, hashes[-1][1], source.id
                await self.db.flush()
        return hashes

    async def _duplicates(self, slug: str, place_id: uuid.UUID | None, hashes: list[tuple[str, str]]) -> None:
        for i, (name_a, hash_a) in enumerate(hashes):
            for name_b, hash_b in hashes[i + 1 :]:
                distance = hamming(hash_a, hash_b)
                if distance <= DUPLICATE_DISTANCE:
                    self.report.near_duplicates.append((name_a, name_b, distance))
                    await self._review(
                        f"municipal-2026-11-25:{slug}:duplicate:{min(name_a, name_b)}|{max(name_a, name_b)}",
                        place_id=place_id, kind="duplicate", field="media",
                        message=f"“{name_a}” and “{name_b}” look almost identical ({distance}/64 bits differ). Both "
                        "were kept; choose which to publish.",
                    )  # fmt: skip

    # --- official tours (drafts) -------------------------------------------------------------------------------
    async def _tours(self, documents: dict[str, ContentSource]) -> None:
        for spec in official.OFFICIAL_TOURS:
            document = documents[spec.document]
            existing = await self.db.scalar(
                select(Tour).where((Tour.import_key == spec.key) | (Tour.slug == spec.slug))
            )
            if existing is not None:
                self.report.tours_existing.append(spec.slug)  # never overwritten: edits happen in the tour editor
                continue
            self.report.tours_created.append(spec.slug)
            if self.report.dry_run:
                continue
            stops: list[TourStop] = []
            for position, stop in enumerate(spec.stops, start=1):
                place_id = (
                    await self.db.scalar(select(Place.id).where(Place.slug == stop.place_slug))
                    if stop.place_slug
                    else None
                )
                stops.append(
                    TourStop(
                        position=position, place_id=place_id, name_sq=stop.name_sq, name_en=stop.name_en,
                        location_sq=stop.location_sq, location_en=stop.location_en,
                        highlights_sq=stop.highlights_sq, highlights_en=stop.highlights_en,
                        start_minute=stop.start_minute, planned_minutes=stop.planned_minutes,
                        outside_city=stop.outside_city, missing_info=None if place_id else official.MISSING,
                    )
                )  # fmt: skip
            tour = Tour(
                slug=spec.slug, status="draft", import_key=spec.key, source_id=document.id,
                min_minutes=spec.min_minutes, max_minutes=spec.max_minutes,
                created_by_id=self.editor.user.id, updated_by_id=self.editor.user.id,
                translations=[
                    TourTranslation(locale="sq", title=spec.title_sq, summary=spec.summary_sq),
                    TourTranslation(locale="en", title=spec.title_en, summary=spec.summary_en),
                ],
                stops=stops,
            )  # fmt: skip
            self.db.add(tour)
            await self.db.flush()
            for i, message in enumerate(spec.reviews):
                await self._review(
                    f"{spec.key}:review:{i}", source_id=document.id,
                    kind="translation" if "translation" in message else "discrepancy", field="tour", message=message,
                )  # fmt: skip
            for stop_spec, row in zip(spec.stops, stops, strict=True):
                if row.place_id is None:
                    await self._review(
                        f"{spec.key}:stop:{row.position}:place", source_id=document.id, kind="missing",
                        field="tour_stop",
                        message=f"{spec.title_en}, stop {row.position} “{row.name_sq}”: {official.MISSING}",
                    )  # fmt: skip
                if stop_spec.note:
                    await self._review(
                        f"{spec.key}:stop:{row.position}:note", source_id=document.id, kind="missing",
                        field="tour_stop", message=f"{spec.title_en}, stop {row.position}: {stop_spec.note}",
                    )  # fmt: skip
            record_audit(
                self.db, action="municipal_import.tour_created", entity_type="tour", entity_id=tour.id,
                user_id=self.editor.user.id, details={"slug": spec.slug, "stops": len(stops)},
            )  # fmt: skip

    # --- entry point ----------------------------------------------------------------------------------------------
    async def run(self) -> MunicipalReport:
        documents: dict[str, ContentSource] = {}
        for filename, title in src.DOCUMENTS:
            data = self._read("documents", filename)
            documents[filename] = await self._source(
                f"municipal-2026-11-25:document:{filename}", kind="document", title=title, filename=filename,
                sha256=sha256_of(data) if data else None,
            )  # fmt: skip
        pilot = documents[src.PILOT_DOC]
        for spec in src.DESTINATIONS:
            place = await self.db.scalar(select(Place).where(Place.slug == spec.slug))
            if place is None:
                place = await self._create_place(spec, pilot)
            else:
                await self.db.refresh(place, ["opening_hours", "translations"])
                await self._compare_existing(place, spec, pilot)
            for kind, field_name, message in spec.reviews:
                await self._review(
                    f"municipal-2026-11-25:{spec.slug}:{kind}:{field_name}",
                    source_id=pilot.id, place_id=place.id if place else None, kind=kind, field=field_name,
                    message=message,
                )  # fmt: skip
            hashes = await self._photos(place, spec)
            await self._duplicates(spec.slug, place.id if place else None, hashes)
        await self._tours(documents)
        for slug, kind, field_name, message in src.OTHER_REVIEWS:
            place = await self.db.scalar(select(Place).where(Place.slug == slug))
            await self._review(
                f"municipal-2026-11-25:{slug}:{kind}:{field_name}",
                source_id=documents[src.CITY_TOUR_DOC].id, place_id=place.id if place else None, kind=kind,
                field=field_name, message=message,
            )  # fmt: skip
        if not self.report.dry_run:
            record_audit(
                self.db, action="municipal_import.run", entity_type="content_source", user_id=self.editor.user.id,
                details={
                    "places_created": self.report.places_created,
                    "hours_applied": self.report.hours_applied,
                    "photos_imported": len(self.report.photos_imported),
                    "review_items": len(self.report.review_items_created),
                },
            )  # fmt: skip
            await self.db.commit()
        return self.report  # a dry run never adds or changes anything, so there is nothing to roll back
