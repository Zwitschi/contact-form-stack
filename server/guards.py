"""Request guards shared by the contact and newsletter endpoints.

Each guard returns a *reason* string when a submission should be discarded, or ``None`` when it may
continue. The routes own the HTTP answer (silently accepted, see W1/W2 in
``planning/2026-12-08-contact-form-hardening.md``); this module owns the decision.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Mapping, Optional, Tuple

from . import settings, spam, tokens
from .metrics import record_rejection


def allowed_origins() -> Tuple[str, ...]:
    """Return the configured origins, tolerating the legacy single-value variable."""
    origins = [origin.rstrip("/") for origin in settings.ALLOWED_ORIGINS if origin]
    legacy = (settings.ALLOWED_ORIGIN or "").rstrip("/")
    if legacy and legacy not in origins:
        origins.append(legacy)
    return tuple(origins)


def origin_acceptable(origin: Optional[str], referer: Optional[str]) -> bool:
    """Return True when the request may proceed past the origin check.

    A request without an ``Origin`` header is allowed: browsers with strict privacy settings strip
    it, and the bot that matters sends one anyway. Guessing here would reject real users to catch
    nothing.
    """
    if not settings.STRICT_ORIGIN_CHECK:
        return True
    origins = allowed_origins()
    if not origins:
        return True
    if not origin:
        return True
    if origin.rstrip("/") in origins:
        return True
    if referer and any(referer.startswith(candidate) for candidate in origins):
        return True
    return False


def form_guard(payload: Mapping[str, Any]) -> str | None:
    """Run the honeypot and the time-to-submit check, recording the rejection reason."""
    if settings.HONEYPOT_ENABLED:
        honeypot = str(payload.get(settings.HONEYPOT_FIELD) or "").strip()
        if honeypot:
            logging.warning("Honeypot field %r filled; discarding submission",
                            settings.HONEYPOT_FIELD)
            record_rejection("honeypot")
            return "honeypot"

    if settings.MIN_SUBMIT_SECONDS <= 0 and not settings.REQUIRE_FORM_TOKEN:
        return None

    token = str(payload.get("form_token") or "").strip()
    if not token:
        # Counted either way: this series is how the deployment decides whether it may enforce.
        record_rejection("missing_token")
        if settings.REQUIRE_FORM_TOKEN:
            logging.warning("Rejected submission without a form token")
            return "missing_token"
        return None

    status = tokens.verify(token, min_seconds=settings.MIN_SUBMIT_SECONDS)
    if status != "ok":
        logging.warning("Discarding submission with form token status %r", status)
        record_rejection(status)
        return status
    return None


def heuristic_guard(
    *,
    name: str,
    email: str,
    message: str,
    company: str = "",
    timeline: str = "",
) -> str | None:
    """Return ``"heuristics"`` when the payload scores at or above the threshold."""
    if not settings.SPAM_HEURISTICS_ENABLED:
        return None
    findings = spam.assess(name=name, email=email, message=message,
                           company=company, timeline=timeline)
    total = spam.score(findings)
    if total < settings.SPAM_SCORE_THRESHOLD:
        return None
    logging.warning("Discarding submission scored %s by heuristics: %s",
                    total, ", ".join(signal for signal, _weight in findings))
    record_rejection("heuristics")
    return "heuristics"
