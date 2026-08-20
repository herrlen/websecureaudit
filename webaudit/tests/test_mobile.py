"""Mobile Nutzbarkeit – Prüfungen am Markup."""
from __future__ import annotations

import pytest
from bs4 import BeautifulSoup

from webaudit.checks import mobile
from webaudit.models import Severity


class _Seite:
    def __init__(self, html):
        self.html = html
        self.final_url = "https://beispiel.de/"
        self.url = self.final_url


class _Ctx:
    """Nur so viel Kontext, wie das Modul anfasst."""
    def __init__(self, html):
        self.base = "https://beispiel.de/"
        self.pages = [_Seite(html)]
        self._soups = {}

    @property
    def home(self):
        return self.pages[0]

    def soup(self, seite):
        if seite.url not in self._soups:
            self._soups[seite.url] = BeautifulSoup(seite.html, "html.parser")
        return self._soups[seite.url]


def seite(kopf="", koerper=""):
    return f"<html><head>{kopf}</head><body>{koerper}</body></html>"


VIEWPORT = '<meta name="viewport" content="width=device-width, initial-scale=1">'


def ids(befunde):
    return {b.id for b in befunde}


def nach_id(befunde, kennung):
    treffer = [b for b in befunde if b.id == kennung]
    assert treffer, f"{kennung} nicht unter {sorted(ids(befunde))}"
    return treffer[0]


# ------------------------------------------------------------------ Viewport
def test_fehlender_viewport_bleibt_der_seo_pruefung():
    """Er steht schon als seo.viewport.missing – zweimal melden hilft niemandem."""
    befunde = mobile.run(_Ctx(seite()))
    assert befunde == []


def test_ohne_viewport_kein_freispruch():
    """„Alles in Ordnung“ wäre falsch, solange der Viewport ganz fehlt."""
    assert "mobile.ok" not in ids(mobile.run(_Ctx(seite())))


def test_viewport_ohne_device_width():
    kopf = '<meta name="viewport" content="width=1024">'
    assert nach_id(mobile.run(_Ctx(seite(kopf))), "mobile.viewport.breite")


@pytest.mark.parametrize("inhalt", [
    "width=device-width, user-scalable=no",
    "width=device-width, maximum-scale=1",
    "width=device-width, maximum-scale=1.0",
])
def test_unterdrueckter_zoom(inhalt):
    kopf = f'<meta name="viewport" content="{inhalt}">'
    befund = nach_id(mobile.run(_Ctx(seite(kopf))), "mobile.viewport.zoom")
    assert befund.severity is Severity.HIGH
    assert "BFSG" in befund.frameworks


def test_maximum_scale_ab_zwei_ist_erlaubt():
    kopf = '<meta name="viewport" content="width=device-width, maximum-scale=5">'
    assert "mobile.viewport.zoom" not in ids(mobile.run(_Ctx(seite(kopf))))


# ------------------------------------------------------------------ Breiten
def test_feste_breite_im_style_attribut():
    koerper = '<div style="width: 980px">breit</div>'
    befund = nach_id(mobile.run(_Ctx(seite(VIEWPORT, koerper))), "mobile.feste_breite")
    assert befund.severity is Severity.MEDIUM


def test_schmale_feste_breite_ist_kein_befund():
    koerper = '<div style="width: 280px">schmal</div>'
    assert "mobile.feste_breite" not in ids(mobile.run(_Ctx(seite(VIEWPORT, koerper))))


@pytest.mark.parametrize("stil", [
    "max-width: 1180px",
    "max-width:1180px;margin:0 auto",
    "MAX-WIDTH: 980px",
])
def test_max_width_ist_die_loesung_und_kein_mangel(stil):
    """Am 2026-08-20 an der eigenen Seite aufgefallen: Sechs Meldungen für
    genau das Muster, das der Befund selbst empfiehlt."""
    koerper = f'<div style="{stil}">richtig gemacht</div>'
    assert "mobile.feste_breite" not in ids(mobile.run(_Ctx(seite(VIEWPORT, koerper))))


def test_max_width_im_stylesheet_ebenso():
    kopf = VIEWPORT + "<style>.wrap { max-width: 1180px; margin: 0 auto }</style>"
    assert "mobile.feste_breite" not in ids(mobile.run(_Ctx(seite(kopf))))


def test_min_width_zaehlt_weiterhin():
    """min-width über der Gerätebreite erzwingt waagerechtes Scrollen."""
    koerper = '<div style="min-width: 900px">zu breit</div>'
    assert nach_id(mobile.run(_Ctx(seite(VIEWPORT, koerper))), "mobile.feste_breite")


def test_bilder_mit_massangabe_sind_kein_mobiler_mangel():
    """width/height am Bild ist genau das, was perf.img.dimensions verlangt –
    beides zu melden hieße, zwei widersprüchliche Anweisungen zu geben."""
    koerper = '<img src="/a.jpg" width="1200" height="800">'
    assert "mobile.feste_breite" not in ids(mobile.run(_Ctx(seite(VIEWPORT, koerper))))


def test_alte_width_attribute_an_tabellen():
    koerper = '<table width="900"><tr><td>x</td></tr></table>'
    assert nach_id(mobile.run(_Ctx(seite(VIEWPORT, koerper))), "mobile.feste_breite")


def test_prozentbreite_stoert_nicht():
    koerper = '<table width="100%"><tr><td>x</td></tr></table>'
    assert "mobile.feste_breite" not in ids(mobile.run(_Ctx(seite(VIEWPORT, koerper))))


# ------------------------------------------------------------------ Tastaturen
def test_email_als_textfeld():
    koerper = '<input type="text" name="email">'
    befund = nach_id(mobile.run(_Ctx(seite(VIEWPORT, koerper))), "mobile.tastatur")
    assert "email" in befund.evidence[0]


def test_telefon_als_textfeld():
    koerper = '<input type="text" name="telefon">'
    assert nach_id(mobile.run(_Ctx(seite(VIEWPORT, koerper))), "mobile.tastatur")


def test_richtiger_typ_wird_nicht_gemeldet():
    koerper = '<input type="email" name="email"><input type="tel" name="telefon">'
    assert "mobile.tastatur" not in ids(mobile.run(_Ctx(seite(VIEWPORT, koerper))))


def test_plz_mit_inputmode_ist_in_ordnung():
    koerper = '<input type="text" name="plz" inputmode="numeric">'
    assert "mobile.tastatur" not in ids(mobile.run(_Ctx(seite(VIEWPORT, koerper))))


# ------------------------------------------------------------------ Schrift
def test_kleine_grundschrift():
    kopf = VIEWPORT + "<style>body { font-size: 13px; }</style>"
    assert nach_id(mobile.run(_Ctx(seite(kopf))), "mobile.schriftgroesse")


def test_sechzehn_pixel_sind_in_ordnung():
    kopf = VIEWPORT + "<style>body { font-size: 16px; }</style>"
    assert "mobile.schriftgroesse" not in ids(mobile.run(_Ctx(seite(kopf))))


# ------------------------------------------------------------------ Gesamt
def test_saubere_seite_meldet_ok():
    kopf = VIEWPORT + "<style>body { font-size: 16px; }</style>"
    koerper = '<input type="email" name="email">'
    befunde = mobile.run(_Ctx(seite(kopf, koerper)))
    assert ids(befunde) == {"mobile.ok"}
    assert befunde[0].severity is Severity.OK


def test_ok_verschwindet_sobald_etwas_gefunden_wird():
    kopf = '<meta name="viewport" content="width=device-width, user-scalable=no">'
    assert "mobile.ok" not in ids(mobile.run(_Ctx(seite(kopf))))
