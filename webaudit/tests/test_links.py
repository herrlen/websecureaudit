"""Tote Links, Weiterleitungsketten und interne http-Verweise."""
from __future__ import annotations

import pytest
from bs4 import BeautifulSoup

from webaudit.checks import seo
from webaudit.config import Config
from webaudit.models import Page, Severity


def _seite(url, html):
    return Page(url=url, status=200, headers={}, html=html, elapsed_ms=10,
                bytes=len(html), final_url=url)


class _Client:
    """Antwortet nach Tabelle: {url: (status, [weiterleitungen])}."""

    def __init__(self, tabelle):
        self.tabelle = tabelle
        self.gefragt: list[str] = []

    def head(self, url, **kw):
        self.gefragt.append(url)
        status, ketten = self.tabelle.get(url, (200, []))
        return Page(url=url, status=status, headers={}, html="", elapsed_ms=5,
                    bytes=0, redirects=list(ketten),
                    final_url=(ketten[-1] if ketten else url))


class _Ctx:
    def __init__(self, seiten, tabelle=None, **cfg):
        self.base = "https://beispiel.de/"
        self.pages = seiten
        self.client = _Client(tabelle or {})
        self.config = Config(**cfg)
        self.stack = None
        self._soups = {}

    @property
    def home(self):
        return self.pages[0]

    def soup(self, seite):
        if seite.url not in self._soups:
            self._soups[seite.url] = BeautifulSoup(seite.html, "html.parser")
        return self._soups[seite.url]


def ids(befunde):
    return {b.id for b in befunde}


def nach_id(befunde, kennung):
    treffer = [b for b in befunde if b.id == kennung]
    assert treffer, f"{kennung} nicht unter {sorted(ids(befunde))}"
    return treffer[0]


def test_toter_interner_link_wiegt_schwer():
    html = '<a href="/weg">fort</a>'
    ctx = _Ctx([_seite("https://beispiel.de/", html)],
               {"https://beispiel.de/weg": (404, [])})
    befund = nach_id(seo._links(ctx), "seo.broken_links.intern")
    assert befund.severity is Severity.HIGH


def test_toter_externer_link_wiegt_leichter():
    html = '<a href="https://fremd.de/weg">fort</a>'
    ctx = _Ctx([_seite("https://beispiel.de/", html)],
               {"https://fremd.de/weg": (404, [])})
    befunde = seo._links(ctx)
    assert nach_id(befunde, "seo.broken_links.extern").severity is Severity.LOW
    assert "seo.broken_links.intern" not in ids(befunde)


def test_www_gilt_als_dieselbe_website():
    html = '<a href="https://www.beispiel.de/weg">fort</a>'
    ctx = _Ctx([_seite("https://beispiel.de/", html)],
               {"https://www.beispiel.de/weg": (404, [])})
    assert "seo.broken_links.intern" in ids(seo._links(ctx))


def test_alle_seiten_werden_durchsucht_nicht_nur_die_startseite():
    ctx = _Ctx([_seite("https://beispiel.de/", '<a href="/a">a</a>'),
                _seite("https://beispiel.de/unter", '<a href="/b">b</a>')],
               {"https://beispiel.de/b": (404, [])})
    befund = nach_id(seo._links(ctx), "seo.broken_links.intern")
    assert "/b" in befund.evidence[0]
    assert "beispiel.de/unter" in befund.evidence[0]   # Quelle wird genannt


def test_weiterleitungskette():
    html = '<a href="/alt">alt</a>'
    ctx = _Ctx([_seite("https://beispiel.de/", html)],
               {"https://beispiel.de/alt":
                (200, ["https://beispiel.de/alt", "https://beispiel.de/mittel"])})
    befund = nach_id(seo._links(ctx), "seo.redirect_chains")
    assert befund.severity is Severity.LOW
    assert "2 Sprünge" in befund.evidence[0]


def test_ein_einzelner_sprung_ist_keine_kette():
    html = '<a href="/alt">alt</a>'
    ctx = _Ctx([_seite("https://beispiel.de/", html)],
               {"https://beispiel.de/alt": (200, ["https://beispiel.de/alt"])})
    assert "seo.redirect_chains" not in ids(seo._links(ctx))


def test_interner_http_link():
    html = '<a href="http://beispiel.de/seite">unsicher</a>'
    ctx = _Ctx([_seite("https://beispiel.de/", html)])
    assert nach_id(seo._links(ctx), "seo.interne_http_links").severity is Severity.LOW


def test_externer_http_link_wird_nicht_bemaengelt():
    html = '<a href="http://fremd.de/seite">fremd</a>'
    ctx = _Ctx([_seite("https://beispiel.de/", html)])
    assert "seo.interne_http_links" not in ids(seo._links(ctx))


def test_mailto_und_anker_werden_uebersprungen():
    html = ('<a href="mailto:a@b.de">m</a><a href="tel:+49">t</a>'
            '<a href="#unten">u</a><a href="javascript:void(0)">j</a>')
    ctx = _Ctx([_seite("https://beispiel.de/", html)])
    assert seo._links(ctx) == []
    assert ctx.client.gefragt == []


def test_eigene_links_kommen_zuerst_ins_budget():
    """Bei knappem Budget zaehlen die eigenen Seiten mehr als fremde."""
    html = ("".join(f'<a href="https://fremd.de/{i}">f</a>' for i in range(10))
            + '<a href="/eigen">e</a>')
    ctx = _Ctx([_seite("https://beispiel.de/", html)],
               {"https://beispiel.de/eigen": (404, [])}, max_link_checks=2)
    befunde = seo._links(ctx)
    assert ctx.client.gefragt[0] == "https://beispiel.de/eigen"
    assert "seo.broken_links.intern" in ids(befunde)


def test_gekuerztes_budget_wird_gemeldet():
    """Eine stille Grenze liest sich wie „alles geprueft“ – das waere gelogen."""
    html = "".join(f'<a href="/s{i}">s</a>' for i in range(10))
    ctx = _Ctx([_seite("https://beispiel.de/", html)], max_link_checks=3)
    befund = nach_id(seo._links(ctx), "seo.links.budget")
    assert "7 weitere" in befund.title
    assert befund.severity is Severity.INFO


def test_vollstaendige_pruefung_meldet_kein_budget():
    html = '<a href="/a">a</a>'
    ctx = _Ctx([_seite("https://beispiel.de/", html)], max_link_checks=25)
    assert "seo.links.budget" not in ids(seo._links(ctx))


def test_abschaltbar():
    html = '<a href="/weg">fort</a>'
    ctx = _Ctx([_seite("https://beispiel.de/", html)],
               {"https://beispiel.de/weg": (404, [])}, check_broken_links=False)
    assert seo._links(ctx) == []
    assert ctx.client.gefragt == []


def test_jeder_link_wird_nur_einmal_gefragt():
    html = '<a href="/a">1</a><a href="/a">2</a><a href="/a#x">3</a>'
    ctx = _Ctx([_seite("https://beispiel.de/", html)])
    seo._links(ctx)
    assert ctx.client.gefragt == ["https://beispiel.de/a"]
