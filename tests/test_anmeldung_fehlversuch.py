"""Fehlgeschlagene Anmeldung mit Passwort (2026-10-17).

Eine Meldung fuer alle drei Faelle – falsches Passwort, unbekannte Adresse,
Konto ohne Passwort –, damit das Formular nicht verraet, wer ein Konto hat.
Beim Konto ohne Passwort geht zusaetzlich der Link zum Festlegen an die
Adresse, begrenzt wie „Passwort vergessen“. Die Meldung ist ein
sichtbarer Kasten mit `role="alert"`, darunter der Knopf „Link zum
Neusetzen senden“. Und ein Passwort kommt nie ueber die Adresse herein.
"""
from __future__ import annotations

import re
import threading
from datetime import datetime, timezone
from pathlib import Path

import pytest

from test_portal_routen import GUT, klient, link_aus, registrieren, token  # noqa: F401

MELDUNG = ("E-Mail-Adresse oder Passwort stimmt nicht. Falls dein Konto noch "
           "kein Passwort hat, haben wir dir gerade einen Link geschickt, mit "
           "dem du eins festlegst.")
VORLAGEN = Path(__file__).resolve().parents[1] / "portal" / "vorlagen"


def _jetzt():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@pytest.fixture()
def sofort(monkeypatch):
    """Die Hintergrundaufgabe laeuft im Test direkt, nicht im Thread."""
    import anmeldung
    monkeypatch.setattr(anmeldung, "_nebenher", lambda ziel, *a: ziel(*a))


def _konto(email, passwort_hash=None, gesperrt=False):
    import datenbank
    with datenbank.sitzung() as s:
        s.add(datenbank.Konto(email=email, bestaetigt_am=_jetzt(),
                              passwort_hash=passwort_hash, gesperrt=gesperrt))
        s.commit()


def _anmelden(c, email, passwort="irgendwas Falsches", versuch=None):
    daten = {"_token": token(c, "/anmelden"), "email": email,
             "passwort": passwort}
    if versuch is not None:
        daten["versuch"] = versuch
    return c.post("/anmelden", data=daten)


def _ohne_veraenderliches(seite: str) -> str:
    """Seite ohne CSRF-Token und ohne die eingetippte Adresse."""
    seite = re.sub(r'name="_token" value="[^"]+"', "", seite)
    return re.sub(r'name="email" (type="email" required\s+autocomplete="email" )?'
                  r'value="[^"]*"', "", seite)


# --------------------------------------------------------------------------
# Eine Meldung, keine Auskunft
# --------------------------------------------------------------------------

def test_drei_faelle_eine_antwort(klient, postfach, sofort):
    from werkzeug.security import generate_password_hash
    _konto("ohne@beispiel.de")
    _konto("mit@beispiel.de", generate_password_hash(GUT))

    antworten = [_anmelden(klient, e) for e in
                 ("ohne@beispiel.de", "mit@beispiel.de", "niemand@beispiel.de")]
    assert {a.status_code for a in antworten} == {401}
    seiten = [a.get_data(as_text=True) for a in antworten]
    for seite in seiten:
        assert MELDUNG in seite
    assert len({_ohne_veraenderliches(s) for s in seiten}) == 1


def test_konto_ohne_passwort_bekommt_den_link(klient, postfach, sofort):
    _konto("ohne@beispiel.de")
    _anmelden(klient, "ohne@beispiel.de")
    assert [m["an"] for m in postfach] == ["ohne@beispiel.de"]
    assert "kein Passwort" in postfach[0]["text"]

    # Derselbe Link wie bei „Passwort vergessen“ – er legt das Passwort fest.
    pfad = link_aus(postfach, "/passwort-neu/")
    antwort = klient.post(pfad, data={"_token": token(klient, pfad),
                                      "passwort": GUT, "passwort2": GUT})
    assert antwort.status_code in (302, 303)
    klient.post("/abmelden", data={"_token": token(klient, "/konto")})
    assert _anmelden(klient, "ohne@beispiel.de", GUT).status_code in (302, 303)


def test_keine_mail_fuer_unbekannte_und_konten_mit_passwort(klient, postfach, sofort):
    from werkzeug.security import generate_password_hash
    _konto("mit@beispiel.de", generate_password_hash(GUT))
    _anmelden(klient, "mit@beispiel.de")
    _anmelden(klient, "niemand@beispiel.de")
    assert postfach == []


def test_keine_mail_fuer_gesperrte_konten(klient, postfach, sofort):
    _konto("zu@beispiel.de", gesperrt=True)
    assert _anmelden(klient, "zu@beispiel.de").status_code == 401
    assert postfach == []


def test_mail_ist_begrenzt(klient, postfach, sofort):
    import anmeldung
    _konto("ohne@beispiel.de")
    for _ in range(anmeldung.MAILS_PRO_STUNDE + 2):
        antwort = _anmelden(klient, "ohne@beispiel.de")
        assert antwort.status_code == 401
        assert MELDUNG in antwort.get_data(as_text=True)
    assert len(postfach) == anmeldung.MAILS_PRO_STUNDE


def test_mail_folgt_der_sprache_des_kontos(klient, postfach, sofort):
    import datenbank
    _konto("ohne@beispiel.de")
    with datenbank.sitzung() as s:
        s.query(datenbank.Konto).one().sprache = "en"
        s.commit()
    _anmelden(klient, "ohne@beispiel.de")
    assert postfach[0]["betreff"] == "Set a password for websecureaudit"


def test_versand_laeuft_im_hintergrund(db, postfach, monkeypatch):
    """Die Anfrage wartet nicht auf den SMTP-Server."""
    import anmeldung
    import post
    freigabe, fertig = threading.Event(), threading.Event()

    def _langsam(*_a, **_k):
        freigabe.wait(5)
        fertig.set()

    monkeypatch.setattr(post, "senden", _langsam)
    _konto("ohne@beispiel.de")
    with pytest.raises(anmeldung.AnmeldeFehler):
        anmeldung.anmelden("ohne@beispiel.de", "falsch", "https://portal.test")
    assert not fertig.is_set()          # anmelden ist schon zurueck
    freigabe.set()
    assert fertig.wait(5)               # und die Mail geht trotzdem raus


def test_ohne_portal_url_keine_mail(db, postfach):
    """Aufrufe ohne Adresse des Portals (Tests, Skripte) schicken nichts."""
    import anmeldung
    _konto("ohne@beispiel.de")
    with pytest.raises(anmeldung.AnmeldeFehler, match="stimmt nicht"):
        anmeldung.anmelden("ohne@beispiel.de", GUT)
    assert postfach == []


# --------------------------------------------------------------------------
# Sichtbar, mit Weg weiter
# --------------------------------------------------------------------------

def test_meldung_ist_ein_alarm_mit_knopf_darunter(klient, postfach, sofort):
    seite = _anmelden(klient, "niemand@beispiel.de").get_data(as_text=True)
    kasten = re.search(r'<div class="fehler schmal" role="alert"[^>]*>(.*?)</div>',
                       seite, re.S)
    assert kasten and MELDUNG in kasten.group(1)
    assert "autofocus" in kasten.group(0)
    danach = seite[kasten.end():]
    knopf = re.search(r'<form method="post" action="/passwort-vergessen">(.*?)</form>',
                      danach, re.S)
    assert knopf, "kein Knopf „Link senden“ unter der Meldung"
    assert danach.index(knopf.group(0)) < danach.index('action="/anmelden"')
    assert 'value="niemand@beispiel.de"' in knopf.group(1)
    assert "Link zum Neusetzen senden" in knopf.group(1)


def test_knopf_schickt_den_link(klient, postfach, sofort):
    from werkzeug.security import generate_password_hash
    _konto("mit@beispiel.de", generate_password_hash(GUT))
    _anmelden(klient, "mit@beispiel.de")
    antwort = klient.post("/passwort-vergessen", data={
        "_token": token(klient, "/anmelden"), "email": "mit@beispiel.de"})
    assert antwort.status_code == 200
    assert len(postfach) == 1 and "/passwort-neu/" in postfach[0]["text"]


def test_jeder_fehlversuch_aendert_die_seite(klient, postfach, sofort):
    erste = _anmelden(klient, "niemand@beispiel.de").get_data(as_text=True)
    assert "Fehlversuch" not in erste
    assert 'name="versuch" value="1"' in erste
    zweite = _anmelden(klient, "niemand@beispiel.de", versuch="1").get_data(as_text=True)
    assert "2. Fehlversuch" in zweite
    assert 'name="versuch" value="2"' in zweite
    # Unsinn im Feld fuehrt nicht zu einem Fehler.
    for unsinn in ("-7", "abc", "100000"):
        assert _anmelden(klient, "niemand@beispiel.de", versuch=unsinn).status_code == 401


def test_meldung_auf_englisch(klient, postfach, sofort):
    klient.get("/anmelden?sprache=en")
    seite = _anmelden(klient, "niemand@beispiel.de").get_data(as_text=True)
    assert ("Email address or password is incorrect. If your account does not "
            "have a password yet, we have just sent you a link to set one.") in seite
    assert "Send a reset link" in seite
    assert "stimmt nicht" not in seite


def test_unbestaetigt_zeigt_keinen_link_knopf(klient, postfach, sofort):
    registrieren(klient)
    antwort = _anmelden(klient, "kunde@beispiel.de", GUT)
    assert antwort.status_code == 403
    assert 'action="/passwort-vergessen"' not in antwort.get_data(as_text=True)


# --------------------------------------------------------------------------
# Nie per GET
# --------------------------------------------------------------------------

def test_alle_passwortformulare_senden_per_post():
    for datei in VORLAGEN.glob("*.html"):
        text = datei.read_text(encoding="utf-8")
        for form in re.findall(r"<form\b.*?</form>", text, re.S):
            if 'type="password"' in form:
                kopf = form[:form.index(">") + 1]
                assert 'method="post"' in kopf, f"{datei.name}: {kopf}"


@pytest.mark.parametrize("pfad", [
    "/anmelden?email=kunde%40beispiel.de&passwort=geheim",
    "/registrieren?passwort=a&passwort2=a",
    "/passwort-neu/abc?passwort=a",
    "/konto?alt=a&neu=b&neu2=b",
])
def test_passwort_in_der_adresse_wird_nicht_ausgewertet(klient, postfach, pfad):
    antwort = klient.get(pfad)
    assert antwort.status_code == 303
    assert "?" not in antwort.headers["Location"]
    assert "geheim" not in antwort.headers["Location"]


def test_get_auf_anmelden_meldet_nicht_an(klient, postfach):
    registrieren(klient)
    antwort = klient.get(f"/anmelden?email=kunde%40beispiel.de&passwort={GUT}")
    assert antwort.status_code == 303
    assert "wsa_sitzung" not in antwort.headers.get("Set-Cookie", "")


def test_protokoll_schwaerzt_passwoerter_in_der_adresse():
    from zugriffsprotokoll import schwaerzen
    zeile = 'GET /anmelden?email=a%40b.de&passwort=Geheim123&x=1 HTTP/1.1'
    assert schwaerzen(zeile) == 'GET /anmelden?email=a%40b.de&passwort=***&x=1 HTTP/1.1'
    assert "Kranich" not in schwaerzen("/konto?alt=Kranich&neu2=Kranich")
    assert schwaerzen("/berichte?neuste=1") == "/berichte?neuste=1"
