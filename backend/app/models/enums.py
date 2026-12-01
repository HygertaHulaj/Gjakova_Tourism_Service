"""Enumerations stored as VARCHAR + CHECK constraints (not native PostgreSQL enums).

Adding a value later is a one-line constraint change in a migration, without ALTER TYPE.
"""

from enum import StrEnum

from sqlalchemy import Enum as SAEnum

# Content languages. The schema accepts any BCP-47-like code (see LOCALE_PATTERN); the application decides
# which ones are supported, so adding Serbian later needs no migration.
SUPPORTED_LOCALES: tuple[str, ...] = ("sq", "en")
REQUIRED_LOCALES: tuple[str, ...] = ("sq", "en")  # a place cannot be published without these
LOCALE_PATTERN = r"^[a-z]{2}(-[A-Za-z]{2,4})?$"


class ContentStatus(StrEnum):
    """Editorial workflow (ADR-5). Only PUBLISHED content is ever visible to the public."""

    DRAFT = "draft"
    IN_REVIEW = "in_review"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class WheelchairAccess(StrEnum):
    YES = "yes"
    LIMITED = "limited"
    NO = "no"
    UNKNOWN = "unknown"


class OpeningHoursMode(StrEnum):
    REGULAR = "regular"  # weekly schedule in opening_hours
    ALWAYS_OPEN = "always_open"  # e.g. an outdoor bridge or square
    # Publicly accessible without staffed hours ("e hapur"): not a verified 24-hour opening claim.
    OPEN_ACCESS = "open_access"
    BY_APPOINTMENT = "by_appointment"
    UNKNOWN = "unknown"  # never assumed open by the planner


class MediaKind(StrEnum):
    IMAGE = "image"
    MODEL_3D = "model_3d"  # GLB/GLTF
    PANORAMA = "panorama"  # 360° image; an addition, never a replacement for the 3D model


class TravelMode(StrEnum):
    WALKING = "walking"
    DRIVING = "driving"


def str_enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    """VARCHAR column restricted by a named CHECK constraint, storing the enum *values*."""
    return SAEnum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda e: [m.value for m in e],
        validate_strings=True,
    )
