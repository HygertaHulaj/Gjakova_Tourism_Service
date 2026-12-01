"""The provider-independent AI interface (ADR-13, ADR-40).

Features never talk to a provider directly: they call `AIService` (limits, retries, validation, usage) which
talks to an `LLMProvider`. Adapters translate one request shape into one vendor protocol and map failures to
a small set of safe error kinds. Raw provider messages are never shown to users or written to logs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from app.core.errors import ServiceUnavailableError

Role = Literal["system", "user", "assistant"]
ErrorKind = Literal[
    "timeout",  # no answer in time
    "unavailable",  # connection failed or server error
    "rate_limited",  # provider throttled us
    "auth",  # key missing, wrong or not allowed
    "bad_request",  # the provider rejected our request (model name, parameters)
    "invalid_output",  # answer was not the JSON we asked for
    "empty",  # nothing usable came back
    "truncated",  # the answer hit the output-token cap
]
RETRYABLE: frozenset[str] = frozenset({"timeout", "unavailable", "rate_limited"})


@dataclass(frozen=True)
class Message:
    role: Role
    content: str


@dataclass(frozen=True)
class LLMRequest:
    """One self-contained call. No conversation state is kept by the provider between calls."""

    messages: tuple[Message, ...]
    max_output_tokens: int
    # When set, the answer must be a JSON object matching this schema (re-validated locally by AIService).
    json_schema: dict[str, Any] | None = None
    schema_name: str = "answer"
    temperature: float = 0.2  # low: factual tourism content, reproducible tests


@dataclass(frozen=True)
class LLMResult:
    text: str
    input_tokens: int
    output_tokens: int
    finish_reason: str | None = None
    raw_usage: dict[str, Any] = field(default_factory=dict)


class AIProviderError(Exception):
    """A provider call failed. `kind` is safe to log and to store; the provider's own message is not kept."""

    def __init__(self, kind: ErrorKind, *, status_code: int | None = None, retry_after: float | None = None) -> None:
        super().__init__(kind)
        self.kind: ErrorKind = kind
        self.status_code = status_code
        self.retry_after = retry_after

    @property
    def retryable(self) -> bool:
        return self.kind in RETRYABLE


class AIUnavailableError(ServiceUnavailableError):
    """AI cannot answer right now (switched off, limit reached, provider failing). Features fall back."""

    code = "ai_unavailable"


class LLMProvider(Protocol):
    name: str
    model: str

    async def complete(self, request: LLMRequest) -> LLMResult: ...

    async def aclose(self) -> None: ...


class DisabledProvider:
    """AI_PROVIDER=disabled (default): refuses every call without any network access."""

    name = "disabled"
    model = "none"

    async def complete(self, request: LLMRequest) -> LLMResult:
        raise AIUnavailableError("AI features are switched off.", code="ai_disabled")

    async def aclose(self) -> None:
        return None
