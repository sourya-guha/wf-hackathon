"""T2: app skeleton, /health, security middleware, offline guard."""

from __future__ import annotations

import socket

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from backend.api.middleware import BodySizeLimitMiddleware, install_middleware

SECURITY_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
}


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["llm_provider"] == "mock"
    assert body["version"]


def test_health_never_exposes_secrets(client, monkeypatch):
    assert "api_key" not in client.get("/health").text.lower()


def test_security_headers_on_every_response(client):
    for path in ("/health", "/does-not-exist"):
        r = client.get(path)
        for name, value in SECURITY_HEADERS.items():
            assert r.headers.get(name) == value, (path, name)
        assert "default-src 'self'" in r.headers["content-security-policy"]


def test_api_docs_reachable_without_strict_csp(client):
    r = client.get("/docs")
    assert r.status_code == 200
    assert "content-security-policy" not in r.headers


def test_trace_id_generated_and_returned(client):
    r = client.get("/health")
    assert len(r.headers["x-trace-id"]) == 32


def test_valid_incoming_trace_id_is_kept(client):
    tid = "a" * 32
    assert client.get("/health", headers={"x-trace-id": tid}).headers["x-trace-id"] == tid


def test_malicious_incoming_trace_id_is_replaced(client):
    r = client.get("/health", headers={"x-trace-id": "<script>alert(1)</script>"})
    assert r.headers["x-trace-id"] != "<script>alert(1)</script>"
    assert len(r.headers["x-trace-id"]) == 32


def _echo_app(limit: int) -> TestClient:
    app = FastAPI()
    install_middleware(app, max_body_bytes=limit)

    @app.post("/echo")
    async def echo(request: Request):
        return {"size": len(await request.body())}

    return TestClient(app)


def test_body_within_limit_accepted():
    assert _echo_app(100).post("/echo", content=b"x" * 100).json() == {"size": 100}


def test_body_over_limit_rejected_by_content_length():
    r = _echo_app(100).post("/echo", content=b"x" * 101)
    assert r.status_code == 413


def test_body_over_limit_rejected_when_streamed_without_length():
    def chunks():
        for _ in range(5):
            yield b"x" * 50

    r = _echo_app(100).post("/echo", content=chunks())
    assert r.status_code == 413


def test_body_size_middleware_rejects_bad_limit():
    with pytest.raises(ValueError):
        BodySizeLimitMiddleware(FastAPI(), max_body_bytes=0)


def test_outbound_network_is_blocked_in_tests():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        with pytest.raises(RuntimeError, match="Network access blocked"):
            s.connect(("203.0.113.10", 443))  # TEST-NET-3, never routable
    finally:
        s.close()
