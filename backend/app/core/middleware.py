"""Request context middleware: request id, one structured access-log line per request, and the last-resort
handler for unexpected errors.

Pure ASGI (not BaseHTTPMiddleware) so it adds no overhead to streaming responses and keeps contextvars intact.
Unexpected exceptions are handled *here* rather than by an `Exception` handler on the app: Starlette runs that
handler in its outermost middleware, after this one has exited, so the request id would already be gone.
"""

import json
import logging
import re
import time
import uuid

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import request_id_var

logger = logging.getLogger("stacknova.access")
error_logger = logging.getLogger("stacknova.errors")

# Accept a caller's id (e.g. from nginx) only if it is short and harmless; otherwise generate one.
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
REQUEST_ID_HEADER = "X-Request-ID"


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = dict(scope["headers"]).get(b"x-request-id", b"").decode("latin-1")
        request_id = incoming if _VALID_REQUEST_ID.match(incoming) else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status_code = 500
        response_started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                status_code = message["status"]
                response_started = True
                headers = MutableHeaders(scope=message)
                headers.append(REQUEST_ID_HEADER, request_id)
                if scope["path"].startswith(("/api/v1/owner/", "/api/v1/admin/business", "/api/v1/admin/events")):
                    headers["Cache-Control"] = "no-store"
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as exc:
            # Type and traceback go to the log (with the request id); never to the client.
            error_logger.error("unhandled_error", exc_info=exc)
            if response_started:
                raise
            from app.core.errors import error_body  # local import: errors imports logging, not middleware

            body = json.dumps(error_body("internal_error", "An unexpected error occurred.")).encode()
            await send_wrapper(
                {
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
                }
            )
            await send_wrapper({"type": "http.response.body", "body": body})
        finally:
            # Path only: query strings may contain search text and are not needed for operations.
            logger.info(
                "request",
                extra={
                    "method": scope["method"],
                    "path": scope["path"],
                    "status": status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            )
            request_id_var.reset(token)
