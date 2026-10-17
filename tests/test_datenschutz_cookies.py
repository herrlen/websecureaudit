"""Die Datenschutzerklärung beschreibt die Cookies, die das Portal setzt.

Gegenstück zu `test_cookies_secure.py`: Dort steht, welche Merkmale die
Cookies tragen, hier, dass die Erklärung (deutsch und englisch) dieselben
nennt.
"""
from __future__ import annotations

import pytest


@pytest.mark.parametrize("sprache, stand", [("de", "17. Oktober 2026"),
                                            ("en", "17 October 2026")])
def test_datenschutz_nennt_beide_cookies_mit_ihren_merkmalen(sprache, stand):
    import app as anwendung
    seite = anwendung._datenschutz_html(sprache)
    assert stand in seite
    for name in ("wsa_sitzung", "wsa_sprache"):
        assert f"<code>{name}</code>" in seite
    # Beide Absätze nennen die drei Merkmale, die der Code setzt.
    for merkmal in ("(HttpOnly)", "(Secure)", "(SameSite=Lax)"):
        assert seite.count(merkmal) >= 2, merkmal
    assert "genau ein Cookie" not in seite and "exactly one cookie" not in seite
