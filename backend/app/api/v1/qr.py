"""QR codes: the public resolver used by printed signs, and staff management (permission qr.manage)."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.core.auth import StaffPrincipal, require_permission
from app.core.dependencies import AppSettings, DbSession
from app.core.permissions import QR_MANAGE
from app.schemas.common import ERROR_RESPONSES, NOT_FOUND_RESPONSE
from app.schemas.qr import QRCodeOut, QRCreateIn, QRListOut, QRPlaceOption, QRResolveOut, QRUpdateIn
from app.services import qr_service
from app.services.qr_service import QRAdminService

public_router = APIRouter(prefix="/public", tags=["public"], responses=ERROR_RESPONSES)
admin_router = APIRouter(prefix="/admin/qr", tags=["admin: QR codes"], responses=ERROR_RESPONSES)

QRManager = Annotated[StaffPrincipal, Depends(require_permission(QR_MANAGE))]
# Accepts upper case too: codes may be typed by hand from a sign.
CodeParam = Annotated[str, Path(pattern=r"^[23456789abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ]{6,12}$")]


@public_router.get(
    "/qr/{code}", response_model=QRResolveOut, summary="Resolve a scanned QR code", responses=NOT_FOUND_RESPONSE
)
async def resolve_qr(code: CodeParam, db: DbSession, settings: AppSettings, response: Response) -> QRResolveOut:
    """Never cached: each call is one scan (counted anonymously), and the target may change at any time."""
    response.headers["Cache-Control"] = "no-store"
    return await qr_service.resolve(db, settings, code)


@admin_router.get("", response_model=QRListOut, summary="All QR codes with what a scan shows now")
async def list_codes(staff: QRManager, db: DbSession, settings: AppSettings) -> QRListOut:
    return await QRAdminService(db, settings, staff).list_all()


@admin_router.get("/place-options", response_model=list[QRPlaceOption], summary="Places a code can point to")
async def place_options(staff: QRManager, db: DbSession, settings: AppSettings) -> list[QRPlaceOption]:
    return await QRAdminService(db, settings, staff).place_options()


@admin_router.post("", response_model=QRCodeOut, status_code=status.HTTP_201_CREATED, summary="Create a QR code")
async def create_code(staff: QRManager, body: QRCreateIn, db: DbSession, settings: AppSettings) -> QRCodeOut:
    return await QRAdminService(db, settings, staff).create(body)


@admin_router.patch("/{qr_id}", response_model=QRCodeOut, summary="Re-point, relabel, (de)activate, mark installed")
async def update_code(
    staff: QRManager, qr_id: uuid.UUID, body: QRUpdateIn, db: DbSession, settings: AppSettings
) -> QRCodeOut:
    return await QRAdminService(db, settings, staff).update(qr_id, body)


@admin_router.get(
    "/{qr_id}/image.{kind}",
    summary="QR image: SVG for print, PNG for screens",
    responses={200: {"content": {"image/svg+xml": {}, "image/png": {}}}},
)
async def image(
    staff: QRManager,
    qr_id: uuid.UUID,
    kind: Literal["svg", "png"],
    db: DbSession,
    settings: AppSettings,
    scale: Annotated[int, Query(ge=1, le=40)] = 10,
    download: bool = False,
) -> Response:
    qr = await QRAdminService(db, settings, staff).get(qr_id)
    content = qr_service.render(settings, qr.code, kind, scale)
    # Files made while the site address is not final are named so nobody mistakes them for print-ready artwork.
    suffix = "" if settings.qr_printable else "-TEST-NOT-FOR-PRINT"
    headers = {"Cache-Control": "no-store"}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="qr-{qr.code}{suffix}.{kind}"'
    media_type = "image/svg+xml" if kind == "svg" else "image/png"
    return Response(content=content, media_type=media_type, headers=headers)
