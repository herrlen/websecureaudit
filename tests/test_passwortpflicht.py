"""Jedes Konto hat E-Mail und Passwort (2026-10-16).

Geprueft wird der Weg ueber HTTP, weil die Pflicht an der Route haengt:
Ein Konto ohne Passwort, das ueber eine Sitzung oder einen Link
hereinkommt, darf nirgends hin, bevor es eins festgelegt hat. Dazu die
beiden Wege in den Kontoeinstellungen – Passwort aendern und Passwort
zuruecksetzen – und dass dabei die uebrigen Sitzungen enden.
"""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

import pytest

from conftest import bestaetigen_formular

from test_portal_routen import GUT, klient, link_aus, registrieren, token  # noqa: F401

NEU = "Elf Fahrraeder am Deich"


def _jetzt():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _zweiter_klient():
    import portal
    c = portal.app.test_client()
    c.environ_base["wsgi.url_scheme"] = "https"
    c.environ_base["HTTP_HOST"] = "app.test"
    return c


def _anmelden(c, email="kunde@beispiel.de", passwort=GUT):
    return c.post("/anmelden", data={"_token": token(c, "/anmelden"),
                                     "email": email, "passwort": passwort})


def _konto_ohne_passwort(klient, email="alt@beispiel.de"):
    """Ein Bestandskonto ohne Passwort mit einer noch gueltigen Sitzung."""
    import anmeldung
    import datenbank
    sitzungstoken = secrets.token_urlsafe(32)
    with datenbank.sitzung() as s:
        konto = datenbank.Konto(email=email, bestaetigt_am=_jetzt())
        s.add(konto)
        s.flush()
        s.add(datenbank.Sitzung(
            konto_id=konto.id, token_hash=anmeldung._hash(sitzungstoken),
            gueltig_bis=_jetzt() + timedelta(days=1), mfa_offen=False))
        s.commit()
    klient.set_cookie("wsa_sitzung", sitzungstoken)
    return sitzungstoken


# --------------------------------------------------------------------------
# Ohne Passwort kein Portal
# --------------------------------------------------------------------------

def test_ohne_passwort_fuehrt_jede_seite_zum_festlegen(klient):
    _konto_ohne_passwort(klient)
    for pfad in ("/", "/konto", "/domains", "/berichte"):
        antwort = klient.get(pfad)
        assert antwort.status_code == 303, pfad
        assert antwort.headers["Location"].endswith("/konto/passwort-festlegen")
    seite = klient.get("/konto/passwort-festlegen")
    assert seite.status_code == 200
    assert 'autocomplete="new-password"' in seite.get_data(as_text=True)


def test_ohne_passwort_auch_kein_schreiben(klient):
    _konto_ohne_passwort(klient)
    csrf = token(klient, "/konto/passwort-festlegen")
    antwort = klient.post("/domains", data={"_token": csrf, "name": "neu.de"})
    assert antwort.status_code == 303
    antwort = klient.post("/konto/passwort-zuruecksetzen", data={"_token": csrf})
    assert antwort.status_code == 303
    import datenbank
    with datenbank.sitzung() as s:
        assert s.query(datenbank.Domain).count() == 0


def test_festlegen_braucht_csrf(klient):
    _konto_ohne_passwort(klient)
    antwort = klient.post("/konto/passwort-festlegen",
                          data={"passwort": NEU, "passwort2": NEU})
    assert antwort.status_code == 400


def test_festlegen_prueft_das_passwort(klient):
    _konto_ohne_passwort(klient)
    csrf = token(klient, "/konto/passwort-festlegen")
    antwort = klient.post("/konto/passwort-festlegen", data={
        "_token": csrf, "passwort": NEU, "passwort2": "etwas anderes"})
    assert antwort.status_code == 400
    antwort = klient.post("/konto/passwort-festlegen", data={
        "_token": csrf, "passwort": "kurz", "passwort2": "kurz"})
    assert antwort.status_code == 400
    assert klient.get("/konto").status_code == 303


def test_festlegen_oeffnet_das_portal_und_beendet_andere_sitzungen(klient):
    import datenbank
    eigenes = _konto_ohne_passwort(klient)
    # Eine zweite, fremde Sitzung desselben Kontos.
    fremd = _zweiter_klient()
    import anmeldung
    fremdes = secrets.token_urlsafe(32)
    with datenbank.sitzung() as s:
        konto = s.query(datenbank.Konto).one()
        s.add(datenbank.Sitzung(
            konto_id=konto.id, token_hash=anmeldung._hash(fremdes),
            gueltig_bis=_jetzt() + timedelta(days=1), mfa_offen=False))
        s.commit()
    fremd.set_cookie("wsa_sitzung", fremdes)

    antwort = klient.post("/konto/passwort-festlegen", data={
        "_token": token(klient, "/konto/passwort-festlegen"),
        "passwort": NEU, "passwort2": NEU})
    assert antwort.status_code == 303
    assert klient.get("/konto").status_code == 200
    # Die fremde Sitzung ist weg, die eigene bleibt.
    assert fremd.get("/konto").status_code == 302
    with datenbank.sitzung() as s:
        reste = s.query(datenbank.Sitzung).all()
        assert [r.token_hash for r in reste] == [anmeldung._hash(eigenes)]

    # Festgelegt ist festgelegt: Ein zweites Mal geht es nur mit dem alten.
    assert klient.get("/konto/passwort-festlegen").status_code == 302
    klient.post("/abmelden", data={"_token": token(klient, "/konto")})
    assert _anmelden(klient, "alt@beispiel.de", NEU).status_code == 302


def test_festlegen_ueberschreibt_kein_bestehendes_passwort(klient, postfach):
    import anmeldung
    import datenbank
    registrieren(klient)
    bestaetigen_formular(klient, link_aus(postfach, "/bestaetigen/"), GUT)
    with datenbank.sitzung() as s:
        konto_id = s.query(datenbank.Konto).one().id
    with pytest.raises(anmeldung.AnmeldeFehler):
        anmeldung.erstes_passwort_setzen(konto_id, NEU)


def test_bestaetigungslink_ohne_passwort_fuehrt_zum_festlegen(klient, postfach):
    """Ein Link ohne Passwort darf kein Konto ohne Passwort hinterlassen."""
    import datenbank
    registrieren(klient)
    with datenbank.sitzung() as s:
        s.query(datenbank.Konto).one().passwort_hash = None
        s.query(datenbank.Anmeldelink).one().passwort_hash = None
        s.commit()
    # Ein Link ohne Passwort, eingeloest ohne Eingabe: Das Konto bleibt
    # ohne Passwort und muss eins festlegen.
    bestaetigen_formular(klient, link_aus(postfach, "/bestaetigen/"), "")
    antwort = klient.get("/domains")
    assert antwort.status_code == 303
    assert antwort.headers["Location"].endswith("/konto/passwort-festlegen")


def test_festlegen_ohne_anmeldung(klient):
    assert klient.get("/konto/passwort-festlegen").status_code == 302


def test_festlegen_auf_englisch(klient):
    _konto_ohne_passwort(klient)
    # Der Sprachwechsel bleibt auch ohne Passwort erreichbar.
    klient.post("/konto/sprache", data={
        "_token": token(klient, "/konto/passwort-festlegen"), "sprache": "en"})
    seite = klient.get("/konto/passwort-festlegen").get_data(as_text=True)
    assert "Please set a password" in seite


# --------------------------------------------------------------------------
# Kontoeinstellungen
# --------------------------------------------------------------------------

def _bestaetigt(klient, postfach):
    registrieren(klient)
    bestaetigen_formular(klient, link_aus(postfach, "/bestaetigen/"), GUT)
    postfach.clear()


def test_konto_zeigt_aendern_und_zuruecksetzen(klient, postfach):
    _bestaetigt(klient, postfach)
    seite = klient.get("/konto").get_data(as_text=True)
    assert 'action="/konto/passwort"' in seite
    assert 'action="/konto/passwort-zuruecksetzen"' in seite
    assert "Passwort zurücksetzen" in seite
    klient.post("/konto/sprache", data={"_token": token(klient, "/konto"),
                                        "sprache": "en"})
    assert "Reset password" in klient.get("/konto").get_data(as_text=True)


def test_aendern_beendet_die_anderen_sitzungen(klient, postfach):
    _bestaetigt(klient, postfach)
    zweiter = _zweiter_klient()
    assert _anmelden(zweiter).status_code == 302
    assert zweiter.get("/konto").status_code == 200

    antwort = klient.post("/konto/passwort", data={
        "_token": token(klient, "/konto"), "alt": GUT, "neu": NEU, "neu2": NEU})
    assert antwort.status_code == 200
    assert klient.get("/konto").status_code == 200
    assert zweiter.get("/konto").status_code == 302
    assert _anmelden(zweiter, passwort=GUT).status_code == 401
    assert _anmelden(zweiter, passwort=NEU).status_code == 302


def test_zuruecksetzen_schickt_den_link(klient, postfach):
    _bestaetigt(klient, postfach)
    zweiter = _zweiter_klient()
    _anmelden(zweiter)

    antwort = klient.post("/konto/passwort-zuruecksetzen",
                          data={"_token": token(klient, "/konto")})
    assert antwort.status_code == 200
    assert "Postfach" in antwort.get_data(as_text=True)
    assert len(postfach) == 1 and postfach[0]["an"] == "kunde@beispiel.de"

    pfad = link_aus(postfach, "/passwort-neu/")
    antwort = klient.post(pfad, data={"_token": token(klient, pfad),
                                      "passwort": NEU, "passwort2": NEU})
    assert antwort.status_code == 302
    # Das Neusetzen beendet alle anderen Sitzungen.
    assert zweiter.get("/konto").status_code == 302
    assert klient.get("/konto").status_code == 200


def test_zuruecksetzen_braucht_csrf_und_anmeldung(klient, postfach):
    assert klient.post("/konto/passwort-zuruecksetzen").status_code == 400
    antwort = klient.post("/konto/passwort-zuruecksetzen",
                          data={"_token": token(klient, "/anmelden")})
    assert antwort.status_code == 302
    assert postfach == []


def test_zuruecksetzen_ist_begrenzt(klient, postfach):
    import anmeldung
    _bestaetigt(klient, postfach)
    for _ in range(anmeldung.MAILS_PRO_STUNDE):
        klient.post("/konto/passwort-zuruecksetzen",
                    data={"_token": token(klient, "/konto")})
    antwort = klient.post("/konto/passwort-zuruecksetzen",
                          data={"_token": token(klient, "/konto")})
    assert antwort.status_code == 400
    # Die Bestaetigung aus der Registrierung zaehlt mit.
    assert len(postfach) == anmeldung.MAILS_PRO_STUNDE - 1


def test_token_steht_nur_als_hash_in_der_datenbank(klient, postfach):
    import datenbank
    _bestaetigt(klient, postfach)
    klient.post("/konto/passwort-zuruecksetzen",
                data={"_token": token(klient, "/konto")})
    roh = link_aus(postfach, "/passwort-neu/").rsplit("/", 1)[1]
    with datenbank.sitzung() as s:
        for link in s.query(datenbank.Anmeldelink).all():
            assert roh not in link.token_hash


# --------------------------------------------------------------------------
# Zugriffsprotokoll
# --------------------------------------------------------------------------

@pytest.mark.parametrize("zeile", [
    "GET /passwort-neu/abc_DEF-123 HTTP/1.1",
    "https://app.websecureaudit.de/bestaetigen/abc_DEF-123?x=1",
    "/passwort-neu/abc_DEF-123",
])
def test_protokoll_schwaerzt_tokens(zeile):
    import zugriffsprotokoll
    ergebnis = zugriffsprotokoll.schwaerzen(zeile)
    assert "abc_DEF-123" not in ergebnis and "***" in ergebnis


def test_protokoll_laesst_anderes_stehen():
    import zugriffsprotokoll
    assert zugriffsprotokoll.schwaerzen("GET /konto HTTP/1.1") == "GET /konto HTTP/1.1"
    assert zugriffsprotokoll.schwaerzen(200) == 200
