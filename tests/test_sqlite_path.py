"""DATABASE_URL parsing: relative, absolute and plain paths."""
from __future__ import annotations

from pathlib import Path

import pytest

from server import settings


@pytest.mark.parametrize(
    "dsn,expected",
    [
        ("sqlite:///./forms.db", Path("forms.db")),
        ("sqlite:///forms.db", Path("forms.db")),
        ("sqlite:////tmp/absolute.db", Path("/tmp/absolute.db")),
        ("sqlite:////var/lib/app/forms.db", Path("/var/lib/app/forms.db")),
        ("sqlite:plain.db", Path("plain.db")),
        ("/srv/data/forms.db", Path("/srv/data/forms.db")),
    ],
)
def test_database_url_is_resolved_as_the_caller_meant_it(dsn, expected, monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_URL", dsn)
    assert settings.resolve_sqlite_path() == expected


def test_without_a_database_url_the_default_sits_beside_the_package(monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_URL", None)
    assert settings.resolve_sqlite_path() == settings.BASE_DIR / "data" / "forms.db"
