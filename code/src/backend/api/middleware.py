"""HTTP middleware: security headers, trace IDs, request-body size limit.

The body limit is pure ASGI so it also catches chunked uploads that send no Content-Length.
"""

from __future__ import annotations

import re

from fastapi import FastAPI, Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.observability import new_trace_id, reset_trace_id, set_trace_id

DEFAULT_MAX_BODY_BYTES = 256 * 1024  # objectives and agent cards are small

TRACE_HEADER = "x-trace-id"
_TRACE_ID_RE = re.compile(r"^[A-Za-z0-9\-]{8,64}$")

# Swagger/ReDoc pages load their own scripts, so the strict CSP is not applied to them.
_DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
    "form-action 'self'"
)


class BodySizeLimitMiddleware:
    """Rejects request bodies larger than `max_body_bytes` with 413."""

    def __init__(self, app: ASGIApp, max_body_bytes: int = DEFAULT_MAX_BODY_BYTES) -> None:
        if max_body_bytes <= 0:
            raise ValueError("max_body_bytes must be positive")
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        for name, value in scope.get("headers", []):
            if name == b"content-length":
                try:
                    declared = int(value)
                except ValueError:
                    await _reject(send, 400, b'{"detail":"Invalid Content-Length"}')
                    return
                if declared > self.max_body_bytes:
                    await _reject(send, 413, b'{"detail":"Request body too large"}')
                    return

        received = 0
        too_large = False
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received, too_large
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_body_bytes:
                    too_large = True
                    raise _BodyTooLarge()
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except _BodyTooLarge:
            if not response_started:
                await _reject(send, 413, b'{"detail":"Request body too large"}')
        except Exception:
            if too_large and not response_started:
                await _reject(send, 413, b'{"detail":"Request body too large"}')
            else:
                raise


class _BodyTooLarge(Exception):
    pass


async def _reject(send: Send, status: int, body: bytes) -> None:
    headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
    headers += [(k.lower().encode(), v.encode()) for k, v in _SECURITY_HEADERS.items()]
    headers.append((b"content-security-policy", _CSP.encode()))
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": body})


def install_middleware(app: FastAPI, max_body_bytes: int = DEFAULT_MAX_BODY_BYTES) -> None:
    @app.middleware("http")
    async def trace_and_security_headers(request: Request, call_next):
        incoming = request.headers.get(TRACE_HEADER, "")
        trace_id = incoming if _TRACE_ID_RE.match(incoming) else new_trace_id()
        token = set_trace_id(trace_id)
        try:
            response = await call_next(request)
        finally:
            reset_trace_id(token)
        response.headers[TRACE_HEADER] = trace_id
        for name, value in _SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if not request.url.path.startswith(_DOCS_PATHS):
            response.headers.setdefault("Content-Security-Policy", _CSP)
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    # Added last so it runs first (outermost): oversized bodies never reach the app.
    app.add_middleware(BodySizeLimitMiddleware, max_body_bytes=max_body_bytes)
