"""Environment driven configuration values."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from .utils import DEFAULT_DISPOSABLE_DOMAINS, normalize_recipients

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev")
SENTRY_DSN = os.getenv("SENTRY_DSN")
SENTRY_TRACES_SAMPLE_RATE = float(
    os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.0"))
ENABLE_REQUEST_LOGS = os.getenv("ENABLE_REQUEST_LOGS", "true").lower() in {
    "1", "true", "yes"}
ENABLE_JSON_LOGS = os.getenv("ENABLE_JSON_LOGS", "false").lower() in {
    "1", "true", "yes"}

DATABASE_URL = os.getenv("DATABASE_URL")
POSTGRES_URL = os.getenv("POSTGRES_URL")


def resolve_sqlite_path() -> Path:
    """Resolve the configured SQLite path honouring DATABASE_URL.

    SQLAlchemy's convention, which callers copy: ``sqlite:///relative.db`` is relative to the
    working directory, ``sqlite:////absolute/path.db`` is absolute. The previous regex swallowed
    the fourth slash, so an "absolute" DSN silently became a relative directory named ``tmp/``.
    """
    if not DATABASE_URL:
        return BASE_DIR / "data" / "forms.db"
    if not DATABASE_URL.startswith("sqlite:"):
        return Path(DATABASE_URL)

    rest = DATABASE_URL.split("sqlite:", 1)[1]
    if rest.startswith("//"):
        rest = rest[2:]
    if rest.startswith("//"):
        return Path("/" + rest.lstrip("/"))
    return Path(rest.lstrip("/") or "data/forms.db")


SQLITE_DB_PATH = resolve_sqlite_path()

RATE_LIMIT_MAX = int(os.getenv("RATE_LIMIT_MAX", "10"))
RATE_LIMIT_WINDOW = int(os.getenv("RATE_LIMIT_WINDOW", "60"))
REDIS_URL = os.getenv("REDIS_URL")


def _csv(value: str | None) -> tuple[str, ...]:
    """Split a comma separated environment value, dropping blanks."""
    return tuple(item.strip() for item in (value or "").split(",") if item.strip())


# Origin enforcement defaults to on. When no origin is configured the check is skipped and
# *warned about once at startup* (see middleware), which is the only way the setting stays useful:
# a warning on every request is a warning nobody reads.
STRICT_ORIGIN_CHECK = os.getenv("STRICT_ORIGIN_CHECK", "true").lower() in {
    "1", "true", "yes"}
ALLOWED_ORIGINS = _csv(os.getenv("ALLOWED_ORIGINS"))
ALLOWED_ORIGIN = os.getenv("ALLOWED_ORIGIN")  # legacy single value, merged by `guards.allowed_origins`

# Form guards (see planning/2026-12-08-contact-form-hardening.md). Every one of them is switchable
# with an environment change so a bad rollout is a variable edit, not a rebuild.
HONEYPOT_ENABLED = os.getenv("HONEYPOT_ENABLED", "true").lower() in {"1", "true", "yes"}
HONEYPOT_FIELD = os.getenv("HONEYPOT_FIELD", "website")
MIN_SUBMIT_SECONDS = int(os.getenv("MIN_SUBMIT_SECONDS", "3"))
REQUIRE_FORM_TOKEN = os.getenv("REQUIRE_FORM_TOKEN", "false").lower() in {"1", "true", "yes"}
SPAM_HEURISTICS_ENABLED = os.getenv("SPAM_HEURISTICS_ENABLED", "true").lower() in {
    "1", "true", "yes"}
SPAM_SCORE_THRESHOLD = int(os.getenv("SPAM_SCORE_THRESHOLD", "3"))

EMAIL_DISPOSABLE_DOMAINS = _csv(os.getenv("EMAIL_DISPOSABLE_DOMAINS")) or DEFAULT_DISPOSABLE_DOMAINS

SMTP_SETTINGS = {
    "host": os.getenv("SMTP_HOST"),
    "port": int(os.getenv("SMTP_PORT", "587")),
    "username": os.getenv("SMTP_USERNAME"),
    "password": os.getenv("SMTP_PASSWORD"),
    "sender": os.getenv("SMTP_SENDER"),
    "use_tls": os.getenv("SMTP_USE_TLS", "true").lower() in {"1", "true", "yes"},
    "recipients": normalize_recipients(os.getenv("SMTP_RECIPIENTS")),
}

EMAIL_NOTIFY_CONTACT_FORM = os.getenv("EMAIL_NOTIFY_CONTACT_FORM", "true").lower() in {
    "1", "true", "yes"}
EMAIL_NOTIFY_NEWSLETTER_SIGNUPS = os.getenv("EMAIL_NOTIFY_NEWSLETTER_SIGNUPS", "false").lower() in {
    "1", "true", "yes"}

SMTP_SETTINGS["notify_contact_form"] = EMAIL_NOTIFY_CONTACT_FORM
SMTP_SETTINGS["notify_newsletter_signups"] = EMAIL_NOTIFY_NEWSLETTER_SIGNUPS

if not SMTP_SETTINGS["sender"] and SMTP_SETTINGS["username"]:
    SMTP_SETTINGS["sender"] = SMTP_SETTINGS["username"]

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin")

# Customer branding: `SITE_NAME` is the customer-facing name shown in emails, `SITE_URL` the public
# origin (no trailing slash) used for links. Keeping them separate from `ALLOWED_ORIGIN` lets one
# deployment serve several customer domains while each email is branded correctly.
SITE_NAME = os.getenv("SITE_NAME", "Contact Form")
SITE_URL = (os.getenv("SITE_URL") or "").rstrip("/")

NEWSLETTER_CONFIRMATION_TEMPLATE = os.getenv("NEWSLETTER_CONFIRMATION_TEMPLATE", """
<html>
<body>
    <h2>Welcome to {site_name}!</h2>
    <p>Thank you for subscribing to our newsletter. You're now part of our community and will receive updates on our latest news and offers.</p>
    <p>If you wish to unsubscribe at any time, you can do so by visiting our <a href="{site_url}/newsletter/manage">subscription management page</a>.</p>
    <p>Best regards,<br>{site_name} Team</p>
</body>
</html>
""").strip()
