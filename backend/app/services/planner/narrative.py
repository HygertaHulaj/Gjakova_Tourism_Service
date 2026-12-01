"""AI-written words around a deterministic plan (Phase 13, ADR-42).

The planner decides everything that matters: places, order, times, feasibility. The model only writes an intro,
one short text per stop and a closing line. Its output is accepted only if:

* it covers exactly the plan's stops, in the plan's order (no added, dropped or reordered destinations);
* every number in it (times, minutes, years, prices) appears in the data it was given;
* it names no other known place (published places not in the plan) and contains no links.

Otherwise no text is shown and the plan stands on its own. Accepted texts are cached in memory per identical plan
data, so the same plan does not cost tokens twice.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts import PLAN_NARRATIVE, PlanNarrative
from app.ai.service import AIService
from app.knowledge.assistant import number_forms, numbers_in
from app.knowledge.text import fold
from app.models import Category, CategoryTranslation, Place, PlaceTranslation
from app.models.enums import ContentStatus
from app.schemas.planner import PlanOut, PlanRequest

logger = logging.getLogger("stacknova.planner.narrative")

Notice = Literal["ai_off", "ai_unavailable", "unverified", "no_stops"]
DESCRIPTION_CHARS = 700
CACHE_SIZE = 256
CACHE_SECONDS = 6 * 3600


@dataclass(frozen=True)
class Narrative:
    intro: str
    stops: list[tuple[str, str]]  # (slug, text) in plan order
    closing: str


@dataclass(frozen=True)
class NarrativeResult:
    narrative: Narrative | None
    notice: Notice | None


class NarrativeCache:
    """Small in-process LRU with expiry (per API process; losing it only costs a new AI call)."""

    def __init__(self, size: int = CACHE_SIZE, seconds: float = CACHE_SECONDS) -> None:
        self.size, self.seconds = size, seconds
        self._items: OrderedDict[str, tuple[float, Narrative]] = OrderedDict()

    def get(self, key: str) -> Narrative | None:
        item = self._items.get(key)
        if item is None or time.monotonic() - item[0] > self.seconds:
            self._items.pop(key, None)
            return None
        self._items.move_to_end(key)
        return item[1]

    def put(self, key: str, value: Narrative) -> None:
        self._items[key] = (time.monotonic(), value)
        self._items.move_to_end(key)
        while len(self._items) > self.size:
            self._items.popitem(last=False)


# --- checks (pure) ------------------------------------------------------------------------------------------------


def check_narrative(reply: PlanNarrative, *, slugs: list[str], data_text: str, other_names: list[str]) -> str | None:
    """The reason the text must not be shown, or None if it passes every check."""
    if [s.slug for s in reply.stops] != slugs:
        return "stops_mismatch"
    texts = [reply.intro, reply.closing, *(s.text for s in reply.stops)]
    if any(not t.strip() for t in texts):
        return "empty_text"
    combined = " ".join(texts)
    lowered = combined.lower()
    if "http" in lowered or "www." in lowered:
        return "link"
    allowed: set[str] = set()
    for token in numbers_in(data_text):
        allowed |= number_forms(token)
    if any(not number_forms(token) & allowed for token in numbers_in(combined)):
        return "unsupported_number"
    folded = f" {fold(combined)} "
    for name in other_names:
        if len(name) >= 4 and fold(name) in folded:
            return "other_place"
    return None


def _clock(value: Any) -> str:
    return str(value.strftime("%H:%M"))


# --- service ------------------------------------------------------------------------------------------------------


class NarrativeService:
    def __init__(self, db: AsyncSession, ai: AIService, cache: NarrativeCache, *, include_demo: bool) -> None:
        self.db = db
        self.ai = ai
        self.cache = cache
        self.include_demo = include_demo

    async def narrate(self, plan: PlanOut, request: PlanRequest, locale: str) -> NarrativeResult:
        if not plan.stops:
            return NarrativeResult(None, "no_stops")
        if not self.ai.enabled:
            return NarrativeResult(None, "ai_off")

        data = await self._data(plan, request, locale)
        slugs = [s.place.slug for s in plan.stops]
        key = hashlib.sha256(
            json.dumps(
                [PLAN_NARRATIVE.version, self.ai.provider.model, data], sort_keys=True, ensure_ascii=False
            ).encode()
        ).hexdigest()
        cached = self.cache.get(key)
        if cached is not None:
            self._log("cached")
            return NarrativeResult(cached, None)

        generation = await self.ai.generate_or_none(PLAN_NARRATIVE, data)
        if generation is None:
            self._log("ai_unavailable")
            return NarrativeResult(None, "ai_unavailable")
        reply: PlanNarrative = generation.output
        problem = check_narrative(
            reply,
            slugs=slugs,
            data_text=json.dumps(data, ensure_ascii=False),
            other_names=await self._other_names(slugs, locale),
        )
        if problem:
            self._log("rejected", reason=problem)
            return NarrativeResult(None, "unverified")

        narrative = Narrative(
            intro=reply.intro.strip(),
            stops=[(s.slug, s.text.strip()) for s in reply.stops],
            closing=reply.closing.strip(),
        )
        self.cache.put(key, narrative)
        self._log("ok")
        return NarrativeResult(narrative, None)

    async def _data(self, plan: PlanOut, request: PlanRequest, locale: str) -> dict[str, Any]:
        slugs = [s.place.slug for s in plan.stops]
        rows = await self.db.execute(
            select(Place.slug, PlaceTranslation.short_description, PlaceTranslation.description)
            .join(PlaceTranslation, PlaceTranslation.place_id == Place.id)
            .where(Place.slug.in_(slugs), PlaceTranslation.locale == locale)
        )
        descriptions = {
            slug: " ".join(p for p in (short, long_ or "") if p)[:DESCRIPTION_CHARS] for slug, short, long_ in rows
        }
        interests: list[str] = []
        if request.categories:
            names = await self.db.execute(
                select(Category.slug, CategoryTranslation.name)
                .join(CategoryTranslation, CategoryTranslation.category_id == Category.id)
                .where(Category.slug.in_(request.categories), CategoryTranslation.locale == locale)
            )
            interests = sorted(name for _, name in names)
        start = {"centre": "town centre", "location": "the visitor's location", "place": "a place"}[
            plan.assumptions.start_label
        ]
        return {
            "language": locale,
            "interests": interests or ["everything"],
            "pace": request.pace,
            "wheelchair_needed": request.wheelchair,
            "start": start,
            "starts_at": _clock(plan.start_at),
            "ends_at": _clock(plan.end_at),
            "stops": [
                {
                    "slug": s.place.slug,
                    "name": s.place.name,
                    "category": s.place.category,
                    "walk_minutes": s.travel.minutes,
                    "wait_minutes": s.wait_minutes,
                    "visit_from": _clock(s.visit_start_at),
                    "visit_until": _clock(s.depart_at),
                    "visit_minutes": s.visit_minutes,
                    "description": descriptions.get(s.place.slug, ""),
                }
                for s in plan.stops
            ],
        }

    async def _other_names(self, slugs: list[str], locale: str) -> list[str]:
        """Names of published places that are not in this plan (in any language): the text must not name them."""
        query = (
            select(PlaceTranslation.name)
            .join(Place, Place.id == PlaceTranslation.place_id)
            .where(Place.status == ContentStatus.PUBLISHED, Place.slug.not_in(slugs))
        )
        if not self.include_demo:
            query = query.where(Place.is_demo.is_(False))
        planned = set(
            await self.db.scalars(
                select(PlaceTranslation.name)
                .join(Place, Place.id == PlaceTranslation.place_id)
                .where(Place.slug.in_(slugs))
            )
        )
        # A name shared with a planned place (e.g. "Ura") is not evidence of another destination.
        return sorted({n for n in await self.db.scalars(query) if n not in planned})

    @staticmethod
    def _log(outcome: str, *, reason: str | None = None) -> None:
        logger.info("plan_narrative", extra={"outcome": outcome, "reason": reason})
