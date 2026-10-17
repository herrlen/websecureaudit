"""Der First-Party-Messpunkt.

Getestet wird gegen einen nachgebauten Matomo, nicht gegen den echten: Ein
Test, der Messdaten in die Produktivinstanz schreibt, verfälscht genau das,
wofür sie da ist.

Die wichtigsten Zusicherungen sind Sperren, keine Funktionen. Der Proxy
nimmt entgegen, was ein beliebiger Browser schickt – und ein Browser darf
weder bestimmen, für welche Site gezählt wird, noch welche Adresse in der
Messung steht.
"""
from __future__ import annotations

import http.server
import socketserver
import threading
import urllib.parse

import pytest


class _Empfang(http.server.BaseHTTPRequestHandler):
    aufrufe: list = []

    def log_message(self, *args):
        return

    def do_GET(self):
        if self.path.startswith("/matomo.js"):
            js = b"/* nachgebauter Zaehler */"
            self.send_response(200)
            self.send_header("Content-Length", str(len(js)))
            self.end_headers()
            self.wfile.write(js)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        laenge = int(self.headers.get("Content-Length", "0"))
        roh = self.rfile.read(laenge).decode()
        type(self).aufrufe.append(
            {k: v[0] for k, v in urllib.parse.parse_qs(roh).items()})
        self.send_response(204)
        self.end_headers()


@pytest.fixture()
def zaehler(monkeypatch):
    _Empfang.aufrufe = []
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Empfang)
    server.allow_reuse_address = True
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()

    monkeypatch.setenv("MATOMO_URL", f"http://127.0.0.1:{port}")
    monkeypatch.setenv("MATOMO_SITE_ID", "3")
    monkeypatch.setenv("MATOMO_TOKEN", "geheimes-token")
    import matomo
    matomo._js_inhalt, matomo._js_geholt = None, 0.0   # Zwischenspeicher leeren
    matomo._aufrufe.clear()
    matomo._alle.clear()
    yield matomo
    server.shutdown()


# ------------------------------------------------------------------ Schalter
def test_ohne_konfiguration_bleibt_alles_still(monkeypatch):
    """Kein halbes Tracking: Fehlt ein Teil, passiert gar nichts."""
    import matomo
    for fehlend in ("MATOMO_URL", "MATOMO_SITE_ID", "MATOMO_TOKEN"):
        monkeypatch.setenv("MATOMO_URL", "https://beispiel.test")
        monkeypatch.setenv("MATOMO_SITE_ID", "3")
        monkeypatch.setenv("MATOMO_TOKEN", "t")
        monkeypatch.delenv(fehlend)
        assert matomo.aktiv() is False, fehlend
        assert matomo.schnipsel() == ""
        assert matomo.js() is None


def test_ohne_token_wird_nicht_gezaehlt(monkeypatch):
    """Ohne Token duerfte der Proxy die Adresse nicht setzen – dann traege
    jede Messung die IP unseres Servers und waere wertlos."""
    import matomo
    monkeypatch.setenv("MATOMO_URL", "https://beispiel.test")
    monkeypatch.setenv("MATOMO_SITE_ID", "3")
    monkeypatch.delenv("MATOMO_TOKEN", raising=False)
    matomo.zaehlen({"url": "https://x.test/"}, "203.0.113.42")   # wirft nicht


# ----------------------------------------------------------------- Anonymitaet
@pytest.mark.parametrize("roh,erwartet", [
    ("203.0.113.42", "203.0.0.0"),
    ("8.8.8.8", "8.8.0.0"),
    ("2a03:2a01:30:84::3:7287", "2a03:2a01:30::"),
    ("kaputt", ""),
    ("", ""),
])
def test_adresse_wird_gekuerzt(roh, erwartet):
    import matomo
    assert matomo.ip_kuerzen(roh) == erwartet


def test_gekuerzte_adresse_verlaesst_den_server(zaehler):
    """Die volle Adresse darf Matomo gar nicht erst erreichen.

    Nicht Matomos eigene Anonymisierung: Die haengt an einer Einstellung,
    die jemand spaeter umstellen kann. Die Zusage in der
    Datenschutzerklaerung soll am Code haengen.
    """
    zaehler.zaehlen({"url": "https://websecureaudit.de/"}, "203.0.113.42")
    assert _Empfang.aufrufe[-1]["cip"] == "203.0.0.0"


# --------------------------------------------------------------------- Sperren
def test_browser_kann_die_site_nicht_umschreiben(zaehler):
    zaehler.zaehlen({"url": "https://x.test/", "idsite": "99"}, "203.0.113.42")
    assert _Empfang.aufrufe[-1]["idsite"] == "3"


def test_browser_kann_die_adresse_nicht_faelschen(zaehler):
    zaehler.zaehlen({"url": "https://x.test/", "cip": "9.9.9.9"}, "203.0.113.42")
    assert _Empfang.aufrufe[-1]["cip"] == "203.0.0.0"


def test_browser_kann_kein_token_unterschieben(zaehler):
    zaehler.zaehlen({"url": "https://x.test/", "token_auth": "gefaelscht"},
                    "203.0.113.42")
    assert _Empfang.aufrufe[-1]["token_auth"] == "geheimes-token"


def test_interne_felder_gehen_nicht_hinaus(zaehler):
    """_client_ip und _ua sind Hausmittel des Servers, keine Messwerte."""
    zaehler.zaehlen({"url": "https://x.test/", "_client_ip": "1.2.3.4",
                     "_ua": "TestBrowser"}, "203.0.113.42")
    assert not [k for k in _Empfang.aufrufe[-1] if k.startswith("_")]


# ------------------------------------------------------------------ Ausliefern
def test_zaehler_wird_von_uns_ausgeliefert(zaehler):
    assert zaehler.js() == b"/* nachgebauter Zaehler */"


def test_schnipsel_schaltet_cookies_vor_dem_ersten_aufruf_ab(zaehler):
    """Reihenfolge zaehlt: disableCookies muss vor trackPageView stehen,
    sonst liefe der erste Aufruf noch mit Cookie."""
    s = zaehler.schnipsel()
    assert s.index("disableCookies") < s.index("trackPageView")
    assert s.index("setDoNotTrack") < s.index("trackPageView")
    assert "'/stat'" in s and "'/stat.js'" in s
    # Die fremde Domain darf im Quelltext der Seite nicht auftauchen.
    assert "klatxt" not in s and "http" not in s.replace("https://", "")


def test_ein_ausfall_von_matomo_bricht_nichts(monkeypatch):
    """Matomo weg heisst: keine Messung. Nicht: keine Website."""
    import matomo
    monkeypatch.setenv("MATOMO_URL", "http://127.0.0.1:1")   # nichts hoert zu
    monkeypatch.setenv("MATOMO_SITE_ID", "3")
    monkeypatch.setenv("MATOMO_TOKEN", "t")
    matomo._js_inhalt, matomo._js_geholt = None, 0.0
    assert matomo.js() is None
    matomo.zaehlen({"url": "https://x.test/"}, "203.0.113.42")   # wirft nicht


# ------------------------------------- Positivliste und Grenzen (17.10.2026)
@pytest.mark.parametrize("feld", ["cid", "country", "region", "city", "lat",
                                  "long", "ua", "cdt", "uid", "unbekannt"])
def test_privilegierte_werte_gehen_nicht_hinaus(zaehler, feld):
    """Mit unserem Token nähme Matomo diese Werte an – der Browser darf sie
    nicht setzen."""
    zaehler.zaehlen({"url": "https://x.test/", feld: "gefaelscht"}, "203.0.113.42")
    assert feld not in _Empfang.aufrufe[-1]


def test_uebliche_messwerte_gehen_durch(zaehler):
    zaehler.zaehlen({"url": "https://x.test/", "action_name": "Start",
                     "res": "1920x1080", "dimension1": "a"}, "203.0.113.42")
    assert {"url", "action_name", "res", "dimension1"} <= set(_Empfang.aufrufe[-1])


def test_zu_grosse_aufrufe_werden_verworfen(zaehler):
    vorher = len(_Empfang.aufrufe)
    zaehler.zaehlen({"url": "https://x.test/", **{f"dimension{i}": "x" * 2000
                                                  for i in range(10)}},
                    "203.0.113.42")
    assert len(_Empfang.aufrufe) == vorher


def test_grenze_je_adresse(zaehler, monkeypatch):
    monkeypatch.setattr(zaehler, "JE_ADRESSE_PRO_MINUTE", 3)
    monkeypatch.setattr(zaehler, "_aufrufe", {})
    monkeypatch.setattr(zaehler, "_alle", [])
    for _ in range(5):
        zaehler.zaehlen({"url": "https://x.test/"}, "198.51.100.7")
    assert len(_Empfang.aufrufe) == 3
