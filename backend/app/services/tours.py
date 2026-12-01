"""Guided tours: editing, four-eyes publication and the visitor view.

* Editors (`places.edit`) change the live tour; every save increments `revision` (stale saves are refused).
* `submit` checks the tour (both languages, at least two stops, names on every stop) and locks it for review.
* `approve` (`places.review`, never the person who submitted or last edited) freezes the live tour into
  `published_snapshot`. Editing a published tour moves it back to draft while visitors keep seeing the snapshot.
* `return` sends a submission back with a note; `archive` withdraws it from visitors; `restore` makes it a draft.
* Visitors read only snapshots. A stop shows its place only while that place is itself publicly visible.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import StaffPrincipal
from app.core.config import Settings
from app.core.errors import BusinessRuleError, ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import PLACES_EDIT, PLACES_REVIEW
from app.heritage.public import heritage_place_ids
from app.models import Place, Tour, TourStop, TourTranslation
from app.repositories import public_content as repo
from app.schemas.tours import (
    AdminTourOut,
    AdminTourSummary,
    PublicStop,
    PublicStopPlace,
    PublicTour,
    PublicTourSummary,
    TourIn,
    TourIssue,
    TourStopOut,
    TourText,
)
from app.services.audit import record_audit
from app.services.auth_service import utcnow
from app.services.public_content import image_out

STOP_FIELDS = (
    "place_id", "name_sq", "name_en", "location_sq", "location_en", "highlights_sq", "highlights_en",
    "start_minute", "planned_minutes", "outside_city", "missing_info",
)  # fmt: skip


def issues(tour: Tour) -> list[TourIssue]:
    out: list[TourIssue] = []
    locales = {t.locale for t in tour.translations}
    for locale in ("sq", "en"):
        if locale not in locales:
            out.append(TourIssue(code=f"missing_translation_{locale}", severity="blocking"))
    if len(tour.stops) < 2:
        out.append(TourIssue(code="too_few_stops", severity="blocking"))
    for stop in tour.stops:
        if stop.place_id is None:
            out.append(TourIssue(code="stop_without_place", severity="warning", stop=stop.position))
        if stop.missing_info:
            out.append(TourIssue(code="stop_missing_information", severity="warning", stop=stop.position))
    return out


def snapshot(tour: Tour) -> dict[str, Any]:
    return {
        "slug": tour.slug,
        "revision": tour.revision,
        "min_minutes": tour.min_minutes,
        "max_minutes": tour.max_minutes,
        "translations": {
            t.locale: {"title": t.title, "summary": t.summary, "description": t.description} for t in tour.translations
        },
        "stops": [
            {"position": s.position, **{f: (str(getattr(s, f)) if f == "place_id" and s.place_id else getattr(s, f))
                                        for f in STOP_FIELDS}}
            for s in tour.stops
        ],
    }  # fmt: skip


class TourService:
    def __init__(self, db: AsyncSession, settings: Settings, staff: StaffPrincipal | None = None) -> None:
        self.db, self.settings, self.staff = db, settings, staff

    # --- staff ----------------------------------------------------------------------------------------------------
    def _require(self, permission: str) -> StaffPrincipal:
        if self.staff is None or not self.staff.can(permission):
            raise ForbiddenError("You do not have permission to do this.", code="insufficient_permission")
        return self.staff

    async def _get(self, tour_id: uuid.UUID, *, lock: bool = False) -> Tour:
        query = select(Tour).where(Tour.id == tour_id).execution_options(populate_existing=True)
        if lock:
            query = query.with_for_update()
        tour = await self.db.scalar(query)
        if tour is None:
            raise NotFoundError("Tour not found.", code="tour_not_found")
        await self.db.refresh(tour, ["translations", "stops"])
        return tour

    def allowed_actions(self, tour: Tour) -> list[str]:
        staff = self.staff
        if staff is None:
            return []
        actions: list[str] = []
        own = staff.user.id in (tour.submitted_by_id, tour.updated_by_id)
        if staff.can(PLACES_EDIT) and tour.status in ("draft", "published"):
            actions.append("edit")
        if staff.can(PLACES_EDIT) and tour.status == "draft":
            actions.append("submit")
        if staff.can(PLACES_REVIEW) and tour.status == "in_review":
            if not own:
                actions.append("approve")
            actions.append("return")
        if staff.can(PLACES_REVIEW) and tour.status in ("published", "draft") and tour.published_snapshot:
            actions.append("archive")
        if staff.can(PLACES_REVIEW) and tour.status == "archived":
            actions.append("restore")
        return actions

    async def detail(self, tour_id: uuid.UUID) -> AdminTourOut:
        self._require_any()
        tour = await self._get(tour_id)
        places = {
            p.id: p
            for p in await self.db.scalars(
                select(Place).where(Place.id.in_([s.place_id for s in tour.stops if s.place_id]))
            )
        }
        return AdminTourOut(
            id=tour.id, slug=tour.slug, status=tour.status, revision=tour.revision,
            published_revision=tour.published_revision,
            has_unpublished_changes=bool(tour.published_snapshot) and tour.published_revision != tour.revision,
            min_minutes=tour.min_minutes, max_minutes=tour.max_minutes,
            translations={t.locale: TourText(title=t.title, summary=t.summary, description=t.description)
                          for t in tour.translations},
            stops=[
                TourStopOut(
                    id=s.id, position=s.position, **{f: getattr(s, f) for f in STOP_FIELDS},
                    place_slug=places[s.place_id].slug if s.place_id in places else None,
                    place_status=places[s.place_id].status.value if s.place_id in places else None,
                )
                for s in tour.stops
            ],
            issues=issues(tour), review_note=tour.review_note, allowed_actions=self.allowed_actions(tour),
            updated_at=tour.updated_at, published_at=tour.published_at,
        )  # fmt: skip

    def _require_any(self) -> None:
        if self.staff is None or not (self.staff.can(PLACES_EDIT) or self.staff.can(PLACES_REVIEW)):
            raise ForbiddenError("You do not have permission to do this.", code="insufficient_permission")

    async def listing(self) -> list[AdminTourSummary]:
        self._require_any()
        out = []
        for tour in await self.db.scalars(select(Tour).order_by(Tour.status, Tour.slug)):
            await self.db.refresh(tour, ["translations", "stops"])
            title = next((t.title for t in sorted(tour.translations, key=lambda t: t.locale != "sq")), tour.slug)
            out.append(
                AdminTourSummary(
                    id=tour.id,
                    slug=tour.slug,
                    status=tour.status,
                    title=title,
                    stops=len(tour.stops),
                    stops_missing_place=sum(1 for s in tour.stops if s.place_id is None),
                    has_unpublished_changes=bool(tour.published_snapshot) and tour.published_revision != tour.revision,
                    updated_at=tour.updated_at,
                )
            )
        return out

    async def update(self, tour_id: uuid.UUID, data: TourIn) -> AdminTourOut:
        staff = self._require(PLACES_EDIT)
        tour = await self._get(tour_id, lock=True)
        if tour.revision != data.revision:
            raise ConflictError("This tour changed. Reload before saving.", code="stale_tour_revision")
        if "edit" not in self.allowed_actions(tour):
            raise BusinessRuleError("This tour cannot be edited now.", code="tour_locked")
        place_ids = {s.place_id for s in data.stops if s.place_id}
        if place_ids and len(list(await self.db.scalars(select(Place.id).where(Place.id.in_(place_ids))))) != len(
            place_ids
        ):
            raise BusinessRuleError("A stop links to a place that does not exist.", code="unknown_place")
        tour.min_minutes, tour.max_minutes = data.min_minutes, data.max_minutes
        by_locale = {t.locale: t for t in tour.translations}
        for locale in ("sq", "en"):
            text = data.translations.get(locale)
            if text is None:
                if locale in by_locale:
                    tour.translations.remove(by_locale[locale])
                continue
            row = by_locale.get(locale) or TourTranslation(locale=locale)
            row.title, row.summary, row.description = text.title, text.summary, text.description
            if locale not in by_locale:
                tour.translations.append(row)
        tour.stops.clear()
        await self.db.flush()  # remove old stops before reusing positions
        tour.stops.extend(TourStop(position=i, **stop.model_dump()) for i, stop in enumerate(data.stops, start=1))
        tour.revision += 1
        tour.status = "draft"  # a published tour keeps its snapshot public until the new revision is approved
        tour.updated_by_id, tour.updated_at, tour.review_note = staff.user.id, utcnow(), None
        self._audit("tour.save", tour, {"revision": tour.revision, "stops": len(data.stops)})
        await self.db.commit()
        return await self.detail(tour.id)

    async def transition(self, tour_id: uuid.UUID, action: str, revision: int, note: str | None) -> AdminTourOut:
        staff = self._require(PLACES_REVIEW if action in ("approve", "return", "archive", "restore") else PLACES_EDIT)
        tour = await self._get(tour_id, lock=True)
        if tour.revision != revision:
            raise ConflictError("This tour changed. Reload before continuing.", code="stale_tour_revision")
        if action not in self.allowed_actions(tour):
            if action == "approve" and staff.user.id in (tour.submitted_by_id, tour.updated_by_id):
                raise BusinessRuleError("Another approver must review your own submission.", code="own_submission")
            raise BusinessRuleError(f"'{action}' is not possible now.", code="invalid_transition")
        now = utcnow()
        before = tour.status
        if action == "submit":
            blocking = [i.code for i in issues(tour) if i.severity == "blocking"]
            if blocking:
                raise BusinessRuleError("The tour is not ready.", code="tour_requirements", details=blocking)
            tour.status, tour.submitted_by_id, tour.submitted_at = "in_review", staff.user.id, now
        elif action == "approve":
            tour.published_snapshot = snapshot(tour)
            tour.published_revision = tour.revision
            tour.status, tour.approved_by_id, tour.approved_at, tour.published_at = "published", staff.user.id, now, now
        elif action == "return":
            if not (note or "").strip():
                raise BusinessRuleError("Tell the editor what to change.", code="note_required")
            tour.status, tour.review_note = "draft", note.strip() if note else None
        elif action == "archive":
            tour.status = "archived"
        elif action == "restore":
            tour.status = "draft"
        tour.updated_at = now
        self._audit(f"tour.{action}", tour, {"from": before, "to": tour.status, "revision": tour.revision})
        await self.db.commit()
        return await self.detail(tour.id)

    def _audit(self, action: str, tour: Tour, details: dict[str, object]) -> None:
        record_audit(
            self.db, action=action, entity_type="tour", entity_id=tour.id,
            user_id=self.staff.user.id if self.staff else None, details=details,
        )  # fmt: skip

    # --- visitors -------------------------------------------------------------------------------------------------
    @staticmethod
    def _visible(tour: Tour) -> bool:
        return tour.published_snapshot is not None and tour.status != "archived"

    async def public_list(self, locale: str) -> list[PublicTourSummary]:
        tours = [t for t in await self.db.scalars(select(Tour).order_by(Tour.slug)) if self._visible(t)]
        out = []
        for tour in tours:
            full = await self._public(tour, locale)
            out.append(PublicTourSummary(**full.model_dump(include=set(PublicTourSummary.model_fields))))
        return out

    async def public_detail(self, slug: str, locale: str) -> PublicTour:
        tour = await self.db.scalar(select(Tour).where(Tour.slug == slug))
        if tour is None or not self._visible(tour):
            raise NotFoundError("Tour not found.", code="tour_not_found")
        return await self._public(tour, locale)

    async def _public(self, tour: Tour, locale: str) -> PublicTour:
        snap = tour.published_snapshot or {}
        texts = snap.get("translations", {})
        text = texts.get(locale) or next(iter(texts.values()))
        rows = await repo.all_visible_places(self.db, locale=locale, include_demo=self.settings.demo_content_visible)
        visible = {str(r.place.id): r for r in rows}
        images = await repo.public_images(self.db, [r.place.id for r in rows])
        heritage = await heritage_place_ids(self.db, self.settings, [r.place.id for r in rows])
        stops: list[PublicStop] = []
        previous_end: int | None = None
        for raw in snap.get("stops", []):
            row = visible.get(raw.get("place_id") or "")
            place = None
            if row is not None:
                cover = images.get(row.place.id)
                place = PublicStopPlace(
                    slug=row.place.slug, name=row.translation.name, short_description=row.translation.short_description,
                    latitude=float(row.place.latitude), longitude=float(row.place.longitude),
                    thumbnail=image_out(cover[0], locale, self.settings).urls["sm"] if cover else None,
                    has_heritage=row.place.id in heritage, is_demo=row.place.is_demo,
                )  # fmt: skip
            start, minutes = raw.get("start_minute"), raw.get("planned_minutes")
            gap = max(0, start - previous_end) if start is not None and previous_end is not None else 0
            previous_end = start + minutes if start is not None and minutes is not None else None
            stops.append(
                PublicStop(
                    position=raw["position"],
                    name=raw.get(f"name_{locale}") or raw.get("name_sq") or "",
                    location=raw.get(f"location_{locale}"),
                    highlights=raw.get(f"highlights_{locale}"),
                    start_minute=start,
                    planned_minutes=minutes,
                    gap_before_minutes=gap,
                    outside_city=bool(raw.get("outside_city")),
                    place=place,
                    pending_information=bool(raw.get("missing_info")) or place is None,
                )
            )
        published: datetime | None = tour.published_at
        return PublicTour(
            slug=tour.slug, locale=locale if locale in texts else next(iter(texts)), title=text["title"],
            summary=text["summary"], description=text.get("description"), min_minutes=snap.get("min_minutes"),
            max_minutes=snap.get("max_minutes"), stops=len(stops),
            available_stops=sum(1 for s in stops if s.place is not None), stop_list=stops, published_at=published,
        )  # fmt: skip
