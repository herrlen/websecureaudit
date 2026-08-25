"""Der Sprachmechanismus: Pfade, Riegel und die Feldkollision.

Der Inhalt der Seiten wird hier nicht geprüft – der kommt Seite für Seite.
Geprüft wird das Gerüst, weil genau daran die Fehler still werden: eine
englische Adresse ohne Inhalt, ein hreflang auf ein 404, oder ein
Formularfeld, das die Sprache der Seite umschreibt.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as anwendung          # noqa: E402
import sprachen                  # noqa: E402


# ---------------------------------------------------------------------------
# sprachen.py für sich
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("eingabe,erwartet", [
    ("de", "de"), ("en", "en"),
    ("EN", "en"), ("en-US", "en"), ("de_DE", "de"),
    ("fr", "de"), ("", "de"), (None, "de"), ("../../etc", "de"),
])
def test_normalisieren(eingabe, erwartet):
    assert sprachen.normalisieren(eingabe) == erwartet


@pytest.mark.parametrize("pfad,sprache,rest", [
    ("/", "de", "/"),
    ("/hilfe", "de", "/hilfe"),
    ("/en", "en", "/"),
    ("/en/", "en", "/"),
    ("/en/hilfe", "en", "/hilfe"),
    # Kein Präfix, nur ein Pfad, der so anfängt.
    ("/energie", "de", "/energie"),
])
def test_aus_pfad(pfad, sprache, rest):
    assert sprachen.aus_pfad(pfad) == (sprache, rest)


@pytest.mark.parametrize("pfad,sprache,erwartet", [
    ("/", "de", "/"),
    ("/", "en", "/en"),
    ("/hilfe", "de", "/hilfe"),
    ("/hilfe", "en", "/en/hilfe"),
])
def test_mit_praefix(pfad, sprache, erwartet):
    assert sprachen.mit_praefix(pfad, sprache) == erwartet


def test_praefix_und_zerlegung_sind_umkehrbar():
    for pfad in ("/", "/hilfe", "/datenschutz"):
        for sprache in sprachen.SPRACHEN:
            adresse = sprachen.mit_praefix(pfad, sprache)
            assert sprachen.aus_pfad(adresse) == (sprache, pfad)


def test_kopfzeile_ist_hinweis_kein_zwang():
    assert sprachen.aus_kopfzeile("en-US,en;q=0.9,de;q=0.8") == "en"
    assert sprachen.aus_kopfzeile("de-DE,de;q=0.9") == "de"
    # Nichts Unterstütztes: None, damit der Aufrufer nichts erzwingt.
    assert sprachen.aus_kopfzeile("fr-FR,fr;q=0.9") is None
    assert sprachen.aus_kopfzeile("") is None
    assert sprachen.aus_kopfzeile(None) is None


def test_jeder_schluessel_hat_beide_sprachen():
    fehlend = [k for k, v in sprachen.TEXTE.items()
               if not v.get("de") or not v.get("en")]
    assert fehlend == [], f"ohne Übersetzung: {fehlend}"


def test_t_setzt_platzhalter_ein():
    text = sprachen.t("form.consent", "en", datenschutz="/en/datenschutz")
    assert "/en/datenschutz" in text
    assert "{" not in text


# ---------------------------------------------------------------------------
# Der Riegel: englische Adressen gibt es nur mit englischem Inhalt
# ---------------------------------------------------------------------------

def test_englische_adresse_ohne_inhalt_ist_404(monkeypatch):
    """Gepatcht statt vom echten Stand abhängig.

    Zweimal hat diese Prüfung schon einen Pfad als Beispiel benutzt, der
    danach übersetzt wurde – erst /hilfe, dann /widerruf. Geprüft wird die
    Regel, nicht die Liste.
    """
    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", {"/"})
    app = anwendung.create_app()
    assert app.dispatch("GET", "/en/hilfe").status_code == 404
    # Die deutsche Fassung bleibt davon unberührt.
    assert app.dispatch("GET", "/hilfe").status_code == 200


def test_freigegebene_seite_antwortet_englisch(monkeypatch):
    app = anwendung.create_app()
    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", {"/widerruf"})
    antwort = app.dispatch("GET", "/en/widerruf")
    assert antwort.status_code == 200
    seite = antwort.data.decode("utf-8")
    assert '<html lang="en">' in seite
    assert 'content="en_US"' in seite


def test_hreflang_nur_bei_zweisprachigen_seiten(monkeypatch):
    app = anwendung.create_app()
    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", set())
    assert 'hreflang="en"' not in app.dispatch("GET", "/widerruf").data.decode("utf-8")

    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", {"/widerruf"})
    seite = app.dispatch("GET", "/widerruf").data.decode("utf-8")
    assert 'hreflang="en"' in seite
    assert 'hreflang="x-default"' in seite


def test_canonical_zeigt_auf_die_eigene_sprache(monkeypatch):
    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", {"/hilfe"})
    # bewusst gepatcht statt auf den echten Stand verlassen: Der Test soll
    # die Regel prüfen, nicht die Liste.
    app = anwendung.create_app()
    deutsch = app.dispatch("GET", "/hilfe").data.decode("utf-8")
    englisch = app.dispatch("GET", "/en/hilfe").data.decode("utf-8")
    assert 'rel="canonical" href="https://websecureaudit.de/hilfe"' in deutsch
    assert 'rel="canonical" href="https://websecureaudit.de/en/hilfe"' in englisch


def test_sitemap_fuehrt_beide_fassungen(monkeypatch):
    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", set())
    ohne = anwendung._sitemap_xml()
    assert "/en/" not in ohne and "/en<" not in ohne

    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", {"/hilfe"})
    mit = anwendung._sitemap_xml()
    assert "<loc>https://websecureaudit.de/hilfe</loc>" in mit
    assert "<loc>https://websecureaudit.de/en/hilfe</loc>" in mit


# ---------------------------------------------------------------------------
# Die Kollision, wegen der SPRACHE_FELD nicht "sprache" heißt
# ---------------------------------------------------------------------------

def test_formularfeld_kann_die_seitensprache_nicht_umschreiben():
    """Das Formular schickt `sprache` für den Report mit.

    Träfe das auf die Sprache der Seite, könnte eine Eingabe die Oberfläche
    umschalten – dieselbe Falle wie bei `_client_ip`.
    """
    app = anwendung.create_app()
    antwort = app.dispatch("GET", "/", {"sprache": "en",
                                        anwendung.SPRACHE_FELD: "en"})
    # Der Pfad entscheidet, nicht das Feld: "/" ist deutsch.
    assert '<html lang="de">' in antwort.data.decode("utf-8")


def test_umschalter_erscheint_nur_bei_uebersetzten_seiten(monkeypatch):
    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", set())
    assert 'class="sprachwahl"' not in anwendung._topbar("/widerruf", "de")
    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", {"/hilfe"})
    leiste = anwendung._topbar("/hilfe", "de")
    assert 'class="sprachwahl"' in leiste
    assert 'href="/en/hilfe"' in leiste


def test_umschalter_bleibt_auf_derselben_seite(monkeypatch):
    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", {"/widerruf"})
    englisch = anwendung._topbar("/widerruf", "en")
    assert 'href="/widerruf"' in englisch


def test_menue_traegt_das_praefix_mit(monkeypatch):
    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", {"/"})
    leiste = anwendung._topbar("/", "en")
    assert 'href="/en/hilfe"' in leiste
    assert 'href="/en#preise"' in leiste     # kein doppelter Schrägstrich
    assert "/en/#" not in leiste
    assert "Pricing" in leiste


# ---------------------------------------------------------------------------
# Kein Verweis darf ins Leere führen
# ---------------------------------------------------------------------------

def test_jeder_verweis_auf_jeder_englischen_seite_antwortet():
    """Dreimal ist derselbe Fehler passiert – hier hört er auf.

    Erst zeigte das Menü auf /en/beispiel-report, dann die Fußzeile der
    Startseite auf /en/datenschutz, /en/nutzungsbedingungen und
    /en/system-audit. Jedes Mal war die Ursache dieselbe: `mit_praefix`
    setzt das Präfix bedingungslos, `seiten_link` nur dort, wo es die
    Seite gibt. Statt einzelne Stellen zu prüfen, geht dieser Test jede
    englische Seite durch und ruft jedes ihrer Ziele auf.
    """
    import re

    app = anwendung.create_app()
    kaputt = []
    for pfad in sorted(anwendung.ENGLISCH_FERTIG):
        englisch = sprachen.mit_praefix(pfad, "en")
        antwort = app.dispatch("GET", englisch,
                               {anwendung.CLIENT_IP_FIELD: "203.0.113.7"})
        if antwort.status_code != 200:
            continue                      # POST-Ziele wie /kaufen
        seite = antwort.data.decode("utf-8")
        for ziel in sorted(set(re.findall(r'href="(/[^"]*)"', seite))):
            ohne_marke = ziel.split("#")[0] or "/"
            if app.dispatch("GET", ohne_marke, {}).status_code == 404:
                kaputt.append(f"{englisch} → {ziel}")
    assert kaputt == [], "Verweise ins Leere: " + ", ".join(kaputt)


def test_seiten_link_praefixt_nur_was_es_gibt():
    """Die Regel selbst, unabhängig vom aktuellen Stand."""
    assert sprachen.seiten_link("/hilfe", "en") == "/en/hilfe"
    assert sprachen.seiten_link("/gibt-es-nicht", "en") == "/gibt-es-nicht"
    # Auf Deutsch bleibt ohnehin alles, wie es ist.
    assert sprachen.seiten_link("/hilfe", "de") == "/hilfe"


def test_der_search_console_nachweis_steht_im_kopf():
    """Google prüft das Tag laufend – verschwindet es, fällt die
    Bestätigung weg. Deshalb ein Test und kein Vertrauen darauf, dass es
    beim nächsten Umbau des Kopfes stehen bleibt.
    """
    import re

    app = anwendung.create_app()
    for pfad in ("/", "/en", "/hilfe", "/impressum", "/en/datenschutz"):
        seite = app.dispatch("GET", pfad, {}).data.decode("utf-8")
        kopf = seite.split("</head>")[0]
        assert "<body" not in kopf, f"{pfad}: kein <head> gefunden"
        treffer = re.search(
            r'<meta name="google-site-verification" content="([^"]+)">', kopf)
        assert treffer, f"{pfad}: Nachweis fehlt im <head>"
        assert treffer.group(1) == anwendung.GOOGLE_SITE_VERIFICATION
