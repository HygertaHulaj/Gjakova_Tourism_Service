"""AIService: the only way features use AI (ADR-40).

Per call, in order:
1. AI switched on, and today's token/cost caps not reached (a request that could exceed them is refused).
2. Prompt rendered from a versioned template; outbound guard (size, secrets). On refusal nothing is sent.
3. Provider call with a timeout; transient failures (timeout, 429, 5xx) retried with exponential backoff,
   honouring Retry-After, up to AI_MAX_RETRIES. Everything else fails at once.
4. Structured answers parsed and validated against the template's Pydantic model.
5. Usage counted per day/task/model (aggregate numbers only) and one log line without any content.

Failures surface as `AIUnavailableError` (503, `ai_unavailable` + a safe reason). Features call
`generate_or_none` and fall back to their non-AI behaviour.

Usage rows are committed by this service, so call AI before staging changes of your own in the same session.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.guard import check_outbound
from app.ai.openai_compatible import parse_json_object
from app.ai.prompts import PromptTemplate
from app.ai.provider import AIProviderError, AIUnavailableError, DisabledProvider, LLMProvider, LLMResult
from app.core.config import Settings
from app.models.ai_usage import AIUsageDaily

logger = logging.getLogger("stacknova.ai")

BACKOFF_SECONDS = 1.0  # first retry; doubles each time
MAX_BACKOFF_SECONDS = 10.0
CHARS_PER_TOKEN_ESTIMATE = 3  # conservative for Albanian text: used only to refuse requests that could overshoot
MILLION = Decimal(1_000_000)


@dataclass(frozen=True)
class UsageSummary:
    day: date
    requests: int
    failures: int
    input_tokens: int
    output_tokens: int
    token_limit: int
    estimated_cost: Decimal | None
    cost_limit: Decimal | None

    @property
    def tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True)
class Generation:
    output: Any  # the validated Pydantic model, or the text when the template has no output model
    template: str
    template_version: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    attempts: int
    latency_ms: int


def build_provider(settings: Settings) -> LLMProvider:
    if settings.ai_provider == "openai_compatible":
        from app.ai.openai_compatible import OpenAICompatibleProvider

        return OpenAICompatibleProvider.from_settings(settings)
    return DisabledProvider()


class AIService:
    def __init__(
        self,
        provider: LLMProvider,
        settings: Settings,
        db: AsyncSession,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.provider = provider
        self.settings = settings
        self.db = db
        self._sleep = sleep
        self._tz = ZoneInfo(settings.timezone)

    @property
    def enabled(self) -> bool:
        return not isinstance(self.provider, DisabledProvider)

    def today(self) -> date:
        return datetime.now(self._tz).date()

    def estimate_cost(self, input_tokens: int, output_tokens: int) -> Decimal | None:
        price_in, price_out = self.settings.ai_price_input_per_mtok, self.settings.ai_price_output_per_mtok
        if price_in is None or price_out is None:
            return None
        return (input_tokens * price_in + output_tokens * price_out) / MILLION

    async def usage_today(self) -> UsageSummary:
        day = self.today()
        row = (
            await self.db.execute(
                select(
                    func.coalesce(func.sum(AIUsageDaily.requests), 0),
                    func.coalesce(func.sum(AIUsageDaily.failures), 0),
                    func.coalesce(func.sum(AIUsageDaily.input_tokens), 0),
                    func.coalesce(func.sum(AIUsageDaily.output_tokens), 0),
                ).where(AIUsageDaily.day == day)
            )
        ).one()
        requests, failures, input_tokens, output_tokens = (int(v) for v in row)
        return UsageSummary(
            day=day,
            requests=requests,
            failures=failures,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            token_limit=self.settings.ai_daily_token_limit,
            estimated_cost=self.estimate_cost(input_tokens, output_tokens),
            cost_limit=self.settings.ai_daily_cost_limit,
        )

    async def generate_or_none(self, template: PromptTemplate, data: dict[str, Any]) -> Generation | None:
        """Like `generate`, but returns None when AI cannot answer, so the caller uses its non-AI fallback."""
        try:
            return await self.generate(template, data)
        except AIUnavailableError:
            return None

    async def generate(self, template: PromptTemplate, data: dict[str, Any]) -> Generation:
        if not self.enabled:
            raise AIUnavailableError("AI features are switched off.", code="ai_disabled")

        request = template.render(data, max_output_tokens=self.settings.ai_max_output_tokens)
        sent_chars = check_outbound(request, max_input_chars=self.settings.ai_max_input_chars)
        await self._check_budget(sent_chars // CHARS_PER_TOKEN_ESTIMATE + request.max_output_tokens)

        started = time.perf_counter()
        attempts = 0
        result: LLMResult | None = None
        while result is None:
            attempts += 1
            try:
                result = await self.provider.complete(request)
            except AIProviderError as error:
                await self._record(template.name, failed=True)
                if error.retryable and attempts <= self.settings.ai_max_retries:
                    backoff = BACKOFF_SECONDS * 2 ** (attempts - 1)
                    delay = error.retry_after if error.retry_after is not None else backoff
                    await self._sleep(min(delay, MAX_BACKOFF_SECONDS))
                    continue
                self._log(template, "failed", attempts, started, reason=error.kind)
                raise AIUnavailableError("The AI service could not answer.", details={"reason": error.kind}) from error

        try:
            output = self._validate(template, result.text)
        except AIProviderError as error:
            await self._record(template.name, failed=True, result=result)
            self._log(template, "failed", attempts, started, reason=error.kind, result=result)
            raise AIUnavailableError("The AI service could not answer.", details={"reason": error.kind}) from error

        await self._record(template.name, failed=False, result=result)
        latency_ms = self._log(template, "ok", attempts, started, result=result)
        return Generation(
            output=output,
            template=template.name,
            template_version=template.version,
            provider=self.provider.name,
            model=self.provider.model,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            attempts=attempts,
            latency_ms=latency_ms,
        )

    # --- internals ---------------------------------------------------------------------------------------------

    async def _check_budget(self, worst_case_tokens: int) -> None:
        usage = await self.usage_today()
        if usage.tokens + worst_case_tokens > usage.token_limit:
            raise AIUnavailableError("Today's AI limit has been reached.", details={"reason": "daily_token_limit"})
        limit = self.settings.ai_daily_cost_limit
        if limit is not None:
            # Worst case priced entirely as output tokens (the dearer side).
            worst = self.estimate_cost(usage.input_tokens, usage.output_tokens + worst_case_tokens)
            if worst is not None and worst > limit:
                raise AIUnavailableError("Today's AI limit has been reached.", details={"reason": "daily_cost_limit"})

    @staticmethod
    def _validate(template: PromptTemplate, text: str) -> Any:
        if template.output_model is None:
            return text.strip()
        try:
            return template.output_model.model_validate(parse_json_object(text))
        except (ValueError, ValidationError, TypeError) as exc:  # JSONDecodeError is a ValueError
            raise AIProviderError("invalid_output") from exc

    async def _record(self, task: str, *, failed: bool, result: LLMResult | None = None) -> None:
        values = {
            "day": self.today(),
            "task": task,
            "provider": self.provider.name,
            "model": self.provider.model,
            "requests": 1,
            "failures": 1 if failed else 0,
            "input_tokens": result.input_tokens if result else 0,
            "output_tokens": result.output_tokens if result else 0,
        }
        statement = insert(AIUsageDaily).values(**values)
        statement = statement.on_conflict_do_update(
            index_elements=["day", "task", "provider", "model"],
            set_={
                name: getattr(AIUsageDaily, name) + statement.excluded[name]
                for name in ("requests", "failures", "input_tokens", "output_tokens")
            }
            | {"updated_at": func.now()},
        )
        await self.db.execute(statement)
        await self.db.commit()

    def _log(
        self,
        template: PromptTemplate,
        outcome: str,
        attempts: int,
        started: float,
        *,
        reason: str | None = None,
        result: LLMResult | None = None,
    ) -> int:
        latency_ms = int((time.perf_counter() - started) * 1000)
        # Never the prompt, the answer or visitor text: counts and identifiers of our own only.
        logger.info(
            "ai_call",
            extra={
                "task": template.name,
                "template_version": template.version,
                "provider": self.provider.name,
                "model": self.provider.model,
                "outcome": outcome,
                "reason": reason,
                "attempts": attempts,
                "latency_ms": latency_ms,
                "input_tokens": result.input_tokens if result else None,
                "output_tokens": result.output_tokens if result else None,
            },
        )
        return latency_ms
