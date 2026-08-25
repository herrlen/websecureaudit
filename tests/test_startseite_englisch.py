"""Die englische Startseite.

Zwei Fragen stehen hier im Mittelpunkt. Erstens: Ist beim Herauslösen der
Texte aus dem HTML nichts verlorengegangen – die deutsche Seite muss
dieselbe geblieben sein. Zweitens: Ist auf der englischen Seite wirklich
nichts Deutsches übriggeblieben, auch nicht auf den Fehlerwegen, die man
beim Durchklicken nicht sieht.
"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as anwendung          # noqa: E402
import landingtexte              # noqa: E402
import sprachen                  # noqa: E402


def _seite(pfad: str) -> str:
    app = anwendung.create_app()
    return app.dispatch("GET", pfad,
                        {anwendung.CLIENT_IP_FIELD: "203.0.113.7"}).data.decode("utf-8")


def _sichtbarer_text(seite: str) -> str:
    """Nur der Fließtext – ohne CSS, ohne Skripte, ohne Attribute."""
    rumpf = seite.split("</style>", 1)[-1]
    rumpf = re.sub(r"<script.*?</script>", " ", rumpf, flags=re.S)
    return re.sub(r"<[^>]+>", " ", rumpf)


# ---------------------------------------------------------------------------
# Vollständigkeit der Tabelle
# ---------------------------------------------------------------------------

def test_jeder_text_hat_beide_sprachen():
    fehlend = [k for k, v in landingtexte.TEXTE.items()
               if not v.get("de") or not v.get("en")]
    assert fehlend == [], f"ohne Übersetzung: {fehlend}"


def test_phasen_stimmen_in_der_anzahl_ueberein():
    """Sonst bekäme eine Phase die Zahlen einer anderen."""
    assert len(landingtexte.PHASEN_EN) == len(anwendung.LANDING_PHASES)


def test_neue_phase_ohne_uebersetzung_faellt_auf_deutsch_zurueck():
    gekuerzt = anwendung.LANDING_PHASES[:-1]
    zurueck = landingtexte.phasen("en", gekuerzt)
    assert zurueck == gekuerzt


def test_platzhalter_werden_alle_gefuellt():
    for sprache in sprachen.SPRACHEN:
        T = landingtexte.texte(
            sprache, seiten=8, datenschutz="/datenschutz",
            systemaudit="/system-audit", portal="https://portal.test",
            beispiel="/website-audit", mail="wer@beispiel.de",
            stand="2026-08-16", anzahl=5, preis="4,90 €")
        offen = {k: v for k, v in T.items() if "{" in v}
        assert offen == {}, f"{sprache}: offene Platzhalter {offen}"


# ---------------------------------------------------------------------------
# Die deutsche Seite darf sich nicht verändert haben
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("satz", [
    "Wie sicher und zukunftsfähig ist deine Website?",
    "Ein passiver Scan prüft Security-Header, TLS",
    "Kein Plugin, kein Agent, keine Installation.",
    "Du bekommst nicht nur eine Fehlerliste.",
    "Frontend-Audit und Backend-Audit",
    "Was solltest du zuerst beheben?",
    "Rechtsstand der geprüften Normen:",
])
def test_deutsche_saetze_stehen_unveraendert(satz):
    assert satz in _sichtbarer_text(_seite("/"))


def test_deutsche_seite_zeigt_keine_sprachauswahl_fuer_den_report():
    """Solange der Report nur Deutsch kann, gibt es nichts zu wählen."""
    assert anwendung.REPORTSPRACHEN == ("de",)
    assert 'name="sprache"' not in _seite("/")


# ---------------------------------------------------------------------------
# Die englische Seite
# ---------------------------------------------------------------------------

def test_englische_startseite_ist_erreichbar():
    for pfad in ("/en", "/en/"):
        app = anwendung.create_app()
        assert app.dispatch("GET", pfad).status_code == 200


def test_englische_startseite_traegt_die_richtigen_kopfangaben():
    seite = _seite("/en")
    assert '<html lang="en">' in seite
    assert 'content="en_US"' in seite
    assert 'rel="canonical" href="https://websecureaudit.de/en"' in seite
    assert 'hreflang="x-default" href="https://websecureaudit.de/"' in seite


@pytest.mark.parametrize("wort", [
    "Prüfung", "Maßnahmen", "Befund", "kostenlos", "Deine Domain",
    "Beispielbefunde", "Wochen", "Nachweis fehlt", "Freigabe",
])
def test_kein_deutsches_wort_auf_der_englischen_seite(wort):
    assert wort not in _sichtbarer_text(_seite("/en"))


def test_englische_seite_verlinkt_englische_ziele():
    """Englisch, wo es die Seite gibt – deutsch, wo nicht.

    Geprüft wird die Regel gegen die Liste, nicht gegen eine feste
    Auswahl: Sie ist seit dem 2026-08-25 zweimal gewachsen, und beide
    Male stand hier die falsche Erwartung.
    """
    import re
    seite = _seite("/en")
    for ziel in re.findall(r'href="(/[^"#]*)"', seite):
        if ziel.startswith("/en/"):
            assert ziel[3:] in sprachen.ENGLISCHE_SEITEN, ziel
        elif ziel in (anwendung.BEISPIEL_REPORT,):
            continue                     # kommt aus dem Werkzeug, nur deutsch
    assert 'href="/en/impressum"' in seite
    assert 'action="/en"' in seite


def test_umschalter_steht_auf_der_startseite():
    deutsch = _seite("/")
    assert 'class="sprachwahl"' in deutsch
    assert 'href="/en"' in deutsch
    assert 'class="sprachwahl"' in _seite("/en")


def test_sitemap_fuehrt_die_englische_startseite(monkeypatch):
    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", {"/"})
    xml = anwendung._sitemap_xml()
    assert "<loc>https://websecureaudit.de/</loc>" in xml
    assert "<loc>https://websecureaudit.de/en</loc>" in xml
    # Was nicht freigegeben ist, steht nur einmal drin.
    assert "<loc>https://websecureaudit.de/en/hilfe</loc>" not in xml


# ---------------------------------------------------------------------------
# Die Wege, die man beim Durchklicken nicht sieht
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("felder,deutsch,englisch", [
    ({"domain": "", "email": "a@b.de", "consent": "ja"},
     "Bitte gib eine Domain ein.", "Please enter a domain."),
    ({"domain": "nicht gueltig", "email": "a@b.de", "consent": "ja"},
     "Bitte gib eine gültige Domain ein.", "Please enter a valid domain."),
    ({"domain": "beispiel.de", "email": "kaputt", "consent": "ja"},
     "Bitte gib eine gültige E-Mail-Adresse ein.",
     "Please enter a valid email address."),
    ({"domain": "beispiel.de", "email": "wer@fremd.de", "consent": "ja"},
     "muss zur geprüften Domain gehören", "must belong to the domain being scanned"),
    ({"domain": "beispiel.de", "email": "wer@beispiel.de"},
     "Bitte bestätige die Datenschutzbestimmungen.",
     "Please confirm the privacy policy."),
])
def test_fehlermeldungen_kommen_in_der_sprache_der_seite(felder, deutsch, englisch):
    app = anwendung.create_app()
    for pfad, erwartet in (("/", deutsch), ("/en", englisch)):
        daten = dict(felder, **{anwendung.CSRF_FIELD: anwendung._csrf_token()})
        seite = app.dispatch("POST", pfad, daten).data.decode("utf-8")
        assert erwartet in seite, f"{pfad}: {erwartet!r} fehlt"


def test_abgelaufenes_formular_meldet_sich_englisch():
    app = anwendung.create_app()
    seite = app.dispatch("POST", "/en", {"domain": "beispiel.de",
                                         "email": "wer@beispiel.de",
                                         "consent": "ja"}).data.decode("utf-8")
    assert "The form has expired" in seite
    assert "Das Formular ist abgelaufen" not in seite


def test_kaufbox_ist_zweisprachig(monkeypatch):
    import bezahlung
    monkeypatch.setattr(bezahlung, "aktiv", lambda: True)
    deutsch = anwendung._landing_page_html(kauf_domain="beispiel.de")
    englisch = anwendung._landing_page_html(kauf_domain="beispiel.de", sprache="en")

    assert "Mit PayPal bezahlen" in deutsch
    assert 'href="/widerruf"' in deutsch

    assert "Pay with PayPal" in englisch
    assert "right of withdrawal" in englisch
    # Der Verweis muss auf die englische Belehrung zeigen, nicht auf die
    # deutsche – sonst springt der Kaufweg mitten im Satz die Sprache um.
    assert 'href="/en/widerruf"' in englisch
    assert 'action="/en/kaufen"' in englisch


def test_absendeziele_der_englischen_seite_sind_nicht_verriegelt():
    """Die Formulare zeigen auf /en und /en/kaufen – beide müssen antworten."""
    app = anwendung.create_app()
    assert app.dispatch("POST", "/en", {}).status_code == 200
    assert app.dispatch("POST", "/en/kaufen", {}).status_code == 200
