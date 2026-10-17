"""SSRF: Adressprüfung, gepinnte Verbindung, Weiterleitungen, TLS-Prüfung.

Regression zur Sicherheitsprüfung vom 17.10.2026: Der Client prüfte nur
die Ziel-URL nach der Weiterleitung, löste den Namen doppelt auf (DNS-
Rebinding), ließ jeden Port zu, und die TLS-Prüfung verband ungeprüft.
"""
from __future__ import annotations

import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from webaudit import http as wh
from webaudit.checks import tls
from webaudit.config import Config
from webaudit.http import Client, ZielNichtErlaubt, adresse_erlaubt, pruefe_ziel


GESPERRT = [
    "127.0.0.1", "10.1.2.3", "172.16.0.1", "192.168.1.1", "169.254.169.254",
    "100.64.0.1", "0.0.0.0", "224.0.0.1", "240.0.0.1", "255.255.255.255",
    "192.0.0.8", "198.18.0.1",
    "::1", "::", "fe80::1", "fc00::1", "ff02::1",
    "::ffff:127.0.0.1", "::ffff:169.254.169.254", "::127.0.0.1",
    "64:ff9b::a9fe:a9fe",          # NAT64 auf 169.254.169.254
    "64:ff9b::0a00:0001",          # NAT64 auf 10.0.0.1
    "2002:7f00:0001::1",           # 6to4 auf 127.0.0.1
    "2002:0a00:0001::1",           # 6to4 auf 10.0.0.1
]
OFFEN = ["93.184.216.34", "1.1.1.1", "2606:4700:4700::1111",
         "::ffff:93.184.216.34", "64:ff9b::5db8:d822"]


@pytest.mark.parametrize("ip", GESPERRT)
def test_gesperrte_adressen(ip):
    assert not adresse_erlaubt(ip)


@pytest.mark.parametrize("ip", OFFEN)
def test_oeffentliche_adressen(ip):
    assert adresse_erlaubt(ip)


def _dns(monkeypatch, tabelle, zaehler=None):
    """getaddrinfo nach Tabelle {host: [ip, ...]} oder Funktion."""
    import ipaddress

    def falsch(host, port, *a, **kw):
        try:                       # IP-Literale (urllib3 verbindet so)
            ipaddress.ip_address(host)
            return [(socket.AF_INET6 if ":" in host else socket.AF_INET,
                     socket.SOCK_STREAM, 6, "", (host, port))]
        except ValueError:
            pass
        if zaehler is not None:
            zaehler.append(host)
        werte = tabelle(host) if callable(tabelle) else tabelle.get(host)
        if werte is None:
            raise socket.gaierror("unbekannt")
        return [(socket.AF_INET6 if ":" in ip else socket.AF_INET,
                 socket.SOCK_STREAM, 6, "", (ip, port)) for ip in werte]
    monkeypatch.setattr(wh.socket, "getaddrinfo", falsch)


def test_eine_private_adresse_sperrt_das_ziel(monkeypatch):
    _dns(monkeypatch, {"gemischt.test": ["93.184.216.34", "10.0.0.1"]})
    with pytest.raises(ZielNichtErlaubt):
        pruefe_ziel("https://gemischt.test/")


@pytest.mark.parametrize("url", [
    "https://ziel.test:8443/", "http://ziel.test:22/", "https://ziel.test:6379/",
    "ftp://ziel.test/", "file:///etc/passwd", "gopher://ziel.test/",
    "https://ziel.test:99999/"])
def test_nur_web_schemata_und_standardports(monkeypatch, url):
    _dns(monkeypatch, {"ziel.test": ["93.184.216.34"]})
    with pytest.raises(ZielNichtErlaubt):
        pruefe_ziel(url)


def test_standardports_erlaubt(monkeypatch):
    _dns(monkeypatch, {"ziel.test": ["93.184.216.34"]})
    assert pruefe_ziel("https://ziel.test/") == ["93.184.216.34"]
    assert pruefe_ziel("http://ziel.test:80/")


# ------------------------------------------------------------ echte Requests
class _Seite(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.gesehen.append((self.path, self.headers.get("Host")))
        if self.path.startswith("/weiter"):
            self.send_response(302)
            self.send_header("Location", self.path.split("?ziel=", 1)[1])
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        return


@pytest.fixture
def lokal(monkeypatch):
    """Lokaler Server; 127.0.0.2 gilt im Test als "öffentlich"."""
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Seite)
    srv.gesehen = []
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    echt = wh.adresse_erlaubt
    monkeypatch.setattr(wh, "adresse_erlaubt",
                        lambda ip: str(ip) == "127.0.0.1" or echt(ip))
    monkeypatch.setattr(wh, "ERLAUBTE_PORTS", {80, 443, srv.server_port})
    yield srv
    srv.shutdown()
    srv.server_close()


def _client():
    cfg = Config(delay=0, nur_oeffentliche_ziele=True)
    cfg.target = "http://ziel.test/"
    return Client(cfg)


def test_verbindung_geht_an_die_gepruefte_adresse(monkeypatch, lokal):
    """Einmal auflösen, die Antwort verwenden – Rebinding greift nicht.

    Die erste DNS-Antwort ist "öffentlich", jede weitere privat. Der
    Request muss trotzdem genau einmal auflösen und an die erste gehen.
    """
    abrufe: list[str] = []
    _dns(monkeypatch, lambda host: ["127.0.0.1"] if not abrufe[1:] else
         ["10.0.0.1"], abrufe)
    port = lokal.server_port
    seite = _client().get(f"http://ziel.test:{port}/start")
    assert seite.status == 200, seite.error
    assert abrufe == ["ziel.test"]
    # Host-Header trägt den Namen, nicht die IP
    assert lokal.gesehen == [("/start", f"ziel.test:{port}")]


def test_weiterleitung_ins_interne_netz_wird_gestoppt(monkeypatch, lokal):
    _dns(monkeypatch, {"ziel.test": ["127.0.0.1"],
                       "intern.test": ["10.0.0.5"],
                       "meta.test": ["169.254.169.254"]})
    port = lokal.server_port
    for ziel in (f"http://intern.test:{port}/geheim",
                 "http://meta.test/latest/meta-data/",
                 f"http://ziel.test:{port + 1}/anderer-port"):
        seite = _client().get(f"http://ziel.test:{port}/weiter?ziel={ziel}")
        assert seite.status == 0 and "nicht erlaubt" in seite.error, ziel


def test_jeder_schritt_wird_neu_geprueft(monkeypatch, lokal):
    _dns(monkeypatch, {"ziel.test": ["127.0.0.1"], "a.test": ["127.0.0.1"],
                       "b.test": ["192.168.0.1"]})
    port = lokal.server_port
    url = (f"http://ziel.test:{port}/weiter?ziel="
           f"http://a.test:{port}/weiter?ziel=http://b.test:{port}/x")
    seite = _client().get(url)
    assert seite.status == 0 and seite.error
    assert [p for p, _ in lokal.gesehen if p == "/x"] == []


def test_tls_pruefung_verbindet_nicht_ins_interne_netz(monkeypatch):
    _dns(monkeypatch, {"intern.test": ["10.0.0.1"]})
    verbunden = []
    monkeypatch.setattr(tls.socket, "create_connection",
                        lambda *a, **kw: verbunden.append(a))
    with pytest.raises(ZielNichtErlaubt):
        tls._cert_info("intern.test", 443, nur_oeffentlich=True)
    with pytest.raises(ZielNichtErlaubt):
        tls._cert_info("intern.test", 8443, nur_oeffentlich=True)
    assert not tls._legacy_protocol_supported("intern.test", 443, 0, True)
    assert verbunden == []


def test_tls_pruefung_nutzt_die_gepruefte_ip(monkeypatch):
    _dns(monkeypatch, {"ziel.test": ["93.184.216.34"]})
    verbunden = []

    def verbinden(adresse, timeout=None):
        verbunden.append(adresse)
        raise OSError("kein Netz im Test")
    monkeypatch.setattr(tls.socket, "create_connection", verbinden)
    with pytest.raises(OSError):
        tls._cert_info("ziel.test", 443, nur_oeffentlich=True)
    assert verbunden == [("93.184.216.34", 443)]
