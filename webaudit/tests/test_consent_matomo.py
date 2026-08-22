"""Cookieloses Matomo ist nicht einwilligungspflichtig.

Aufgefallen an der eigenen Seite: Der bloße Fund von `_paq.push` im
Quelltext löste einen Blocker aus, ohne zu prüfen, ob überhaupt etwas auf
dem Endgerät gespeichert wird. § 25 TDDDG setzt aber genau das voraus.

Der Fehlalarm hätte jeden Kunden getroffen, der seine Reichweitenmessung
korrekt cookiefrei konfiguriert – also gerade die, die es richtig machen.
"""
from __future__ import annotations

from webaudit.checks import consent
from webaudit.models import Severity

ZAEHLER_COOKIELOS = """
<script>var _paq=window._paq=window._paq||[];
_paq.push(['disableCookies']);_paq.push(['trackPageView']);</script>
"""
ZAEHLER_MIT_COOKIES = """
<script>var _paq=window._paq=window._paq||[];
_paq.push(['trackPageView']);</script>
"""


class _Seite:
    def __init__(self, html, cookies=""):
        self.html = html
        self.headers = {"set-cookie": cookies} if cookies else {}
        self.ok = True
        self.status = 200
        self.final_url = "https://beispiel.test/"
        self.url = "https://beispiel.test/"


class _Ctx:
    def __init__(self, html, cookies=""):
        self.html_all = html
        self.extra = {}
        self._seite = _Seite(html, cookies)


def _laufen(monkeypatch, html, cookies=""):
    ctx = _Ctx(html, cookies)
    monkeypatch.setattr(consent, "_fresh_fetch", lambda c: c._seite)
    return consent.run(ctx)


def ids(befunde):
    return {b.id for b in befunde}


def test_cookieloses_matomo_loest_keinen_blocker_aus(monkeypatch):
    befunde = _laufen(monkeypatch, ZAEHLER_COOKIELOS)
    assert "consent.missing_cmp" not in ids(befunde)


def test_und_wird_ausdruecklich_als_in_ordnung_ausgewiesen(monkeypatch):
    """Schweigen sähe aus, als hätte die Prüfung nichts bemerkt."""
    befunde = _laufen(monkeypatch, ZAEHLER_COOKIELOS)
    treffer = [b for b in befunde if b.id == "consent.matomo_cookielos"]
    assert treffer, sorted(ids(befunde))
    assert treffer[0].severity is Severity.OK
    assert "§ 25 TDDDG" in treffer[0].summary


def test_matomo_mit_cookies_bleibt_einwilligungspflichtig(monkeypatch):
    befunde = _laufen(monkeypatch, ZAEHLER_MIT_COOKIES)
    assert "consent.missing_cmp" in ids(befunde)
    assert "consent.matomo_cookielos" not in ids(befunde)


def test_gesetztes_trackingcookie_schlaegt_die_absichtserklaerung(monkeypatch):
    """`disableCookies` im Quelltext und trotzdem ein Cookie: Dann zählt,
    was beobachtet wurde, nicht was dasteht."""
    befunde = _laufen(monkeypatch, ZAEHLER_COOKIELOS, cookies="_pk_id=abc; Path=/")
    assert "consent.missing_cmp" in ids(befunde)
    assert "consent.matomo_cookielos" not in ids(befunde)


def test_zweiter_zaehler_daneben_hebt_die_ausnahme_auf(monkeypatch):
    """Google Analytics speichert immer – dann hilft cookieloses Matomo nicht."""
    befunde = _laufen(monkeypatch, ZAEHLER_COOKIELOS + "<script>gtag('js')</script>")
    assert "consent.missing_cmp" in ids(befunde)
    assert "consent.matomo_cookielos" not in ids(befunde)


def test_minifizierter_aufruf_wird_erkannt(monkeypatch):
    """Das Schnipsel wird oft ohne Leerzeichen ausgeliefert."""
    befunde = _laufen(monkeypatch,
                      '<script>_paq.push(["disableCookies"]);_paq.push(["trackPageView"])</script>')
    assert "consent.matomo_cookielos" in ids(befunde)


def test_ohne_jeden_zaehler_passiert_nichts(monkeypatch):
    befunde = _laufen(monkeypatch, "<p>nur Text</p>")
    assert "consent.missing_cmp" not in ids(befunde)
    assert "consent.matomo_cookielos" not in ids(befunde)
