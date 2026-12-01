"""AI provider status and connection check for administrators (ADR-40). The visitor assistant is in public.py."""

from typing import Annotated
from urllib.parse import urlparse

from fastapi import APIRouter, Depends

from app.ai.dependencies import AI
from app.ai.prompts import CONNECTION_CHECK, CONNECTION_CHECK_DATA, BilingualSentence
from app.ai.provider import AIUnavailableError
from app.ai.service import UsageSummary
from app.core.auth import StaffPrincipal, require_permission
from app.core.dependencies import AppSettings, DbSession
from app.core.permissions import AI_MANAGE
from app.schemas.ai import AICheckOut, AIStatusOut, AIUsageOut
from app.services.audit import record_audit

router = APIRouter(prefix="/admin/ai", tags=["admin: AI"])
AIManager = Annotated[StaffPrincipal, Depends(require_permission(AI_MANAGE))]


def usage_out(usage: UsageSummary) -> AIUsageOut:
    return AIUsageOut(
        day=usage.day,
        requests=usage.requests,
        failures=usage.failures,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        token_limit=usage.token_limit,
        estimated_cost=usage.estimated_cost,
        cost_limit=usage.cost_limit,
    )


@router.get("", response_model=AIStatusOut, summary="AI configuration (without secrets) and today's usage")
async def ai_status(_: AIManager, ai: AI, settings: AppSettings) -> AIStatusOut:
    enabled = ai.enabled
    return AIStatusOut(
        enabled=enabled,
        provider=settings.ai_provider,
        model=settings.ai_model if enabled else None,
        host=urlparse(settings.ai_base_url).hostname if enabled and settings.ai_base_url else None,
        host_is_local=enabled and settings.ai_host_is_local,
        external_data_approved=settings.ai_external_data_approved,
        api_key_configured=settings.ai_api_key is not None,
        structured_output=settings.ai_structured_output,
        timeout_seconds=settings.ai_timeout_seconds,
        max_retries=settings.ai_max_retries,
        max_input_chars=settings.ai_max_input_chars,
        max_output_tokens=settings.ai_max_output_tokens,
        usage_today=usage_out(await ai.usage_today()),
    )


@router.post(
    "/check",
    response_model=AICheckOut,
    summary="Send one short fixed test request to the provider (uses a few hundred tokens)",
)
async def ai_check(staff: AIManager, ai: AI, db: DbSession) -> AICheckOut:
    try:
        generation = await ai.generate(CONNECTION_CHECK, CONNECTION_CHECK_DATA)
    except AIUnavailableError as error:
        reason = error.details.get("reason") if isinstance(error.details, dict) else None
        result = AICheckOut(ok=False, reason=reason or error.code.removeprefix("ai_"), model=None)
    else:
        sample: BilingualSentence = generation.output
        result = AICheckOut(
            ok=True,
            model=generation.model,
            latency_ms=generation.latency_ms,
            input_tokens=generation.input_tokens,
            output_tokens=generation.output_tokens,
            sample_sq=sample.sq,
            sample_en=sample.en,
        )
    record_audit(
        db,
        action="ai.check",
        entity_type="ai_provider",
        user_id=staff.user.id,
        details={"ok": result.ok, "reason": result.reason, "model": result.model},
    )
    await db.commit()
    return result
