"""Hilfe und Kontakt auf Englisch.

Dieselben zwei Fragen wie bei der Startseite: Ist die deutsche Fassung
beim Herauslösen der Texte dieselbe geblieben, und ist auf der englischen
wirklich nichts Deutsches stehengeblieben.
"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as anwendung          # noqa: E402
import seitentexte               # noqa: E402
import sprachen                  # noqa: E402


def _seite(pfad: str) -> str:
    app = anwendung.create_app()
    return app.dispatch("GET", pfad,
                        {anwendung.CLIENT_IP_FIELD: "203.0.113.7"}).data.decode("utf-8")


def _sichtbarer_text(seite: str) -> str:
    rumpf = seite.split("</style>", 1)[-1]
    rumpf = re.sub(r"<script.*?</script>", " ", rumpf, flags=re.S)
    return re.sub(r"<[^>]+>", " ", rumpf)


# ---------------------------------------------------------------------------
# Vollständigkeit
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tabelle,name", [
    (seitentexte.HILFE, "HILFE"), (seitentexte.KONTAKT, "KONTAKT")])
def test_jeder_text_hat_beide_sprachen(tabelle, name):
    fehlend = [k for k, v in tabelle.items() if not v.get("de") or not v.get("en")]
    assert fehlend == [], f"{name} ohne Übersetzung: {fehlend}"


def test_die_pruefbereiche_bleiben_siebzehn():
    """Die Seite nennt die Zahl im Text – sie darf nicht auseinanderlaufen."""
    for sprache in sprachen.SPRACHEN:
        assert len(seitentexte.bereiche(sprache)) == 17


def test_fehlende_uebersetzung_der_bereiche_faellt_auf_deutsch_zurueck(monkeypatch):
    monkeypatch.setitem(seitentexte.HILFE_BEREICHE, "en", ["nur einer"])
    assert seitentexte.bereiche("en") == seitentexte.HILFE_BEREICHE["de"]


@pytest.mark.parametrize("tabelle", [seitentexte.HILFE, seitentexte.KONTAKT])
def test_platzhalter_werden_gefuellt(tabelle):
    for sprache in sprachen.SPRACHEN:
        T = seitentexte.texte(tabelle, sprache, mail="wer@beispiel.de",
                              stand="2026-08-16", beispiel="/website-audit",
                              backend="/#backend", kontakt="/kontakt",
                              anfrage="/#anfrage")
        offen = {k: v for k, v in T.items() if "{" in v}
        assert offen == {}, f"{sprache}: offene Platzhalter {offen}"


# ---------------------------------------------------------------------------
# Die deutschen Seiten
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("pfad,satz", [
    ("/hilfe", "Diese Seite erklärt, was die Prüfung tut"),
    ("/hilfe", "Ladezeit: was die Zahlen bedeuten"),
    ("/hilfe", "Das Freigabeurteil verstehen"),
    ("/hilfe", "Die Prüfung ist"),
    ("/kontakt", "Fragen zum Bericht, zu einem einzelnen Befund"),
    ("/kontakt", "Wir antworten in der Regel innerhalb von zwei Werktagen."),
])
def test_deutsche_saetze_stehen_unveraendert(pfad, satz):
    assert satz in _sichtbarer_text(_seite(pfad))


# ---------------------------------------------------------------------------
# Die englischen Seiten
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("pfad", ["/en/hilfe", "/en/kontakt"])
def test_erreichbar_und_richtig_ausgezeichnet(pfad):
    seite = _seite(pfad)
    assert '<html lang="en">' in seite
    assert 'content="en_US"' in seite
    assert f'rel="canonical" href="https://websecureaudit.de{pfad}"' in seite
    assert 'hreflang="x-default"' in seite


@pytest.mark.parametrize("pfad,wort", [
    ("/en/hilfe", "Prüfung"), ("/en/hilfe", "Bericht"),
    ("/en/hilfe", "Freigabe"), ("/en/hilfe", "Ladezeit"),
    ("/en/hilfe", "Grenzen"), ("/en/hilfe", "Ablauf"),
    ("/en/kontakt", "Anschrift"), ("/en/kontakt", "Sicherheitslücke"),
    ("/en/kontakt", "Werktagen"),
])
def test_kein_deutsches_wort_uebrig(pfad, wort):
    assert wort not in _sichtbarer_text(_seite(pfad))


def test_englische_seiten_verweisen_englisch():
    hilfe = _seite("/en/hilfe")
    assert 'href="/en#backend"' in hilfe
    assert 'href="/en/kontakt"' in hilfe
    kontakt = _seite("/en/kontakt")
    assert 'href="/en#anfrage"' in kontakt


def test_umschalter_zeigt_auf_dieselbe_seite():
    assert '<a href="/en/hilfe" hreflang="en" lang="en">EN' in _seite("/hilfe")
    assert '<a href="/hilfe" hreflang="de" lang="de">DE' in _seite("/en/hilfe")


def test_sitemap_fuehrt_beide_fassungen(monkeypatch):
    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", {"/hilfe", "/kontakt"})
    xml = anwendung._sitemap_xml()
    for pfad in ("/hilfe", "/kontakt"):
        assert f"<loc>https://websecureaudit.de{pfad}</loc>" in xml
        assert f"<loc>https://websecureaudit.de/en{pfad}</loc>" in xml
    # Was nicht freigegeben ist, steht nur einmal drin.
    assert "<loc>https://websecureaudit.de/en/widerruf</loc>" not in xml


def test_der_riegel_haelt_was_nicht_freigegeben_ist(monkeypatch):
    """Gepatcht statt vom echten Stand abhängig.

    Dreimal hat diese Prüfung einen Pfad als Beispiel genommen, der danach
    übersetzt wurde. Geprüft wird die Regel: Was nicht in ENGLISCH_FERTIG
    steht, antwortet nicht auf Englisch.
    """
    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", {"/"})
    app = anwendung.create_app()
    for pfad in ("/en/hilfe", "/en/kontakt", "/en/datenschutz"):
        assert app.dispatch("GET", pfad).status_code == 404, pfad
    assert app.dispatch("GET", "/en").status_code == 200
