"""Tests for the guard layer: origin, honeypot, timing and the heuristic threshold."""
from __future__ import annotations

import pytest

from server import guards, tokens


@pytest.fixture(autouse=True)
def quiet_guards(monkeypatch):
    """Default the flags so each test only states the one it cares about."""
    monkeypatch.setattr("server.settings.STRICT_ORIGIN_CHECK", True)
    monkeypatch.setattr("server.settings.ALLOWED_ORIGINS", ("https://site.example",))
    monkeypatch.setattr("server.settings.ALLOWED_ORIGIN", None)
    monkeypatch.setattr("server.settings.HONEYPOT_ENABLED", True)
    monkeypatch.setattr("server.settings.MIN_SUBMIT_SECONDS", 3)
    monkeypatch.setattr("server.settings.REQUIRE_FORM_TOKEN", False)
    monkeypatch.setattr("server.settings.SPAM_HEURISTICS_ENABLED", True)
    monkeypatch.setattr("server.settings.SPAM_SCORE_THRESHOLD", 3)
    yield


# ------------------------------- origin ------------------------------------

def test_a_listed_origin_is_accepted():
    assert guards.origin_acceptable("https://site.example", None) is True


def test_a_foreign_origin_is_refused():
    assert guards.origin_acceptable("https://evil.example", None) is False


def test_a_foreign_origin_with_a_listed_referer_is_accepted():
    assert guards.origin_acceptable("https://evil.example", "https://site.example/page") is True


def test_a_missing_origin_is_accepted_so_privacy_browsers_still_work():
    assert guards.origin_acceptable(None, None) is True


def test_the_legacy_single_origin_variable_is_still_honoured(monkeypatch):
    monkeypatch.setattr("server.settings.ALLOWED_ORIGINS", ())
    monkeypatch.setattr("server.settings.ALLOWED_ORIGIN", "https://legacy.example/")
    assert guards.allowed_origins() == ("https://legacy.example",)
    assert guards.origin_acceptable("https://legacy.example", None) is True


def test_an_empty_allowlist_skips_the_check(monkeypatch):
    monkeypatch.setattr("server.settings.ALLOWED_ORIGINS", ())
    monkeypatch.setattr("server.settings.ALLOWED_ORIGIN", None)
    assert guards.origin_acceptable("https://evil.example", None) is True


def test_disabling_the_check_accepts_everything(monkeypatch):
    monkeypatch.setattr("server.settings.STRICT_ORIGIN_CHECK", False)
    assert guards.origin_acceptable("https://evil.example", None) is True


# ------------------------------- honeypot ----------------------------------

def test_an_empty_honeypot_passes():
    assert guards.form_guard({"website": ""}) is None


def test_a_filled_honeypot_is_discarded():
    assert guards.form_guard({"website": "http://spam.example"}) == "honeypot"


def test_the_honeypot_can_be_switched_off(monkeypatch):
    monkeypatch.setattr("server.settings.HONEYPOT_ENABLED", False)
    assert guards.form_guard({"website": "http://spam.example"}) is None


def test_the_honeypot_field_name_is_configurable(monkeypatch):
    monkeypatch.setattr("server.settings.HONEYPOT_FIELD", "company_url")
    assert guards.form_guard({"company_url": "x"}) == "honeypot"


# ------------------------------- timing ------------------------------------

def test_a_missing_token_is_tolerated_by_default():
    assert guards.form_guard({}) is None


def test_a_missing_token_is_rejected_when_required(monkeypatch):
    monkeypatch.setattr("server.settings.REQUIRE_FORM_TOKEN", True)
    assert guards.form_guard({}) == "missing_token"


def test_a_fresh_token_is_discarded_as_too_fast():
    payload = {"form_token": tokens.issue()}
    assert guards.form_guard(payload) == "too_fast"


def test_an_old_enough_token_passes(monkeypatch):
    monkeypatch.setattr("server.settings.MIN_SUBMIT_SECONDS", 0)
    assert guards.form_guard({"form_token": tokens.issue()}) is None


def test_a_forged_token_is_discarded():
    assert guards.form_guard({"form_token": "123.456"}) == "bad_token"


def test_timing_can_be_disabled_entirely(monkeypatch):
    monkeypatch.setattr("server.settings.MIN_SUBMIT_SECONDS", 0)
    monkeypatch.setattr("server.settings.REQUIRE_FORM_TOKEN", False)
    assert guards.form_guard({"form_token": "123.456"}) is None


# ------------------------------ heuristics ---------------------------------

def test_a_clean_payload_passes_the_heuristics():
    assert guards.heuristic_guard(
        name="Anna", email="anna@example.com",
        message="Guten Tag, wir hätten gern ein Angebot für die Migration.") is None


def test_a_spammy_payload_is_discarded():
    assert guards.heuristic_guard(
        name="x", email="x@example.com",
        message="https://a.example https://b.example www.c.example") == "heuristics"


def test_the_threshold_is_the_boundary(monkeypatch):
    payload = dict(name="x", email="x@example.com",
                   message="https://a.example https://b.example www.c.example")
    monkeypatch.setattr("server.settings.SPAM_SCORE_THRESHOLD", 99)
    assert guards.heuristic_guard(**payload) is None
    monkeypatch.setattr("server.settings.SPAM_SCORE_THRESHOLD", 2)
    assert guards.heuristic_guard(**payload) == "heuristics"


def test_the_heuristics_can_be_switched_off(monkeypatch):
    monkeypatch.setattr("server.settings.SPAM_HEURISTICS_ENABLED", False)
    assert guards.heuristic_guard(
        name="x", email="x@example.com",
        message="https://a.example https://b.example www.c.example") is None
