from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class AIUsageOut(BaseModel):
    day: date = Field(description="Municipal day (Europe/Belgrade) the counters belong to")
    requests: int
    failures: int
    input_tokens: int
    output_tokens: int
    token_limit: int
    estimated_cost: Decimal | None = Field(description="From the configured prices; null when no prices are set")
    cost_limit: Decimal | None


class AIStatusOut(BaseModel):
    enabled: bool
    provider: Literal["disabled", "openai_compatible"]
    model: str | None
    host: str | None = Field(description="Host name of the AI server only (never the key or full URL)")
    host_is_local: bool
    external_data_approved: bool
    api_key_configured: bool
    structured_output: Literal["json_schema", "json_object", "none"]
    timeout_seconds: float
    max_retries: int
    max_input_chars: int
    max_output_tokens: int
    usage_today: AIUsageOut


class AICheckOut(BaseModel):
    ok: bool
    reason: str | None = Field(default=None, description="Safe failure reason, e.g. timeout, auth, daily_token_limit")
    model: str | None = None
    latency_ms: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    sample_sq: str | None = Field(default=None, description="The test sentence in Albanian, for a quick quality look")
    sample_en: str | None = None
