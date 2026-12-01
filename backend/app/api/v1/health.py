"""Health checks.

* `/health` — liveness: the process is up. Never touches the database (a DB outage must not restart the API).
* `/health/ready` — readiness: the database answers. Used by Docker/nginx to route traffic (Phase 14).
"""

import logging
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text

from app.core.dependencies import AppSettings, DbSession
from app.core.errors import ServiceUnavailableError
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/health", tags=["system"])
logger = logging.getLogger("stacknova.health")


class HealthOut(BaseModel):
    status: Literal["ok"]
    environment: str


class ReadinessOut(HealthOut):
    database: Literal["ok"]


@router.get("", response_model=HealthOut, summary="Liveness check")
async def health(settings: AppSettings) -> HealthOut:
    return HealthOut(status="ok", environment=settings.environment)


@router.get(
    "/ready",
    response_model=ReadinessOut,
    summary="Readiness check (database)",
    responses={503: {"model": ErrorResponse, "description": "Database unavailable"}},
)
async def ready(settings: AppSettings, db: DbSession) -> ReadinessOut:
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.warning("readiness_failed", extra={"exc_type": type(exc).__name__})
        raise ServiceUnavailableError("Database unavailable.", code="database_unavailable") from None
    return ReadinessOut(status="ok", environment=settings.environment, database="ok")
