"""Materialize an approved business into the existing visitor-facing place schema."""

import uuid
from decimal import Decimal

from sqlalchemy import delete, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import BusinessRuleError
from app.models import (
    Business,
    BusinessAsset,
    OpeningHours,
    OpeningHoursException,
    Place,
    PlaceMedia,
    PlaceTranslation,
    PlaceTravelTime,
)
from app.models.enums import ContentStatus, MediaKind
from app.schemas.owner_business import BusinessDraft
from app.services.auth_service import utcnow
from app.services.place_admin_service import slugify

BUSINESS_MEDIA_PREFIX = "approved-business/"


async def project_business(
    db: AsyncSession,
    business: Business,
    draft: BusinessDraft,
    photos: dict[BusinessAsset, int],
    reviewer: uuid.UUID,
    duration: int,
    *,
    publish: bool,
) -> Place:
    if draft.category_id is None or draft.latitude is None or draft.longitude is None:
        raise BusinessRuleError(
            "The frozen proposal needs a category and location.", code="incomplete_business_submission"
        )
    latitude = Decimal(str(draft.latitude)).quantize(Decimal("0.000001"))
    longitude = Decimal(str(draft.longitude)).quantize(Decimal("0.000001"))
    place = await db.get(Place, business.place_id) if business.place_id else None
    now = utcnow()
    if place is None:
        slug = (slugify(draft.name) or "business")[:85].rstrip("-") + "-" + business.id.hex
        place = Place(slug=slug, created_by_id=reviewer, translations=[])
        db.add(place)
    elif (place.latitude, place.longitude) != (latitude, longitude):
        await db.execute(
            delete(PlaceTravelTime).where(
                or_(PlaceTravelTime.from_place_id == place.id, PlaceTravelTime.to_place_id == place.id)
            )
        )

    place.category_id = draft.category_id
    place.latitude, place.longitude = latitude, longitude
    place.visit_duration_minutes = duration
    place.phone, place.email, place.website = draft.phone or None, draft.public_email, draft.website or None
    place.wheelchair_access = draft.wheelchair_access
    place.opening_hours_mode = draft.hours.mode
    place.verification_source = "Municipal business review"
    place.verified_at = place.approved_at = now
    place.verified_by_id = place.approved_by_id = place.updated_by_id = reviewer
    place.published_at = now
    place.status = ContentStatus.PUBLISHED if publish else ContentStatus.ARCHIVED

    translations = {item.locale: item for item in place.translations}
    for locale, text in (("sq", draft.sq), ("en", draft.en)):
        translation = translations.get(locale)
        if translation is None:
            translation = PlaceTranslation(locale=locale)
            place.translations.append(translation)
        translation.name = draft.name
        translation.short_description = text.short_description
        translation.description = text.description
        translation.address = draft.address
        translation.accessibility_notes = text.accessibility or None
        translation.price_notes = text.price_notes or None
        translation.services = text.services or None
    await db.flush()
    for model in (OpeningHours, OpeningHoursException, PlaceMedia):
        await db.execute(delete(model).where(model.place_id == place.id))
    db.add_all(OpeningHours(place_id=place.id, **item.model_dump()) for item in draft.hours.weekly)
    db.add_all(OpeningHoursException(place_id=place.id, **item.model_dump()) for item in draft.hours.exceptions)
    sizes = {asset.id: (asset, size) for asset, size in photos.items()}
    for index, photo in enumerate(draft.photos):
        asset, size = sizes[photo.id]
        db.add(
            PlaceMedia(
                place_id=place.id,
                kind=MediaKind.IMAGE,
                storage_key=BUSINESS_MEDIA_PREFIX + str(asset.id),
                mime_type="image/webp",
                size_bytes=size,
                width=asset.width,
                height=asset.height,
                sort_order=index,
                is_primary=photo.id == draft.primary_photo_id,
                rights_confirmed=True,
                credit=photo.credit,
                alt_text={"sq": draft.name, "en": draft.name},
                uploaded_by_id=reviewer,
            )
        )
    return place
