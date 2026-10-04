"""Die englischen Rechtstexte.

Anders als bei den übrigen Seiten geht es hier nicht nur darum, dass
nichts Deutsches stehenbleibt. Es geht auch darum, dass jede Seite den
Vorbehalt trägt – die deutsche Fassung ist die verbindliche –, und dass
kein Querverweis auf eine englische Adresse zeigt, die es nicht gibt.
"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as anwendung          # noqa: E402
import rechtstexte              # noqa: E402
import sprachen                 # noqa: E402

# Welche Rechtstexte es auf Englisch gibt.
UEBERSETZT = ["/impressum", "/widerruf", "/datenschutz",
              "/nutzungsbedingungen", "/auftragsverarbeitung"]


def _seite(pfad: str) -> str:
    app = anwendung.create_app()
    return app.dispatch("GET", pfad,
                        {anwendung.CLIENT_IP_FIELD: "203.0.113.7"}).data.decode("utf-8")


def _sichtbarer_text(seite: str) -> str:
    rumpf = seite.split("</style>", 1)[-1]
    rumpf = re.sub(r"<script.*?</script>", " ", rumpf, flags=re.S)
    return re.sub(r"<[^>]+>", " ", rumpf)


@pytest.mark.parametrize("pfad", UEBERSETZT)
def test_erreichbar_und_englisch_ausgezeichnet(pfad):
    seite = _seite("/en" + pfad)
    assert '<html lang="en">' in seite
    assert f'rel="canonical" href="https://websecureaudit.de/en{pfad}"' in seite


@pytest.mark.parametrize("pfad", UEBERSETZT)
def test_jede_seite_traegt_den_vorbehalt(pfad):
    """Ohne ihn wäre die Übersetzung eine zweite verbindliche Fassung."""
    seite = _seite("/en" + pfad)
    assert "courtesy translation" in seite
    assert "German version of this document is the legally binding one" in seite
    # Und der Verweis führt auf die deutsche Fassung.
    assert f'href="{pfad}"' in seite


@pytest.mark.parametrize("pfad", UEBERSETZT)
def test_der_vorbehalt_steht_vor_dem_text(pfad):
    """Wer sich auf etwas berufen will, soll ihn zuerst lesen."""
    seite = _seite("/en" + pfad)
    rumpf = seite.split("<h1", 1)[1]
    vorbehalt = rumpf.index("courtesy translation")
    erste_ueberschrift = rumpf.index("<h2")
    assert vorbehalt < erste_ueberschrift


@pytest.mark.parametrize("pfad,wort", [
    ("/impressum", "Anschrift"), ("/impressum", "Haftung"),
    ("/impressum", "Verbraucher"), ("/impressum", "Angaben gemäß"),
    ("/widerruf", "Widerrufsrecht"), ("/widerruf", "Vertrag"),
    ("/widerruf", "Prüfungen"), ("/widerruf", "Verbraucher"),
    ("/datenschutz", "Verantwortlicher"), ("/datenschutz", "Speicherdauer"),
    ("/datenschutz", "Grundlage"), ("/datenschutz", "Einwilligung"),
    ("/nutzungsbedingungen", "Haftung"), ("/nutzungsbedingungen", "Anbieter"),
    ("/nutzungsbedingungen", "Kontingent"),
    ("/auftragsverarbeitung", "Auftragnehmer"),
    ("/auftragsverarbeitung", "Weisung"), ("/auftragsverarbeitung", "Löschung"),
])
def test_kein_deutsches_wort_uebrig(pfad, wort):
    assert wort not in _sichtbarer_text(_seite("/en" + pfad))


def test_kein_verweis_auf_eine_englische_seite_die_es_nicht_gibt():
    """Der Fallstrick: /en/datenschutz gibt es noch nicht."""
    for pfad in UEBERSETZT:
        seite = _seite("/en" + pfad)
        for ziel in re.findall(r'href="(/en/[^"#]*)"', seite):
            rest = ziel[3:]
            assert rest in sprachen.ENGLISCHE_SEITEN, f"{pfad} zeigt auf {ziel}"


def test_die_verkaufsseite_ist_vollstaendig():
    """Seit dem 2026-08-25 gibt es jede Seite auch auf Englisch.

    Was fehlt, ist der Beispiel-Report – er kommt aus dem Prüfwerkzeug und
    ist mit dessen 175 Befundtexten deutsch.
    """
    app = anwendung.create_app()
    for pfad in sorted(sprachen.ENGLISCHE_SEITEN):
        adresse = sprachen.mit_praefix(pfad, "en")
        assert app.dispatch("GET", adresse).status_code == 200, adresse
    assert app.dispatch("GET", "/en/website-audit").status_code == 404


def test_die_deutschen_fassungen_sind_unberuehrt():
    for pfad in UEBERSETZT:
        text = _sichtbarer_text(_seite(pfad))
        assert "courtesy translation" not in text
    proben = {
        "/impressum": "Angaben gemäß § 5 DDG",
        "/widerruf": "Muster-Widerrufsformular",
        "/datenschutz": "Das ist das Empfindlichste, was wir speichern",
        "/nutzungsbedingungen": "Wer eine Prüfung beauftragen darf",
        "/auftragsverarbeitung": "Der Vertrag kommt zustande",
    }
    for pfad, satz in proben.items():
        text = " ".join(_sichtbarer_text(_seite(pfad)).split())
        assert satz in text, pfad


def test_das_musterformular_nennt_das_deutsche_original():
    """Das Muster ist gesetzlich vorgegeben – die Übersetzung ersetzt es nicht."""
    # Leerraum normalisieren: Der Satz steht im Quelltext umgebrochen.
    seite = " ".join(_seite("/en/widerruf").split())
    assert "The German original of this form is the one that applies" in seite


def test_der_vorbehalt_ist_fuer_jede_seite_derselbe():
    """Sonst stünde auf einer Seite versehentlich eine schwächere Zusage."""
    roh = rechtstexte.vorbehalt()
    assert "{deutsch}" in roh
    gesetzt = rechtstexte.mit_vorbehalt("/impressum", "<p>x</p>")
    assert 'href="/impressum"' in gesetzt
    assert gesetzt.index("courtesy") < gesetzt.index("<p>x</p>")


def test_die_abschnittsnummern_stimmen_ueberein():
    """Die Texte zitieren einander – „siehe Abschnitt 5" muss stimmen.

    Wäre die englische Fassung anders nummeriert, zeigte jeder
    Querverweis auf den falschen Abschnitt. Das fällt beim Lesen nicht
    auf und beim Berufen darauf zu spät.
    """
    for pfad in ("/datenschutz", "/nutzungsbedingungen",
                 "/auftragsverarbeitung"):
        deutsch = re.findall(r"<h2>(\d+[ab]?)\.", _seite(pfad))
        englisch = re.findall(r"<h2>(\d+[ab]?)\.", _seite("/en" + pfad))
        assert deutsch == englisch, f"{pfad}: {deutsch} vs {englisch}"
        assert deutsch, f"{pfad}: keine nummerierten Abschnitte gefunden"


def test_der_avv_nennt_denselben_unterauftragsverarbeiter():
    """Ein Vertrag, der in zwei Sprachen verschiedene Dritte nennt, wäre kaputt."""
    for pfad in ("/auftragsverarbeitung", "/en/auftragsverarbeitung"):
        seite = _seite(pfad)
        assert "Mittwald CM Service GmbH" in seite
        assert "32339 Espelkamp" in seite


def test_die_aufsichtsbehoerde_behaelt_ihren_namen():
    """Eigennamen werden nicht übersetzt – man muss sie finden können."""
    englisch = _seite("/en/datenschutz")
    assert "Der Hamburgische Beauftragte für Datenschutz" in englisch
