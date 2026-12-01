"""Knowledge documents: written by editors, approved by a second person, then indexed (ADR-41).

Rules (same spirit as places, ADR-33):
* create / edit: `places.edit`. Editing an approved document takes it out of the assistant until re-approved.
* approve / archive / restore: `places.review`. Nobody approves a document they created or last edited.
* Text extraction from uploaded files returns text for the editor to check and paste; it never publishes.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import StaffPrincipal
from app.core.errors import BusinessRuleError, NotFoundError
from app.core.permissions import PLACES_EDIT, PLACES_REVIEW
from app.knowledge.indexer import reindex_document
from app.models import KnowledgeChunk, KnowledgeDocument, Place
from app.models.knowledge import DocumentStatus
from app.schemas.knowledge import DocumentIn, DocumentOut, ExtractedText
from app.services.audit import record_audit

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 200


def _now() -> datetime:
    return datetime.now(UTC)


def allowed_actions(document: KnowledgeDocument, staff: StaffPrincipal) -> list[str]:
    actions: list[str] = []
    if staff.can(PLACES_EDIT) and document.status != DocumentStatus.ARCHIVED:
        actions.append("edit")
    if staff.can(PLACES_REVIEW):
        own = staff.user.id in (document.created_by_id, document.updated_by_id)
        if document.status == DocumentStatus.DRAFT and not own:
            actions.append("approve")
        if document.status != DocumentStatus.ARCHIVED:
            actions.append("archive")
        if document.status == DocumentStatus.ARCHIVED:
            actions.append("restore")
    return actions


class KnowledgeDocumentService:
    def __init__(self, db: AsyncSession, staff: StaffPrincipal) -> None:
        self.db = db
        self.staff = staff

    async def _get(self, document_id: uuid.UUID) -> KnowledgeDocument:
        document = await self.db.get(KnowledgeDocument, document_id, populate_existing=True)
        if document is None:
            raise NotFoundError("Document not found.", code="document_not_found")
        return document

    async def _out(self, document: KnowledgeDocument) -> DocumentOut:
        await self.db.refresh(document)  # updated_at is set by the database
        chunks = await self.db.scalar(
            select(func.count()).select_from(KnowledgeChunk).where(KnowledgeChunk.document_id == document.id)
        )
        place_slug = (
            await self.db.scalar(select(Place.slug).where(Place.id == document.place_id)) if document.place_id else None
        )
        return DocumentOut(
            id=document.id,
            title=document.title,
            locale=document.locale,
            body=document.body,
            source_label=document.source_label,
            source_url=document.source_url,
            place_id=document.place_id,
            place_slug=place_slug,
            section=document.section,
            series_slug=document.series_slug,
            import_key=document.import_key,
            source_pages=document.source_pages,
            rights_note=document.rights_note,
            highlights=document.highlights or [],
            sort_order=document.sort_order,
            status=document.status,
            is_demo=document.is_demo,
            indexed_chunks=chunks or 0,
            approved_at=document.approved_at,
            updated_at=document.updated_at,
            own=self.staff.user.id in (document.created_by_id, document.updated_by_id),
            allowed_actions=allowed_actions(document, self.staff),
        )

    async def list(self) -> list[DocumentOut]:
        documents = await self.db.scalars(
            select(KnowledgeDocument).order_by(KnowledgeDocument.status, KnowledgeDocument.title)
        )
        return [await self._out(d) for d in documents]

    async def detail(self, document_id: uuid.UUID) -> DocumentOut:
        return await self._out(await self._get(document_id))

    async def _check_place(self, place_id: uuid.UUID | None) -> None:
        if place_id and not await self.db.scalar(select(Place.id).where(Place.id == place_id)):
            raise BusinessRuleError("The linked place does not exist.", code="place_not_found")

    async def create(self, data: DocumentIn) -> DocumentOut:
        await self._check_place(data.place_id)
        document = KnowledgeDocument(
            **data.model_dump(mode="json") | {"place_id": data.place_id},
            status=DocumentStatus.DRAFT,
            created_by_id=self.staff.user.id,
            updated_by_id=self.staff.user.id,
        )
        self.db.add(document)
        await self.db.flush()
        self._audit("knowledge.create", document, {"locale": document.locale})
        await self.db.commit()
        return await self._out(document)

    async def update(self, document_id: uuid.UUID, data: DocumentIn) -> DocumentOut:
        document = await self._get(document_id)
        if "edit" not in allowed_actions(document, self.staff):
            raise BusinessRuleError("Restore the document before editing it.", code="document_archived")
        await self._check_place(data.place_id)
        values = data.model_dump(mode="json") | {"place_id": data.place_id}
        changed = [k for k, v in values.items() if getattr(document, k) != v]
        if not changed:
            return await self._out(document)
        for key, value in values.items():
            setattr(document, key, value)
        was_approved = document.status == DocumentStatus.APPROVED
        document.status = DocumentStatus.DRAFT  # any change needs a fresh approval
        document.approved_by_id = document.approved_at = None
        document.updated_by_id = self.staff.user.id
        document.updated_at = _now()
        self._audit("knowledge.update", document, {"fields": changed, "was_approved": was_approved})
        await reindex_document(self.db, document)  # drafts are not indexed
        await self.db.commit()
        return await self._out(document)

    async def transition(self, document_id: uuid.UUID, action: str) -> DocumentOut:
        document = await self._get(document_id)
        if action not in allowed_actions(document, self.staff):
            own = self.staff.user.id in (document.created_by_id, document.updated_by_id)
            if action == "approve" and own:
                raise BusinessRuleError("Another approver must review your own document.", code="own_submission")
            raise BusinessRuleError(f"'{action}' is not possible now.", code="invalid_transition")
        before = document.status
        if action == "approve":
            document.status = DocumentStatus.APPROVED
            document.approved_by_id, document.approved_at = self.staff.user.id, _now()
        elif action == "archive":
            document.status = DocumentStatus.ARCHIVED
            document.approved_by_id = document.approved_at = None
        elif action == "restore":
            document.status = DocumentStatus.DRAFT
        self._audit(f"knowledge.{action}", document, {"from": before.value, "to": document.status.value})
        await reindex_document(self.db, document)  # approved: indexed; archived/draft: removed
        await self.db.commit()
        return await self._out(document)

    def _audit(self, action: str, document: KnowledgeDocument, details: dict[str, object]) -> None:
        record_audit(
            self.db,
            action=action,
            entity_type="knowledge_document",
            entity_id=document.id,
            user_id=self.staff.user.id,
            details=details,
        )


# --- text extraction ------------------------------------------------------------------------------------------


def extract_text(filename: str, content: bytes) -> ExtractedText:
    """Plain text from an uploaded file, for the editor to review. Nothing is stored."""
    if len(content) > MAX_UPLOAD_BYTES:
        raise BusinessRuleError("The file is larger than 5 MB.", code="file_too_large")
    name = filename.lower()
    if name.endswith((".txt", ".md")):
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise BusinessRuleError("The file is not UTF-8 text.", code="unsupported_encoding") from None
        return ExtractedText(text=text.replace("\r\n", "\n").strip(), pages=None, warnings=[])
    if name.endswith(".pdf"):
        return _extract_pdf(content)
    raise BusinessRuleError("Upload a .txt, .md or .pdf file.", code="unsupported_file_type")


def _extract_pdf(content: bytes) -> ExtractedText:
    try:
        from pypdf import PdfReader  # optional dependency (not installed until approved)
        from pypdf.errors import PdfReadError
    except ImportError:
        raise BusinessRuleError(
            "PDF text extraction is not installed on this server. Copy the text from the PDF and paste it instead.",
            code="pdf_extraction_unavailable",
        ) from None
    import io

    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            raise BusinessRuleError("The PDF is password-protected.", code="pdf_encrypted")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise BusinessRuleError(f"The PDF has more than {MAX_PDF_PAGES} pages.", code="pdf_too_long")
        pages = [page.extract_text() or "" for page in reader.pages]
    except PdfReadError:
        raise BusinessRuleError("The PDF could not be read.", code="pdf_unreadable") from None
    warnings = ["no_text_found"] if not any(p.strip() for p in pages) else []
    return ExtractedText(text="\n\n".join(p.strip() for p in pages if p.strip()), pages=len(pages), warnings=warnings)
