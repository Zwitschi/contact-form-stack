import sqlite3
import importlib

import pytest

server_app_module = importlib.import_module("server.app")

# Expose app and init_db from the imported module
app = server_app_module.app
init_db = server_app_module.init_db


@pytest.fixture
def client():
    with app.test_client() as client:
        yield client


def test_newsletter_subscription_creates_record(client):
    resp = client.post("/api/newsletter", json={"email": "test@example.com"})
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["status"] == "ok"
    # Note: The API doesn't return an ID in the response


def test_newsletter_duplicate_subscription_returns_conflict(client):
    # First subscription
    client.post("/api/newsletter", json={"email": "test@example.com"})
    # Duplicate subscription
    resp = client.post("/api/newsletter", json={"email": "test@example.com"})
    assert resp.status_code == 409
    body = resp.get_json()
    assert body["status"] == "error"
    assert "already subscribed" in body["message"].lower()


def test_newsletter_unsubscribe(client):
    # Subscribe first
    client.post("/api/newsletter", json={"email": "test@example.com"})
    # Unsubscribe
    resp = client.delete("/api/newsletter", json={"email": "test@example.com"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "ok"
    assert "unsubscribed" in body["message"].lower()


def test_newsletter_unsubscribe_not_subscribed(client):
    resp = client.delete("/api/newsletter", json={"email": "test@example.com"})
    assert resp.status_code == 404
    body = resp.get_json()
    assert body["status"] == "error"
    assert "not subscribed" in body["message"].lower()


def test_newsletter_update_email(client):
    # Subscribe first
    client.post("/api/newsletter", json={"email": "old@example.com"})
    # Update email
    resp = client.put(
        "/api/newsletter", json={"old_email": "old@example.com", "new_email": "new@example.com"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "ok"
    assert "updated" in body["message"].lower()


def test_newsletter_update_email_not_found(client):
    resp = client.put(
        "/api/newsletter", json={"old_email": "nonexistent@example.com", "new_email": "new@example.com"})
    assert resp.status_code == 404
    body = resp.get_json()
    assert body["status"] == "error"
    assert "not found" in body["message"].lower()


def test_newsletter_manage_page_get(client):
    resp = client.get("/newsletter/manage")
    assert resp.status_code == 200
    assert b"Newsletter Subscription Management" in resp.data


def test_newsletter_manage_subscribe(client):
    resp = client.post("/newsletter/manage",
                       data={"email": "manage@example.com", "action": "subscribe"})
    assert resp.status_code == 200
    assert b"Successfully subscribed" in resp.data


def test_newsletter_manage_unsubscribe(client):
    # Subscribe first
    client.post("/newsletter/manage",
                data={"email": "manage@example.com", "action": "subscribe"})
    # Unsubscribe
    resp = client.post("/newsletter/manage",
                       data={"email": "manage@example.com", "action": "unsubscribe"})
    assert resp.status_code == 200
    assert b"Unsubscription Confirmed" in resp.data


def test_newsletter_manage_update(client):
    # Subscribe first
    client.post("/newsletter/manage",
                data={"email": "old@example.com", "action": "subscribe"})
    # Update
    resp = client.post("/newsletter/manage", data={
                       "old_email": "old@example.com", "email": "updated@example.com", "action": "update"})
    assert resp.status_code == 200
    # Check that some success message is displayed
    assert b"updated successfully" in resp.data.lower()


def test_newsletter_manage_invalid_email(client):
    resp = client.post("/newsletter/manage",
                       data={"email": "invalid-email", "action": "subscribe"})
    assert resp.status_code == 200
    assert b"Please enter a valid email address" in resp.data


def subscriber_exists(client, email):
    import sqlite3

    import server.database as database

    conn = sqlite3.connect(str(database.DB_PATH))
    try:
        cur = conn.execute("SELECT COUNT(*) FROM subscribers WHERE email = ?", (email,))
        return cur.fetchone()[0] == 1
    finally:
        conn.close()


def test_a_filled_honeypot_is_accepted_but_not_subscribed(client):
    resp = client.post("/api/newsletter", data={"email": "bot@example.com",
                                                "website": "http://spam.example"})
    assert resp.status_code == 201
    assert resp.get_json()["status"] == "ok"
    assert subscriber_exists(client, "bot@example.com") is False


def test_an_instant_newsletter_subscription_is_discarded(client):
    from server import tokens

    resp = client.post("/api/newsletter", data={"email": "fast@example.com",
                                                "form_token": tokens.issue()})
    assert resp.status_code == 201
    assert subscriber_exists(client, "fast@example.com") is False


def test_a_foreign_origin_newsletter_post_is_refused(client, monkeypatch):
    monkeypatch.setattr("server.settings.STRICT_ORIGIN_CHECK", True)
    monkeypatch.setattr("server.settings.ALLOWED_ORIGINS", ("https://site.example",))
    resp = client.post("/api/newsletter", data={"email": "x@example.com"},
                       headers={"Origin": "https://evil.example"})
    assert resp.status_code == 403
