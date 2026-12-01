"""Reusable FastAPI dependencies."""

from typing import Annotated, Literal

from fastapi import Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.models.enums import SUPPORTED_LOCALES

DbSession = Annotated[AsyncSession, Depends(get_db)]

Locale = Literal["sq", "en"]
DEFAULT_LOCALE: Locale = "sq"


def get_app_settings(request: Request) -> Settings:
    """The settings this app instance was built with (tests build apps with their own settings)."""
    settings: Settings = request.app.state.settings
    return settings


AppSettings = Annotated[Settings, Depends(get_app_settings)]


def _from_accept_language(header: str | None) -> Locale | None:
    """First supported language in Accept-Language, honouring q-values (e.g. "en-GB,en;q=0.9,sq;q=0.8")."""
    if not header:
        return None
    candidates: list[tuple[float, int, str]] = []
    for index, part in enumerate(header.split(",")):
        lang, _, params = part.strip().partition(";")
        quality = 1.0
        if params.strip().startswith("q="):
            try:
                quality = float(params.strip()[2:])
            except ValueError:
                continue
        primary = lang.strip().lower().split("-")[0]
        if primary in SUPPORTED_LOCALES and quality > 0:
            candidates.append((-quality, index, primary))
    return min(candidates)[2] if candidates else None  # type: ignore[return-value]


def get_locale(
    request: Request,
    lang: Annotated[
        Locale | None,
        Query(description="Content language. Default: the first supported Accept-Language, otherwise Albanian."),
    ] = None,
) -> Locale:
    return lang or _from_accept_language(request.headers.get("accept-language")) or DEFAULT_LOCALE


RequestLocale = Annotated[Locale, Depends(get_locale)]
