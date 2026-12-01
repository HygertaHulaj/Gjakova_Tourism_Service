"""Known-questions evaluation of the assistant (Phase 12) on the FICTIONAL dataset in eval_dataset.json.

`seed_dataset` writes the fictional places/documents into the given session (callers roll back afterwards; they
are marked as demo content so they can never be shown in production). `evaluate` asks every question and scores:

* retrieval: the expected source is among the sources shown; facts appear in the sources' text;
* answer (AI mode only): the expected facts appear in the answer;
* unanswerable questions: no source is shown and nothing is answered.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.knowledge.assistant import AssistantAnswer, AssistantService
from app.knowledge.indexer import reindex_document, reindex_place
from app.models import (
    Category,
    CategoryTranslation,
    KnowledgeDocument,
    OpeningHours,
    Place,
    PlaceTranslation,
)
from app.models.enums import ContentStatus, OpeningHoursMode, WheelchairAccess
from app.models.knowledge import DocumentStatus

DATASET_PATH = Path(__file__).with_name("eval_dataset.json")


def load_dataset() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    return data


def _hhmm(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


@dataclass
class Seeded:
    places: dict[str, Place] = field(default_factory=dict)
    documents: dict[str, KnowledgeDocument] = field(default_factory=dict)


async def seed_dataset(db: AsyncSession, data: dict[str, Any] | None = None) -> Seeded:
    data = data or load_dataset()
    now = datetime.now(UTC)
    categories: dict[str, Category] = {}
    for c in data["categories"]:
        category = Category(slug=c["slug"])
        category.translations = [
            CategoryTranslation(locale="sq", name=c["sq"]),
            CategoryTranslation(locale="en", name=c["en"]),
        ]
        db.add(category)
        categories[c["slug"]] = category
    await db.flush()

    seeded = Seeded()
    for p in data["places"]:
        place = Place(
            slug=p["slug"],
            category_id=categories[p["category"]].id,
            latitude=Decimal("42.380000"),
            longitude=Decimal("20.430000"),
            visit_duration_minutes=p["visit_minutes"],
            is_free=p["is_free"],
            admission_fee=Decimal(p["fee"]) if p["fee"] else None,
            wheelchair_access=WheelchairAccess(p["wheelchair"]),
            opening_hours_mode=OpeningHoursMode(p["mode"]),
            phone=p["phone"],
            status=ContentStatus.PUBLISHED,
            is_demo=True,  # fictional: never visible in production
            approved_at=now,
            published_at=now,
        )
        place.translations = [
            PlaceTranslation(
                locale=locale,
                name=t["name"],
                short_description=t["short"],
                description=t["description"],
                history=t["history"],
                address=t["address"],
                price_notes=t["price_notes"],
                accessibility_notes=t["accessibility_notes"],
            )
            for locale, t in p["texts"].items()
        ]
        place.opening_hours = [OpeningHours(weekday=d, opens_at=_hhmm(o), closes_at=_hhmm(c)) for d, o, c in p["hours"]]
        db.add(place)
        await db.flush()
        await reindex_place(db, place.id)
        seeded.places[p["slug"]] = place

    for d in data["documents"]:
        document = KnowledgeDocument(
            title=d["title"],
            locale=d["locale"],
            body=d["body"],
            source_label=d["source_label"],
            status=DocumentStatus.APPROVED,
            is_demo=True,
            approved_at=now,
        )
        db.add(document)
        await db.flush()
        await reindex_document(db, document)
        seeded.documents[d["key"]] = document
    return seeded


@dataclass(frozen=True)
class QuestionResult:
    lang: str
    question: str
    expected_source: str | None
    mode: str
    notice: str | None
    source_found: bool  # expected source shown (or, if none expected, nothing shown)
    facts_in_sources: bool
    facts_in_answer: bool | None  # None unless an AI answer was given
    answer: str | None

    @property
    def passed(self) -> bool:
        if self.expected_source is None:
            return self.source_found and self.mode in ("none", "search") and self.answer is None
        return self.source_found and self.facts_in_sources and self.facts_in_answer is not False


def _source_keys(result: AssistantAnswer, seeded: Seeded) -> set[str]:
    doc_keys = {d.title: key for key, d in seeded.documents.items()}
    keys = {s.place_slug for s in result.sources if s.type == "place" and s.place_slug}
    for s in result.sources:
        if s.type == "document":
            title = s.title.split(":")[0]
            if title in doc_keys:
                keys.add(f"doc:{doc_keys[title]}")
    return keys


async def evaluate(
    service: AssistantService, seeded: Seeded, data: dict[str, Any] | None = None
) -> list[QuestionResult]:
    data = data or load_dataset()
    results = []
    for item in data["questions"]:
        result = await service.ask(item["q"], item["lang"])
        expected = item["source"]
        shown = _source_keys(result, seeded)
        source_found = (expected in shown) if expected else not result.sources
        text = " ".join(s.snippet for s in result.sources)
        full = " ".join(getattr(s, "content", "") for s in result.sources)
        facts_in_sources = all(f.lower() in (full or text).lower() for f in item["facts"])
        facts_in_answer = None
        if result.mode == "ai" and result.answer is not None:
            facts_in_answer = all(f.lower() in result.answer.lower() for f in item["facts"])
        results.append(
            QuestionResult(
                lang=item["lang"],
                question=item["q"],
                expected_source=expected,
                mode=result.mode,
                notice=result.notice,
                source_found=source_found,
                facts_in_sources=facts_in_sources,
                facts_in_answer=facts_in_answer,
                answer=result.answer,
            )
        )
    return results
