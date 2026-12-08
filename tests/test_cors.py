"""Tests for the CORS policy: an allowlisted origin is echoed, nothing else is."""
from __future__ import annotations

import importlib

import pytest

server_app_module = importlib.import_module("server.app")
app = server_app_module.app

ALLOWED = "https://site.example"


@pytest.fixture
def client():
    with app.test_client() as client:
        yield client


@pytest.fixture(autouse=True)
def one_allowed_origin(monkeypatch):
    monkeypatch.setattr("server.settings.ALLOWED_ORIGINS", (ALLOWED,))
    monkeypatch.setattr("server.settings.ALLOWED_ORIGIN", None)
    monkeypatch.setattr("server.settings.STRICT_ORIGIN_CHECK", True)
    yield


def _post(client, origin=None):
    headers = {"Origin": origin} if origin else {}
    return client.post("/api/contact", data={"name": "", "email": "", "message": ""},
                       headers=headers)


def test_an_allowlisted_origin_is_echoed(client):
    resp = _post(client, ALLOWED)
    assert resp.headers["Access-Control-Allow-Origin"] == ALLOWED
    assert "Origin" in resp.headers.get("Vary", "")


def test_a_foreign_origin_gets_no_cors_headers(client):
    resp = _post(client, "https://evil.example")
    assert "Access-Control-Allow-Origin" not in resp.headers


def test_a_request_without_origin_gets_no_cors_headers(client):
    resp = _post(client)
    assert "Access-Control-Allow-Origin" not in resp.headers


def test_the_blanket_wildcard_is_gone(client):
    resp = _post(client, ALLOWED)
    assert resp.headers.get("Access-Control-Allow-Origin") != "*"


def test_preflight_is_answered_for_an_allowlisted_origin(client):
    resp = client.options("/api/contact", headers={
        "Origin": ALLOWED,
        "Access-Control-Request-Method": "POST",
    })
    assert resp.status_code == 200
    assert resp.headers["Access-Control-Allow-Origin"] == ALLOWED
    assert "POST" in resp.headers["Access-Control-Allow-Methods"]
    assert "Content-Type" in resp.headers["Access-Control-Allow-Headers"]


def test_preflight_from_a_foreign_origin_gets_no_permission(client):
    resp = client.options("/api/contact", headers={"Origin": "https://evil.example"})
    assert resp.status_code == 200
    assert "Access-Control-Allow-Origin" not in resp.headers


def test_non_api_paths_are_left_alone(client):
    resp = client.get("/embed/contact", headers={"Origin": "https://evil.example"})
    assert resp.status_code == 200
    assert "Access-Control-Allow-Origin" not in resp.headers
