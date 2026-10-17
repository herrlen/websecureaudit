"""Jedes Cookie des Portals trägt Secure, HttpOnly und SameSite=Lax.

Hinter dem TLS-Proxy von mittwald spricht gunicorn selbst nur HTTP. Ob
`request.is_secure` dort stimmt, hängt am Hoster – deshalb wird das
Secure-Merkmal aus `PORTAL_URL` abgeleitet. Die Tests stellen genau diese
Lage nach: Die Anfrage kommt als `http` beim Portal an, der Proxy schreibt
`X-Forwarded-Proto: https` dazu. Jede Set-Cookie-Zeile muss trotzdem
Secure tragen – auch die Löschanweisung beim Abmelden.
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
    monkeypatch.setattr(portal, "COOKIE_SICHER", True, raising=False)
    with portal.app.test_client() as c:
        # So sieht gunicorn die Anfrage hinter dem Proxy.
        c.environ_base["wsgi.url_scheme"] = "http"
        c.environ_base["HTTP_HOST"] = "app.websecureaudit.de"
        c.environ_base["HTTP_X_FORWARDED_PROTO"] = "https"
        yield c


def _token(klient, pfad):
    seite = klient.get(pfad).get_data(as_text=True)
    treffer = re.search(r'name="_token" value="([^"]+)"', seite)
    assert treffer, f"kein CSRF-Feld auf {pfad}"
    return treffer.group(1)


def _set_cookies(antwort) -> list[str]:
    return antwort.headers.getlist("Set-Cookie")


def _alle_sicher(zeilen: list[str]) -> None:
    assert zeilen, "keine Set-Cookie-Zeile – der Test prüft dann nichts"
    for zeile in zeilen:
        merkmale = [teil.strip().lower() for teil in zeile.split(";")]
        assert "secure" in merkmale, zeile
        assert "httponly" in merkmale, zeile
        assert "samesite=lax" in merkmale, zeile


def _registrieren_und_bestaetigen(klient, postfach, email="kunde@beispiel.de"):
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
    return klient.post(f"/bestaetigen/{link}", data={
        "_token": _token(klient, f"/bestaetigen/{link}"), "passwort": GUT})


def test_sprachcookie_ist_secure_hinter_dem_proxy(klient):
    antwort = klient.get("/anmelden?sprache=en")
    zeilen = _set_cookies(antwort)
    assert any(z.startswith("wsa_sprache=en") for z in zeilen)
    _alle_sicher(zeilen)


def test_sitzungscookie_ist_secure_nach_bestaetigung(klient, postfach):
    antwort = _registrieren_und_bestaetigen(klient, postfach)
    zeilen = _set_cookies(antwort)
    assert any(z.startswith("wsa_sitzung=") for z in zeilen)
    _alle_sicher(zeilen)


def test_sitzungscookie_ist_secure_nach_anmeldung(klient, postfach):
    _registrieren_und_bestaetigen(klient, postfach)
    klient.post("/abmelden", data={"_token": _token(klient, "/konto")})
    antwort = klient.post("/anmelden", data={
        "_token": _token(klient, "/anmelden"),
        "email": "kunde@beispiel.de", "passwort": GUT})
    zeilen = _set_cookies(antwort)
    assert any(z.startswith("wsa_sitzung=") and not z.startswith("wsa_sitzung=;")
               for z in zeilen), zeilen
    _alle_sicher(zeilen)


def test_sprachwahl_im_konto_setzt_secure_cookie(klient, postfach):
    _registrieren_und_bestaetigen(klient, postfach)
    antwort = klient.post("/konto/sprache", data={
        "_token": _token(klient, "/konto"), "sprache": "en", "weiter": "/konto"})
    zeilen = _set_cookies(antwort)
    assert any(z.startswith("wsa_sprache=en") for z in zeilen)
    _alle_sicher(zeilen)


def test_abmelden_loescht_mit_secure(klient, postfach):
    _registrieren_und_bestaetigen(klient, postfach)
    antwort = klient.post("/abmelden", data={"_token": _token(klient, "/konto")})
    zeilen = _set_cookies(antwort)
    assert any(z.startswith("wsa_sitzung=;") for z in zeilen), zeilen
    _alle_sicher(zeilen)


def test_konto_loeschen_loescht_cookie_mit_secure(klient, postfach):
    _registrieren_und_bestaetigen(klient, postfach)
    antwort = klient.post("/konto/loeschen", data={
        "_token": _token(klient, "/konto"), "bestaetigt": "ja"})
    zeilen = _set_cookies(antwort)
    assert any(z.startswith("wsa_sitzung=;") for z in zeilen), zeilen
    _alle_sicher(zeilen)


def test_csrf_braucht_kein_cookie(klient):
    """Das CSRF-Token steht im Formular, nicht in einem Cookie."""
    antwort = klient.get("/anmelden")
    assert _set_cookies(antwort) == []


def test_https_in_portal_url_schaltet_secure_ein(monkeypatch):
    import portal
    assert portal.PORTAL_URL.startswith("https://")
    assert portal.COOKIE_SICHER is True
    assert portal.app.config["SESSION_COOKIE_SECURE"] is True


def test_lokal_ohne_tls_bleibt_die_anmeldung_moeglich(klient, postfach,
                                                      monkeypatch):
    """`PORTAL_URL=http://localhost:…` – dann kein Secure, sonst schickte
    der Browser das Cookie über http nicht zurück."""
    import portal
    monkeypatch.setattr(portal, "COOKIE_SICHER", False)
    klient.environ_base.pop("HTTP_X_FORWARDED_PROTO", None)
    antwort = klient.get("/anmelden?sprache=en")
    zeile = next(z for z in _set_cookies(antwort) if z.startswith("wsa_sprache="))
    merkmale = [teil.strip().lower() for teil in zeile.split(";")]
    assert "secure" not in merkmale
    assert "httponly" in merkmale and "samesite=lax" in merkmale


@pytest.mark.parametrize("wert, stufen", [
    ("", 0), ("0", 0), ("1", 1), ("2", 2), ("-1", 0), ("ja", 0)])
def test_proxy_stufen_aus_der_umgebung(monkeypatch, wert, stufen):
    import portal
    monkeypatch.setenv("PORTAL_PROXY_STUFEN", wert)
    assert portal._proxy_stufen() == stufen


def test_proxyfix_macht_die_anfrage_https():
    """Mit `PORTAL_PROXY_STUFEN=1` sieht die Anwendung die öffentliche
    Adresse – geprüft an einer eigenen kleinen Flask-App, damit das Portal
    für die übrigen Tests unverändert bleibt."""
    from flask import Flask, request
    from werkzeug.middleware.proxy_fix import ProxyFix

    mini = Flask("mini")

    @mini.route("/")
    def _wurzel():
        return f"{request.scheme} {request.host} {request.is_secure}"

    mini.wsgi_app = ProxyFix(mini.wsgi_app, x_for=0, x_proto=1, x_host=1)
    with mini.test_client() as c:
        antwort = c.get("/", base_url="http://intern:8000",
                        headers={"X-Forwarded-Proto": "https",
                                 "X-Forwarded-Host": "app.websecureaudit.de"})
    assert antwort.get_data(as_text=True) == "https app.websecureaudit.de True"

