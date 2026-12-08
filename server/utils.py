"""Common utility helpers for the server package."""
from __future__ import annotations

import re
import uuid
from typing import Iterable, List  # noqa: F401  (Iterable is used in annotations below)

# Deliberately not RFC 5322: the grammar allows addresses no mail system accepts, and a strict
# parser rejects valid-but-unusual ones (quoted local parts, comments). What matters here is
# "shaped like a deliverable address", so: no spaces, exactly one `@`, a dot in the domain, a
# plausible TLD.
_EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[A-Za-z]{2,}$")

# The throwaway domains that actually appear in spam waves. Kept as a module constant rather than a
# large vendored list: a stale 3 000-entry list mostly rejects people who legitimately used a
# burner address, and `EMAIL_DISPOSABLE_DOMAINS` extends it per deployment.
DEFAULT_DISPOSABLE_DOMAINS = (
    "10minutemail.com",
    "guerrillamail.com",
    "guerrillamail.net",
    "mailinator.com",
    "sharklasers.com",
    "tempmail.com",
    "temp-mail.org",
    "throwawaymail.com",
    "trashmail.com",
    "yopmail.com",
    "getnada.com",
    "dispostable.com",
    "maildrop.cc",
    "mytemp.email",
    "spam4.me",
    "fakeinbox.com",
    "mailnesia.com",
    "tempr.email",
    "discard.email",
    "emailondeck.com",
)


def normalize_recipients(value: str | None) -> List[str]:
    """Split a comma separated string of emails into a clean list."""
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def is_valid_email(value: str) -> bool:
    """Return True when ``value`` is shaped like a deliverable address."""
    return bool(_EMAIL_RE.match((value or "").strip()))


def is_disposable_email(value: str, domains: Iterable[str] | None = None) -> bool:
    """Return True when the address belongs to a known throwaway domain."""
    address = (value or "").strip().lower()
    if "@" not in address:
        return False
    domain = address.rsplit("@", 1)[1].strip(".")
    known = DEFAULT_DISPOSABLE_DOMAINS if domains is None else domains
    return any(
        domain == candidate or domain.endswith("." + candidate)
        for candidate in (str(entry).strip().lower() for entry in known if entry)
    )


def generate_request_id() -> str:
    """Return a UUID4 string for request correlation."""
    return str(uuid.uuid4())
