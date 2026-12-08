"""Unit tests for the heuristic scorer: one test per signal, plus the boundaries."""
from __future__ import annotations

import pytest

from server import spam


def test_a_normal_enquiry_scores_nothing():
    findings = spam.assess(
        name="Anna Müller",
        email="anna@example.com",
        message=(
            "Guten Tag, wir planen die Migration unserer Buchhaltung und hätten gern ein "
            "Angebot für die Begleitung. Zeitraum: Q2 nächsten Jahres."
        ),
        company="Müller GmbH",
        timeline="Q2",
    )
    assert findings == []
    assert spam.score(findings) == 0


def test_a_single_reference_link_is_not_a_url_burst():
    findings = spam.assess(
        name="Ben", email="ben@example.com",
        message="See the specification at https://example.org/spec for the details please.",
    )
    assert "url_burst" not in dict(findings)


def test_three_links_are_a_url_burst():
    findings = dict(spam.assess(
        name="Ben", email="ben@example.com",
        message="Read https://a.example, https://b.example and www.c.example today please.",
    ))
    assert findings["url_burst"] == 2


def test_three_links_inside_a_paragraph_are_not_a_rejection():
    """A person citing three sources is not a spam wave; prose around the links proves it."""
    findings = spam.assess(
        name="Ben", email="ben@example.com",
        message=(
            "For the migration we compared the three sources in the appendix: "
            "https://a.example/spec, https://b.example/notes and www.c.example/faq. "
            "The second one matches what you described in the workshop last week, so that "
            "is the path I would take if the timeline holds."
        ),
    )
    assert spam.score(findings) < 3


def test_bare_links_are_link_dominant():
    findings = dict(spam.assess(
        name="x", email="x@example.com",
        message="https://a.example https://b.example www.c.example"))
    assert findings["link_dominant"] == 2
    assert spam.score(findings.items()) >= 3


def test_a_short_message_that_is_only_a_link_scores_twice():
    findings = dict(spam.assess(
        name="x", email="x@example.com", message="https://cheap.example"))
    assert findings["link_only"] == 2


def test_one_keyword_is_not_a_keyword_run():
    findings = dict(spam.assess(
        name="Ben", email="ben@example.com",
        message="We are interested in your casino reporting module.",
    ))
    assert "keyword_run" not in findings


def test_two_keywords_make_a_run():
    findings = dict(spam.assess(
        name="x", email="x@example.com",
        message="Buy viagra and cialis without a prescription.",
    ))
    assert findings["keyword_run"] == 2


def test_pure_cyrillic_is_not_penalised_for_its_script_alone():
    """A message written entirely in Cyrillic scores 1.0 on the ratio — still only one signal."""
    findings = dict(spam.assess(
        name="Иван", email="ivan@example.com",
        message="Здравствуйте, мы хотели бы обсудить сотрудничество с вашей компанией.",
    ))
    assert findings["script_mix"] == 2
    # ... and on its own that is below the default threshold of 3.
    assert spam.score(findings.items()) < 3


def test_latin_with_a_foreign_block_is_flagged():
    findings = dict(spam.assess(
        name="x", email="x@example.com",
        message="Cheap offers. 您好，我们需要 SEO 服务，也提供 backlink。",
    ))
    assert findings["script_mix"] == 2


def test_a_message_without_any_whitespace_is_a_long_token():
    findings = dict(spam.assess(
        name="x", email="x@example.com", message="a" * 250))
    assert findings["long_token"] == 2


def test_a_short_token_is_tolerated():
    findings = dict(spam.assess(
        name="x", email="x@example.com", message="a" * 120))
    assert "long_token" not in findings


def test_the_message_repeating_the_sender_identity_is_weighted_lightly():
    findings = dict(spam.assess(
        name="Spammer", email="spammer@example.com",
        message="spammer@example.com",
    ))
    assert findings["email_repeat"] == 1


def test_a_disposable_address_scores_two(monkeypatch):
    monkeypatch.setattr("server.settings.EMAIL_DISPOSABLE_DOMAINS",
                        ("mailinator.com", "yopmail.com"))
    findings = dict(spam.assess(
        name="x", email="x@mailinator.com", message="Hello, please send the catalogue."))
    assert findings["disposable_email"] == 2


def test_a_subdomain_of_a_disposable_domain_counts(monkeypatch):
    monkeypatch.setattr("server.settings.EMAIL_DISPOSABLE_DOMAINS", ("mailinator.com",))
    findings = dict(spam.assess(
        name="x", email="x@inbox.mailinator.com", message="Hello there."))
    assert findings["disposable_email"] == 2


def test_score_sums_the_weights():
    assert spam.score([("a", 2), ("b", 1)]) == 3
    assert spam.score([]) == 0


@pytest.mark.parametrize(
    "text,expected",
    [
        ("no links here", 0),
        ("https://a.example", 1),
        ("www.a.example", 1),
        ("http://a.example https://b.example www.c.example", 3),
        ("[url=https://a.example]x[/url]", 2),
    ],
)
def test_count_urls(text, expected):
    assert spam.count_urls(text) == expected
