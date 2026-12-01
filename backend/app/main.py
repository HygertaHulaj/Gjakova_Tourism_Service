"""FastAPI application factory."""

import mimetypes
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.ai.service import build_provider
from app.api.v1 import api_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import REQUEST_ID_HEADER, RequestContextMiddleware
from app.core.rate_limit import LoginLimiter, SlidingWindowLimiter
from app.services.planner.narrative import NarrativeCache

OPENAPI_TAGS = [
    {"name": "public", "description": "Visitor-facing, read-only. No authentication. Published content only."},
    {
        "name": "admin",
        "description": "Municipal staff. Session cookie + X-CSRF-Token on changes; permissions per route.",
    },
    {"name": "admin: places", "description": "Places, opening hours, photos and the review workflow (ADR-33)."},
    {"name": "admin: QR codes", "description": "Location QR codes: stable URLs, re-pointing, print files (ADR-37)."},
    {"name": "admin: AI", "description": "AI provider status, daily usage and a connection check (ADR-40)."},
    {"name": "admin: knowledge", "description": "Verified documents for the visitor assistant, index, search test."},
    {"name": "owner", "description": "Private business owner accounts and listing proposals."},
    {"name": "system", "description": "Health and readiness checks."},
]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    await app.state.ai_provider.aclose()
    from app.db.session import get_engine

    if get_engine.cache_info().currsize:  # only if a connection pool was ever created
        await get_engine().dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_format)

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description=(
            "Digital Service for Local Tourism — Municipality of Gjakova.\n\n"
            'Errors always have the shape `{"error": {"code", "message", "details", "request_id"}}`. '
            "Every response carries an `X-Request-ID` header; quote it when reporting a problem."
        ),
        openapi_tags=OPENAPI_TAGS,
        docs_url="/api/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.docs_enabled else None,
        lifespan=lifespan,
    )
    app.state.settings = settings  # endpoints read the settings this app was built with (tests build their own)
    # One provider (and HTTP connection pool) per app; "disabled" unless AI_PROVIDER is configured (ADR-40).
    app.state.ai_provider = build_provider(settings)
    app.state.assistant_limiter = SlidingWindowLimiter(settings.assistant_questions_per_ip_per_minute, 60)
    app.state.owner_ip_limiter = SlidingWindowLimiter(30, 60)
    app.state.owner_email_limiter = SlidingWindowLimiter(5, 900)
    app.state.owner_mutation_limiter = SlidingWindowLimiter(60, 60)
    app.state.owner_upload_limiter = SlidingWindowLimiter(12, 60)
    app.state.route_limiter = SlidingWindowLimiter(120, 60)  # walking routes: cheap, but not free
    app.state.narrative_cache = NarrativeCache()
    app.state.login_limiter = LoginLimiter(
        per_ip_per_minute=settings.login_attempts_per_ip_per_minute,
        failures_per_email=settings.login_failures_per_email,
        failure_window_minutes=settings.login_failure_window_minutes,
    )

    # Order: added last = outermost. Request context wraps everything, so even CORS rejections are logged.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept-Language", "X-CSRF-Token", REQUEST_ID_HEADER],
        expose_headers=[REQUEST_ID_HEADER],
    )
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)
    app.include_router(api_router)

    # Processed public photos. In production nginx serves this directory directly (Phase 14); the mount keeps
    # development and tests self-contained. File names are random UUIDs, never derived from user input.
    mimetypes.add_type("image/webp", ".webp")  # missing from some OS tables (e.g. Windows)
    mimetypes.add_type("model/gltf-binary", ".glb")
    media_dir = Path(settings.media_dir)
    media_dir.mkdir(parents=True, exist_ok=True)
    app.mount(settings.media_url, StaticFiles(directory=media_dir), name="media")
    return app


app = create_app()
