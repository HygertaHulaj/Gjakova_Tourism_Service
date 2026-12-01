"""Staff permissions and roles: the single source of truth.

Routes check *permissions*, never role names, so a role's rights can change in one place. The database stores
only which roles a user holds (roles table, seeded by the initial migration with the same codes).

Separation of duties: the administrator manages accounts, QR codes and categories but does not edit or publish
tourism content by default; an editor prepares content; an approver publishes it. One person may hold several
roles, but the content workflow (Phase 6) still prevents approving one's own submission.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PermissionDef:
    code: str
    description: str


# Content (Phase 6)
PLACES_EDIT = "places.edit"
PLACES_REVIEW = "places.review"
MEDIA_MANAGE = "media.manage"
BUSINESSES_REVIEW = "businesses.review"
EVENTS_EDIT = "events.edit"
EVENTS_REVIEW = "events.review"
# Platform
CATEGORIES_MANAGE = "categories.manage"
QR_MANAGE = "qr.manage"
USERS_MANAGE = "users.manage"
AUDIT_READ = "audit.read"
AI_MANAGE = "ai.manage"

PERMISSIONS: tuple[PermissionDef, ...] = (
    PermissionDef(PLACES_EDIT, "Create and edit places, translations and opening hours; submit them for review"),
    PermissionDef(PLACES_REVIEW, "Approve, publish, reject, unpublish and archive places"),
    PermissionDef(BUSINESSES_REVIEW, "Review business requests and manage their publication"),
    PermissionDef(EVENTS_EDIT, "Create, edit and submit events"),
    PermissionDef(EVENTS_REVIEW, "Review and manage event publication"),
    PermissionDef(MEDIA_MANAGE, "Upload, edit and remove photos and 3D models"),
    PermissionDef(CATEGORIES_MANAGE, "Create and edit categories"),
    PermissionDef(QR_MANAGE, "Create, re-point, deactivate and download QR codes"),
    PermissionDef(USERS_MANAGE, "Create staff accounts, assign roles, deactivate accounts, reset passwords"),
    PermissionDef(AUDIT_READ, "Read the audit log"),
    PermissionDef(AI_MANAGE, "See the AI configuration and usage, and run a connection check"),
)
PERMISSION_CODES = frozenset(p.code for p in PERMISSIONS)

ADMIN = "admin"
EDITOR = "editor"
APPROVER = "approver"

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    ADMIN: frozenset({USERS_MANAGE, AUDIT_READ, QR_MANAGE, CATEGORIES_MANAGE, AI_MANAGE}),
    EDITOR: frozenset({PLACES_EDIT, MEDIA_MANAGE, EVENTS_EDIT}),
    APPROVER: frozenset({PLACES_REVIEW, BUSINESSES_REVIEW, EVENTS_REVIEW}),
}
ROLE_CODES = frozenset(ROLE_PERMISSIONS)


def permissions_for(role_codes: set[str] | frozenset[str]) -> frozenset[str]:
    """Union of the permissions of the given roles. Unknown role codes grant nothing."""
    granted: set[str] = set()
    for code in role_codes:
        granted |= ROLE_PERMISSIONS.get(code, frozenset())
    return frozenset(granted)
