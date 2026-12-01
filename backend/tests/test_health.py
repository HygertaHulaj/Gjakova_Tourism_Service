"""Health checks, settings, error envelope, request ids and logging."""

import json
import logging
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from fastapi import APIRouter
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.logging import JsonFormatter, request_id_var
from app.db.session import get_db
from app.main import create_app

PROD_URL = "https://visit.gjakova.example"  # production requires the final https address (Phase 8)


def _app(**settings: object):  # type: ignore[no-untyped-def]
    return create_app(Settings(environment="test", log_format="text", **settings))  # type: ignore[arg-type]


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=_app()), base_url="http://test") as ac:
        yield ac


# --- health --------------------------------------------------------------------------------------------------


async def test_liveness(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "environment": "test"}


async def test_readiness_checks_database(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json()["database"] == "ok"


async def test_readiness_reports_database_outage() -> None:
    class BrokenSession:
        async def execute(self, *_: object) -> None:
            raise ConnectionRefusedError("db down")

    app = _app()

    async def _broken() -> AsyncIterator[object]:
        yield BrokenSession()

    app.dependency_overrides[get_db] = _broken
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert "db down" not in response.text


# --- OpenAPI / settings --------------------------------------------------------------------------------------


async def test_openapi_documents_endpoints_and_errors(client: AsyncClient) -> None:
    spec = (await client.get("/api/openapi.json")).json()
    for path in ("/api/v1/health", "/api/v1/health/ready", "/api/v1/public/categories", "/api/v1/public/places",
                 "/api/v1/public/places/{slug}"):  # fmt: skip
        assert path in spec["paths"], path
    assert "404" in spec["paths"]["/api/v1/public/places/{slug}"]["get"]["responses"]
    assert "ErrorResponse" in spec["components"]["schemas"]


def test_docs_disabled_in_production() -> None:
    app = create_app(Settings(environment="production", show_demo_content=False, public_base_url=PROD_URL))
    assert app.docs_url is None
    assert app.openapi_url is None


def test_wildcard_cors_rejected() -> None:
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        Settings(cors_origins="*")  # type: ignore[arg-type]


def test_cors_origins_parsed_from_comma_string() -> None:
    settings = Settings(cors_origins="http://a.test, http://b.test")  # type: ignore[arg-type]
    assert settings.cors_origins == ["http://a.test", "http://b.test"]


def test_demo_content_visibility_defaults() -> None:
    assert Settings(environment="development").demo_content_visible is True
    assert Settings(environment="production", public_base_url=PROD_URL).demo_content_visible is False
    assert Settings(environment="development", show_demo_content=False).demo_content_visible is False


def test_demo_content_cannot_be_enabled_in_production() -> None:
    with pytest.raises(ValueError, match="SHOW_DEMO_CONTENT"):
        Settings(environment="production", show_demo_content=True, public_base_url=PROD_URL)


def test_unknown_timezone_rejected() -> None:
    with pytest.raises(ValueError):
        Settings(timezone="Mars/Olympus")


def test_database_url_must_use_asyncpg() -> None:
    with pytest.raises(ValueError, match="database_url"):
        Settings(database_url="postgresql://u:p@h/db")


# --- error envelope and request ids --------------------------------------------------------------------------


async def test_unknown_route_uses_error_envelope(client: AsyncClient) -> None:
    response = await client.get("/api/v1/nope")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"] == response.headers["x-request-id"]


async def test_method_not_allowed(client: AsyncClient) -> None:
    response = await client.post("/api/v1/health")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


async def test_unexpected_error_is_generic_and_traceable(caplog: pytest.LogCaptureFixture) -> None:
    app = _app()
    boom = APIRouter()

    @boom.get("/boom")
    async def _boom() -> None:
        raise RuntimeError("secret internal detail")

    app.include_router(boom)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        with caplog.at_level(logging.ERROR, logger="stacknova.errors"):
            response = await ac.get("/boom")

    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "internal_error"
    assert "secret" not in response.text
    assert body["error"]["request_id"] == response.headers["x-request-id"]
    record = next(r for r in caplog.records if r.getMessage() == "unhandled_error")
    assert record.exc_info is not None
    assert record.request_id == response.headers["x-request-id"]  # type: ignore[attr-defined]


async def test_request_id_generated(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    assert len(response.headers["x-request-id"]) == 32


async def test_valid_incoming_request_id_is_kept(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"X-Request-ID": "nginx-abc123def456"})
    assert response.headers["x-request-id"] == "nginx-abc123def456"


@pytest.mark.parametrize("bad", ["short", "has spaces in it", "x" * 65, "inject\nheader-value"])
async def test_invalid_incoming_request_id_is_replaced(client: AsyncClient, bad: str) -> None:
    response = await client.get("/api/v1/health", headers={"X-Request-ID": bad.replace("\n", "%0A")})
    assert response.headers["x-request-id"] != bad
    assert len(response.headers["x-request-id"]) == 32


async def test_cors_exposes_request_id_to_the_frontend(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"Origin": "http://localhost:5180"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:5180"
    assert "x-request-id" in response.headers["access-control-expose-headers"].lower()


async def test_access_log_has_no_query_string(client: AsyncClient, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="stacknova.access"):
        await client.get("/api/v1/health", params={"q": "private search"})
    record = next(r for r in caplog.records if r.name == "stacknova.access")
    assert record.path == "/api/v1/health"  # type: ignore[attr-defined]
    assert record.status == 200  # type: ignore[attr-defined]
    assert "private" not in json.dumps(record.__dict__, default=str)


def test_json_formatter_includes_request_id_and_extras() -> None:
    token = request_id_var.set("req-12345678")
    try:
        record = logging.getLogger("t").makeRecord(
            "t", logging.INFO, __file__, 1, "hello", None, None, extra={"path": "/x"}
        )
        line = json.loads(JsonFormatter().format(record))
    finally:
        request_id_var.reset(token)
    assert line["msg"] == "hello"
    assert line["request_id"] == "req-12345678"
    assert line["path"] == "/x"


def test_settings_read_docker_secret_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Production passes secrets as files (/run/secrets/<name>); an empty optional secret means "not set"."""
    (tmp_path / "database_url").write_text("postgresql+asyncpg://app:from-file@db:5432/stacknova" + chr(10))
    (tmp_path / "ai_api_key").write_text("")
    monkeypatch.delenv("DATABASE_URL")  # environment variables win over secret files
    settings = Settings(_secrets_dir=str(tmp_path), _env_file=None)  # type: ignore[call-arg]
    assert settings.database_url == "postgresql+asyncpg://app:from-file@db:5432/stacknova"
    assert settings.ai_api_key is None
