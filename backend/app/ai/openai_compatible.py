"""Adapter for servers speaking the OpenAI-compatible Chat Completions protocol (`POST {base}/chat/completions`).

Covers hosted APIs that offer this protocol and local model servers (Ollama, vLLM, llama.cpp server), so the
municipality can move between them by configuration. Plain httpx: no vendor SDK (ADR-13).

Each call is stateless. Retries are not done here (AIService owns them, so attempts are counted once).
"""

from __future__ import annotations

import json
from typing import Any

import httpx

from app.ai.provider import AIProviderError, LLMRequest, LLMResult
from app.core.config import Settings

StructuredMode = str  # "json_schema" | "json_object" | "none"


def _retry_after(response: httpx.Response) -> float | None:
    value = response.headers.get("retry-after")
    try:
        return max(0.0, float(value)) if value is not None else None
    except ValueError:
        return None  # HTTP-date form: ignore, the normal backoff applies


class OpenAICompatibleProvider:
    name = "openai_compatible"

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str | None,
        timeout_seconds: float,
        structured_output: StructuredMode = "json_schema",
        transport: httpx.AsyncBaseTransport | None = None,  # tests pass httpx.MockTransport
    ) -> None:
        self.model = model
        self.structured_output = structured_output
        headers = {"Accept": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/") + "/",
            headers=headers,
            timeout=httpx.Timeout(timeout_seconds),
            transport=transport,
            follow_redirects=False,  # a redirect could send the key elsewhere
        )

    @classmethod
    def from_settings(cls, settings: Settings) -> OpenAICompatibleProvider:
        if not settings.ai_base_url or not settings.ai_model:  # Settings validation already guarantees both
            raise ValueError("AI_BASE_URL and AI_MODEL are required.")
        return cls(
            base_url=settings.ai_base_url,
            model=settings.ai_model,
            api_key=settings.ai_api_key.get_secret_value() if settings.ai_api_key else None,
            timeout_seconds=settings.ai_timeout_seconds,
            structured_output=settings.ai_structured_output,
        )

    def build_body(self, request: LLMRequest) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "max_tokens": request.max_output_tokens,
            "temperature": request.temperature,
            "stream": False,
        }
        if request.json_schema is not None:
            if self.structured_output == "json_schema":
                body["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {"name": request.schema_name, "schema": request.json_schema, "strict": True},
                }
            elif self.structured_output == "json_object":
                body["response_format"] = {"type": "json_object"}
        return body

    async def complete(self, request: LLMRequest) -> LLMResult:
        try:
            response = await self._client.post("chat/completions", json=self.build_body(request))
        except httpx.TimeoutException as exc:
            raise AIProviderError("timeout") from exc
        except httpx.HTTPError as exc:  # connection refused, DNS, TLS, protocol errors
            raise AIProviderError("unavailable") from exc

        status = response.status_code
        if status in (401, 403):
            raise AIProviderError("auth", status_code=status)
        if status == 429:
            raise AIProviderError("rate_limited", status_code=status, retry_after=_retry_after(response))
        if status in (408, 504):
            raise AIProviderError("timeout", status_code=status)
        if status >= 500:
            raise AIProviderError("unavailable", status_code=status, retry_after=_retry_after(response))
        if status >= 400:
            raise AIProviderError("bad_request", status_code=status)

        try:
            data = response.json()
            choice = data["choices"][0]
            text = choice["message"].get("content") or ""
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise AIProviderError("invalid_output", status_code=status) from exc
        finish_reason = choice.get("finish_reason")
        if finish_reason == "length":
            raise AIProviderError("truncated", status_code=status)
        if not isinstance(text, str) or not text.strip():
            raise AIProviderError("empty", status_code=status)

        usage = data.get("usage") or {}
        return LLMResult(
            text=text,
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
            finish_reason=finish_reason,
            raw_usage={k: v for k, v in usage.items() if isinstance(v, int)},
        )

    async def aclose(self) -> None:
        await self._client.aclose()


def parse_json_object(text: str) -> Any:
    """The answer as JSON. Tolerates a ```json fence, which some local models add despite instructions."""
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.split("\n", 1)[1] if "\n" in stripped else ""
        stripped = stripped.rsplit("```", 1)[0]
    return json.loads(stripped)
