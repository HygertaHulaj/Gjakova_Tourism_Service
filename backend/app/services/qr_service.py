"""Location QR codes (ADR-8, ADR-37).

A printed code encodes `<PUBLIC_BASE_URL>/q/<code>` and never changes. Staff can re-point it to another place or
switch it off. A visitor scanning it always gets a page: the place, or a friendly explanation.
"""

import secrets
import uuid
from datetime import UTC, datetime
from io import BytesIO

import segno
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import StaffPrincipal
from app.core.config import Settings
from app.core.errors import BusinessRuleError, NotFoundError
from app.models import Category, Place, PlaceTranslation, QRCode
from app.models.enums import ContentStatus
from app.repositories.public_content import visible_places_filter
from app.schemas.qr import (
    QRCodeOut,
    QRCreateIn,
    QRListOut,
    QRPlaceOption,
    QRPlaceRef,
    QRResolveOut,
    QRTargetState,
    QRUpdateIn,
)
from app.services.audit import record_audit

# Same alphabet as the database CHECK constraint: no 0/o, 1/l/i, so a code can be typed from a worn sign.
ALPHABET = "23456789abcdefghjkmnpqrstuvwxyz"
CODE_LENGTH = 8  # 31^8 ≈ 8.5e11 codes: not guessable by enumeration at any useful rate
# Error correction "Q" restores up to ~25% of a damaged code: outdoor signs get scratched, stained and faded.
ERROR_CORRECTION = "q"


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def qr_url(settings: Settings, code: str) -> str:
    return f"{settings.public_base_url}/q/{code}"


def render(settings: Settings, code: str, kind: str, scale: int) -> bytes:
    """SVG (vector, for print shops) or PNG. The quiet zone (border of 4 modules) is required by scanners."""
    qr = segno.make(qr_url(settings, code), error=ERROR_CORRECTION, micro=False)
    out = BytesIO()
    if kind == "svg":
        qr.save(out, kind="svg", scale=scale, border=4, dark="#000000", light="#ffffff", xmldecl=False,
                title=f"QR {code}")  # fmt: skip
    else:
        qr.save(out, kind="png", scale=scale, border=4, dark="#000000", light="#ffffff")
    return out.getvalue()


async def _is_visible(db: AsyncSession, place_id: uuid.UUID, settings: Settings) -> bool:
    """Visible to the public in at least one language (published, active category, demo rules)."""
    query = (
        select(Place.id)
        .join(Category, Category.id == Place.category_id)
        .where(
            Place.id == place_id,
            visible_places_filter(include_demo=settings.demo_content_visible),
            Category.is_active.is_(True),
        )
    )
    return await db.scalar(query) is not None


async def resolve(db: AsyncSession, settings: Settings, raw_code: str) -> QRResolveOut:
    """Public: what a scan should show. Counts the scan anonymously (no IP, device or visitor data)."""
    code = raw_code.strip().lower()
    qr = await db.scalar(select(QRCode).where(QRCode.code == code))
    if qr is None:
        raise NotFoundError("This code is not known.", code="qr_not_found")
    await db.execute(
        update(QRCode).where(QRCode.id == qr.id).values(scan_count=QRCode.scan_count + 1, last_scanned_at=utcnow())
    )
    await db.commit()

    if not qr.is_active:
        return QRResolveOut(code=code, status="inactive", place_slug=None)
    if qr.place_id is None or not await _is_visible(db, qr.place_id, settings):
        return QRResolveOut(code=code, status="unavailable", place_slug=None)
    slug = await db.scalar(select(Place.slug).where(Place.id == qr.place_id))
    return QRResolveOut(code=code, status="active", place_slug=slug)


class QRAdminService:
    def __init__(self, db: AsyncSession, settings: Settings, staff: StaffPrincipal) -> None:
        self.db = db
        self.settings = settings
        self.staff = staff

    async def _names(self, place_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        """Albanian name (fallback English) per place."""
        if not place_ids:
            return {}
        rows = await self.db.execute(
            select(PlaceTranslation.place_id, PlaceTranslation.locale, PlaceTranslation.name).where(
                PlaceTranslation.place_id.in_(place_ids)
            )
        )
        names: dict[uuid.UUID, dict[str, str]] = {}
        for place_id, locale, name in rows:
            names.setdefault(place_id, {})[locale] = name
        return {pid: n.get("sq") or n.get("en") or "" for pid, n in names.items()}

    async def _out(self, qrs: list[QRCode]) -> list[QRCodeOut]:
        place_ids = [q.place_id for q in qrs if q.place_id]
        places = {p.id: p for p in (await self.db.scalars(select(Place).where(Place.id.in_(place_ids)))).all()}
        names = await self._names(list(places))
        visible = {pid for pid in places if await _is_visible(self.db, pid, self.settings)}
        out = []
        for qr in qrs:
            place = places.get(qr.place_id) if qr.place_id else None
            state: QRTargetState
            if not qr.is_active:
                state = "inactive"
            elif place is None:
                state = "no_place"
            elif place.id not in visible:
                state = "place_not_public"
            else:
                state = "live"
            out.append(
                QRCodeOut(
                    id=qr.id,
                    code=qr.code,
                    url=qr_url(self.settings, qr.code),
                    label=qr.label,
                    is_active=qr.is_active,
                    is_demo=qr.is_demo,
                    place=QRPlaceRef(
                        id=place.id, slug=place.slug, name=names.get(place.id, place.slug), status=place.status
                    )
                    if place
                    else None,
                    target_state=state,
                    installed_at=qr.installed_at,
                    deactivated_at=qr.deactivated_at,
                    scan_count=qr.scan_count,
                    last_scanned_at=qr.last_scanned_at,
                    created_at=qr.created_at,
                )
            )
        return out

    async def list_all(self) -> QRListOut:
        qrs = list((await self.db.scalars(select(QRCode).order_by(QRCode.created_at.desc(), QRCode.code))).all())
        return QRListOut(
            base_url=self.settings.public_base_url, printable=self.settings.qr_printable, items=await self._out(qrs)
        )

    async def get(self, qr_id: uuid.UUID) -> QRCode:
        qr = await self.db.get(QRCode, qr_id)
        if qr is None:
            raise NotFoundError("QR code not found.", code="qr_not_found")
        return qr

    async def one(self, qr_id: uuid.UUID) -> QRCodeOut:
        return (await self._out([await self.get(qr_id)]))[0]

    async def _check_place(self, place_id: uuid.UUID | None) -> None:
        if place_id is not None and await self.db.get(Place, place_id) is None:
            raise BusinessRuleError("Unknown place.", code="unknown_place")

    async def create(self, data: QRCreateIn) -> QRCodeOut:
        await self._check_place(data.place_id)
        for _ in range(5):  # a collision is astronomically unlikely; retry rather than fail
            qr = QRCode(
                code=new_code(),
                place_id=data.place_id,
                label=(data.label or "").strip() or None,
                created_by_id=self.staff.user.id,
            )
            self.db.add(qr)
            try:
                await self.db.flush()
                break
            except IntegrityError:
                await self.db.rollback()
        else:  # pragma: no cover
            raise BusinessRuleError("Could not create a unique code. Try again.", code="qr_code_collision")
        record_audit(
            self.db, action="qr.create", entity_type="qr_code", entity_id=qr.id, user_id=self.staff.user.id,
            details={"place_id": str(data.place_id) if data.place_id else None},
        )  # fmt: skip
        await self.db.commit()
        await self.db.refresh(qr, attribute_names=["created_at"])
        return await self.one(qr.id)

    async def update(self, qr_id: uuid.UUID, data: QRUpdateIn) -> QRCodeOut:
        qr = await self.get(qr_id)
        changes = data.model_dump(exclude_unset=True)
        details: dict[str, object] = {}
        if "place_id" in changes and changes["place_id"] != qr.place_id:
            await self._check_place(changes["place_id"])
            details["place_id"] = {"from": str(qr.place_id) if qr.place_id else None,
                                   "to": str(changes["place_id"]) if changes["place_id"] else None}  # fmt: skip
            qr.place_id = changes["place_id"]
        if "label" in changes:
            qr.label = (changes["label"] or "").strip() or None
            details["label"] = True
        if "is_active" in changes and changes["is_active"] is not None and changes["is_active"] != qr.is_active:
            qr.is_active = changes["is_active"]
            qr.deactivated_at = None if qr.is_active else utcnow()
            details["is_active"] = qr.is_active
        if "installed_at" in changes:
            qr.installed_at = changes["installed_at"]
            details["installed_at"] = changes["installed_at"].isoformat() if changes["installed_at"] else None
        if details:
            record_audit(
                self.db, action="qr.update", entity_type="qr_code", entity_id=qr.id, user_id=self.staff.user.id,
                details=details,
            )  # fmt: skip
            await self.db.commit()
        return await self.one(qr.id)

    async def place_options(self) -> list[QRPlaceOption]:
        """Every non-archived place, for the "points to" picker (admins don't hold content permissions)."""
        name = (
            select(PlaceTranslation.name)
            .where(PlaceTranslation.place_id == Place.id)
            .order_by((PlaceTranslation.locale != "sq"), PlaceTranslation.locale)
            .limit(1)
            .scalar_subquery()
        )
        rows = await self.db.execute(
            select(Place, name)
            .where(Place.status != ContentStatus.ARCHIVED)
            .order_by(func.lower(func.coalesce(name, Place.slug)))
        )
        return [QRPlaceOption(id=p.id, slug=p.slug, name=n or p.slug, status=p.status) for p, n in rows]
