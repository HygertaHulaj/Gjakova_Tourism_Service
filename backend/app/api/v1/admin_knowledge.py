"""Knowledge documents for the visitor assistant, index maintenance and a search test for staff (ADR-41)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile

from app.core.auth import StaffPrincipal, require_any_permission, require_permission
from app.core.dependencies import AppSettings, DbSession
from app.core.permissions import AI_MANAGE, PLACES_EDIT, PLACES_REVIEW
from app.knowledge.documents import MAX_UPLOAD_BYTES, KnowledgeDocumentService, extract_text
from app.knowledge.indexer import rebuild_all
from app.knowledge.retrieval import search
from app.schemas.knowledge import DocumentAction, DocumentIn, DocumentOut, ExtractedText, ReindexOut, SearchHitOut
from app.services.audit import record_audit

router = APIRouter(prefix="/admin/knowledge", tags=["admin: knowledge"])

Reader = Annotated[StaffPrincipal, Depends(require_any_permission(PLACES_EDIT, PLACES_REVIEW, AI_MANAGE))]
Editor = Annotated[StaffPrincipal, Depends(require_permission(PLACES_EDIT))]
Reviewer = Annotated[StaffPrincipal, Depends(require_permission(PLACES_REVIEW))]
Maintainer = Annotated[StaffPrincipal, Depends(require_any_permission(PLACES_REVIEW, AI_MANAGE))]


@router.get("/documents", response_model=list[DocumentOut], summary="All knowledge documents")
async def list_documents(staff: Reader, db: DbSession) -> list[DocumentOut]:
    return await KnowledgeDocumentService(db, staff).list()


@router.post("/documents", response_model=DocumentOut, status_code=201, summary="Create a draft document")
async def create_document(body: DocumentIn, staff: Editor, db: DbSession) -> DocumentOut:
    return await KnowledgeDocumentService(db, staff).create(body)


@router.get("/documents/{document_id}", response_model=DocumentOut, summary="One document")
async def get_document(document_id: uuid.UUID, staff: Reader, db: DbSession) -> DocumentOut:
    return await KnowledgeDocumentService(db, staff).detail(document_id)


@router.put(
    "/documents/{document_id}",
    response_model=DocumentOut,
    summary="Edit a document (an approved one goes back to draft until approved again)",
)
async def update_document(document_id: uuid.UUID, body: DocumentIn, staff: Editor, db: DbSession) -> DocumentOut:
    return await KnowledgeDocumentService(db, staff).update(document_id, body)


@router.post(
    "/documents/{document_id}/workflow",
    response_model=DocumentOut,
    summary="Approve (another person than the author), archive or restore",
)
async def document_workflow(
    document_id: uuid.UUID, body: DocumentAction, staff: Reviewer, db: DbSession
) -> DocumentOut:
    return await KnowledgeDocumentService(db, staff).transition(document_id, body.action)


@router.post(
    "/extract",
    response_model=ExtractedText,
    summary="Text from a .txt, .md or .pdf file, for the editor to check (nothing is stored)",
)
async def extract(_: Editor, file: Annotated[UploadFile, File()]) -> ExtractedText:
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    return extract_text(file.filename or "", content)


@router.post("/reindex", response_model=ReindexOut, summary="Rebuild the whole search index")
async def reindex(staff: Maintainer, db: DbSession) -> ReindexOut:
    counts = await rebuild_all(db)
    record_audit(db, action="knowledge.reindex", entity_type="knowledge_index", user_id=staff.user.id, details=counts)
    await db.commit()
    return ReindexOut(**counts)


@router.get("/search", response_model=list[SearchHitOut], summary="Test what the assistant would find (no AI)")
async def search_test(
    _: Reader,
    db: DbSession,
    settings: AppSettings,
    q: Annotated[str, Query(min_length=2, max_length=500)],
    lang: Annotated[str, Query(pattern="^(sq|en)$")] = "sq",
) -> list[SearchHitOut]:
    hits = await search(db, q, locale=lang, include_demo=settings.demo_content_visible, limit=10)
    return [
        SearchHitOut(
            title=h.title,
            kind=h.kind,
            locale=h.locale,
            score=h.score,
            place_id=h.place_id,
            document_id=h.document_id,
            content=h.content,
        )
        for h in hits
    ]
