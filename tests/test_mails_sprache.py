"""Die Sprache der E-Mails.

Die Regel: Was zu einem bestehenden Konto gehört, folgt `konto.sprache` –
die Mail geht in ein Postfach, dessen Besitzer die Einstellung getroffen
hat, und sie entsteht oft, wenn niemand mehr am Bildschirm sitzt. Nur die
Bestätigungsmail kann das nicht, denn beim Registrieren gibt es das Konto
noch nicht. Sie nimmt die Sprache der Seite – und die wird gleich die des
neuen Kontos.
"""
from __future__ import annotations

import re

import pytest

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
    return re.search(r'name="_token" value="([^"]+)"', seite).group(1)


def _registrieren(klient, pfad="/registrieren", email="kunde@beispiel.de"):
    return klient.post(pfad, data={
        "_token": _token(klient, pfad), "benutzername": "Lena", "email": email,
        "domain": "beispiel.de", "passwort": GUT, "passwort2": GUT,
        "einverstanden": "ja"})


# ---------------------------------------------------------------------------
# Vollständigkeit
# ---------------------------------------------------------------------------

def test_jeder_mailtext_hat_beide_sprachen():
    import mailtexte
    fehlend = [k for k, v in mailtexte.TEXTE.items()
               if not v.get("de") or not v.get("en")]
    assert fehlend == [], f"ohne Übersetzung: {fehlend}"


# ---------------------------------------------------------------------------
# Registrierung: die Seite entscheidet, und prägt das Konto
# ---------------------------------------------------------------------------

def test_registrierung_auf_deutsch_schickt_deutsch(klient, postfach):
    _registrieren(klient)
    assert postfach[-1]["betreff"] == (
        "Bitte bestätige deine Anmeldung bei websecureaudit")
    assert "Hallo Lena," in postfach[-1]["text"]


def test_registrierung_auf_englisch_schickt_englisch(klient, postfach):
    _registrieren(klient, "/registrieren?sprache=en")
    assert postfach[-1]["betreff"] == (
        "Please confirm your registration at websecureaudit")
    text = postfach[-1]["text"]
    assert "Hello Lena," in text
    assert "Your account for beispiel.de has been created." in text
    assert "Hallo" not in text and "Konto" not in text


def test_die_sprache_der_seite_wird_die_des_kontos(klient, postfach, db):
    """Damit spätere Mails aus dem Cronjob dieselbe Sprache treffen."""
    _registrieren(klient, "/registrieren?sprache=en")
    with db.sitzung() as s:
        assert s.query(db.Konto).one().sprache == "en"


def test_deutsche_registrierung_laesst_das_konto_deutsch(klient, postfach, db):
    _registrieren(klient)
    with db.sitzung() as s:
        assert s.query(db.Konto).one().sprache == "de"


# ---------------------------------------------------------------------------
# Bestehendes Konto: seine Sprache gilt, nicht die Seite
# ---------------------------------------------------------------------------

def _bestaetigen(klient, postfach):
    token = None
    for mail in postfach:
        treffer = re.search(r"/bestaetigen/([A-Za-z0-9_-]+)", mail["html"])
        if treffer:
            token = treffer.group(1)
    klient.post(f"/bestaetigen/{token}", data={
        "_token": _token(klient, f"/bestaetigen/{token}"), "passwort": GUT})


def test_passwortmail_folgt_dem_konto_nicht_der_seite(klient, postfach, db):
    _registrieren(klient, "/registrieren?sprache=en")
    _bestaetigen(klient, postfach)
    postfach.clear()

    # Die Seite steht auf Deutsch, das Konto auf Englisch.
    klient.post("/passwort-vergessen", data={
        "_token": _token(klient, "/passwort-vergessen"),
        "email": "kunde@beispiel.de"})
    assert postfach[-1]["betreff"] == "New password for websecureaudit"
    assert "Passwort" not in postfach[-1]["text"]


def test_hinweis_auf_bestehendes_konto_folgt_dem_konto(klient, postfach):
    _registrieren(klient, "/registrieren?sprache=en")
    _bestaetigen(klient, postfach)
    postfach.clear()

    # Nach dem Bestätigen ist der Klient angemeldet; /registrieren zeigt
    # dann kein Formular mehr. Erst abmelden.
    klient.post("/abmelden", data={"_token": _token(klient, "/")})

    # Zweite Registrierung mit derselben Adresse, diesmal auf der deutschen
    # Seite. Der Hinweis geht ins Postfach des Kontos – also auf Englisch.
    _registrieren(klient)
    assert postfach[-1]["betreff"] == (
        "You already have an account at websecureaudit")


def test_zweite_bestaetigung_folgt_dem_konto(klient, postfach):
    _registrieren(klient, "/registrieren?sprache=en")
    postfach.clear()
    klient.post("/bestaetigung", data={
        "_token": _token(klient, "/anmelden"), "email": "kunde@beispiel.de"})
    assert postfach
    assert postfach[-1]["betreff"] == (
        "Please confirm your registration at websecureaudit")


# ---------------------------------------------------------------------------
# Die Fehlschlagmail der Verkaufsseite
# ---------------------------------------------------------------------------

def test_fehlschlagmail_in_beiden_sprachen(monkeypatch):
    import app as anwendung
    gesendet = []
    monkeypatch.setattr(anwendung, "_send_mail",
                        lambda *a, **k: gesendet.append(a))

    anwendung._send_failure_mail("wer@beispiel.de", "beispiel.de", "Timeout")
    assert gesendet[-1][1] == "WebSecureAudit – Prüfung für beispiel.de nicht möglich"
    assert "konnte nicht abgeschlossen werden" in gesendet[-1][2]

    anwendung._send_failure_mail("wer@beispiel.de", "beispiel.de", "Timeout", "en")
    assert gesendet[-1][1] == "WebSecureAudit – scan of beispiel.de not possible"
    assert "could not be completed" in gesendet[-1][2]
    assert "Prüfung" not in gesendet[-1][2]


def test_die_warteschlange_traegt_die_sprache(monkeypatch):
    """Der Worker läuft im eigenen Thread – von der Anfrage ist dort nichts."""
    import app as anwendung
    eingereiht = []
    monkeypatch.setattr(anwendung._audit_queue, "put_nowait",
                        lambda wert: eingereiht.append(wert))
    monkeypatch.setattr(anwendung, "_smtp_configured", lambda: True)
    monkeypatch.setattr(anwendung, "_assert_scannable", lambda d: None)
    monkeypatch.setattr(anwendung, "_ensure_worker", lambda: None)
    import datenbank
    monkeypatch.setattr(datenbank, "ist_konfiguriert", lambda: False)

    anwendung._queue_audit("beispiel.de", "wer@beispiel.de", "", "en")
    # Viertes Feld: die Optionen aus dem Formular (ohne Angabe: Standard)
    assert eingereiht == [("beispiel.de", "wer@beispiel.de", "en", None)]


def test_berichtsbetreff_bleibt_deutsch():
    """Der Rumpf kommt aus dem Werkzeug und ist deutsch – der Betreff auch."""
    import app as anwendung
    betreff = anwendung._subject(
        "beispiel.de", {"counts": {"blocker": 0, "high": 3}, "overall": 71},
        "REVIEW")
    assert betreff.startswith("Website-Audit beispiel.de")
