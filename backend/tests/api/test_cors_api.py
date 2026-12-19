"""Only the chat frontend may call the API from a browser."""

import pytest
from fastapi.testclient import TestClient

import main

client = TestClient(main.app)


def _preflight(origin):
    return client.options(
        "/api/chat/",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )


@pytest.mark.parametrize("origin", ["http://localhost:3000", "http://127.0.0.1:3000"])
def test_frontend_origin_is_allowed(origin):
    response = _preflight(origin)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin


@pytest.mark.parametrize("origin", ["https://evil.example", "http://localhost:8080", "null"])
def test_other_origins_are_refused(origin):
    response = _preflight(origin)
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_simple_request_from_other_origin_gets_no_cors_header():
    response = client.get("/", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in response.headers


def test_sources_header_stays_readable_by_the_frontend():
    response = client.get("/", headers={"Origin": "http://localhost:3000"})
    assert "X-Sources" in response.headers["access-control-expose-headers"]
