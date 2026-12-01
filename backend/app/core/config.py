"""Application settings, read from environment variables (or a local `backend/.env`).

Settings are added in the phases that use them (JWT in 4, AI in 11), each with fail-fast validation:
secrets never get defaults.
"""

import os
from decimal import Decimal
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Docker secrets (ADR-43): a file /run/secrets/<setting name> provides that setting, e.g. database_url, ai_api_key.
# Secrets never go into environment variables or images. Environment variables still win over files.
SECRETS_DIR = "/run/secrets"


class Settings(BaseSettings):
    # Real environment variables take precedence over .env. A misconfigured value is never echoed in errors.
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
        secrets_dir=SECRETS_DIR if os.path.isdir(SECRETS_DIR) else None,
    )

    app_name: str = "StackNova Tourism API"
    environment: Literal["development", "test", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # json: one JSON object per line (staging/production, log collectors); text: readable (local development).
    log_format: Literal["json", "text"] = "json"

    # Local time of the municipality: "today", opening hours and exceptions are evaluated in this zone.
    timezone: str = "Europe/Belgrade"

    # Demo rows (is_demo) are visible outside production by default and can never be shown in production.
    show_demo_content: bool | None = None

    # --- Media (ADR-7) ---
    # Local directory for processed public images. A Docker volume in deployments; nginx serves it at MEDIA_URL.
    media_dir: str = "media"
    media_url: str = "/media"
    private_media_dir: str = "private_media"

    # Municipal policy is optional during the pilot. Production activation requires a later policy release.
    business_registration_number_required: bool = False
    business_category_slugs: Annotated[list[str], NoDecode] = []

    # Optional authenticated submission for owner email in local development.
    # Business owner portal and municipal business review. Unset: on everywhere except production.
    # BUSINESS_WORKFLOW=true turns it on in production (public test deployment).
    business_workflow: bool | None = None
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_user: str | None = None
    smtp_from: str | None = None
    smtp_pass: SecretStr | None = None

    max_image_mb: int = Field(default=12, ge=1, le=50)
    # 3D models (.glb). Visitors on phones should get far less: the checklist warns above 8 MB (ADR-38).
    max_model_mb: int = Field(default=25, ge=1, le=100)

    # Public address of the visitor site. QR codes encode <public_base_url>/q/<code>, so once codes are printed this
    # must never change. Production requires https and a real domain (ADR-37).
    public_base_url: str = Field(default="http://localhost:5180", pattern=r"^https?://[^/\s]+$")

    # --- Trip planner (Phase 10) ---
    # Default start point when the visitor chooses "town centre". Approximate; plans say so (ADR-39).
    # Pedestrian routing (Phase D): mapped walking routes over the local OSM extract are used by the planner and
    # the tour/navigation APIs where they cover both ends. An optional self-hosted Valhalla can be configured.
    walking_routes_enabled: bool = True
    valhalla_url: str | None = Field(default=None, pattern=r"^(https?://[^\s]+)?$")  # blank = off
    planner_start_latitude: float = Field(default=42.3803, ge=-90, le=90)
    planner_start_longitude: float = Field(default=20.4308, ge=-180, le=180)

    # --- AI provider (Phase 11, ADR-40) ---
    # Off by default: every AI feature has a non-AI fallback, so the service is complete without a provider.
    # "openai_compatible" covers hosted APIs with that interface and local servers such as Ollama or vLLM.
    ai_provider: Literal["disabled", "openai_compatible"] = "disabled"
    ai_base_url: str | None = Field(default=None, pattern=r"^https?://[^\s]+$")  # e.g. http://localhost:11434/v1
    ai_api_key: SecretStr | None = None  # never logged or returned; local servers usually need none
    ai_model: str | None = Field(default=None, max_length=200)
    # Sending visitor text to a provider outside our own network is a municipal policy decision (privacy).
    ai_external_data_approved: bool = False
    # "json_schema": the server enforces the schema; "json_object": JSON only; "none": plain text.
    # Output is always validated again locally, so a weaker mode only means more rejected answers.
    ai_structured_output: Literal["json_schema", "json_object", "none"] = "json_schema"
    ai_timeout_seconds: float = Field(default=30, gt=0, le=300)
    ai_max_retries: int = Field(default=2, ge=0, le=5)  # transient failures only (timeouts, 429, 5xx)
    ai_max_input_chars: int = Field(default=24_000, ge=500, le=400_000)
    ai_max_output_tokens: int = Field(default=1_024, ge=16, le=32_000)
    # Spending caps per municipal day, across all AI features. Reaching one switches AI off until midnight.
    ai_daily_token_limit: int = Field(default=200_000, ge=1_000)
    # Optional cost estimate: the provider's prices per million tokens, in the currency of the daily limit.
    ai_price_input_per_mtok: Decimal | None = Field(default=None, ge=0)
    ai_price_output_per_mtok: Decimal | None = Field(default=None, ge=0)
    ai_daily_cost_limit: Decimal | None = Field(default=None, gt=0)

    # --- Visitor assistant (Phase 12, ADR-41) ---
    # Per visitor IP and API process; the AI daily caps (above) still apply on top.
    assistant_questions_per_ip_per_minute: int = Field(default=6, ge=1, le=600)

    # Public responses may be cached by browsers/proxies for this many seconds (0 disables).
    public_cache_seconds: int = Field(default=60, ge=0, le=86400)

    # postgresql+asyncpg://user:password@host:port/db — no default on purpose (contains a secret).
    database_url: str = Field(pattern=r"^postgresql\+asyncpg://")
    database_echo: bool = False
    # Disable pooling (tests: avoids connections shared across event loops).
    database_null_pool: bool = False

    # --- Staff sessions (ADR-28) ---
    # A session ends after this much inactivity, and in any case after the absolute lifetime.
    session_idle_minutes: int = Field(default=60, ge=5, le=24 * 60)
    session_absolute_hours: int = Field(default=10, ge=1, le=72)
    # Secure cookies need HTTPS. Only local HTTP development may turn this off; production requires it.
    cookie_secure: bool = True
    # bcrypt cost. Lower values are only for the test suite.
    bcrypt_rounds: int = Field(default=12, ge=4, le=15)
    password_min_length: int = Field(default=12, ge=8, le=64)

    # --- Login rate limiting (per API process, see app/core/rate_limit.py) ---
    login_attempts_per_ip_per_minute: int = Field(default=20, ge=1, le=1000)
    login_failures_per_email: int = Field(default=5, ge=1, le=100)
    login_failure_window_minutes: int = Field(default=15, ge=1, le=1440)
    # Reverse proxies whose X-Forwarded-For is trusted for the client IP (e.g. the nginx container).
    trusted_proxy_ips: Annotated[list[str], NoDecode] = []

    # Comma-separated list of allowed browser origins. "*" is rejected (credentials will be used in Phase 4).
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5180", "http://127.0.0.1:5180"]

    @property
    def business_workflow_enabled(self) -> bool:
        if self.business_workflow is not None:
            return self.business_workflow
        return self.environment != "production"

    @model_validator(mode="after")
    def _development_smtp(self) -> "Settings":
        if self.smtp_host:
            if self.environment != "development" and not self.business_workflow:
                raise ValueError("Owner SMTP outside development needs BUSINESS_WORKFLOW=true.")
            if not self.smtp_user or not self.smtp_pass or not self.smtp_pass.get_secret_value().strip():
                raise ValueError("Owner SMTP requires SMTP_USER and a nonempty smtp_pass secret.")
        return self

    @field_validator("cors_origins", "trusted_proxy_ips", "business_category_slugs", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def _no_wildcard_cors(self) -> "Settings":
        if "*" in self.cors_origins:
            raise ValueError("CORS_ORIGINS must list explicit origins; '*' is not allowed.")
        return self

    @model_validator(mode="after")
    def _no_demo_in_production(self) -> "Settings":
        if self.environment == "production" and self.show_demo_content:
            raise ValueError("SHOW_DEMO_CONTENT cannot be enabled in production.")
        return self

    @property
    def qr_printable(self) -> bool:
        """QR codes are fit for printing only when they point at the real, https site address."""
        host = self.public_base_url.split("://", 1)[1].split(":")[0]
        return self.public_base_url.startswith("https://") and host not in ("localhost", "127.0.0.1")

    @model_validator(mode="after")
    def _production_security(self) -> "Settings":
        if self.environment == "production" and not self.qr_printable:
            raise ValueError("PUBLIC_BASE_URL must be the https address of the public site in production.")
        if self.environment in ("production", "staging"):
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in staging and production (HTTPS only).")
            if self.bcrypt_rounds < 12:
                raise ValueError("BCRYPT_ROUNDS below 12 is only allowed in development and tests.")
        return self

    @field_validator(
        "ai_base_url",
        "ai_api_key",
        "ai_model",
        "ai_price_input_per_mtok",
        "ai_price_output_per_mtok",
        "ai_daily_cost_limit",
        mode="before",
    )
    @classmethod
    def _blank_is_unset(cls, value: object) -> object:
        """`AI_API_KEY=` (as copied from .env.example) means "not set", not an empty key."""
        return None if isinstance(value, str) and not value.strip() else value

    @property
    def ai_host_is_local(self) -> bool:
        """True when the AI server runs on this machine or a private network (no data leaves the municipality)."""
        import ipaddress
        from urllib.parse import urlparse

        host = (urlparse(self.ai_base_url or "").hostname or "").lower()
        if not host:
            return False
        # Single-label names ("localhost", a Docker service such as "ollama") resolve inside our own network.
        if "." not in host or host.endswith((".local", ".internal", ".localhost")):
            return True
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            return False
        return address.is_private or address.is_loopback

    @model_validator(mode="after")
    def _ai_configuration(self) -> "Settings":
        if self.ai_provider == "disabled":
            return self
        if not self.ai_base_url or not self.ai_model:
            raise ValueError("AI_BASE_URL and AI_MODEL are required when AI_PROVIDER is set.")
        if not self.ai_host_is_local:
            if not self.ai_base_url.startswith("https://"):
                raise ValueError("AI_BASE_URL must use https for a provider outside the local network.")
            if not self.ai_external_data_approved:
                raise ValueError(
                    "An external AI provider needs AI_EXTERNAL_DATA_APPROVED=true (municipal privacy approval)."
                )
        if self.ai_daily_cost_limit is not None and (
            self.ai_price_input_per_mtok is None or self.ai_price_output_per_mtok is None
        ):
            raise ValueError("AI_DAILY_COST_LIMIT needs AI_PRICE_INPUT_PER_MTOK and AI_PRICE_OUTPUT_PER_MTOK.")
        return self

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError(f"Unknown time zone: {value!r}") from None
        return value

    @property
    def demo_content_visible(self) -> bool:
        if self.show_demo_content is not None:
            return self.show_demo_content
        return self.environment != "production"

    @property
    def docs_enabled(self) -> bool:
        """Interactive API docs are off in production (the OpenAPI schema is published with the docs instead)."""
        return self.environment != "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # required values (DATABASE_URL) come from the environment
