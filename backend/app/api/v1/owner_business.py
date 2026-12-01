"""Owner-only listing, version history and private image endpoints."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from starlette.concurrency import run_in_threadpool

from app.api.v1.owner_auth import owner_access, throttle
from app.core.auth import SAFE_METHODS
from app.core.dependencies import AppSettings, DbSession
from app.core.errors import BusinessRuleError
from app.core.owner_auth import CurrentOwner
from app.schemas.common import Page
from app.schemas.owner_business import (
    BusinessDetail,
    BusinessOptions,
    BusinessSummary,
    BusinessWrite,
    ExpectedRevision,
    SubmissionDetail,
)
from app.services.images import process_image
from app.services.owner_business import OwnerBusinessService, image_limit

router = APIRouter(prefix="/owner", tags=["owner"], dependencies=[Depends(owner_access)])


def owner_business(db: DbSession, settings: AppSettings, owner: CurrentOwner, request: Request) -> OwnerBusinessService:
    if request.method not in SAFE_METHODS:
        throttle(request.app.state.owner_mutation_limiter, str(owner.user_id))
    return OwnerBusinessService(db, settings, owner)


Service = Annotated[OwnerBusinessService, Depends(owner_business)]
Revision = Annotated[int, Query(ge=1)]


@router.get("/business-options")
async def options(service: Service) -> BusinessOptions:
    return await service.options()


@router.get("/businesses")
async def businesses(
    service: Service, page: Annotated[int, Query(ge=1)] = 1, size: Annotated[int, Query(ge=1, le=50)] = 20
) -> Page[BusinessSummary]:
    return await service.list_businesses(page, size)


@router.post("/businesses", status_code=201)
async def create(service: Service) -> SubmissionDetail:
    return await service.create()


@router.get("/businesses/{business_id}")
async def business(service: Service, business_id: uuid.UUID) -> BusinessDetail:
    return await service.business(business_id)


@router.post("/businesses/{business_id}/submissions", status_code=201)
async def propose(service: Service, business_id: uuid.UUID) -> SubmissionDetail:
    return await service.propose(business_id)


@router.get("/submissions/{request_id}")
async def submission(service: Service, request_id: uuid.UUID) -> SubmissionDetail:
    return await service.get(request_id)


@router.put("/submissions/{request_id}")
async def update(service: Service, request_id: uuid.UUID, body: BusinessWrite) -> SubmissionDetail:
    return await service.update(request_id, body.revision, body.draft)


@router.post("/submissions/{request_id}/submit")
async def submit(service: Service, request_id: uuid.UUID, body: ExpectedRevision) -> SubmissionDetail:
    return await service.submit(request_id, body.revision)


@router.post(
    "/submissions/{request_id}/assets",
    status_code=201,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def upload(
    service: Service, request_id: uuid.UUID, revision: Revision, request: Request, settings: AppSettings
) -> SubmissionDetail:
    """Stream one raw image after authorization, then decode and re-encode it privately."""
    throttle(request.app.state.owner_upload_limiter, str(service.owner.user_id))
    await service.editable(request_id, revision, lock=False)
    maximum = image_limit(settings)
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > maximum:
            raise BusinessRuleError("The photo exceeds the upload size limit.", code="file_too_large")
        content.extend(chunk)
    image = await run_in_threadpool(process_image, bytes(content), max_bytes=maximum)
    return await service.upload(request_id, revision, image)


@router.get("/submissions/{request_id}/assets/{asset_id}", response_class=Response)
async def image(
    service: Service, request_id: uuid.UUID, asset_id: uuid.UUID, variant: Literal["sm", "md", "lg"] = "md"
) -> Response:
    return Response(
        await service.read_image(request_id, asset_id, variant),
        media_type="image/webp",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.delete("/submissions/{request_id}/assets/{asset_id}")
async def unlink(service: Service, request_id: uuid.UUID, asset_id: uuid.UUID, revision: Revision) -> SubmissionDetail:
    return await service.unlink(request_id, asset_id, revision)
