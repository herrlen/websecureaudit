"""Der Umschalter „DE | EN" in der Kopfleiste – Verkaufsseite und Portal.

Geprüft wird, was ein Besucher davon hat: Er sieht beide Kürzel, die
aktive Sprache ist markiert und kein Verweis, die andere führt auf
dieselbe Seite, und im Portal greift die Wahl auch für Angemeldete – dort
schlägt das Konto die Adresse, ein blosser `?sprache=`-Verweis liefe also
ins Leere.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

from conftest import bestaetigen_formular

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as anwendung          # noqa: E402
import sprachen                 # noqa: E402

GUT = "Sieben Kraniche im Hafen"


def _seite(pfad: str) -> str:
    app = anwendung.create_app()
    return app.dispatch("GET", pfad, {anwendung.CLIENT_IP_FIELD: "203.0.113.7"}
                        ).data.decode("utf-8")


def _umschalter(seite: str) -> str:
    treffer = re.search(r'<nav class="sprachwahl".*?</nav>', seite, re.S)
    assert treffer, "kein Umschalter in der Kopfleiste"
    return treffer.group(0)


# ---------------------------------------------------------------------------
# Verkaufsseite
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("pfad", sorted(sprachen.ENGLISCHE_SEITEN))
def test_jede_zweisprachige_seite_hat_de_und_en(pfad):
    for sprache in sprachen.SPRACHEN:
        adresse = sprachen.mit_praefix(pfad, sprache)
        leiste = _umschalter(_seite(adresse))
        assert ">DE<" in leiste and ">EN<" in leiste, adresse
        # Die aktive Sprache ist markiert und kein Verweis …
        assert (f'<span class="sprachwahl-aktiv" lang="{sprache}" '
                f'aria-current="true">{sprache.upper()}') in leiste
        # … die andere führt auf dieselbe Seite.
        gegen = sprachen.andere(sprache)
        ziel = sprachen.mit_praefix(pfad, gegen)
        assert f'<a href="{ziel}" hreflang="{gegen}" lang="{gegen}">' in leiste


def test_umschalter_hat_einen_zugaenglichen_namen():
    leiste = _umschalter(_seite("/"))
    assert 'aria-label="Sprache / Language"' in leiste
    assert '<span class="sr-only"> – English</span>' in leiste
    assert '<span class="sr-only"> – Deutsch</span>' in leiste
    # Der Trenner ist Zierde und wird nicht vorgelesen.
    assert '<span class="sprachwahl-trenner" aria-hidden="true">|</span>' in leiste


def test_umschalter_ist_gestaltet():
    """Bis zum 2026-10-16 stand er als nackter Verweis ohne eigene Regeln da."""
    for pfad in ("/", "/hilfe"):
        assert ".sprachwahl-aktiv" in _seite(pfad)
        assert ".sr-only" in _seite(pfad)


def test_englische_seite_fuehrt_ins_englische_portal():
    seite = _seite("/en")
    assert f'href="{anwendung.PORTAL_URL}/anmelden?sprache=en"' in seite
    assert f'href="{anwendung.PORTAL_URL}/registrieren?sprache=en"' in seite
    deutsch = _seite("/")
    assert f'href="{anwendung.PORTAL_URL}/anmelden"' in deutsch
    assert "?sprache=" not in deutsch


@pytest.mark.parametrize("pfad", ["/hilfe", "/kontakt", "/impressum"])
def test_fusszeile_der_unterseiten_ist_englisch(pfad):
    seite = _seite("/en" + pfad)
    assert "Back to the home page" in seite
    assert 'href="/en">Back to the home page' in seite
    assert "Zurück zur Startseite" not in seite
    assert "Rechtsstand" not in seite.split("</style>")[-1]


def test_kaufmeldungen_kommen_englisch():
    app = anwendung.create_app()
    seite = app.dispatch("GET", "/en/bezahlt", {}).data.decode("utf-8")
    assert "missing the order number" in seite
    assert "Bestellnummer" not in seite


def test_kein_umschalter_auf_einsprachigen_seiten(monkeypatch):
    monkeypatch.setattr(anwendung, "ENGLISCH_FERTIG", set())
    assert 'class="sprachwahl"' not in anwendung._topbar("/hilfe", "de")


# ---------------------------------------------------------------------------
# Portal
# ---------------------------------------------------------------------------

@pytest.fixture()
def klient(db, postfach, offene_domain, monkeypatch):
    monkeypatch.setenv("PORTAL_SECRET", "test-geheimnis-fuer-die-tests")
    monkeypatch.setenv("CSRF_SECRET", "test-csrf-geheimnis")
    import portal
    portal.app.config["TESTING"] = True
    with portal.app.test_client() as c:
        c.environ_base["wsgi.url_scheme"] = "https"
        c.environ_base["HTTP_HOST"] = "app.test"
        yield c


def _token(klient, pfad):
    seite = klient.get(pfad).get_data(as_text=True)
    return re.search(r'name="_token" value="([^"]+)"', seite).group(1)


def _anmelden(klient, postfach):
    klient.post("/registrieren", data={
        "_token": _token(klient, "/registrieren"),
        "benutzername": "Lena", "email": "kunde@beispiel.de",
        "domain": "beispiel.de", "passwort": GUT, "passwort2": GUT,
        "einverstanden": "ja"})
    link = None
    for mail in postfach:
        treffer = re.search(r"/bestaetigen/([A-Za-z0-9_-]+)", mail["html"])
        if treffer:
            link = treffer.group(1)
    bestaetigen_formular(klient, f"/bestaetigen/{link}", GUT)


def test_portal_abgemeldet_de_und_en(klient):
    leiste = _umschalter(klient.get("/anmelden").get_data(as_text=True))
    assert 'aria-current="true">DE' in leiste
    assert '<a href="/anmelden?sprache=en" hreflang="en" lang="en">EN' in leiste
    leiste = _umschalter(klient.get("/anmelden?sprache=en").get_data(as_text=True))
    assert 'aria-current="true">EN' in leiste
    assert 'href="/anmelden?sprache=de"' in leiste


def test_portal_umschalter_behaelt_die_parameter(klient):
    seite = klient.get("/passwort-vergessen?x=1").get_data(as_text=True)
    assert 'href="/passwort-vergessen?x=1&amp;sprache=en"' in _umschalter(seite)


def test_portal_angemeldet_schreibt_ans_konto(klient, postfach, db):
    """Vorher ein Verweis mit ?sprache=en – den überstimmte das Konto."""
    _anmelden(klient, postfach)
    seite = klient.get("/domains").get_data(as_text=True)
    leiste = _umschalter(seite)
    assert 'action="/konto/sprache"' in leiste
    assert 'name="weiter" value="/domains"' in leiste
    token = re.search(r'name="_token" value="([^"]+)"', leiste).group(1)
    antwort = klient.post("/konto/sprache", data={
        "_token": token, "sprache": "en", "weiter": "/domains"})
    assert antwort.status_code == 303
    assert antwort.headers["Location"].endswith("/domains")
    assert "wsa_sprache=en" in antwort.headers.get("Set-Cookie", "")
    seite = klient.get("/domains").get_data(as_text=True)
    assert '<html lang="en">' in seite
    assert 'aria-current="true">EN' in _umschalter(seite)
    with db.sitzung() as s:
        assert s.query(db.Konto).one().sprache == "en"


@pytest.mark.parametrize("ziel", ["//boese.example/", "https://boese.example/",
                                  "/\\boese.example", "domains"])
def test_portal_springt_nicht_nach_draussen(klient, postfach, ziel):
    _anmelden(klient, postfach)
    antwort = klient.post("/konto/sprache", data={
        "_token": _token(klient, "/konto"), "sprache": "en", "weiter": ziel})
    # Ohne gültiges Ziel bleibt es bei der Kontoseite.
    assert antwort.status_code == 200
    assert "The language has been saved." in antwort.get_data(as_text=True)


def test_portal_verweist_auf_die_englische_website(klient):
    seite = klient.get("/anmelden?sprache=en").get_data(as_text=True)
    assert 'href="https://websecureaudit.de/en"' in seite or \
        re.search(r'href="[^"]*/en">', seite)
