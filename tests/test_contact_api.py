import importlib

import pytest

from server import tokens
from server.database import db_cursor

server_app_module = importlib.import_module("server.app")

# Expose app and init_db from the imported module
app = server_app_module.app
init_db = server_app_module.init_db


@pytest.fixture
def client():
    with app.test_client() as client:
        yield client


def post(client, data):
    return client.post("/api/contact", data=data)


def test_valid_submission_creates_record_and_returns_201(client):
    resp = post(
        client,
        {"name": "Test User", "email": "test@example.com",
            "message": "Hello", "consent": "on"},
    )
    assert resp.status_code in (201, 202)
    body = resp.get_json()
    assert body["status"] == "ok"
    assert isinstance(body.get("id"), int)


def test_missing_required_fields_returns_400(client):
    resp = post(client, {"name": "", "email": "", "message": ""})
    assert resp.status_code == 400
    body = resp.get_json()
    assert body["status"] == "error"
    assert "errors" in body


def contact_rows() -> int:
    with db_cursor() as (_conn, cur):
        cur.execute("SELECT COUNT(*) FROM contact")
        return int(cur.fetchone()[0])


def a_submission(**overrides):
    payload = {"name": "Test User", "email": "test@example.com",
               "message": "Hello, we would like a quote.", "consent": "on"}
    payload.update(overrides)
    return payload


def test_a_filled_honeypot_is_accepted_but_not_stored(client):
    before = contact_rows()
    resp = post(client, a_submission(website="https://spam.example"))
    assert resp.status_code == 201
    assert resp.get_json()["status"] == "ok"
    assert "id" not in resp.get_json()
    assert contact_rows() == before


def test_a_honeypot_field_can_be_relabelled(client, monkeypatch):
    monkeypatch.setattr("server.settings.HONEYPOT_FIELD", "company_url")
    before = contact_rows()
    resp = post(client, a_submission(company_url="bot"))
    assert resp.status_code == 201
    assert contact_rows() == before


def test_an_instant_submission_is_discarded(client):
    before = contact_rows()
    resp = post(client, a_submission(form_token=tokens.issue()))
    assert resp.status_code == 201
    assert contact_rows() == before


def test_a_settled_submission_with_a_token_is_stored(client, monkeypatch):
    monkeypatch.setattr("server.settings.MIN_SUBMIT_SECONDS", 0)
    before = contact_rows()
    resp = post(client, a_submission(form_token=tokens.issue()))
    assert resp.status_code in (201, 202)
    assert contact_rows() == before + 1


def test_a_forged_token_is_discarded(client):
    """A forged token cannot pretend to be old, because the timestamp is inside the signature."""
    before = contact_rows()
    resp = post(client, a_submission(form_token="1000.forged"))
    assert resp.status_code == 201
    assert contact_rows() == before


def test_a_missing_token_is_rejected_only_when_required(client, monkeypatch):
    monkeypatch.setattr("server.settings.REQUIRE_FORM_TOKEN", True)
    before = contact_rows()
    resp = post(client, a_submission())
    assert resp.status_code == 201
    assert contact_rows() == before


def test_a_spammy_message_is_discarded(client):
    before = contact_rows()
    resp = post(client, a_submission(
        message="https://a.example https://b.example www.c.example"))
    assert resp.status_code == 201
    assert contact_rows() == before


def test_a_foreign_origin_is_refused(client, monkeypatch):
    monkeypatch.setattr("server.settings.STRICT_ORIGIN_CHECK", True)
    monkeypatch.setattr("server.settings.ALLOWED_ORIGINS", ("https://site.example",))
    resp = client.post("/api/contact", data=a_submission(),
                       headers={"Origin": "https://evil.example"})
    assert resp.status_code == 403
    assert resp.get_json()["status"] == "error"


def test_an_allowlisted_origin_is_accepted(client, monkeypatch):
    monkeypatch.setattr("server.settings.STRICT_ORIGIN_CHECK", True)
    monkeypatch.setattr("server.settings.ALLOWED_ORIGINS", ("https://site.example",))
    resp = client.post("/api/contact", data=a_submission(),
                       headers={"Origin": "https://site.example"})
    assert resp.status_code in (201, 202)


def test_an_unusual_but_valid_address_is_accepted(client):
    resp = post(client, a_submission(email="anna.mueller+news@example.co.uk"))
    assert resp.status_code in (201, 202)


def test_an_address_without_a_tld_is_rejected_by_field_validation(client):
    resp = post(client, a_submission(email="anna@example"))
    assert resp.status_code == 400
    assert "email" in resp.get_json()["errors"]


def test_the_served_form_carries_the_honeypot_and_a_signed_token(client):
    body = client.get("/embed/contact").get_data(as_text=True)
    assert 'name="website"' in body
    assert 'name="form_token"' in body
    # A token is `<issued_at>.<signature>`, so it contains a dot and a digit prefix.
    import re

    token = re.search(r'name="form_token" value="([^"]+)"', body).group(1)
    assert re.match(r"^\d+\.[0-9a-f]{32}$", token)


def test_the_served_newsletter_form_carries_the_same_guards(client):
    body = client.get("/embed/newsletter").get_data(as_text=True)
    assert 'name="website"' in body
    assert 'name="form_token"' in body
