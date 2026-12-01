"""All models, imported here so Alembic autogenerate and relationship strings see every table."""

from app.db.base import Base
from app.models.ai_usage import AIUsageDaily
from app.models.audit import AuditLog
from app.models.business import (
    Business,
    BusinessAsset,
    BusinessReviewConflict,
    BusinessReviewDecision,
    BusinessSubmission,
    BusinessSubmissionVersion,
    BusinessVersionContributor,
)
from app.models.category import Category, CategoryTranslation
from app.models.content_source import ContentReviewItem, ContentSource
from app.models.event import Event, EventDecision, EventPhoto, EventRevision, EventTranslation
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.models.media import PlaceMedia
from app.models.owner_auth import OwnerAccountToken, OwnerSession
from app.models.place import OpeningHours, OpeningHoursException, Place, PlaceTranslation, PlaceTravelTime
from app.models.qr import QRCode
from app.models.session import StaffSession
from app.models.tour import Tour, TourStop, TourTranslation
from app.models.user import Role, User, user_roles

__all__ = [
    "AIUsageDaily",
    "AuditLog",
    "Base",
    "Business",
    "BusinessAsset",
    "BusinessReviewConflict",
    "BusinessReviewDecision",
    "BusinessSubmission",
    "BusinessSubmissionVersion",
    "BusinessVersionContributor",
    "Category",
    "CategoryTranslation",
    "ContentReviewItem",
    "ContentSource",
    "Event",
    "EventDecision",
    "EventPhoto",
    "EventRevision",
    "EventTranslation",
    "KnowledgeChunk",
    "KnowledgeDocument",
    "OpeningHours",
    "OpeningHoursException",
    "OwnerAccountToken",
    "OwnerSession",
    "Place",
    "PlaceMedia",
    "PlaceTranslation",
    "PlaceTravelTime",
    "QRCode",
    "Role",
    "StaffSession",
    "Tour",
    "TourStop",
    "TourTranslation",
    "User",
    "user_roles",
]
