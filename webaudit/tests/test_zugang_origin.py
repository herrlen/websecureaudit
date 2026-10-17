"""Zugangsdaten gehen nur an den Origin des Ziels.

Regression zur Sicherheitsprüfung vom 17.10.2026: Anwendungspasswort,
Shopify-Token, Cookie und eigene Header hingen an der requests-Session und
gingen damit an jeden externen Link, jedes Fremd-Asset und PageSpeed.
"""
from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from webaudit.auth import login
from webaudit.config import AuthConfig, Config
from webaudit.http import Client, Zugang


class _Aufzeichner(BaseHTTPRequestHandler):
    """Merkt sich die Kopfzeilen jedes Requests; /weiter leitet um."""

    def do_GET(self):
        self.server.gesehen.append((self.path, dict(self.headers.items())))
        if self.path.startswith("/weiter"):
            ziel = self.path.split("?ziel=", 1)[1]
            self.send_response(302)
            self.send_header("Location", ziel)
            self.end_headers()
            return
        rumpf = b'{"name": "Lena", "roles": ["administrator"]}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(rumpf)))
        self.end_headers()
        self.wfile.write(rumpf)

    def do_POST(self):
        laenge = int(self.headers.get("Content-Length") or 0)
        rumpf = self.rfile.read(laenge)
        self.server.gesehen.append((self.path, dict(self.headers.items()),
                                    rumpf))
        if self.path.startswith("/weiter"):
            ziel = self.path.split("?ziel=", 1)[1]
            self.send_response(307)
            self.send_header("Location", ziel)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        return


@pytest.fixture
def server():
    laufende = []

    def starten():
        srv = ThreadingHTTPServer(("127.0.0.1", 0), _Aufzeichner)
        srv.gesehen = []
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        laufende.append(srv)
        return srv, f"http://127.0.0.1:{srv.server_port}"

    yield starten
    for srv in laufende:
        srv.shutdown()
        srv.server_close()


ZUGANGS_KOPF = {"authorization", "cookie", "x-shopify-access-token",
                "x-geheim"}


def _kopf(eintrag) -> set[str]:
    return {k.lower() for k in eintrag[1]}


def _client(ziel: str, **auth) -> Client:
    cfg = Config(delay=0, nur_oeffentliche_ziele=False)
    cfg.target = ziel + "/"
    cfg.auth = AuthConfig(**auth)
    return Client(cfg)


def test_cookie_und_header_nur_an_das_ziel(server):
    ziel, ziel_url = server()
    fremd, fremd_url = server()
    client = _client(ziel_url, mode="cookie", cookie="sitzung=geheim",
                     headers={"X-Geheim": "1"})
    client.get(ziel_url + "/seite")
    client.get(fremd_url + "/extern")
    assert {"cookie", "x-geheim"} <= _kopf(ziel.gesehen[0])
    assert not (_kopf(fremd.gesehen[0]) & ZUGANGS_KOPF)


def test_anwendungspasswort_bleibt_beim_ziel(server):
    ziel, ziel_url = server()
    fremd, fremd_url = server()
    client = _client(ziel_url, mode="wordpress_app", username="lena",
                     app_password="abcd " * 6)
    zustand = login(client, ziel_url, client.config)
    assert zustand.ok
    assert "authorization" in _kopf(ziel.gesehen[-1])
    # Danach: externer Link, Fremd-Asset, PageSpeed – alles ohne Zugang
    client.get(fremd_url + "/link")
    client.head(fremd_url + "/bild.png")
    client.get(ziel_url + "/wieder")
    assert all(not (_kopf(e) & ZUGANGS_KOPF) for e in fremd.gesehen)
    assert "authorization" in _kopf(ziel.gesehen[-1])


def test_weiterleitung_zu_fremdem_host_ohne_zugang(server):
    ziel, ziel_url = server()
    fremd, fremd_url = server()
    client = _client(ziel_url, mode="wordpress_app", username="lena",
                     app_password="x" * 24, cookie="sitzung=geheim")
    login(client, ziel_url, client.config)
    seite = client.get(f"{ziel_url}/weiter?ziel={fremd_url}/angekommen",
                       use_cache=False)
    assert seite.status == 200
    assert seite.final_url == f"{fremd_url}/angekommen"
    assert seite.redirects == [f"{ziel_url}/weiter?ziel={fremd_url}/angekommen"]
    assert fremd.gesehen and not (_kopf(fremd.gesehen[-1]) & ZUGANGS_KOPF)


def test_formularrumpf_geht_bei_307_nicht_an_fremden_host(server):
    ziel, ziel_url = server()
    fremd, fremd_url = server()
    client = _client(ziel_url)
    client.post(f"{ziel_url}/weiter?ziel={fremd_url}/abgreifen",
                data={"log": "lena", "pwd": "geheim"})
    # Am fremden Host kommt höchstens ein GET ohne Rumpf an
    for eintrag in fremd.gesehen:
        assert len(eintrag) == 2 or b"geheim" not in eintrag[2]


def test_weiterleitungen_sind_begrenzt(server):
    ziel, ziel_url = server()
    url = ziel_url + "/ende"
    for _ in range(7):
        url = f"{ziel_url}/weiter?ziel={url}"
    seite = _client(ziel_url).get(url)
    assert seite.status == 0 and seite.error


def test_shopify_token_nur_an_myshopify_admin():
    client = _client("https://kundenshop.de")
    client.zugang_setzen(Zugang(origin="https://laden.myshopify.com",
                                pfad="/admin/", art="shopify",
                                headers={"X-Shopify-Access-Token": "t"}))
    assert client._zugang_fuer(
        "https://laden.myshopify.com/admin/api/2024-10/shop.json")[0]
    for url in ("https://laden.myshopify.com/",
                "http://laden.myshopify.com/admin/api/x",
                "https://kundenshop.de/admin/api/x",
                "https://laden.myshopify.com.boese.de/admin/",
                "https://fonts.googleapis.com/admin/"):
        assert not client._zugang_fuer(url)[0], url


def test_shopify_shop_muss_myshopify_sein():
    client = _client("https://kundenshop.de")
    zustand = login(client, "https://kundenshop.de", Config(auth=AuthConfig(
        mode="shopify", shopify_shop="boese.example", shopify_token="t")))
    assert not zustand.ok
    assert not client.zugaenge


def test_zugang_folgt_nicht_anderem_port_oder_schema():
    client = _client("https://beispiel.de", cookie="a=b")
    assert client._zugang_fuer("https://beispiel.de/x")[0]
    assert client._zugang_fuer("https://BEISPIEL.de:443/x")[0]
    for url in ("http://beispiel.de/x", "https://beispiel.de:8443/x",
                "https://www.beispiel.de/x", "https://sub.beispiel.de/x"):
        assert not client._zugang_fuer(url)[0], url


def test_frische_sitzung_ohne_zugang():
    cfg = Config(delay=0)
    cfg.target = "https://beispiel.de/"
    cfg.auth = AuthConfig(cookie="a=b", headers={"X-Geheim": "1"})
    assert not Client(cfg, mit_zugang=False)._zugang_fuer("https://beispiel.de/")[0]
