"""Place photos: upload (validated and re-encoded), metadata, ordering, cover photo, removal.

Files are written before the database commit and removed again if the commit fails; on deletion the row goes first
and the files after, so a failure can at worst leave an unreachable file, never a row pointing at nothing.
"""

import logging
import uuid
from pathlib import PurePath

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import StaffPrincipal
from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError
from app.models import PlaceMedia
from app.models.enums import MediaKind
from app.schemas.admin_places import MediaUpdateIn, PlaceAdminDetail
from app.services.audit import record_audit
from app.services.glb import validate_glb
from app.services.images import process_image
from app.services.place_admin_service import PlaceAdminService, utcnow
from app.services.storage import get_storage

logger = logging.getLogger("stacknova.media")


def _safe_filename(name: str | None) -> str | None:
    """Kept as metadata only (never used in a path)."""
    if not name:
        return None
    return PurePath(name.replace("\\", "/")).name[:255] or None


class MediaService:
    def __init__(self, db: AsyncSession, settings: Settings, staff: StaffPrincipal) -> None:
        self.db = db
        self.settings = settings
        self.staff = staff
        self.places = PlaceAdminService(db, settings, staff)
        self.storage = get_storage(settings)

    async def upload(
        self,
        place_id: uuid.UUID,
        data: bytes,
        *,
        filename: str | None,
        alt_sq: str | None,
        alt_en: str | None,
        credit: str | None,
        license: str | None,
        rights_confirmed: bool,
    ) -> PlaceAdminDetail:
        place = await self.places._load(place_id)
        await self.places._require_media_edit(place)
        image = process_image(data, max_bytes=self.settings.max_image_mb * 1024 * 1024)

        media_id = uuid.uuid4()
        prefix = f"places/{place.id}/{media_id}"
        images = [m for m in place.media if m.kind == MediaKind.IMAGE]
        next_order = max((m.sort_order for m in place.media), default=-1) + 1
        alt = {k: v.strip()[:300] for k, v in (("sq", alt_sq), ("en", alt_en)) if v and v.strip()}
        media = PlaceMedia(
            id=media_id,
            place_id=place.id,
            kind=MediaKind.IMAGE,
            storage_key=prefix,
            mime_type="image/webp",
            size_bytes=len(image.variants["lg"]),
            width=image.width,
            height=image.height,
            original_filename=_safe_filename(filename),
            sort_order=next_order,
            is_primary=not images,  # the first photo becomes the cover
            alt_text=alt,
            caption={},
            credit=(credit or "").strip()[:200] or None,
            license=(license or "").strip()[:100] or None,
            rights_confirmed=rights_confirmed,
            uploaded_by_id=self.staff.user.id,
        )
        for size, content in image.variants.items():
            self.storage.save(f"{prefix}/{size}.webp", content)
        try:
            self.db.add(media)
            place.updated_at = utcnow()
            record_audit(
                self.db, action="media.upload", entity_type="place", entity_id=place.id, user_id=self.staff.user.id,
                details={"media_id": str(media_id), "rights_confirmed": rights_confirmed},
            )  # fmt: skip
            await self.db.commit()
        except Exception:
            self.storage.delete_prefix(prefix)
            raise
        return await self.places.detail(place.id)

    async def upload_model(
        self,
        place_id: uuid.UUID,
        data: bytes,
        *,
        filename: str | None,
        alt_sq: str | None,
        alt_en: str | None,
        caption_sq: str | None,
        caption_en: str | None,
        credit: str | None,
        license: str | None,
        rights_confirmed: bool,
    ) -> PlaceAdminDetail:
        """A self-contained .glb (validated, stored unchanged). One model per place: remove the old one first."""
        place = await self.places._load(place_id)
        await self.places._require_media_edit(place)
        if any(m.kind == MediaKind.MODEL_3D for m in place.media):
            raise ConflictError("This place already has a 3D model. Remove it first.", code="model_exists")
        info = validate_glb(data, max_bytes=self.settings.max_model_mb * 1024 * 1024)

        media_id = uuid.uuid4()
        prefix = f"places/{place.id}/{media_id}"

        def texts(sq: str | None, en: str | None) -> dict[str, str]:
            return {k: v.strip()[:300] for k, v in (("sq", sq), ("en", en)) if v and v.strip()}

        media = PlaceMedia(
            id=media_id,
            place_id=place.id,
            kind=MediaKind.MODEL_3D,
            storage_key=prefix,
            mime_type="model/gltf-binary",
            size_bytes=info.size_bytes,
            original_filename=_safe_filename(filename),
            sort_order=max((m.sort_order for m in place.media), default=-1) + 1,
            alt_text=texts(alt_sq, alt_en),
            caption=texts(caption_sq, caption_en),
            credit=(credit or "").strip()[:200] or None,
            license=(license or "").strip()[:100] or None,
            rights_confirmed=rights_confirmed,
            uploaded_by_id=self.staff.user.id,
        )
        self.storage.save(f"{prefix}/model.glb", data)
        try:
            self.db.add(media)
            place.updated_at = utcnow()
            record_audit(
                self.db, action="media.upload_model", entity_type="place", entity_id=place.id,
                user_id=self.staff.user.id,
                details={"media_id": str(media_id), "size_bytes": info.size_bytes,
                         "triangles": info.triangles_estimate, "rights_confirmed": rights_confirmed},
            )  # fmt: skip
            await self.db.commit()
        except Exception:
            self.storage.delete_prefix(prefix)
            raise
        return await self.places.detail(place.id)

    async def _get(self, media_id: uuid.UUID) -> PlaceMedia:
        media = await self.db.get(PlaceMedia, media_id)
        if media is None:
            raise NotFoundError("Photo not found.", code="media_not_found")
        return media

    async def update(self, media_id: uuid.UUID, data: MediaUpdateIn) -> PlaceAdminDetail:
        media = await self._get(media_id)
        place = await self.places._load(media.place_id)
        await self.places._require_media_edit(place)
        changes = data.model_dump(exclude_unset=True)
        if changes.get("is_primary"):
            if media.kind != MediaKind.IMAGE:
                changes.pop("is_primary")
            else:
                await self.db.execute(
                    update(PlaceMedia).where(PlaceMedia.place_id == place.id).values(is_primary=False)
                )
                await self.db.flush()
        if changes.get("is_primary") is False and media.is_primary:
            changes.pop("is_primary")  # the cover changes by choosing another photo, never by leaving none
        for field, value in changes.items():
            if value is None and field in ("alt_text", "caption"):
                value = {}
            setattr(media, field, value)
        place.updated_at = utcnow()
        record_audit(
            self.db, action="media.update", entity_type="place", entity_id=place.id, user_id=self.staff.user.id,
            details={"media_id": str(media.id), "fields": sorted(changes)},
        )  # fmt: skip
        await self.db.commit()
        return await self.places.detail(place.id)

    async def delete(self, media_id: uuid.UUID) -> PlaceAdminDetail:
        media = await self._get(media_id)
        place = await self.places._load(media.place_id)
        await self.places._require_media_edit(place)
        prefix, was_primary = media.storage_key, media.is_primary
        await self.db.delete(media)
        await self.db.flush()
        if was_primary:
            next_cover = await self.db.scalar(
                select(PlaceMedia)
                .where(PlaceMedia.place_id == place.id, PlaceMedia.kind == MediaKind.IMAGE)
                .order_by(PlaceMedia.sort_order, PlaceMedia.created_at)
                .limit(1)
            )
            if next_cover is not None:
                next_cover.is_primary = True
        place.updated_at = utcnow()
        record_audit(
            self.db, action="media.delete", entity_type="place", entity_id=place.id, user_id=self.staff.user.id,
            details={"media_id": str(media_id)},
        )  # fmt: skip
        await self.db.commit()
        try:
            self.storage.delete_prefix(prefix)
        except OSError:
            logger.warning("media_file_delete_failed", extra={"media_id": str(media_id)})
        return await self.places.detail(place.id)
