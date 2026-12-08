"""Signed form tokens: a "when was this form rendered" stamp the client cannot forge.

The token is ``<issued_at>.<hmac>``. It is signed with ``SECRET_KEY`` and needs no storage, which
matters because the app must stay stateless behind the container's load balancer.

``verify`` returns a *reason* rather than a boolean so the caller can count ``bad_token``
separately from ``too_fast`` — a forged token and a bot that posts instantly are different events.
"""
from __future__ import annotations

import hashlib
import hmac
import time
from typing import Optional

from . import settings

_SIGNATURE_LENGTH = 32


def _sign(payload: str) -> str:
    key = (settings.SECRET_KEY or "").encode("utf-8")
    return hmac.new(key, payload.encode("utf-8"), hashlib.sha256).hexdigest()[:_SIGNATURE_LENGTH]


def issue(now: Optional[float] = None) -> str:
    """Return a fresh signed token for the current (or supplied) time."""
    issued_at = str(int(time.time() if now is None else now))
    return f"{issued_at}.{_sign(issued_at)}"


def verify(token: str, *, min_seconds: int, now: Optional[float] = None) -> str:
    """Return ``"ok"``, ``"bad_token"`` or ``"too_fast"`` for ``token``.

    ``min_seconds`` of 0 disables the age check but not the signature check.
    """
    if not token or "." not in token:
        return "bad_token"
    issued_at, signature = token.split(".", 1)
    if not issued_at.isdigit():
        return "bad_token"
    if not hmac.compare_digest(_sign(issued_at), signature):
        return "bad_token"

    current = time.time() if now is None else now
    age = current - int(issued_at)
    # A future timestamp means a clock skew or a hand-made token; both are bots.
    if age < 0 or age < min_seconds:
        return "too_fast"
    return "ok"
