"""Die Sprache im Portal.

Drei Regeln stehen hier auf dem Prüfstand. Die Sprache kommt aus dem
Konto, sonst aus dem Cookie, sonst ist sie deutsch. Eine Wahl in der
Adresse (`?sprache=en`) gilt sofort und wird gemerkt. Und das Konto
schlägt das Cookie – wer die Einstellung getroffen hat, soll sie nicht
von einem fremden Rechner überstimmt bekommen.
"""
from __future__ import annotations

import re

import pytest

from conftest import bestaetigen_formular

GUT = "Sieben Kraniche im Hafen"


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
    treffer = re.search(r'name="_token" value="([^"]+)"', seite)
    assert treffer, f"kein CSRF-Feld auf {pfad}"
    return treffer.group(1)


def _anmelden(klient, postfach, email="kunde@beispiel.de"):
    """Legt ein Konto an, bestätigt es und meldet an."""
    klient.post("/registrieren", data={
        "_token": _token(klient, "/registrieren"),
        "benutzername": "Lena", "email": email, "domain": "beispiel.de",
        "passwort": GUT, "passwort2": GUT, "einverstanden": "ja"})
    link = None
    for mail in postfach:
        treffer = re.search(r"/bestaetigen/([A-Za-z0-9_-]+)", mail["html"])
        if treffer:
            link = treffer.group(1)
    assert link, "kein Bestätigungslink im Postfach"
    bestaetigen_formular(klient, f"/bestaetigen/{link}", GUT)


# ---------------------------------------------------------------------------
# Vollständigkeit
# ---------------------------------------------------------------------------

def test_jeder_schluessel_hat_beide_sprachen():
    import portaltexte
    fehlend = [k for k, v in portaltexte.TEXTE.items()
               if not v.get("de") or not v.get("en")]
    assert fehlend == [], f"ohne Übersetzung: {fehlend}"


# ---------------------------------------------------------------------------
# Ohne Anmeldung
# ---------------------------------------------------------------------------

def test_ohne_alles_ist_die_seite_deutsch(klient):
    seite = klient.get("/anmelden").get_data(as_text=True)
    assert '<html lang="de">' in seite
    assert "Passwort vergessen" in seite


def test_wahl_in_der_adresse_gilt_sofort(klient):
    seite = klient.get("/anmelden?sprache=en").get_data(as_text=True)
    assert '<html lang="en">' in seite
    assert "Forgot your password" in seite
    assert "Passwort vergessen" not in seite


def test_die_wahl_wird_im_cookie_gemerkt(klient):
    antwort = klient.get("/anmelden?sprache=en")
    assert "wsa_sprache=en" in antwort.headers.get("Set-Cookie", "")
    # Der naechste Aufruf kommt ohne Parameter aus.
    seite = klient.get("/anmelden").get_data(as_text=True)
    assert '<html lang="en">' in seite


def test_unbekannte_sprache_faellt_auf_deutsch_zurueck(klient):
    seite = klient.get("/anmelden?sprache=kl").get_data(as_text=True)
    assert '<html lang="de">' in seite


def test_registrieren_ist_ganz_englisch(klient):
    seite = klient.get("/registrieren?sprache=en").get_data(as_text=True)
    for englisch in ("Keep an eye on your website", "Username",
                     "Domain to be scanned", "Repeat password",
                     "Create account"):
        assert englisch in seite, englisch
    for deutsch in ("Benutzername", "Passwort wiederholen", "Konto anlegen"):
        assert deutsch not in seite, deutsch


def test_fusszeile_verweist_nur_dorthin_wo_es_englisch_gibt(klient):
    """Ein Verweis auf /en/impressum liefe ins Leere."""
    seite = klient.get("/anmelden?sprache=en").get_data(as_text=True)
    import sprachen
    # Gegen die Liste geprüft, nicht gegen eine feste Auswahl: Sie wächst
    # mit jeder übersetzten Seite, und der Test soll die Regel halten.
    for ziel in re.findall(r'href="[^"]*?(/en/[^"]*)"', seite):
        assert ziel[3:] in sprachen.ENGLISCHE_SEITEN, ziel
    assert "/en/hilfe" in seite


# ---------------------------------------------------------------------------
# Mit Anmeldung: das Konto entscheidet
# ---------------------------------------------------------------------------

def test_konto_kann_die_sprache_speichern(klient, postfach, db):
    _anmelden(klient, postfach)
    antwort = klient.post("/konto/sprache", data={
        "_token": _token(klient, "/konto"), "sprache": "en"})
    seite = antwort.get_data(as_text=True)
    assert antwort.status_code == 200
    assert "The language has been saved." in seite
    assert '<html lang="en">' in seite

    with db.sitzung() as s:
        assert s.query(db.Konto).one().sprache == "en"


def test_die_gespeicherte_sprache_gilt_auf_jeder_seite(klient, postfach):
    _anmelden(klient, postfach)
    klient.post("/konto/sprache", data={
        "_token": _token(klient, "/konto"), "sprache": "en"})
    for pfad in ("/", "/domains", "/berichte", "/konto"):
        seite = klient.get(pfad).get_data(as_text=True)
        assert '<html lang="en">' in seite, pfad
        assert "Sign out" in seite, pfad


def test_das_konto_schlaegt_das_cookie(klient, postfach):
    """Sonst überstimmte ein fremder Rechner die getroffene Wahl."""
    _anmelden(klient, postfach)
    klient.post("/konto/sprache", data={
        "_token": _token(klient, "/konto"), "sprache": "en"})
    # Das Cookie sagt Deutsch, das Konto sagt Englisch.
    klient.set_cookie("wsa_sprache", "de", domain="app.test")
    seite = klient.get("/konto").get_data(as_text=True)
    assert '<html lang="en">' in seite


def test_unsinn_im_formular_wird_nicht_gespeichert(klient, postfach, db):
    _anmelden(klient, postfach)
    klient.post("/konto/sprache", data={
        "_token": _token(klient, "/konto"), "sprache": "../../etc/passwd"})
    with db.sitzung() as s:
        assert s.query(db.Konto).one().sprache == "de"


def test_neues_konto_beginnt_auf_deutsch(klient, postfach, db):
    _anmelden(klient, postfach)
    with db.sitzung() as s:
        assert s.query(db.Konto).one().sprache == "de"


# ---------------------------------------------------------------------------
# Der Riegel
# ---------------------------------------------------------------------------

def test_der_schalter_steht_offen(klient, postfach):
    """Seit dem 2026-08-24: Umschalter und Einstellung sind da."""
    import portal
    assert portal.PORTAL_ENGLISCH is True
    assert 'class="sprachwahl"' in klient.get("/anmelden").get_data(as_text=True)
    _anmelden(klient, postfach)
    assert 'action="/konto/sprache"' in klient.get("/konto").get_data(as_text=True)


def test_verriegelt_verschwindet_beides(klient, postfach, monkeypatch):
    """Der Schalter bleibt der Weg zurück, falls etwas Einsprachiges dazukommt."""
    import portal
    monkeypatch.setattr(portal, "PORTAL_ENGLISCH", False)
    assert 'class="sprachwahl"' not in klient.get("/anmelden").get_data(as_text=True)
    _anmelden(klient, postfach)
    assert 'action="/konto/sprache"' not in klient.get("/konto").get_data(as_text=True)


def test_meldungen_kommen_englisch(klient):
    """Die Prüfung selbst weiß nichts von Sprachen – die Route übersetzt."""
    seite = klient.post("/registrieren?sprache=en", data={
        "_token": _token(klient, "/registrieren?sprache=en"),
        "benutzername": "L", "email": "kunde@beispiel.de",
        "domain": "beispiel.de", "passwort": GUT, "passwort2": GUT,
        "einverstanden": "ja"}).get_data(as_text=True)
    assert "Please enter a username of at least two characters." in seite
    assert "Benutzernamen mit mindestens" not in seite


def test_ohne_schluessel_bleibt_die_meldung_deutsch():
    """Lieber eine deutsche Zeile als eine leere."""
    import meldungen
    ohne = ValueError("Etwas ganz Eigenes ging schief.")
    assert meldungen.uebersetzt(ohne, "en") == "Etwas ganz Eigenes ging schief."
    mit = meldungen.MitSchluessel("Konto nicht gefunden.", "m.konto_fehlt")
    assert meldungen.uebersetzt(mit, "en") == "Account not found."
    assert meldungen.uebersetzt(mit, "de") == "Konto nicht gefunden."
