"""Heuristic spam scoring for contact and newsletter payloads.

Deliberately pure: no Flask, no database, no network. The caller decides what a score *means*
(the threshold lives in :mod:`server.settings`), which keeps this module unit-testable and lets
the same signals serve both forms.

Every finding is a ``(signal, weight)`` pair, so a rejection can be explained in the log without
guessing which rule fired.
"""
from __future__ import annotations

import re
from typing import Iterable, List, Tuple

from . import settings
from .utils import is_disposable_email

# `http://`, `https://`, `www.` and BBCode ``[url]``/``[url=...]`` are the link shapes that show
# up in automated submissions; a user pasting a reference rarely produces three of them.
URL_RE = re.compile(r"https?://|www\.|\[url[=\]]", re.IGNORECASE)

# Kept short and word-bounded on purpose: a longer list mostly produces false positives in a
# German-language enquiry ("Kredit" is a legitimate word in a loan enquiry, so it is not here).
SPAM_KEYWORDS = (
    "seo services",
    "backlink",
    "guest post",
    "casino",
    "viagra",
    "cialis",
    "escort",
    "crypto wallet",
    "click here",
    "buy now",
    "free quote",
    "work from home",
)

_FOREIGN_LETTER_RE = re.compile(r"[\u0400-\u04ff\u4e00-\u9fff]")
_LATIN_LETTER_RE = re.compile(r"[A-Za-z]")
_WHITESPACE_RE = re.compile(r"\s")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]")

# Thresholds for the individual signals. Named so a test can assert the intent, not the number.
MIN_URL_BURST = 3
MIN_KEYWORD_HITS = 2
SCRIPT_MIX_RATIO = 0.25
LONG_TOKEN_LENGTH = 200
SHORT_MESSAGE_LENGTH = 40


def count_urls(text: str) -> int:
    """Return how many link shapes appear in ``text``."""
    return len(URL_RE.findall(text or ""))


def non_link_text(text: str) -> str:
    """Return ``text`` with the URLs removed — what is left is the actual message."""
    return URL_RE.sub(" ", text or "").strip()


def keyword_hits(text: str) -> List[str]:
    """Return the spam phrases present in ``text``, deduplicated and lower-cased."""
    lowered = (text or "").lower()
    return [phrase for phrase in SPAM_KEYWORDS if phrase in lowered]


def foreign_letter_ratio(text: str) -> float:
    """Return the share of letters that are Cyrillic or CJK.

    Not a judgement about the language — a message written *only* in Cyrillic scores 1.0 and is
    still just one signal. It is the *mix* that is suspicious: Latin text with a block of another
    script pasted into it is what link-farm templates look like.
    """
    letters = _FOREIGN_LETTER_RE.findall(text or "") + _LATIN_LETTER_RE.findall(text or "")
    if not letters:
        return 0.0
    return len(_FOREIGN_LETTER_RE.findall(text or "")) / len(letters)


def _looks_like_email_repeat(name: str, email: str, message: str) -> bool:
    """Return True when the message merely repeats the sender's own identity."""
    if not email or "@" not in email or email.lower() not in (message or "").lower():
        return False
    local = _NON_ALNUM_RE.sub("", email.split("@", 1)[0].lower())
    normalized_name = _NON_ALNUM_RE.sub("", (name or "").lower())
    if not local or not normalized_name:
        return False
    return local == normalized_name or normalized_name in local


def assess(
    *,
    name: str,
    email: str,
    message: str,
    company: str = "",
    timeline: str = "",
) -> List[Tuple[str, int]]:
    """Return the findings for one submission as ``(signal, weight)`` pairs.

    An empty list means "nothing suspicious". The weights are additive; the caller compares the
    sum against ``SPAM_SCORE_THRESHOLD``.
    """
    combined = " ".join(part for part in (message, company, timeline) if part)
    findings: List[Tuple[str, int]] = []

    urls = count_urls(combined)
    if urls >= MIN_URL_BURST:
        findings.append(("url_burst", 2))
    if urls and len((message or "").strip()) < SHORT_MESSAGE_LENGTH:
        findings.append(("link_only", 2))
    # Three links inside a paragraph are a person citing sources; three links with two words
    # around them are a delivery mechanism. Only the second is worth a second finding.
    if urls >= 2 and len(non_link_text(message)) < SHORT_MESSAGE_LENGTH:
        findings.append(("link_dominant", 2))

    hits = keyword_hits(combined)
    if len(hits) >= MIN_KEYWORD_HITS:
        findings.append(("keyword_run", 2))

    if foreign_letter_ratio(combined) >= SCRIPT_MIX_RATIO:
        findings.append(("script_mix", 2))

    stripped = (message or "").strip()
    if len(stripped) > LONG_TOKEN_LENGTH and not _WHITESPACE_RE.search(stripped):
        findings.append(("long_token", 2))

    if _looks_like_email_repeat(name, email, message):
        findings.append(("email_repeat", 1))

    if is_disposable_email(email, settings.EMAIL_DISPOSABLE_DOMAINS):
        findings.append(("disposable_email", 2))

    return findings


def score(findings: Iterable[Tuple[str, int]]) -> int:
    """Return the summed weight of ``findings``."""
    return sum(weight for _signal, weight in findings)
