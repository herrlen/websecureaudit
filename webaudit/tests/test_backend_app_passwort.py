"""WordPress über Anwendungspasswort: Anmeldung und REST-Prüfungen."""
from __future__ import annotations

import json

import pytest

from webaudit.auth import login
from webaudit.checks import backend
from webaudit.config import AuthConfig, Config
from webaudit.models import Page, Severity


class _Client:
    """Antwortet nach Tabelle: {pfadfragment: (status, rumpf)}."""

    def __init__(self, tabelle):
        self.tabelle = tabelle
        self.zugaenge = []
        self.gefragt: list[str] = []

    def zugang_setzen(self, zugang):
        self.zugaenge.append(zugang)

    def zugang_entfernen(self, art):
        self.zugaenge = [z for z in self.zugaenge if z.art != art]

    @property
    def basic(self):
        return next((z.basic for z in self.zugaenge if z.basic), None)

    def get(self, url, **kw):
        self.gefragt.append(url)
        for fragment, (status, rumpf) in self.tabelle.items():
            if fragment in url:
                return Page(url=url, status=status, headers={},
                            html=json.dumps(rumpf) if rumpf is not None else "",
                            elapsed_ms=5, bytes=0, final_url=url)
        return Page(url=url, status=404, headers={}, html="", elapsed_ms=5,
                    bytes=0, final_url=url)


class _Intel:
    def __init__(self, plugins=None, themes=None):
        self.plugins = plugins or {}
        self.themes = themes or {}

    def latest_wp_plugin(self, slug):
        return {"version": self.plugins[slug]} if slug in self.plugins else None

    def latest_wp_theme(self, slug):
        return self.themes.get(slug)


class _Stack:
    platform = "wordpress"


class _Ctx:
    def __init__(self, client, intel=None, state=None):
        self.base = "https://beispiel.de/"
        self.client = client
        self.intel = intel or _Intel()
        self.stack = _Stack()
        self.extra = {"auth_state": state} if state else {}


def konfig(**kw):
    cfg = Config()
    cfg.auth = AuthConfig(**kw)
    return cfg


def ids(befunde):
    return {b.id for b in befunde}


def nach_id(befunde, kennung):
    treffer = [b for b in befunde if b.id == kennung]
    assert treffer, f"{kennung} nicht unter {sorted(ids(befunde))}"
    return treffer[0]


# ------------------------------------------------------------------ Anmeldung
def test_anmeldung_gelingt():
    client = _Client({"users/me": (200, {"name": "Lena",
                                         "roles": ["administrator"]})})
    zustand = login(client, "https://beispiel.de", konfig(
        mode="wordpress_app", username="lena", app_password="abcd" * 6))
    assert zustand.ok
    assert zustand.user_display == "Lena"
    assert client.basic == ("lena", "abcd" * 6)
    # nur an den Origin des Ziels gebunden
    assert client.zugaenge[0].origin == "https://beispiel.de:443"


def test_leerzeichen_gehoeren_nicht_zum_passwort():
    """WordPress zeigt sechs Vierergruppen – die Leerzeichen sind Anzeige."""
    client = _Client({"users/me": (200, {"name": "L", "roles": ["administrator"]})})
    login(client, "https://beispiel.de", konfig(
        mode="wordpress_app", username="lena",
        app_password="aaaa bbbb cccc dddd eeee ffff"))
    assert client.basic == ("lena", "aaaabbbbccccddddeeeeffff")


def test_abgelehntes_passwort():
    client = _Client({"users/me": (401, None)})
    zustand = login(client, "https://beispiel.de", konfig(
        mode="wordpress_app", username="lena", app_password="x" * 24))
    assert not zustand.ok
    assert "abgelehnt" in zustand.detail
    assert client.basic is None      # nichts Kaputtes zurueckgelassen


def test_gesperrte_rest_schnittstelle():
    client = _Client({})           # alles 404
    zustand = login(client, "https://beispiel.de", konfig(
        mode="wordpress_app", username="lena", app_password="x" * 24))
    assert not zustand.ok
    assert "wp-json" in zustand.detail


def test_ohne_administratorrolle_trotzdem_angemeldet():
    client = _Client({"users/me": (200, {"name": "Redakteurin",
                                         "roles": ["editor"]})})
    zustand = login(client, "https://beispiel.de", konfig(
        mode="wordpress_app", username="red", app_password="x" * 24))
    assert zustand.ok
    assert "Ohne Administratorrolle" in zustand.detail


def test_fehlende_angaben():
    zustand = login(_Client({}), "https://beispiel.de",
                    konfig(mode="wordpress_app", username="lena"))
    assert not zustand.ok


def test_modus_wird_aus_der_umgebung_erkannt(monkeypatch):
    monkeypatch.setenv("WEBAUDIT_USER", "lena")
    monkeypatch.setenv("WEBAUDIT_APP_PASS", "x" * 24)
    assert AuthConfig.from_env().mode == "wordpress_app"


# ------------------------------------------------------------------ Plugins
def test_veraltete_plugins_werden_erkannt():
    client = _Client({"wp/v2/plugins": (200, [
        {"name": "Kontakt", "plugin": "kontakt/kontakt", "version": "1.0",
         "status": "active"},
        {"name": "Aktuell", "plugin": "aktuell/aktuell", "version": "3.2",
         "status": "active"},
    ])})
    ctx = _Ctx(client, _Intel(plugins={"kontakt": "2.5", "aktuell": "3.2"}))
    befunde = backend._wp_rest_plugins(ctx)
    befund = nach_id(befunde, "backend.wp.rest.plugins_veraltet")
    assert befund.severity is Severity.HIGH
    assert "Kontakt: 1.0 → 2.5" in befund.evidence
    assert not any("Aktuell" in e for e in befund.evidence)


def test_inaktive_plugins_sind_ein_eigener_befund():
    client = _Client({"wp/v2/plugins": (200, [
        {"name": "Alt", "plugin": "alt/alt", "version": "1.0",
         "status": "inactive"},
    ])})
    befund = nach_id(backend._wp_rest_plugins(_Ctx(client)),
                     "backend.wp.rest.plugins_inaktiv")
    assert befund.severity is Severity.MEDIUM
    assert "Alt 1.0" in befund.evidence


def test_bestand_wird_immer_gemeldet():
    client = _Client({"wp/v2/plugins": (200, [
        {"name": "Eins", "plugin": "eins/eins", "version": "1.0",
         "status": "active"}])})
    befund = nach_id(backend._wp_rest_plugins(_Ctx(client)),
                     "backend.wp.rest.bestand")
    assert "1 Plugin installiert" in befund.title


def test_verwehrter_endpunkt_wird_benannt():
    """Schweigen sähe aus, als gäbe es keine Plugins."""
    befund = nach_id(backend._wp_rest_plugins(_Ctx(_Client({}))),
                     "backend.wp.rest.plugins_verwehrt")
    assert befund.severity is Severity.INFO
    assert befund.automated is False


# ------------------------------------------------------------------ Benutzer
def test_zu_viele_administratoren():
    nutzer = [{"name": f"A{i}", "slug": f"a{i}", "roles": ["administrator"]}
              for i in range(5)]
    client = _Client({"wp/v2/users": (200, nutzer)})
    befund = nach_id(backend._wp_rest_users(_Ctx(client)),
                     "backend.wp.rest.viele_admins")
    assert "5 Benutzer" in befund.title


def test_drei_administratoren_sind_in_ordnung():
    nutzer = [{"name": f"A{i}", "slug": f"a{i}", "roles": ["administrator"]}
              for i in range(3)]
    client = _Client({"wp/v2/users": (200, nutzer)})
    assert "backend.wp.rest.viele_admins" not in ids(
        backend._wp_rest_users(_Ctx(client)))


def test_konto_namens_admin():
    client = _Client({"wp/v2/users": (200, [
        {"name": "Admin", "slug": "admin", "roles": ["administrator"]}])})
    assert nach_id(backend._wp_rest_users(_Ctx(client)),
                   "backend.wp.rest.standardname").severity is Severity.MEDIUM


# ------------------------------------------------------------------ Themes
def test_veraltetes_theme():
    client = _Client({"wp/v2/themes": (200, [
        {"name": {"rendered": "Zwanzig"}, "stylesheet": "zwanzig",
         "version": "1.2"}])})
    ctx = _Ctx(client, _Intel(themes={"zwanzig": "2.0"}))
    befund = nach_id(backend._wp_rest_themes(ctx),
                     "backend.wp.rest.themes_veraltet")
    assert "Zwanzig: 1.2 → 2.0" in befund.evidence


# ------------------------------------------------------------------ Verteiler
class _Zustand:
    def __init__(self, mode, ok=True):
        self.mode, self.ok = mode, ok


def test_run_nimmt_bei_app_passwort_die_rest_pruefungen():
    client = _Client({"wp/v2/plugins": (200, [])})
    befunde = backend.run(_Ctx(client, state=_Zustand("wordpress_app")))
    assert "backend.wp.rest.bestand" in ids(befunde)


def test_run_schweigt_ohne_zugang():
    assert backend.run(_Ctx(_Client({}), state=_Zustand("none", ok=False))) == []
