"""Version 1 of the HTTP API, mounted at /api/v1.

Public routers (no authentication, published content only) and admin routers (staff session + permissions,
Phase 4) are registered here.
"""

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    admin_ai,
    admin_businesses,
    admin_content_review,
    admin_knowledge,
    admin_places,
    events,
    health,
    heritage,
    owner_auth,
    owner_business,
    public,
    qr,
    routes,
    tours,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(public.router)
api_router.include_router(admin.router)
api_router.include_router(admin_businesses.router)
api_router.include_router(admin_places.router)
api_router.include_router(admin_ai.router)
api_router.include_router(admin_knowledge.router)
api_router.include_router(admin_content_review.router)
api_router.include_router(tours.admin_router)
api_router.include_router(tours.public_router)
api_router.include_router(routes.public_router)
api_router.include_router(qr.public_router)
api_router.include_router(qr.admin_router)
api_router.include_router(owner_auth.router)
api_router.include_router(owner_business.router)
api_router.include_router(events.admin_router)
api_router.include_router(events.public_router)
api_router.include_router(heritage.public_router)
api_router.include_router(heritage.admin_router)
