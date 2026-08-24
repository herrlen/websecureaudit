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

GUT = "Sieben Kraniche im Hafen"


@pytest.fixture()
def angeboten(monkeypatch):
    """Schaltet die Sprachwahl frei.

    Solange die angemeldeten Seiten deutsch sind, wird sie nicht
    angeboten – der Mechanismus dahinter funktioniert trotzdem, und genau
    den prüfen diese Tests. Beim Freischalten fällt die Vorrichtung hier
    ersatzlos weg.
    """
    import portal
    monkeypatch.setattr(portal, "PORTAL_ENGLISCH", True)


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
    klient.get(f"/bestaetigen/{link}")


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
    assert "/en/hilfe" in seite
    assert "/en/kontakt" in seite
    assert "/en/impressum" not in seite
    assert "/en/datenschutz" not in seite


# ---------------------------------------------------------------------------
# Mit Anmeldung: das Konto entscheidet
# ---------------------------------------------------------------------------

def test_konto_kann_die_sprache_speichern(angeboten, klient, postfach, db):
    _anmelden(klient, postfach)
    antwort = klient.post("/konto/sprache", data={
        "_token": _token(klient, "/konto"), "sprache": "en"})
    seite = antwort.get_data(as_text=True)
    assert antwort.status_code == 200
    assert "The language has been saved." in seite
    assert '<html lang="en">' in seite

    with db.sitzung() as s:
        assert s.query(db.Konto).one().sprache == "en"


def test_die_gespeicherte_sprache_gilt_auf_jeder_seite(angeboten, klient, postfach):
    _anmelden(klient, postfach)
    klient.post("/konto/sprache", data={
        "_token": _token(klient, "/konto"), "sprache": "en"})
    for pfad in ("/", "/domains", "/berichte", "/konto"):
        seite = klient.get(pfad).get_data(as_text=True)
        assert '<html lang="en">' in seite, pfad
        assert "Sign out" in seite, pfad


def test_das_konto_schlaegt_das_cookie(angeboten, klient, postfach):
    """Sonst überstimmte ein fremder Rechner die getroffene Wahl."""
    _anmelden(klient, postfach)
    klient.post("/konto/sprache", data={
        "_token": _token(klient, "/konto"), "sprache": "en"})
    # Das Cookie sagt Deutsch, das Konto sagt Englisch.
    klient.set_cookie("wsa_sprache", "de", domain="app.test")
    seite = klient.get("/konto").get_data(as_text=True)
    assert '<html lang="en">' in seite


def test_unsinn_im_formular_wird_nicht_gespeichert(angeboten, klient, postfach, db):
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

def test_solange_verriegelt_wird_nichts_angeboten(klient, postfach):
    """Kein Umschalter, keine Einstellung – aber auch kein Fehler."""
    import portal
    assert portal.PORTAL_ENGLISCH is False
    assert 'class="sprachwahl"' not in klient.get("/anmelden").get_data(as_text=True)
    _anmelden(klient, postfach)
    seite = klient.get("/konto").get_data(as_text=True)
    assert 'action="/konto/sprache"' not in seite


def test_freigeschaltet_erscheint_beides(angeboten, klient, postfach):
    assert 'class="sprachwahl"' in klient.get("/anmelden").get_data(as_text=True)
    _anmelden(klient, postfach)
    assert 'action="/konto/sprache"' in klient.get("/konto").get_data(as_text=True)
