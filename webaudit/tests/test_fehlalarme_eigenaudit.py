"""Drei Fehlalarme, die der Bericht über die eigene Seite gezeigt hat.

Alle drei träfen jeden Kunden, keiner beruhte auf einem echten Mangel. Sie
stehen hier zusammen, weil sie dasselbe Muster haben: Ein Wort im
Fliesstext wurde als technische Tatsache gelesen.

Gefunden am 2026-08-22 im Go-live-Audit von websecureaudit.de.
"""
from __future__ import annotations

import re

from webaudit.fingerprint import EINBINDUNG_RE, FRAMEWORK_MARKERS, third_party_domains


class _Seite:
    def __init__(self, html, url="https://beispiel.de/"):
        self.html = html
        self.url = self.final_url = url


def _plattformen(html: str) -> set[str]:
    return {name for name, muster in FRAMEWORK_MARKERS
            if re.search(muster, html, re.I)}


# ------------------------------------------------- 1. Systeme nur genannt
def test_aufzaehlung_von_systemen_ist_keine_installation():
    """Der eigene Bericht wies die eigene Seite als Joomla aus.

    Ursache: Auf der Hilfeseite stehen die prüfbaren Systeme namentlich.
    Das trifft jede Agenturseite und jeden Vergleichsartikel.
    """
    html = ("<p>Wir prüfen WordPress, TYPO3, Drupal, Joomla, Contao, "
            "Shopware, PrestaShop, Jimdo und HubSpot.</p>")
    assert _plattformen(html) == set(), _plattformen(html)


def test_echte_spuren_werden_weiter_erkannt():
    """Die Verschärfung darf die Erkennung nicht abschalten."""
    for html, erwartet in [
        ('<script src="/media/jui/js/jquery.min.js"></script>', "Joomla"),
        ('<a href="/index.php?option=com_content&view=article">x</a>', "Joomla"),
        ('<meta name="generator" content="Joomla! - Open Source">', "Joomla"),
        ('<link href="/assets/contao/css/layout.css">', "Contao"),
        ('<script src="/bundles/storefront/js/all.js"></script>', "Shopware"),
        ('<script>var prestashop = {};</script>', "PrestaShop"),
        ('<script src="//js.hs-analytics.net/analytics/1.js"></script>', "HubSpot CMS"),
        ('<img src="https://u.jimstatic.com/bild.jpg">', "Jimdo"),
    ]:
        assert erwartet in _plattformen(html), (erwartet, html)


# ------------------------------------------- 2. Link ist keine Einbindung
def test_ein_link_ist_keine_drittanbieter_einbindung():
    """Der PayPal-Spendenknopf loeste einen Drittlandtransfer aus.

    Ein <a href> uebertraegt nichts, bis jemand klickt – genau das sagt
    unsere eigene Datenschutzerklaerung. Als Einbindung gezaehlt, meldete
    die Pruefung einen HOCH-Befund fuer einen Transfer, den es nicht gab.
    """
    seite = _Seite('<a href="https://www.paypal.com/donate/?business=x">Spenden</a>')
    assert third_party_domains([seite]) == {}


def test_echte_einbindungen_zaehlen_weiter():
    seite = _Seite(
        '<script src="https://cdn.example.org/t.js"></script>'
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">'
        '<iframe src="https://www.youtube.com/embed/x"></iframe>'
        '<img src="https://tracker.example.net/pixel.gif">'
        '<a href="https://www.paypal.com/donate/">nur ein Link</a>')
    treffer = third_party_domains([seite])
    assert set(treffer) == {"cdn.example.org", "fonts.googleapis.com",
                            "www.youtube.com", "tracker.example.net"}
    assert "www.paypal.com" not in treffer


def test_eigene_domain_zaehlt_nicht_als_dritter():
    seite = _Seite('<script src="https://beispiel.de/eigen.js"></script>'
                   '<img src="https://cdn.beispiel.de/bild.png">')
    assert third_party_domains([seite]) == {}


# --------------------------------------- 3. Haftungsformel ist kein Anlass
def test_haftungsformel_loest_keine_dsfa_aus(monkeypatch, tmp_path):
    """"Verletzung des Lebens, des Körpers oder der Gesundheit" steht in
    fast jedem deutschen AGB-Text. Sie als Hinweis auf
    Gesundheitsdatenverarbeitung zu werten, bestraft gerade die, die
    ordentliche Rechtstexte haben."""
    from webaudit.checks.privacy import HAFTUNGSFLOSKEL_RE
    for formel in (
        "Wir haften unbeschränkt für Schäden aus der Verletzung des Lebens, "
        "des Körpers oder der Gesundheit.",
        "Bei Verletzung von Leben, Körper und Gesundheit haften wir "
        "unbeschränkt.",
    ):
        rest = HAFTUNGSFLOSKEL_RE.sub(" ", formel)
        assert not re.search(r"\b(gesundheit|diagnose|patient)", rest, re.I), rest


def test_echter_gesundheitsbezug_bleibt_erkannt():
    from webaudit.checks.privacy import HAFTUNGSFLOSKEL_RE
    for text in ("Wir verarbeiten Ihre Gesundheitsdaten vertraulich.",
                 "Termin bei Ihrem Therapeuten – Therapie online buchen.",
                 "Ihre Krankenkasse übernimmt die Kosten."):
        rest = HAFTUNGSFLOSKEL_RE.sub(" ", text)
        assert re.search(r"\b(gesundheit|diagnose|patient|therapie|krankenkasse)",
                         rest, re.I), text


# ------------------------------- 4. Der geteilte Baum darf nicht schrumpfen
def test_textauslese_nimmt_spaeteren_pruefungen_nichts_weg():
    """Der schwerwiegendste der vier Fehler.

    `ctx.soup()` gibt allen Prüfungen dasselbe Objekt. Drei Stellen
    entfernten daraus die Skript-Elemente, um an den sichtbaren Text zu
    kommen – und `infer` läuft als erste. Danach war das JSON-LD für die
    Schema-Prüfung unsichtbar, und zwar bei **jeder** Seite: Der Befund
    „keine strukturierten Daten" konnte nie verschwinden, egal wie sauber
    eine Seite ausgezeichnet war.
    """
    from webaudit.context import Context

    html = ('<html><body><p>Sichtbarer Text</p>'
            '<script type="application/ld+json">{"@type":"Organization"}</script>'
            '</body></html>')
    seite = _Seite(html)
    ctx = Context(base="https://beispiel.de/", config=None, client=None,
                  intel=None, pages=[seite], stack=None, scope=None)

    # So holt sich eine Prüfung den sichtbaren Text …
    text = ctx.nur_text(seite)
    assert "Sichtbarer Text" in text
    assert "Organization" not in text, "Skriptinhalt gehoert nicht in den Text"

    # … und danach muss das Skript für die nächste Prüfung noch da sein.
    uebrig = ctx.soup(seite).find_all("script")
    assert uebrig, "die Textauslese hat den geteilten Baum beschnitten"
    assert "Organization" in uebrig[0].get_text()


def test_nur_text_kann_zusaetzliche_bereiche_ausblenden():
    """legal.py blendet zusätzlich Navigation, Kopf und Fuß aus."""
    from webaudit.context import Context

    seite = _Seite("<body><nav>Menü</nav><main>Impressum</main>"
                   "<footer>Fuss</footer></body>")
    ctx = Context(base="https://beispiel.de/", config=None, client=None,
                  intel=None, pages=[seite], stack=None, scope=None)
    text = ctx.nur_text(seite, ("script", "style", "nav", "header", "footer"))
    assert "Impressum" in text
    assert "Menü" not in text and "Fuss" not in text
    # Der Standardaufruf blendet sie nicht aus – sonst verschwaende das
    # Impressum, das oft in der Fusszeile steht.
    assert "Menü" in ctx.nur_text(seite)
