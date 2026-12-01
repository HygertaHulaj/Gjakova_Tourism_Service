"""FastAPI dependency giving endpoints an AIService bound to the app's provider and the request's session."""

from typing import Annotated

from fastapi import Depends, Request

from app.ai.provider import LLMProvider
from app.ai.service import AIService
from app.core.dependencies import AppSettings, DbSession


def get_ai_service(request: Request, db: DbSession, settings: AppSettings) -> AIService:
    provider: LLMProvider = request.app.state.ai_provider
    return AIService(provider, settings, db)


AI = Annotated[AIService, Depends(get_ai_service)]
