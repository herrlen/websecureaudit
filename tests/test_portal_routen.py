"""Die Seiten der Anmeldung durch den echten HTTP-Weg.

Hier geht es nicht mehr um die Logik – die steht in test_anmeldung.py –,
sondern um das, was nur an der Route sichtbar wird: CSRF, das Cookie mit
seinen Merkmalen, die Weiterleitungen und dass die Vorlagen ueberhaupt
uebersetzen.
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
    # Ohne HTTPS setzt Flask das Secure-Cookie nicht in der Antwort um.
    with portal.app.test_client() as c:
        c.environ_base["wsgi.url_scheme"] = "https"
        c.environ_base["HTTP_HOST"] = "app.test"
        yield c


def token(klient, pfad):
    seite = klient.get(pfad).get_data(as_text=True)
    treffer = re.search(r'name="_token" value="([^"]+)"', seite)
    assert treffer, f"kein CSRF-Feld auf {pfad}"
    return treffer.group(1)


def registrieren(klient, email="kunde@beispiel.de"):
    return klient.post("/registrieren", data={
        "_token": token(klient, "/registrieren"),
        "benutzername": "Lena", "email": email, "domain": "beispiel.de",
        "passwort": GUT, "passwort2": GUT, "einverstanden": "ja"})


def link_aus(postfach, teil):
    for stueck in postfach[-1]["text"].split():
        if teil in stueck:
            return stueck[stueck.index("/" + teil.strip("/")):]
    raise AssertionError(f"kein Link mit {teil!r}")


def test_seiten_uebersetzen(klient):
    for pfad in ("/", "/anmelden", "/registrieren", "/passwort-vergessen",
                 "/passwort-neu/irgendein-token"):
        antwort = klient.get(pfad)
        assert antwort.status_code == 200, pfad


def test_menue_zeigt_anmelden_und_registrieren(klient):
    seite = klient.get("/").get_data(as_text=True)
    assert 'href="/anmelden"' in seite and 'href="/registrieren"' in seite


def test_ohne_csrf_kein_schreiben(klient):
    antwort = klient.post("/registrieren", data={"email": "x@beispiel.de"})
    assert antwort.status_code == 400


def test_registrieren_meldet_ins_postfach(klient, postfach):
    antwort = registrieren(klient)
    assert antwort.status_code == 200
    assert "Postfach" in antwort.get_data(as_text=True)
    assert len(postfach) == 1


def test_passwoerter_muessen_uebereinstimmen(klient, postfach):
    antwort = klient.post("/registrieren", data={
        "_token": token(klient, "/registrieren"),
        "benutzername": "Lena", "email": "kunde@beispiel.de",
        "domain": "beispiel.de", "passwort": GUT,
        "passwort2": "etwas anderes", "einverstanden": "ja"})
    assert antwort.status_code == 400
    assert "nicht überein" in antwort.get_data(as_text=True)
    assert postfach == []


def test_ohne_zustimmung_keine_registrierung(klient, postfach):
    antwort = klient.post("/registrieren", data={
        "_token": token(klient, "/registrieren"),
        "benutzername": "Lena", "email": "kunde@beispiel.de",
        "domain": "beispiel.de", "passwort": GUT, "passwort2": GUT})
    assert antwort.status_code == 400
    assert postfach == []


def test_bestaetigen_setzt_das_cookie_richtig(klient, postfach):
    registrieren(klient)
    antwort = bestaetigen_formular(klient, link_aus(postfach, "/bestaetigen/"), GUT)
    assert antwort.status_code == 302
    assert antwort.headers["Location"].endswith("/domains")
    keks = antwort.headers["Set-Cookie"]
    assert "wsa_sitzung=" in keks
    assert "HttpOnly" in keks and "Secure" in keks and "SameSite=Lax" in keks


def test_der_ganze_weg(klient, postfach):
    registrieren(klient)
    bestaetigen_formular(klient, link_aus(postfach, "/bestaetigen/"), GUT)

    # Angemeldet: Das Menue wechselt, geschuetzte Seiten sind offen.
    seite = klient.get("/").get_data(as_text=True)
    assert 'href="/domains"' in seite and 'href="/konto"' in seite
    assert 'href="/registrieren"' not in seite
    assert klient.get("/domains").status_code == 200
    assert "beispiel.de" in klient.get("/domains").get_data(as_text=True)

    klient.post("/abmelden", data={"_token": token(klient, "/konto")})
    assert klient.get("/domains", follow_redirects=False).status_code == 302

    # Wieder hinein, diesmal mit Passwort.
    antwort = klient.post("/anmelden", data={
        "_token": token(klient, "/anmelden"),
        "email": "kunde@beispiel.de", "passwort": GUT})
    assert antwort.status_code == 302
    assert klient.get("/konto").status_code == 200


def test_falsche_anmeldung_gibt_401_und_verraet_nichts(klient, postfach):
    registrieren(klient)
    bestaetigen_formular(klient, link_aus(postfach, "/bestaetigen/"), GUT)
    klient.post("/abmelden", data={"_token": token(klient, "/konto")})

    for email in ("kunde@beispiel.de", "niemand@beispiel.de"):
        antwort = klient.post("/anmelden", data={
            "_token": token(klient, "/anmelden"),
            "email": email, "passwort": "daneben daneben"})
        assert antwort.status_code == 401
        assert "stimmt nicht" in antwort.get_data(as_text=True)


def test_anmelden_vor_bestaetigung_bietet_neue_mail_an(klient, postfach):
    registrieren(klient)
    antwort = klient.post("/anmelden", data={
        "_token": token(klient, "/anmelden"),
        "email": "kunde@beispiel.de", "passwort": GUT})
    assert antwort.status_code == 403
    assert 'action="/bestaetigung"' in antwort.get_data(as_text=True)


def test_passwort_vergessen_antwortet_immer_gleich(klient):
    seiten = []
    for email in ("kunde@beispiel.de", "niemand@beispiel.de"):
        antwort = klient.post("/passwort-vergessen", data={
            "_token": token(klient, "/passwort-vergessen"), "email": email})
        assert antwort.status_code == 200
        seiten.append(antwort.get_data(as_text=True))
    assert seiten[0] == seiten[1]


def test_passwort_neu_und_wieder_anmelden(klient, postfach):
    registrieren(klient)
    bestaetigen_formular(klient, link_aus(postfach, "/bestaetigen/"), GUT)
    klient.post("/abmelden", data={"_token": token(klient, "/konto")})
    postfach.clear()

    klient.post("/passwort-vergessen", data={
        "_token": token(klient, "/passwort-vergessen"),
        "email": "kunde@beispiel.de"})
    pfad = link_aus(postfach, "/passwort-neu/")
    neu = "Elf Fahrraeder am Deich"
    antwort = klient.post(pfad, data={"_token": token(klient, pfad),
                                      "passwort": neu, "passwort2": neu})
    assert antwort.status_code == 302
    assert klient.get("/konto").status_code == 200


def test_passwort_im_konto_aendern(klient, postfach):
    registrieren(klient)
    bestaetigen_formular(klient, link_aus(postfach, "/bestaetigen/"), GUT)
    neu = "Elf Fahrraeder am Deich"

    antwort = klient.post("/konto/passwort", data={
        "_token": token(klient, "/konto"), "alt": "falsch",
        "neu": neu, "neu2": neu})
    assert antwort.status_code == 400
    assert "bisherige" in antwort.get_data(as_text=True)

    antwort = klient.post("/konto/passwort", data={
        "_token": token(klient, "/konto"), "alt": GUT,
        "neu": neu, "neu2": neu})
    assert antwort.status_code == 200
    assert "ist geändert" in antwort.get_data(as_text=True)


def test_angemeldet_kein_zurueck_zur_anmeldung(klient, postfach):
    registrieren(klient)
    bestaetigen_formular(klient, link_aus(postfach, "/bestaetigen/"), GUT)
    for pfad in ("/anmelden", "/registrieren"):
        assert klient.get(pfad).status_code == 302


def test_kopfzeilen_stehen(klient):
    kopf = klient.get("/anmelden").headers
    assert "unsafe-inline" not in kopf["Content-Security-Policy"]
    assert kopf["X-Frame-Options"] == "DENY"
    assert "noindex" in kopf["X-Robots-Tag"]


def test_gesundheit_meldet_die_geheimnisse(klient):
    """Der stille Fehler vom 2026-08-19 soll sichtbar sein.

    Fehlen `PORTAL_SECRET` und `CSRF_SECRET`, hat jeder gunicorn-Arbeiter
    eigene, und ein Teil aller Formulare scheitert am CSRF-Token – ohne
    dass irgendwo etwas rot wird.
    """
    # Nur dieses eine Feld: Ablage und Datenbank zeigen im Test erwartbar
    # „fehlt“, weil es beide hier nicht als echte Ressource gibt.
    assert klient.get("/gesundheit").get_json()["geheimnisse"] == "ok"


def test_gesundheit_schlaegt_an_wenn_sie_fehlen(monkeypatch):
    import portal
    monkeypatch.setattr(portal, "GEHEIMNISSE_FEHLEN", ["CSRF_SECRET"])
    with portal.app.test_client() as c:
        c.environ_base["wsgi.url_scheme"] = "https"
        antwort = c.get("/gesundheit")
    assert antwort.status_code == 503
    # Oeffentlich ohne Namen (Sicherheitspruefung 17.10.2026); die stehen
    # im Protokoll.
    assert antwort.get_json()["geheimnisse"] == "fehlen"
    assert "CSRF_SECRET" not in antwort.get_data(as_text=True)


def test_gesundheit_nennt_keine_fehlerklasse(monkeypatch):
    import datenbank
    import portal

    def kaputt():
        raise RuntimeError("geheime Einzelheit")
    monkeypatch.setattr(datenbank, "sitzung", kaputt)
    with portal.app.test_client() as c:
        antwort = c.get("/gesundheit")
    assert antwort.status_code == 503
    text = antwort.get_data(as_text=True)
    assert "RuntimeError" not in text and "geheime" not in text
    assert antwort.get_json()["datenbank"] == "fehler"


# --------------------------------------------------------------------------
# Backend-Zugänge über den HTTP-Weg
# --------------------------------------------------------------------------

APP_PW = "abcd efgh ijkl mnop qrst uvwx"


@pytest.fixture()
def angemeldet(klient, postfach, monkeypatch):
    """Ein angemeldetes Konto mit nachgewiesener Domain und Krypto-Schlüssel."""
    import datenbank
    import geheimnis
    monkeypatch.setenv("ZUGANG_SCHLUESSEL", geheimnis.schluessel_erzeugen())
    registrieren(klient)
    bestaetigen_formular(klient, link_aus(postfach, "/bestaetigen/"), GUT)
    with datenbank.sitzung() as s:
        domain = s.query(datenbank.Domain).one()
        domain.nachweis_bestaetigt_am = datenbank._jetzt().replace(tzinfo=None)
        s.commit()
        return domain.id


def test_zugangsformular_nur_bei_nachweis(klient, postfach, monkeypatch):
    import datenbank, geheimnis
    monkeypatch.setenv("ZUGANG_SCHLUESSEL", geheimnis.schluessel_erzeugen())
    registrieren(klient)
    bestaetigen_formular(klient, link_aus(postfach, "/bestaetigen/"), GUT)
    with datenbank.sitzung() as s:
        domain_id = s.query(datenbank.Domain).one().id
    seite = klient.get(f"/domains/{domain_id}").get_data(as_text=True)
    assert "Backend-Zugang" not in seite       # Nachweis fehlt noch


def test_zugang_hinterlegen_und_wieder_loeschen(klient, angemeldet):
    pfad = f"/domains/{angemeldet}"
    assert "Backend-Zugang" in klient.get(pfad).get_data(as_text=True)

    antwort = klient.post(f"{pfad}/zugang", data={
        "_token": token(klient, pfad), "art": "wordpress_app",
        "benutzer": "lena", "geheim": APP_PW, "verstanden": "ja"})
    assert antwort.status_code == 200
    seite = antwort.get_data(as_text=True)
    assert "ist hinterlegt" in seite
    assert "lena" in seite
    # Das Geheimnis darf nirgends wieder auftauchen.
    assert APP_PW not in seite and APP_PW.replace(" ", "") not in seite

    antwort = klient.post(f"{pfad}/zugang/entfernen",
                          data={"_token": token(klient, pfad)})
    assert antwort.status_code == 302
    assert "Zugang hinterlegen" in klient.get(pfad).get_data(as_text=True)


def test_ohne_haekchen_kein_zugang(klient, angemeldet):
    pfad = f"/domains/{angemeldet}"
    antwort = klient.post(f"{pfad}/zugang", data={
        "_token": token(klient, pfad), "art": "wordpress_app",
        "benutzer": "lena", "geheim": APP_PW})
    assert antwort.status_code == 400
    assert "berechtigt" in antwort.get_data(as_text=True)


def test_fehlerhafte_eingabe_bleibt_auf_der_seite(klient, angemeldet):
    pfad = f"/domains/{angemeldet}"
    antwort = klient.post(f"{pfad}/zugang", data={
        "_token": token(klient, pfad), "art": "wordpress_app",
        "benutzer": "lena", "geheim": "zu kurz", "verstanden": "ja"})
    assert antwort.status_code == 400
    assert "24 Zeichen" in antwort.get_data(as_text=True)


def test_zugang_ohne_anmeldung(klient, angemeldet):
    klient.post("/abmelden", data={"_token": token(klient, "/konto")})
    antwort = klient.post(f"/domains/{angemeldet}/zugang", data={
        "_token": token(klient, "/anmelden"), "art": "wordpress_app",
        "benutzer": "lena", "geheim": APP_PW, "verstanden": "ja"})
    assert antwort.status_code == 302        # zur Anmeldung


def test_gesundheit_nennt_die_zugangsverwaltung(klient):
    zustand = klient.get("/gesundheit").get_json()
    assert "zugangsverwaltung" in zustand


def test_pruefung_aus_dem_portal_traegt_die_optionen(klient, angemeldet):
    """Das Portal-Formular zeigt den Optionsbereich und schickt Modus,
    Module und Antworten bis in die Auftragstabelle."""
    import json

    import datenbank
    pfad = f"/domains/{angemeldet}"
    seite = klient.get(pfad).get_data(as_text=True)
    assert 'name="optionen_gesendet"' in seite and 'name="scope_rolle"' in seite
    antwort = klient.post(f"{pfad}/pruefung", data={
        "_token": token(klient, pfad), "optionen_gesendet": "ja",
        "modus": "einsteiger", "modul_recht": "ja", "scope_zielgruppe": "b2b"})
    assert antwort.status_code == 200
    with datenbank.sitzung() as s:
        auftrag = s.query(datenbank.Auftrag).one()
        assert json.loads(auftrag.optionen) == {
            "modus": "einsteiger", "module": ["recht"],
            "antworten": {"zielgruppe": "b2b"}}
