"""CSRF: an die Sitzung gebunden, Anfragen fremder Seiten abgewiesen.

Sicherheitsprüfung 17.10.2026, Befund 6: Das Token des Portals war ein
HMAC nur über die Zeit – jedes selbst abgeholte Token galt zwei Stunden
lang für jedes Konto.
"""
from __future__ import annotations

import json
import re

import pytest

from conftest import bestaetigen_formular
from test_portal_routen import GUT, klient, link_aus, registrieren  # noqa: F401


def _feld(klient, pfad):
    seite = klient.get(pfad).get_data(as_text=True)
    return re.search(r'name="_token" value="([^"]+)"', seite).group(1)


def _angemeldet(klient, postfach):
    registrieren(klient)
    bestaetigen_formular(klient, link_aus(postfach, "/bestaetigen/"), GUT)


def test_token_einer_anderen_sitzung_gilt_nicht(klient, postfach):
    import portal
    _angemeldet(klient, postfach)
    eigenes = _feld(klient, "/konto")
    # Der Angreifer holt sich sein Token ohne Sitzung (oder mit seiner)
    fremd = portal.app.test_client()
    fremdes = _feld(fremd, "/anmelden")
    assert fremdes != eigenes
    antwort = klient.post("/abmelden", data={"_token": fremdes})
    assert antwort.status_code == 400
    assert klient.post("/abmelden", data={"_token": eigenes}).status_code in (302, 303)


def test_token_ohne_sitzung_gilt_nicht_mit_sitzung(klient, postfach):
    vorher = _feld(klient, "/anmelden")
    _angemeldet(klient, postfach)
    assert klient.post("/abmelden", data={"_token": vorher}).status_code == 400


@pytest.mark.parametrize("kopf", [{"Sec-Fetch-Site": "cross-site"},
                                  {"Origin": "https://boese.example"},
                                  {"Origin": "null"}])
def test_fremde_herkunft_wird_abgewiesen(klient, postfach, kopf):
    _angemeldet(klient, postfach)
    feld = _feld(klient, "/konto")
    antwort = klient.post("/abmelden", data={"_token": feld}, headers=kopf)
    assert antwort.status_code == 403


def test_eigene_herkunft_geht(klient, postfach):
    import portal
    _angemeldet(klient, postfach)
    feld = _feld(klient, "/konto")
    antwort = klient.post("/abmelden", data={"_token": feld}, headers={
        "Origin": portal.PORTAL_URL, "Sec-Fetch-Site": "same-origin"})
    assert antwort.status_code in (302, 303)


# ------------------------------------------------------------- Verkaufsseite
def test_startseite_weist_fremde_herkunft_ab():
    import app as anwendung
    client = anwendung.create_app().test_client()
    for kopf in ({"Sec-Fetch-Site": "cross-site"},
                 {"Origin": "https://boese.example"}):
        antwort = client.post("/", {
            anwendung.CSRF_FIELD: anwendung._csrf_token(),
            "domain": "beispiel.de", "email": "a@beispiel.de", "consent": "ja",
            anwendung.KOPFZEILEN_FELD: json.dumps(kopf)})
        assert "abgelaufen" in antwort.text or "expired" in antwort.text
    assert not anwendung._von_fremder_seite({anwendung.KOPFZEILEN_FELD: json.dumps(
        {"Origin": "https://websecureaudit.de", "Sec-Fetch-Site": "same-origin"})})
