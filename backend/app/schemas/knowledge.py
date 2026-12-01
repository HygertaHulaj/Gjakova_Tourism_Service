import uuid
from datetime import datetime
from typing import Literal, get_args

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.knowledge import DOCUMENT_SECTIONS, SLUG_PATTERN, DocumentStatus

Section = Literal["history", "architecture", "exhibitions", "crafts", "artifacts", "textiles", "household", "festival"]
if set(get_args(Section)) != set(DOCUMENT_SECTIONS):  # keep the schema and the database check in step
    raise RuntimeError("Section values differ from DOCUMENT_SECTIONS")


class Highlight(BaseModel):
    """One highlighted object or fact, e.g. a catalogued instrument, with its catalogue page."""

    title: str = Field(min_length=1, max_length=200)
    detail: str | None = Field(default=None, max_length=1000)
    pages: str | None = Field(default=None, max_length=60)

    @field_validator("title", "detail", "pages")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class DocumentIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    locale: Literal["sq", "en"]
    body: str = Field(min_length=20, max_length=50_000, description="Plain text or simple Markdown (# headings)")
    source_label: str = Field(
        min_length=3, max_length=300, description="Where the information comes from, shown to visitors"
    )
    source_url: str | None = Field(default=None, max_length=500, pattern=r"^https?://\S+$")
    place_id: uuid.UUID | None = None
    # Heritage metadata: optional. A document with a section appears on the visitor heritage/festival page
    # (after approval). Festival overviews name their series; museum sections link the museum place.
    section: Section | None = None
    series_slug: str | None = Field(default=None, max_length=120, pattern=SLUG_PATTERN)
    source_pages: str | None = Field(default=None, max_length=100)
    rights_note: str | None = Field(default=None, max_length=500)
    highlights: list[Highlight] = Field(default_factory=list, max_length=40)
    sort_order: int = Field(default=0, ge=0, le=100)

    @field_validator("title", "body", "source_label")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()

    @field_validator("source_pages", "rights_note", "series_slug")
    @classmethod
    def _blank_is_none(cls, value: str | None) -> str | None:
        return (value.strip() or None) if value is not None else None

    @model_validator(mode="after")
    def _festival_has_series(self) -> "DocumentIn":
        if self.section == "festival" and not self.series_slug:
            raise ValueError("A festival overview needs the festival's series slug.")
        return self


class DocumentOut(BaseModel):
    id: uuid.UUID
    title: str
    locale: str
    body: str
    source_label: str
    source_url: str | None
    place_id: uuid.UUID | None
    place_slug: str | None
    section: str | None
    series_slug: str | None
    import_key: str | None = Field(description="Set for drafts created by a content import")
    source_pages: str | None
    rights_note: str | None
    highlights: list[Highlight]
    sort_order: int
    status: DocumentStatus
    is_demo: bool
    indexed_chunks: int = Field(description="Search chunks the assistant can use (0 unless approved)")
    approved_at: datetime | None
    updated_at: datetime
    own: bool = Field(description="Created or last edited by the current user (cannot approve it)")
    allowed_actions: list[str]


class DocumentAction(BaseModel):
    action: Literal["approve", "archive", "restore"]


class ExtractedText(BaseModel):
    text: str
    pages: int | None
    warnings: list[str]


class SearchHitOut(BaseModel):
    title: str
    kind: str
    locale: str
    score: float
    place_id: uuid.UUID | None
    document_id: uuid.UUID | None
    content: str


class ReindexOut(BaseModel):
    places: int
    documents: int
    chunks: int


# --- public assistant ---------------------------------------------------------------------------------------------


class AssistantIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class AssistantSourceOut(BaseModel):
    id: str
    type: Literal["place", "document"]
    title: str
    place_slug: str | None
    place_name: str | None
    source_label: str | None
    source_url: str | None
    snippet: str
    locale: str = Field(description="Language of the source (may differ from the answer for documents)")
    is_demo: bool


class AssistantOut(BaseModel):
    mode: Literal["ai", "search", "none"] = Field(
        description="ai: short answer written from the sources; search: matching verified sources only; "
        "none: no verified information found"
    )
    answer: str | None
    sources: list[AssistantSourceOut]
    notice: Literal["ai_off", "ai_unavailable", "not_in_sources", "unverified_answer"] | None
