"""Fehlalarme aus den Kundentests vom 09.10.2026 – je Regel ein kleiner Fall."""
from __future__ import annotations

from bs4 import BeautifulSoup

from webaudit import fingerprint, kontakt
from webaudit.checks import exposure, geo, mobile, security_headers
from webaudit.checks.seo import TEILEN
from webaudit.models import Page


def _page(html, url="https://x.de/"):
    return Page(url=url, status=200, headers={}, html=html, elapsed_ms=1,
                bytes=len(html), final_url=url)


class _Ctx:
    def __init__(self, *seiten):
        self.pages = [_page(h, f"https://x.de/{i}") for i, h in enumerate(seiten)]
        self.extra = {}
        self.pflichtseiten = {}

    def soup(self, page):
        return BeautifulSoup(page.html, "html.parser")

    def nur_text(self, page, ohne=None):
        return BeautifulSoup(page.html, "html.parser").get_text(" ")


# --- gmpg.org: rel="profile" lädt nichts
def test_link_profile_ist_kein_drittanbieter():
    html = ('<link rel="profile" href="https://gmpg.org/xfn/11">'
            '<link rel="preconnect" href="https://fonts.gstatic.com">'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?f=Inter">'
            '<a href="https://partner.example">Partner</a>')
    domains = fingerprint.third_party_domains([_page(html)])
    assert list(domains) == ["fonts.googleapis.com"]


# --- CSRF: öffentliche Formulare
def test_warenkorb_und_suche_brauchen_keinen_nonce():
    html = ('<form class="variations_form cart" method="post">'
            '<input name="add-to-cart" value="1"></form>'
            '<form role="search" method="post"><input name="s"></form>'
            '<form method="post" class="mailpoet_form"><input name="email"></form>')
    ctx = _Ctx(html)
    assert security_headers.check_forms(ctx) == []


def test_unbekanntes_postformular_wird_weiter_gemeldet():
    ctx = _Ctx('<form method="post" action="/konto/adresse"><input name="strasse"></form>')
    assert [f.id for f in security_headers.check_forms(ctx)] == ["sec.form.csrf"]


# --- Feste Breiten: Media-Queries und max-width
def test_media_query_breite_ist_kein_ueberlauf():
    css = ("@media screen and (min-width: 992px) { .container { width: 992px } }"
           "@media (min-width:550px) { .x { padding: 0 } }"
           ".bild { width: 550px; max-width: 100% }"
           ".zu_breit { width: 600px }")
    treffer = [(m, s) for m, s, d in mobile.css_regeln(css)
               if mobile._gilt_bei(m, 320) and mobile._ueberlaeuft(d)]
    assert [s for _, s in treffer] == [".zu_breit"]


# --- Share-Endpunkte
def test_teilen_knoepfe_sind_keine_links_zum_pruefen():
    for url in ("https://facebook.com/sharer.php?u=x",
                "https://www.linkedin.com/shareArticle?mini=true&url=x",
                "https://twitter.com/share?url=x", "https://x.com/intent/tweet?text=y"):
        assert TEILEN.search(url), url
    assert not TEILEN.search("https://www.facebook.com/charcoal24")


# --- readme.html
def test_readme_ohne_version_ist_nur_info():
    f = exposure._readme("https://x.de/readme.html", "/readme.html",
                         "<h1>WordPress</h1><p>Semantic Personal Publishing</p>",
                         _page("x"))
    assert f.severity.key == "info" and "verrät" not in f.title


def test_readme_mit_version_verraet_sie():
    f = exposure._readme("https://x.de/readme.html", "/readme.html",
                         "<h1>WordPress</h1> Version 6.4.3", _page("x"))
    assert f.severity.key == "low" and "6.4.3" in f.title


# --- FAQ nur bei echten FAQ
def test_faq_erkennung():
    assert not geo._hat_faq(_Ctx("<h2>Unser Sortiment</h2><p>Lachs</p>"))
    assert geo._hat_faq(_Ctx("<details><summary>A?</summary>x</details>"
                             "<details><summary>B?</summary>y</details>"))


# --- Kontakt: eine Ermittlung für Impressum und NAP
def test_kontaktformular_ist_zweiter_kontaktweg():
    ctx = _Ctx('<p>E-Mail: shop@x.de</p>',
               '<form class="wpforms-form"><input type="email"><textarea></textarea></form>')
    k = kontakt.ermitteln(ctx)
    assert k.telefone == [] and k.formulare and k.zweiter_weg


def test_telefon_nur_aus_sichtbarem_text():
    ctx = _Ctx('<script>var id = 4915123456789;</script><p>Willkommen</p>')
    assert kontakt.ermitteln(ctx).telefone == []
    ctx = _Ctx('<p>Telefon: +49 (0) 40/3743 591</p>')
    assert kontakt.ermitteln(ctx).telefone == ["+49040374359" "1"]
