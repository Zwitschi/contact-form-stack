"""Tests for the signed form token and the email validation it sits beside."""
from __future__ import annotations

import pytest

from server import tokens
from server.utils import is_disposable_email, is_valid_email


def test_a_fresh_token_round_trips():
    token = tokens.issue()
    assert token.count(".") == 1
    assert tokens.verify(token, min_seconds=0) == "ok"


def test_a_young_token_is_too_fast():
    token = tokens.issue(now=1_000_000)
    assert tokens.verify(token, min_seconds=5, now=1_000_002) == "too_fast"


def test_an_old_enough_token_passes():
    token = tokens.issue(now=1_000_000)
    assert tokens.verify(token, min_seconds=5, now=1_000_010) == "ok"


def test_a_future_timestamp_is_rejected():
    token = tokens.issue(now=1_000_100)
    assert tokens.verify(token, min_seconds=0, now=1_000_000) == "too_fast"


def test_a_tampered_timestamp_is_a_bad_token():
    token = tokens.issue(now=1_000_000)
    _issued, signature = token.split(".")
    assert tokens.verify(f"999999.{signature}", min_seconds=0, now=1_000_100) == "bad_token"


def test_a_tampered_signature_is_a_bad_token():
    token = tokens.issue(now=1_000_000)
    issued, _signature = token.split(".")
    assert tokens.verify(f"{issued}.{'0' * 32}", min_seconds=0) == "bad_token"


@pytest.mark.parametrize("token", ["", "nonsense", "abc.def", ".", "1.2.3"])
def test_malformed_tokens_are_bad_tokens(token):
    assert tokens.verify(token, min_seconds=0) == "bad_token"


def test_a_changed_secret_invalidates_the_token(monkeypatch):
    token = tokens.issue(now=1_000_000)
    monkeypatch.setattr("server.settings.SECRET_KEY", "a-different-secret")
    assert tokens.verify(token, min_seconds=0, now=1_000_100) == "bad_token"


@pytest.mark.parametrize(
    "value,expected",
    [
        ("anna@example.com", True),
        ("anna.mueller+news@example.co.uk", True),
        ("anna@example", False),
        ("anna@example.c", False),
        ("a@b.c", False),
        ("anna@@example.com", False),
        ("anna@exa mple.com", False),
        ("", False),
        ("@example.com", False),
    ],
)
def test_email_shape(value, expected):
    assert is_valid_email(value) is expected


@pytest.mark.parametrize(
    "value,expected",
    [
        ("x@mailinator.com", True),
        ("x@inbox.mailinator.com", True),
        ("x@example.com", False),
        ("not-an-address", False),
    ],
)
def test_disposable_domains(value, expected):
    assert is_disposable_email(value, ("mailinator.com",)) is expected
