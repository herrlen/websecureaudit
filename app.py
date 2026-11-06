"""WebSecureAudit landing page for websecureaudit.de."""
from __future__ import annotations

import base64
import functools
import hashlib
import hmac
import html
import ipaddress
import json
import logging
import os
import queue
import re
import socket
import tempfile
import threading
import time
from email.message import EmailMessage
from pathlib import Path
from typing import Callable

import bezahlung
import formularschutz
import landingtexte
import mailtexte
import matomo
import rechtstexte
import seitentexte
import speicher
import sprachen
from urllib.parse import parse_qs, urlparse

PAYPAL_DONATE_URL = (
    "https://www.paypal.com/donate/?business=Len.Messerschmidt%40outlook.com"
    "&no_note=1&currency_code=EUR"
)

AUDIT_USER_AGENT = ("Mozilla/5.0 (compatible; WebSecureAudit/1.0; "
                    "+https://websecureaudit.de/) AuditBot")
AUDIT_MAX_PAGES = int(os.getenv("AUDIT_MAX_PAGES", "8"))
AUDIT_QUEUE_SIZE = int(os.getenv("AUDIT_QUEUE_SIZE", "20"))
AUDIT_MAX_PER_WINDOW = int(os.getenv("AUDIT_MAX_PER_HOUR", "3"))
MAIL_SENDER_NAME = os.getenv("MAIL_SENDER_NAME", "WebSecureAudit")
MAX_BODY_BYTES = 64 * 1024

# Nachweis fuer die Google Search Console. Google prueft das Tag nicht nur
# einmal: Verschwindet es, faellt die Bestaetigung wieder weg - deshalb
# bleibt es dauerhaft stehen und nicht nur bis zum ersten Haken.
#
# Es steht in _head_meta und damit auf jeder Seite, nicht nur auf der
# Startseite. Verlangt ist nur die Startseite; ueberall zu stehen kostet
# 90 Byte je Seite und uebersteht einen Umbau, bei dem jemand den Kopf der
# Startseite anfasst.
#
# Bestaetigt wird damit die URL-Praefix-Property https://websecureaudit.de/ -
# die englischen Seiten unter /en/ fallen darunter. Eine Domain-Property
# ueber alle Subdomains, also inklusive app.websecureaudit.de, ginge nur
# ueber einen TXT-Eintrag im DNS.
GOOGLE_SITE_VERIFICATION = os.getenv(
    "GOOGLE_SITE_VERIFICATION",
    "DtNbKiirpL8WK4lRQllaB2-UqFeUi58FK66o-IjFNgo")

# Rechtsstand, auf den sich die geprüften Normen beziehen.
RECHTSSTAND = "2026-08-16"
# Seit dem 2026-08-25 `/website-audit`. Der alte Pfad hiess nach dem, was
# die Seite ist – ein Beispiel-Report; der neue nach dem, wonach jemand
# sucht. Beide alten Adressen leiten dauerhaft hierher, siehe ALTE_PFADE.
BEISPIEL_REPORT = "/website-audit"
ALTE_PFADE = {"/beispiel-report": BEISPIEL_REPORT, "/preview": BEISPIEL_REPORT}


# Farben und Kontraste an genau einer Stelle. Bis zum 2026-08-23 stand
# derselbe Block zweimal in dieser Datei – Startseite und Dokumentseiten
# liefen bei jeder Aenderung auseinander. Das Portal fuehrt seine eigene
# Kopie in portal/statisch/portal.css; die beiden Anwendungen teilen sich
# keine Auslieferung.
TOKENS_CSS = """:root {
  --plane:#ffffff; --surface:#f8fafc; --surface-2:#eef2f7;
  --ink:#0b0b0b; --ink-2:#41464d; --ink-3:#6b7280;
  --line:#e2e8f0; --line-strong:#cbd5e1;
  --link:#0369a1; --link-hover:#075985;
  --cta:#0369a1; --cta-ink:#ffffff;
  --ok-bg:#e7f6e7; --ok-ink:#0a5c0a; --ok-line:#8fd08f;
  --err-bg:#fbeceb; --err-ink:#a02020; --err-line:#e8a3a0;
}
:root[data-theme="dark"] {
  --plane:#0f172a; --surface:#141d33; --surface-2:#1c2540;
  --ink:#f1f5f9; --ink-2:#cbd5e1; --ink-3:#94a3b8;
  --line:#243049; --line-strong:#33415c;
  --link:#7dd3fc; --link-hover:#bae6fd;
  --cta:#0284c7; --cta-ink:#ffffff;
  --ok-bg:#0d2a16; --ok-ink:#b7f0c2; --ok-line:#1f5c33;
  --err-bg:#2c1214; --err-ink:#fecaca; --err-line:#7f2a2a;
}"""

# Der Titel der Startseite. Fuehrt mit dem, was die Seite anbietet – der
# kostenlose Scan – statt mit der Produktgattung.
HOME_TITEL = "Kostenloser Website-Scan für Sicherheit, Datenschutz und SEO"

# Alle Zahlen unten stammen aus beispielreport.html (Abschnitt „Phasenplan")
# und den Fenstern in webaudit/roadmap.py. Nichts davon ist geschätzt.
# Die Karten zeigen derzeit nur Ziel und Inhalt; "claude", "human",
# "check", "hours", "cost" und "driver" bleiben stehen, damit sie ohne
# erneutes Nachschlagen im Report wieder eingeblendet werden können.
LANDING_PHASES = [
    {
        "name": "Phase G – Freigabe & Pflichten",
        "window": "sofort",
        "goal": "Alles, was die Freigabe verhindert: Blocker "
                "schließen, offene Scope- und Nachweisfragen klären.",
        "items": ["§ 30 BSIG: 3 von 10 Maßnahmenfamilien ohne Nachweis",
                  "Prompt-Injection-Resistenz nicht nachgewiesen",
                  "Nachweis fehlt: ISMS-Nachweis / Risikoregister",
                  "Nachweis fehlt: KI-Inventar / AI-BOM inkl. Modellversionen"],
        "count": "11 Maßnahmen",
        "hours": "100–476 h",
        "cost": "11.160–53.400 €",
        "claude": "Entwürfe für Inventar, Risikoregister und Nachweisdokumente.",
        "human": "Jede rechtliche Einordnung und jede Freigabe.",
        "check": "Erneuter Scan mit --expect-resolved je Befund.",
        "driver": "Die Spanne hängt daran, ob Nachweise schon existieren und "
                  "nur zusammengetragen werden müssen – oder von Grund auf "
                  "entstehen.",
    },
    {
        "name": "Phase 0 – Sofortmaßnahmen",
        "window": "0–2 Wochen",
        "goal": "Akute Risiken schließen, bevor sie ausgenutzt werden. "
                "Gefahr im Verzug.",
        "items": ["robots.txt sperrt die komplette Seite",
                  "install.php erreichbar"],
        "count": "2 Maßnahmen",
        "hours": "0–2 h",
        "cost": "56–298 €",
        "claude": "Konkreter Patch mit Dateiliste und Prüfbefehl.",
        "human": "Freigabe des Eingriffs am Produktivsystem.",
        "check": "Erneuter Abruf des Pfads, der offen stand.",
        "driver": "Kurz und günstig – solange nichts davon in einem "
                  "individuell gebauten Deployment hängt.",
    },
    {
        "name": "Phase 1 – Absicherung & Aktualität",
        "window": "2–6 Wochen",
        "goal": "Technische Basis auf einen wartbaren Stand bringen, "
                "Angriffsfläche dauerhaft verkleinern.",
        "items": ["Nachweis fehlt: Interessenabwägung (Legitimate Interest "
                  "Assessment)",
                  "Nachweis fehlt: Standardvertragsklauseln und Transfer "
                  "Impact Assessment",
                  "Nachweis fehlt: AI Impact Assessment",
                  "Nachweis fehlt: Erklärung zur Barrierefreiheit"],
        "count": "28 Maßnahmen",
        "hours": "72–318 h",
        "cost": "8.108–35.828 €",
        "claude": "Dokumentgerüste, Header-Konfiguration, Update-Plan.",
        "human": "Fachliche Prüfung jeder Abwägung und jedes Vertrags.",
        "check": "Erneuter Scan; die Nachweisprüfung erkennt die Dokumente.",
        "driver": "Zahl der Plugins und Fremdbibliotheken – jede zusätzliche "
                  "Abhängigkeit ist ein eigener Update- und Prüfpfad.",
    },
    {
        "name": "Phase 2 – Sichtbarkeit & Performance",
        "window": "6–14 Wochen",
        "goal": "Auffindbarkeit in klassischer Suche und in KI-Systemen "
                "herstellen, Ladezeiten und Conversion verbessern.",
        "items": ["Keine strukturierten Daten (JSON-LD)",
                  "1 KI-Crawler werden per robots.txt ausgesperrt",
                  "Sehr wenig Textinhalt",
                  "Nachweis fehlt: Penetrationstest oder Sicherheitsprüfung"],
        "count": "23 Maßnahmen",
        "hours": "61–274 h",
        "cost": "6.140–27.740 €",
        "claude": "JSON-LD, Meta-Angaben, llms.txt, Bild- und Skript-Budget.",
        "human": "Redaktionelle Inhalte und die Entscheidung, welche "
                 "KI-Crawler zugelassen werden.",
        "check": "Erneuter Scan; strukturierte Daten und Crawler-Regeln "
                 "werden neu ausgelesen.",
        "driver": "Der Individualisierungsgrad des Themes – ein Standardtheme "
                  "ist in Stunden angepasst, ein gewachsenes in Wochen.",
    },
    {
        "name": "Phase 3 – Ausbau & Betrieb",
        "window": "3–6 Monate",
        "goal": "Feinschliff, Barrierefreiheit, Monitoring und ein Prozess, "
                "der den Stand hält.",
        "items": ["Kein Skip-Link zum Hauptinhalt"],
        "count": "1 Maßnahme",
        "hours": "0–2 h",
        "cost": "50–200 €",
        "claude": "Umsetzung der verbleibenden technischen Kleinteile.",
        "human": "Der Betriebsprozess: Wer prüft wann, und wer entscheidet.",
        "check": "Wiederkehrender Scan als fester Termin.",
        "driver": "Ob KI im Einsatz ist – dann kommt die laufende Prüfung der "
                  "KI-Funktionen dauerhaft dazu.",
    },
]
AUDIT_RATE_WINDOW_S = 3600.0

_LOG = logging.getLogger("websecureaudit")
_audit_queue: "queue.Queue[tuple[str, str]]" = queue.Queue(maxsize=AUDIT_QUEUE_SIZE)
_worker: threading.Thread | None = None
_worker_lock = threading.Lock()
_rate_hits: dict[str, list[float]] = {}
_rate_lock = threading.Lock()

# Interner Formularschlüssel, unter dem der HTTP-Handler die Client-IP
# durchreicht; aus einem echten Formular kann er nicht stammen.
CLIENT_IP_FIELD = "_client_ip"
# Der unveraenderte Rumpf und die Kopfzeilen der Anfrage. Nur der Webhook
# von PayPal braucht sie: Seine Signatur gilt fuer den Text, wie er ankam -
# einmal durch parse_qs und wieder zurueck ergaebe eine andere Zeichenfolge
# und damit eine ungueltige Signatur.
ROHTEXT_FELD = "_rohtext"
KOPFZEILEN_FELD = "_kopfzeilen"
# Die Sprache der Oberflaeche, aus dem Pfad gelesen. Sie steht bewusst nicht
# unter "sprache": Dieses Feld schickt das Formular selbst mit, fuer die
# Sprache des Reports. Wuerden beide denselben Namen tragen, koennte eine
# Eingabe die Sprache der Seite umschreiben - dieselbe Falle wie bei
# _client_ip, nur leiser.
SPRACHE_FELD = "_sprache"
# Die Methode der Anfrage. Bis zum 2026-08-24 unterschieden die beiden
# Routen, die GET und POST teilen, am gefuellten Formular - `if form:`.
# Das trug nur, solange GET mit einem leeren Woerterbuch ankam. Seit der
# Messpunkt Query, Client-IP und User-Agent auch fuer GET durchreicht, ist
# es immer gefuellt, und jeder Besucher der Startseite bekam den Kasten
# "Das Formular ist abgelaufen" zu sehen. Die Methode gehoert benannt.
METHODE_FELD = "_methode"




# Ohne Sitzung und ohne Datenbank: Das Token ist ein HMAC über ein
# Zeitfenster. Es bindet das Formular an diese Seite, ohne Zustand zu halten.
_CSRF_SECRET = os.getenv("CSRF_SECRET", "").encode("utf-8") or os.urandom(32)
CSRF_FIELD = "_token"
CSRF_FENSTER_S = 7200


class EingabeFehler(ValueError):
    """Ein Fehler, den der Absender beheben kann – mit Schlüssel.

    Der Text bleibt deutsch und bleibt der `str` der Ausnahme, damit
    bestehende Aufrufer und Protokolle unveraendert weiterlaufen. Der
    Schluessel kommt dazu, damit die Seite die Meldung in ihrer eigenen
    Sprache zeigen kann: Uebersetzt wird dort, wo die Sprache bekannt ist,
    nicht in der Pruefung, die von Sprachen nichts weiss.
    """

    def __init__(self, text: str, schluessel: str = "", **werte):
        super().__init__(text)
        self.schluessel = schluessel
        self.werte = werte


def _fehlertext(exc: Exception, sprache: str) -> str:
    """Die Meldung in der Sprache der Seite, sonst wie gehabt.

    Ohne Schluessel - etwa bei einem Fehler aus dem Pruefwerkzeug - bleibt
    es beim deutschen Text. Lieber eine deutsche Zeile als eine leere.
    """
    schluessel = getattr(exc, "schluessel", "")
    if not schluessel or sprachen.normalisieren(sprache) == sprachen.STANDARD:
        return str(exc)
    try:
        return sprachen.t(schluessel, sprache, **getattr(exc, "werte", {}))
    except KeyError:
        return str(exc)


def _sprache(form: dict[str, str] | None) -> str:
    """Die Sprache der Seite, wie `dispatch` sie aus dem Pfad gelesen hat.

    Bewusst nicht aus `form["sprache"]`: Das Feld gehoert dem Formular und
    meint die Sprache des Reports, nicht die der Seite.
    """
    return sprachen.normalisieren((form or {}).get(SPRACHE_FELD))


def _csrf_token(versatz: int = 0) -> str:
    fenster = int(time.time() // CSRF_FENSTER_S) - versatz
    return hmac.new(_CSRF_SECRET, str(fenster).encode("ascii"),
                    hashlib.sha256).hexdigest()[:32]


def _csrf_feld() -> str:
    return f'<input type="hidden" name="{CSRF_FIELD}" value="{_csrf_token()}">'


def _von_fremder_seite(form: dict[str, str]) -> bool:
    """Sagt der Browser, dass der POST von einer fremden Seite kommt?

    Sec-Fetch-Site senden alle aktuellen Browser, Origin auch die älteren.
    Fehlt beides, entscheidet allein das Token. Die Kopfzeilen legt der
    Server selbst ins Formular (KOPFZEILEN_FELD), nach dem Parsen.
    """
    try:
        kopf = {k.lower(): v for k, v in
                json.loads(form.get(KOPFZEILEN_FELD) or "{}").items()}
    except (ValueError, AttributeError):
        return False
    if kopf.get("sec-fetch-site", "").lower() == "cross-site":
        return True
    herkunft = (kopf.get("origin") or "").rstrip("/").lower()
    if not herkunft:
        return False
    eigene = SITE_URL.rstrip("/").lower()
    return herkunft not in (eigene, eigene.replace("https://", "https://www."))


def _csrf_pruefen(form: dict[str, str]) -> None:
    if _von_fremder_seite(form):
        raise EingabeFehler("Das Formular ist abgelaufen. Bitte lade die Seite "
                            "neu und sende es noch einmal ab.",
                            "fehler.abgelaufen")
    gesendet = form.get(CSRF_FIELD, "")
    # Das vorige Fenster bleibt gültig, sonst schlägt ein Formular fehl, das
    # beim Ausfüllen die Stunde überschreitet.
    if not any(hmac.compare_digest(gesendet, _csrf_token(v)) for v in (0, 1)):
        raise EingabeFehler("Das Formular ist abgelaufen. Bitte lade die Seite "
                            "neu und sende es noch einmal ab.",
                            "fehler.abgelaufen")



def _script_hash(js: str) -> str:
    """CSP-Hash eines Inline-Skripts – exakt der Text zwischen den Tags."""
    return "'sha256-" + base64.b64encode(
        hashlib.sha256(js.encode("utf-8")).digest()).decode("ascii") + "'"


def _bloecke(seite: str, art: str) -> list[str]:
    return [_script_hash(t) for t in
            re.findall(rf"<{art}[^>]*>(.*?)</{art}>", seite, re.S)]


@functools.lru_cache(maxsize=8)
def _csp_fuer(seite: str) -> str:
    """Content-Security-Policy zu genau dieser Seite.

    Skript- und Stilblöcke werden gehasht, statt 'unsafe-inline' zu
    erlauben. Das geht erst, seit weder die Seiten noch der Report ein
    einziges style-Attribut mehr tragen – ein Hash in style-src hebt
    'unsafe-inline' auf, beides zusammen ergibt keinen Sinn.
    """
    skripte = _bloecke(seite, "script")
    stile = _bloecke(seite, "style")
    return "; ".join([
        "default-src 'self'",
        ("script-src 'self' " + " ".join(skripte)).strip(),
        ("style-src 'self' " + " ".join(stile)).strip(),
        "img-src 'self' data:",
        "font-src 'self'",
        "connect-src 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
        "base-uri 'self'",
        "object-src 'none'",
        "upgrade-insecure-requests",
    ])


def _security_headers(seite: str = "") -> dict[str, str]:
    return {
        "Content-Security-Policy": _csp_fuer(seite),
        "X-Content-Type-Options": "nosniff",
        # DENY wie frame-ancestors 'none' in der CSP; SAMEORIGIN widersprach ihr.
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": ("geolocation=(), camera=(), microphone=(), "
                               "payment=(), usb=(), interest-cohort=()"),
        "Cross-Origin-Opener-Policy": "same-origin",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    }



def _load_env_file(path: str | None = None) -> None:
    """Read KEY=VALUE lines from a .env file next to app.py into os.environ.

    Real environment variables always win, so the file is only a fallback.
    """
    env_path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    try:
        with open(env_path, encoding="utf-8") as env_file:
            lines = env_file.readlines()
    except OSError:
        return

    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


class Response:
    def __init__(self, body: str, status_code: int = 200,
                 headers: dict[str, str] | None = None,
                 content_type: str = "text/html; charset=utf-8"):
        self.status_code = status_code
        self.data = body.encode("utf-8")
        self.headers = headers or {}
        self.content_type = content_type

    @property
    def text(self) -> str:
        return self.data.decode("utf-8")


class TestClient:
    def __init__(self, app: "WebSecureAuditApp"):
        self.app = app

    def get(self, path: str) -> Response:
        return self.app.dispatch("GET", path, {})

    def post(self, path: str, data: dict[str, str] | None = None) -> Response:
        return self.app.dispatch("POST", path, data or {})


class WebSecureAuditApp:
    def __init__(self):
        self.routes: dict[tuple[str, str], Callable[[dict[str, str]], Response]] = {}

    def route(self, path: str, methods: tuple[str, ...] = ("GET",)):
        def decorator(func: Callable[[dict[str, str]], Response]) -> Callable[[dict[str, str]], Response]:
            for method in methods:
                self.routes[(method, path)] = func
            return func

        return decorator

    def dispatch(self, method: str, path: str, form: dict[str, str] | None = None) -> Response:
        """Sucht die Route und reicht die Sprache aus dem Pfad mit durch.

        `/en/hilfe` und `/hilfe` fuehren auf denselben Handler; nur der Text
        wechselt. Jede Route doppelt anzumelden waere die Alternative - und
        haette bei der naechsten neuen Seite genau eine Sprache vergessen.
        """
        sprache, pfad = sprachen.aus_pfad(path)
        handler = self.routes.get((method, pfad))
        if handler is None:
            return Response("Not found", 404)
        # Eine englische Adresse, deren Inhalt es noch nicht gibt, ist keine
        # Seite. 404 statt deutschem Text unter englischer Kopfleiste.
        if sprache != sprachen.STANDARD and pfad not in ENGLISCH_FERTIG:
            return Response("Not found", 404)
        daten = dict(form or {})
        # Nach dem Uebernehmen des Formulars, nicht davor: Sonst schriebe ein
        # Feld namens _sprache die Sprache der Seite um. Siehe SPRACHE_FELD.
        daten[SPRACHE_FELD] = sprache
        daten[METHODE_FELD] = method
        return handler(daten)

    def run(self, host: str = "127.0.0.1", port: int = 8000) -> None:
        import http.server
        import socketserver

        class Handler(http.server.BaseHTTPRequestHandler):
            def _antwort(self, response, mit_koerper=True):
                self.send_response(response.status_code)
                self.send_header("Content-Type", response.content_type)
                self.send_header("Content-Length", str(len(response.data)))
                inhalt = (response.data.decode("utf-8", "replace")
                          if response.content_type.startswith("text/html") else "")
                for name, wert in _security_headers(inhalt).items():
                    self.send_header(name, wert)
                for name, wert in response.headers.items():
                    self.send_header(name, wert)
                self.end_headers()
                # Bei HEAD bleiben die Kopfzeilen wie bei GET, nur der Rumpf
                # entfaellt - Content-Length meldet weiter die echte Laenge.
                if mit_koerper:
                    self.wfile.write(response.data)

            def _kanonisch(self, parsed):
                """www und Großschreibung auf eine Variante ziehen – sonst
                liefern zwei Hosts denselben Inhalt."""
                host = (self.headers.get("Host") or "").split(":")[0].lower()
                if host.startswith("www."):
                    # Ziel aus der Konfiguration, nie aus dem Host-Header:
                    # Sonst leitete "Host: www.boese.example" nach
                    # boese.example weiter (Sicherheitspruefung 17.10.2026).
                    return Response("", 301, {"Location": _kanonisches_ziel(self.path)})
                return None

            def _beantworte_get(self, mit_koerper):
                parsed = urlparse(self.path)
                umleitung = self._kanonisch(parsed)
                if umleitung is not None:
                    return self._antwort(umleitung, mit_koerper)
                # Die Query stand bisher keiner GET-Route zur Verfuegung –
                # keine brauchte sie. Der Messpunkt schon: Der Zaehler
                # schickt seine Werte genau so.
                daten = {}
                for key, values in parse_qs(parsed.query,
                                            keep_blank_values=True).items():
                    daten[key] = values[0]
                # Nach dem Parsen, nicht davor: Sonst koennte ?_client_ip=
                # die echte Adresse ueberschreiben. Dieselbe Regel wie bei POST.
                daten[CLIENT_IP_FIELD] = formularschutz.client_ip(
                    self.headers.get("X-Forwarded-For", ""),
                    self.client_address[0])
                daten["_ua"] = self.headers.get("User-Agent", "")
                response = self.server.app.dispatch("GET", parsed.path, daten)
                self._antwort(response, mit_koerper)

            def do_GET(self):
                self._beantworte_get(mit_koerper=True)

            # Ohne das hier antwortete der Server auf HEAD mit 501. Fuer
            # Besucher belanglos, aber Uptime-Pruefer und manche Crawler
            # fragen zuerst so an - und lasen dann einen Fehler.
            def do_HEAD(self):
                self._beantworte_get(mit_koerper=False)

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0") or 0)
                if length > MAX_BODY_BYTES:
                    groesse_sprache, _ = sprachen.aus_pfad(urlparse(self.path).path)
                    return self._antwort(Response(_landing_page_html(
                        sprache=groesse_sprache,
                        form_error=sprachen.t("fehler.zu_gross", groesse_sprache)), 413))
                raw = self.rfile.read(max(0, length)).decode("utf-8", errors="replace")
                form = {}
                for key, values in parse_qs(raw, keep_blank_values=True).items():
                    form[key] = values[0]
                # Vom Client gesendete Werte dürfen die IP nicht überschreiben.
                # Aus Sicht des eigenen Proxys (rechter Wert), nicht der
                # erste Wert – den schreibt der Client selbst.
                form[CLIENT_IP_FIELD] = formularschutz.client_ip(
                    self.headers.get("X-Forwarded-For", ""),
                    self.client_address[0])
                form["_ua"] = self.headers.get("User-Agent", "")
                form[ROHTEXT_FELD] = raw
                form[KOPFZEILEN_FELD] = json.dumps(dict(self.headers.items()))
                parsed = urlparse(self.path)
                response = self.server.app.dispatch("POST", parsed.path, form)
                self._antwort(response)

            def log_message(self, format, *args):
                return

        class Server(socketserver.ThreadingTCPServer):
            # Ohne Threads blockiert ein langsamer Client die gesamte Seite.
            allow_reuse_address = True
            daemon_threads = True

        server = Server((host, port), Handler)
        server.app = self
        try:
            server.serve_forever()
        finally:
            server.server_close()

    def test_client(self) -> TestClient:
        return TestClient(self)


def _kanonisches_ziel(pfad: str) -> str:
    """Die Weiterleitung von www auf die eine Domain aus SITE_URL."""
    pfad = pfad if (pfad or "").startswith("/") else "/" + (pfad or "")
    return f"{SITE_URL.rstrip('/')}{pfad}"


def _normalize_domain(value: str) -> str:
    domain = (value or "").strip().lower()
    domain = domain.replace("https://", "").replace("http://", "")
    domain = domain.strip("/")
    return domain


def _validate_domain(value: str) -> str:
    domain = _normalize_domain(value)
    if not domain:
        raise EingabeFehler("Bitte gib eine Domain ein.",
                            "fehler.domain_fehlt")
    if re.fullmatch(r"[a-z0-9.-]+", domain) is None:
        raise EingabeFehler("Bitte gib eine gültige Domain ein.",
                            "fehler.domain_ungueltig")
    # Keine Suffixe (de, co.uk, github.io) und keine Freemail-Dienste: Für
    # gmail.com erfüllt jedes Gmail-Postfach die Regel „Adresse gehört zur
    # Domain“ – das Formular wäre ein Werkzeug für Fremdscans.
    if formularschutz.ist_public_suffix(domain):
        raise EingabeFehler("Das ist keine einzelne Domain, sondern eine "
                            "Endung. Bitte gib deine eigene Domain ein.",
                            "fehler.domain_suffix")
    if formularschutz.ist_freemail(domain):
        raise EingabeFehler("Domains von E-Mail-Anbietern prüfen wir nicht. "
                            "Bitte gib deine eigene Domain ein.",
                            "fehler.domain_freemail")
    return domain


def _validate_email_for_domain(email: str, domain: str) -> str:
    """Die E-Mail muss zur geprüften Domain gehören.

    Das ist kein Eigentumsnachweis, aber es verhindert den Normalfall des
    Missbrauchs: eine fremde Domain prüfen lassen und den Bericht an eine
    beliebige Adresse schicken. Wer den Bericht bekommen will, muss ein
    Postfach der Domain lesen können.
    """
    email = (email or "").strip()
    if email.count("@") != 1 or "." not in email.split("@")[1]:
        raise EingabeFehler("Bitte gib eine gültige E-Mail-Adresse ein.",
                            "fehler.email_ungueltig")
    mail_domain = email.split("@")[1].lower().strip(".")
    domain = domain.lower()
    # Zulässig: exakt die Domain oder eine Subdomain davon (mail.example.de
    # für example.de) sowie umgekehrt www.example.de → example.de.
    naked = domain[4:] if domain.startswith("www.") else domain
    if mail_domain == naked or mail_domain.endswith("." + naked):
        return email
    raise EingabeFehler(
        f"Die E-Mail-Adresse muss zur geprüften Domain gehören – also auf "
        f"@{naked} enden. So geht der Bericht nur an jemanden, der die "
        f"Domain betreut.",
        "fehler.email_fremd", domain=naked)


def _assert_scannable(domain: str) -> None:
    """Nur öffentlich erreichbare Ziele prüfen.

    Ohne diese Sperre wäre das Formular ein Werkzeug, um aus dem Hosting
    heraus interne Adressen abzuklopfen (SSRF).
    """
    try:
        infos = socket.getaddrinfo(domain, None)
    except socket.gaierror:
        raise EingabeFehler("Diese Domain ist im DNS nicht auflösbar.",
                            "fehler.dns")
    # Dieselbe Regel wie beim Scan (webaudit.http.adresse_erlaubt, auch
    # NAT64, 6to4, IPv4-mapped). Massgeblich bleibt die Pruefung beim Scan
    # selbst: Bis dahin kann der Name auf etwas anderes zeigen.
    from webaudit.http import adresse_erlaubt

    for info in infos:
        if not adresse_erlaubt(str(info[4][0])):
            raise EingabeFehler("Diese Adresse wird nicht geprüft.",
                                "fehler.nicht_oeffentlich")


def _rate_limited(key: str) -> bool:
    """Einfaches Zeitfensterlimit je Absender-IP und je Empfängeradresse."""
    now = time.monotonic()
    with _rate_lock:
        hits = [t for t in _rate_hits.get(key, []) if now - t < AUDIT_RATE_WINDOW_S]
        if len(hits) >= AUDIT_MAX_PER_WINDOW:
            _rate_hits[key] = hits
            return True
        hits.append(now)
        _rate_hits[key] = hits
        return False


def _build_pdf(result, summary, plan, claude, version) -> bytes:
    """PDF möglichst über die Druckansicht des HTML-Reports.

    Auf diesem Hosting fehlt jeder Browser, deshalb greift dort der
    ReportLab-Weg. Die Reihenfolge steht trotzdem so, damit dieselbe
    Funktion auf einer Maschine mit Chromium das identische Layout
    liefert wie der HTML-Report.
    """
    from webaudit.report import PDFNichtVerfuegbar, html_zu_pdf, render_html

    from pdf_fallback import render_pdf

    with tempfile.TemporaryDirectory(prefix="websecureaudit-pdf-") as tmp:
        html_path = Path(tmp) / "report.html"
        pdf_path = Path(tmp) / "report.pdf"
        html_path.write_text(render_html(result, summary, plan, claude, version),
                             encoding="utf-8")
        try:
            return html_zu_pdf(html_path, pdf_path).read_bytes()
        except (PDFNichtVerfuegbar, FileNotFoundError):
            return render_pdf(result, summary, plan, claude, version)


def _backend_zugang(config, domain: str,
                    konto_id: int | None = None) -> dict | None:
    """Setzt einen hinterlegten Backend-Zugang in die Scan-Konfiguration.

    Die CMS-Pruefung laeuft nur, wenn der Kunde in seinem Profil Zugangsdaten
    fuer eine nachgewiesene Domain abgelegt hat. Ohne Datenbank oder ohne
    Schluessel passiert hier schlicht nichts – der Scan laeuft dann wie
    bisher von aussen.

    Nur fuer Laeufe eines Kontos, und nur mit dem Zugang, den genau dieses
    Konto fuer seine nachgewiesene Domain hinterlegt hat
    (`zugaenge.fuer_scan`). Formular-Laeufe haben kein Konto und scannen
    immer von aussen.

    Das entschluesselte Geheimnis bleibt in der Konfiguration und darf
    nirgends protokolliert werden.
    """
    if konto_id is None:
        return None
    try:
        import zugaenge
    except ImportError:
        return None
    try:
        zugang = zugaenge.fuer_scan(domain, konto_id)
    except Exception:  # noqa: BLE001 - ein Zugangsproblem darf den Scan nicht kippen
        _LOG.exception("Backend-Zugang fuer %s nicht lesbar", domain)
        return None
    if not zugang:
        return None

    art = zugang["art"]
    if art == "wordpress_app":
        config.auth.mode = "wordpress_app"
        config.auth.username = zugang["benutzer"]
        config.auth.app_password = zugang["geheim"]
    elif art == "wordpress_passwort":
        config.auth.mode = "wordpress"
        config.auth.username = zugang["benutzer"]
        config.auth.password = zugang["geheim"]
    elif art == "shopify":
        config.auth.mode = "shopify"
        config.auth.shopify_shop = zugang["benutzer"]
        config.auth.shopify_token = zugang["geheim"]
    else:
        return None
    _LOG.info("Backend-Zugang fuer %s gesetzt (%s)", domain, art)
    return zugang


def _zugang_ergebnis_merken(zugang: dict, result) -> None:
    """Haelt fest, ob die Anmeldung geklappt hat.

    Damit sieht der Kunde auf seiner Domainseite, dass der Zugang abgelaufen
    ist – statt sich zu wundern, warum der Bericht keine Backend-Befunde
    mehr enthaelt.
    """
    try:
        import zugaenge
        auth = (result.meta or {}).get("auth") or {}
        zugaenge.status_merken(zugang["domain_id"], bool(auth.get("ok")),
                               auth.get("detail", ""))
    except Exception:  # noqa: BLE001
        _LOG.exception("Zugangsstatus konnte nicht vermerkt werden")


def _run_audit(domain: str, empfaenger: str = "",
               optionen: dict | None = None,
               konto_id: int | None = None) -> tuple[bytes, dict, dict]:
    """Prüft die Domain und liefert (PDF, Kennzahlen, Mailfassungen).

    `optionen`: Berichtsmodus, Module und Scope-Antworten aus dem Formular
    (webaudit.optionen.Optionen als dict); ohne Angabe der Standard.
    `konto_id`: das Konto, das die Prüfung angestoßen hat; der Lauf wird
    dort abgelegt (speicher._besitzer).
    """
    from webaudit.optionen import Optionen
    from webaudit import __version__ as webaudit_version
    from webaudit import claudeplan, scoring
    from webaudit.config import Config
    from webaudit.report import render_email_html, render_email_text
    from webaudit.roadmap import build as build_roadmap
    from webaudit.scanner import scan

    # Config.load statt Config: Nur load() liest PSI_API_KEY aus der Umgebung.
    # Mit dem blossen Konstruktor blieb der Schluessel unbenutzt, auch wenn er
    # in der .env stand – und der Bericht riet dann an, ihn zu hinterlegen.
    config = Config.load(max_pages=AUDIT_MAX_PAGES, user_agent=AUDIT_USER_AGENT,
                         nur_oeffentliche_ziele=True)
    zugang = _backend_zugang(config, domain, konto_id)
    result = scan(f"https://{domain}", config,
                  optionen=Optionen.aus_dict(optionen))
    if zugang:
        _zugang_ergebnis_merken(zugang, result)
    if result.errors and not result.findings:
        raise ValueError("; ".join(result.errors))

    summary = scoring.summarize(result)
    plan = build_roadmap(result, config.rates)

    # Ablegen vor dem Rendern: Wenn das Erzeugen des PDF scheitert, ist der
    # Lauf trotzdem gesichert und laesst sich spaeter erneut ausgeben.
    try:
        lauf_id = speicher.ablegen(result, config.rates, domain, summary,
                                   empfaenger=empfaenger, konto_id=konto_id)
        _LOG.info("Lauf %s fuer %s abgelegt", lauf_id, domain)
    except Exception:  # noqa: BLE001 - Ablage darf den Versand nicht stoppen
        _LOG.exception("Lauf fuer %s konnte nicht abgelegt werden", domain)

    with tempfile.TemporaryDirectory(prefix="websecureaudit-") as tmp:
        claude = claudeplan.generate(result, plan, Path(tmp))
        pdf = _build_pdf(result, summary, plan, claude, webaudit_version)
        mail = {
            "html": render_email_html(result, summary, plan, claude,
                                      absender=MAIL_SENDER_NAME),
            "text": render_email_text(result, summary, plan, claude),
            "verdict": result.gate.verdict if result.gate else "REVIEW_REQUIRED",
            # Nur fuer den Betreiber, wird nie verschickt
            "admin_alarme": result.meta.get("admin_alarme", []),
        }
    return pdf, summary, mail




def _alarme_behandeln(domain: str, empfaenger: str, mail: dict) -> bool:
    """Meldet Admin-Alarme eines Laufs. True heisst: Bericht zurueckhalten."""
    import alarm

    zurueckhalten = False
    for eintrag in mail.get("admin_alarme") or []:
        if eintrag.get("art") == "psi_config_error":
            # PSI_BEI_KONFIGFEHLER: "nachreichen" (Standard) schickt den
            # Bericht mit neutralem Hinweis, "zurueckhalten" haelt ihn an,
            # bis der Betreiber die Pruefung erneut anstoesst.
            halten = os.getenv("PSI_BEI_KONFIGFEHLER",
                               "nachreichen") == "zurueckhalten"
            betreff, text = alarm.psi_text(eintrag.get("grund", ""), domain,
                                           empfaenger, zurueckgehalten=halten)
            alarm.melden("psi_config_error", betreff, text)
            zurueckhalten = zurueckhalten or halten
        else:
            alarm.melden(eintrag.get("art", "unbekannt"),
                         f"Alarm aus dem Lauf für {domain}",
                         json.dumps(eintrag, ensure_ascii=False))
    return zurueckhalten


_PSI_GESUNDHEIT_GUELTIG = 3600


def _psi_gesundheit(erzwingen: bool = False) -> bool:
    """Prueft den PSI-Schluessel, hoechstens einmal pro Stunde.

    Laeuft beim Start und vor jedem Stapel von Auftraegen. Ein kaputter
    Schluessel faellt so auf, bevor der erste Kunde einen Bericht ohne
    Messung bekommt – und nicht erst, wenn jemand den Bericht liest.
    """
    import alarm
    from webaudit.checks.performance import psi_schluessel_pruefen
    from webaudit.config import Config
    from webaudit.http import Client

    datei = Path(os.environ.get("DATEN_DIR", Path(__file__).resolve().parent
                                / "daten")) / "psi_gesundheit.json"
    jetzt = time.time()
    if not erzwingen:
        try:
            stand = json.loads(datei.read_text(encoding="utf-8"))
            if jetzt - stand.get("zeit", 0) < _PSI_GESUNDHEIT_GUELTIG:
                return bool(stand.get("ok"))
        except (OSError, ValueError):
            pass
    config = Config.load(user_agent=AUDIT_USER_AGENT)
    ok, grund = psi_schluessel_pruefen(config.psi_api_key, Client(config))
    try:
        datei.parent.mkdir(parents=True, exist_ok=True)
        datei.write_text(json.dumps({"zeit": jetzt, "ok": ok}), encoding="utf-8")
    except OSError:
        _LOG.warning("PSI-Gesundheit nicht speicherbar: %s", datei)
    if not ok:
        betreff, text = alarm.psi_text(grund)
        alarm.melden("psi_config_error", betreff, text)
    return ok


def _adresse_maskiert(adresse: str) -> str:
    """E-Mail-Adresse fürs Protokoll: `l***@beispiel.de` statt Klartext."""
    lokal, at, domain = (adresse or "").partition("@")
    if not at:
        return "***"
    return f"{lokal[:1]}***@{domain}"


def _audit_worker() -> None:
    """Arbeitet die Prüfaufträge nacheinander ab.

    Bewusst ein einzelner Worker: ein Scan erzeugt Last auf einer fremden
    Seite, mehrere gleichzeitig wären weder höflich noch nötig.
    """
    while True:
        domain, recipient, sprache, optionen = _audit_queue.get()
        try:
            report, summary, mail = _run_audit(domain, recipient, optionen)
            if _alarme_behandeln(domain, recipient, mail):
                _LOG.warning("Bericht für %s zurückgehalten", domain)
                continue
            _send_report_mail(recipient, domain, report, summary, mail)
            _LOG.info("Bericht für %s versendet (%s/100)", domain, summary["overall"])
        except Exception as exc:  # noqa: BLE001 - der Worker darf nie sterben
            _LOG.exception("Prüfung für %s fehlgeschlagen", domain)
            try:
                _send_failure_mail(recipient, domain, str(exc), sprache)
            except Exception:  # noqa: BLE001
                _LOG.exception("Fehlermeldung an %s nicht zustellbar",
                               _adresse_maskiert(recipient))
        finally:
            _audit_queue.task_done()


def _ensure_worker() -> None:
    global _worker
    with _worker_lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_audit_worker,
                                       name="audit-worker", daemon=True)
            _worker.start()


def _queue_audit(domain: str, recipient: str, client_ip: str = "",
                 sprache: str = sprachen.STANDARD,
                 optionen: dict | None = None) -> str:
    """Nimmt einen Prüfauftrag an; gibt die Bestätigung für die Seite zurück."""
    if not _smtp_configured():
        raise EingabeFehler("Der Versand ist derzeit nicht konfiguriert. "
                            "Bitte versuch es später erneut.",
                            "fehler.kein_versand")
    _assert_scannable(domain)
    for key in (f"ip:{client_ip}" if client_ip else "", f"mail:{recipient.lower()}"):
        if key and _rate_limited(key):
            raise EingabeFehler(
                f"Es sind maximal {AUDIT_MAX_PER_WINDOW} Prüfungen "
                f"pro Stunde möglich. Bitte später erneut versuchen.",
                "fehler.zu_viele", anzahl=AUDIT_MAX_PER_WINDOW)

    import auftraege
    import datenbank

    if datenbank.ist_konfiguriert():
        # Double-Opt-in (Sicherheitspruefung 17.10.2026): Der Auftrag steht
        # als "unbestaetigt" in der Datenbank; geprueft wird erst, wenn der
        # Empfaenger den Link in der Mail anklickt. Wer eine fremde Domain
        # eintippt, bekommt so nichts. Kein Rueckfall auf die Warteschlange
        # im Speicher - die kennt keine Bestaetigung.
        try:
            token = auftraege.formular_vormerken(domain, recipient, optionen)
        except auftraege.FormularGrenze as exc:
            raise EingabeFehler(str(exc), exc.schluessel, **exc.werte)
        except Exception:  # noqa: BLE001
            _LOG.exception("Formularanfrage fuer %s ging nicht in die Datenbank",
                           domain)
            raise EingabeFehler("Die Anfrage konnte gerade nicht angenommen "
                                "werden. Bitte versuch es später erneut.",
                                "fehler.warteschlange")
        link = (f"{SITE_URL}{sprachen.mit_praefix('/pruefung-bestaetigen', sprache)}"
                f"?t={token}")
        _send_bestaetigung_mail(recipient, domain, link, sprache)
        return sprachen.t("erfolg.bestaetigen", sprache,
                          domain=domain, empfaenger=recipient)

    _ensure_worker()
    try:
        _audit_queue.put_nowait((domain, recipient, sprache, optionen))
    except queue.Full:
        raise EingabeFehler("Es warten derzeit zu viele Prüfungen. "
                            "Bitte versuch es in einigen Minuten erneut.",
                            "fehler.warteschlange")
    return sprachen.t("erfolg.eingereicht", sprache,
                      domain=domain, empfaenger=recipient)


class KontingentAus(ValueError):
    """Das Tageskontingent ist aufgebraucht – mit der betroffenen Domain.

    Getrennt von ValueError, weil die Seite hier etwas anderes zeigt als
    bei einem Eingabefehler: kein „so nicht", sondern ein Angebot.
    """

    def __init__(self, meldung: str, domain: str):
        super().__init__(meldung)
        self.domain = domain


def _kopfzeile(wert: str) -> str:
    """Entfernt Steuerzeichen, die eine Mail-Kopfzeile aufbrechen könnten."""
    return re.sub(r"[\r\n\t]+", " ", wert or "").strip()


def _smtp_configured() -> bool:
    host = os.getenv("MAIL_HOST")
    user = os.getenv("MAIL_USER")
    password = os.getenv("MAIL_PASSWORD")
    return bool(host) and not (user and not password)


def _send_mail(recipient: str, subject: str, text: str, html_body: str,
               attachment: tuple[str, bytes] | None = None,
               reply_to: str = "", abmelden: str = "") -> None:
    """Verschickt eine Mail; wirft bei Fehlern, damit der Worker es protokolliert.

    Kopfzeilen und Versand kommen aus post.py: Absendername, Message-ID und
    Date auf der eigenen Domain, Envelope-From = MAIL_FROM. Steuerzeichen in
    Kopfzeilen werden dort entfernt (Header-Injection).
    """
    import post

    message = EmailMessage()
    post.kopf_setzen(message, subject, recipient, reply_to, abmelden)
    message.set_content(text)
    message.add_alternative(html_body, subtype="html")
    if attachment:
        filename, content = attachment
        message.add_attachment(content, maintype="application", subtype="pdf",
                               filename=filename)
    post.versenden(message)


def _mail_frame(inner: str) -> str:
    return f"""
        <html>
          <body style="font-family: Arial, sans-serif; background:#f8fafc; color:#0f172a; padding:24px;">
            <div style="max-width:640px; margin:0 auto; background:#fff; border-radius:16px; padding:24px; border:1px solid #e2e8f0;">
              {inner}
              <hr style="border:0; border-top:1px solid #e2e8f0; margin:24px 0;" />
              <p style="font-size:13px; color:#475569;">
                Diese Prüfung ist automatisiert und ersetzt kein manuelles Sicherheitsaudit.
                Unterstützen kannst du das Projekt per
                <a href="{PAYPAL_DONATE_URL}">PayPal</a>.
              </p>
            </div>
          </body>
        </html>
        """


def _subject(domain: str, summary: dict, verdict: str) -> str:
    """Betreff nennt den Entscheid, nicht nur eine Zahl – erkennbar, ohne zu
    alarmieren.

    Bleibt deutsch, und zwar bewusst: Der Rumpf dieser Mail kommt aus dem
    Pruefwerkzeug und ist deutsch, der Bericht im Anhang ebenfalls. Eine
    englische Betreffzeile ueber deutschem Inhalt waere schlechter als
    beides auf Deutsch. Wenn die 175 Befundtexte uebersetzt sind, kommt
    dieser Betreff mit."""
    blockers = summary["counts"].get("blocker", 0)
    if blockers:
        return (f"Website-Audit {domain} – {blockers} Blocker vor der Freigabe")
    if verdict == "PASS":
        return f"Website-Audit {domain} – freigegeben, {summary['overall']}/100"
    high = summary["counts"].get("high", 0)
    return (f"Website-Audit {domain} – {summary['overall']}/100, "
            f"{high} Punkte mit hoher Priorität")


def _send_report_mail(recipient: str, domain: str, report_pdf: bytes,
                      summary: dict, mail: dict, wiederkehrend: bool = False) -> None:
    # Wiederkehrende Prüfungen sind abbestellbar – dafür List-Unsubscribe.
    # Ein einzeln angeforderter Bericht ist eine Transaktionsmail und bekommt
    # den Kopf nicht.
    _send_mail(recipient, _subject(domain, summary, mail["verdict"]),
               mail["text"], mail["html"],
               attachment=(f"go-live-audit-{domain}.pdf", report_pdf),
               abmelden=f"{PORTAL_URL}/domains" if wiederkehrend else "")


def _send_failure_mail(recipient: str, domain: str, reason: str,
                       sprache: str = sprachen.STANDARD) -> None:
    """Die Sprache ist die der Seite, auf der das Formular stand.

    Sie reist mit dem Auftrag durch die Warteschlange – der Worker laeuft
    in einem eigenen Thread, wo von der Anfrage nichts mehr uebrig ist.
    """
    T = lambda k, **w: mailtexte.t(k, sprache, **w)  # noqa: E731
    safe_domain = html.escape(domain)
    text = (f'{T("fehlschlag.text", domain=domain)}\n\n'
            f'{T("fehlschlag.grund")} {reason}\n\n'
            f'{T("fehlschlag.ursache")}')
    inner = f"""
              <h1 style="margin-top:0;">{T("fehlschlag.h1", domain=safe_domain)}</h1>
              <p>{T("fehlschlag.analyse")}</p>
              <p style="color:#b91c1c;"><strong>{T("fehlschlag.grund")}</strong>
              {html.escape(reason)}</p>
              <p>{T("fehlschlag.ursache_html")}</p>
    """
    _send_mail(recipient, T("fehlschlag.betreff", domain=domain), text,
               _mail_frame(inner))


def _send_bestaetigung_mail(recipient: str, domain: str, link: str,
                            sprache: str = sprachen.STANDARD) -> None:
    """Der Link, mit dem der Empfaenger die Pruefung freigibt."""
    T = lambda k, **w: mailtexte.t(k, sprache, **w)  # noqa: E731
    safe_domain = html.escape(domain)
    text = (f'{T("optin.text", domain=domain)}\n\n{link}\n\n'
            f'{T("optin.gueltig")}\n\n{T("optin.nicht_du")}')
    inner = f"""
              <h1 style="margin-top:0;">{T("optin.h1", domain=safe_domain)}</h1>
              <p>{T("optin.text", domain=safe_domain)}</p>
              <p><a href="{html.escape(link)}" style="display:inline-block;padding:12px 18px;background:#0f172a;color:#fff;border-radius:8px;text-decoration:none;">{T("optin.knopf")}</a></p>
              <p style="font-size:13px;color:#475569;">{T("optin.gueltig")} {T("optin.nicht_du")}</p>
              <p style="font-size:12px;color:#64748b;word-break:break-all;">{html.escape(link)}</p>
    """
    _send_mail(recipient, T("optin.betreff", domain=domain), text,
               _mail_frame(inner))


def _bestaetigung_html(token: str, sprache: str, fehler: str = "",
                       erfolg: str = "", kauf_domain: str = "") -> str:
    """Die Seite hinter dem Link: zeigt Domain und einen Knopf (POST).

    Ein GET loest nichts aus – Mailprogramme und Virenscanner rufen Links
    vorab auf, und das darf keine Pruefung starten.
    """
    if erfolg or fehler:
        return _landing_page_html(sprache=sprache, success_msg=erfolg,
                                  form_error=fehler, kauf_domain=kauf_domain)
    import auftraege

    vorschau = auftraege.formular_vorschau(token)
    T = lambda k, **w: sprachen.t(k, sprache, **w)  # noqa: E731
    if vorschau is None:
        return _landing_page_html(sprache=sprache,
                                  form_error=T("optin.ungueltig"))
    ziel = sprachen.mit_praefix("/pruefung-bestaetigen", sprache)
    return _doc_page(T("optin.seite_titel"), f"""
        <p>{T("optin.seite_text", domain=html.escape(vorschau["domain"]),
              empfaenger=html.escape(vorschau["empfaenger"]))}</p>
        <form method="post" action="{ziel}">
          {_csrf_feld()}
          <input type="hidden" name="t" value="{html.escape(token)}">
          <button type="submit">{T("optin.seite_knopf")}</button>
        </form>
    """, pfad="/pruefung-bestaetigen", sprache=sprache)


def _phase_cards_html(sprache: str = sprachen.STANDARD) -> str:
    """Baut die fünf Phasenkarten aus LANDING_PHASES.

    Die Beispielbefunde stecken in einem <details>: Fünf Karten mit je vier
    aufgeklappten Zeilen ergaben auf dem Telefon eine Kolonne, durch die man
    nur noch scrollt. Zugeklappt bleibt sichtbar, worum es geht – Fenster,
    Ziel und Anzahl.
    """
    cards = []
    im_beispiel = landingtexte.beschriftung("phase.im_beispiel", sprache)
    befunde = landingtexte.beschriftung("phase.befunde", sprache)
    for phase in landingtexte.phasen(sprache, LANDING_PHASES):
        items = "".join(f"<li>{html.escape(i)}</li>" for i in phase["items"])
        cards.append(f"""
          <article class="phase">
            <header>
              <h3>{html.escape(phase["name"])}</h3>
              <p class="window">{html.escape(phase["window"])}</p>
            </header>
            <p class="goal">{html.escape(phase["goal"])}</p>
            <p class="hint">{html.escape(phase["count"])} {im_beispiel}</p>
            <details class="mehr">
              <summary>{befunde}</summary>
              <ul class="items">{items}</ul>
            </details>
          </article>""")
    return "".join(cards)


def _landing_page_html(form_error: str | None = None, success_msg: str | None = None,
                       kauf_domain: str | None = None,
                       sprache: str = sprachen.STANDARD) -> str:
    """kauf_domain: Das Tageskontingent ist aufgebraucht – dann steht unter
    der Fehlermeldung das Angebot, weitere Prüfungen zu kaufen. Als eigener
    Parameter und nicht als HTML in der Fehlermeldung: `form_error` wird
    escapt, und das soll so bleiben."""
    sprache = sprachen.normalisieren(sprache)
    error_box = "" if not form_error else f'<div class="error" role="alert">{html.escape(form_error)}</div>'
    if kauf_domain and bezahlung.aktiv():
        angebot = sprachen.t(
            "kauf.angebot", sprache, anzahl=bezahlung.PRUEFUNGEN_JE_KAUF,
            preis=html.escape(bezahlung.preis_text()),
            domain=html.escape(kauf_domain))
        sofort = sprachen.t("kauf.sofort", sprache,
                            widerruf=sprachen.seiten_link("/widerruf", sprache))
        error_box += (
            '<div class="kaufbox">'
            f'<p>{angebot}</p>'
            # mit_praefix und nicht seiten_link: /kaufen ist keine Seite,
            # sondern ein Absendeziel. Es steht in ENGLISCH_FERTIG und muss
            # das Praefix bekommen, damit die Antwort englisch bleibt.
            f'<form method="post" action="{sprachen.mit_praefix("/kaufen", sprache)}">'
            f'{_csrf_feld()}'
            f'<input type="hidden" name="domain" value="{html.escape(kauf_domain)}">'
            f'<label class="zustimmung"><input type="checkbox" name="sofort" '
            f'value="ja" required> {sofort}</label>'
            f'<button type="submit" class="btn primary">'
            f'{html.escape(sprachen.t("kauf.knopf", sprache))}</button>'
            f'</form></div>')
    elif kauf_domain:
        error_box += ('<div class="kaufbox"><p>'
                      f'{html.escape(sprachen.t("kauf.nicht_buchbar", sprache))}'
                      '</p></div>')
    success_box = "" if not success_msg else f'<div class="status" role="status">{html.escape(success_msg)}</div>'
    phase_cards = _phase_cards_html(sprache)
    topbar = _topbar("/", sprache)
    theme_script = THEME_SCRIPT
    # Durchgehend seiten_link statt mit_praefix: Es setzt das Praefix nur,
    # wo es die Seite auf Englisch wirklich gibt. Mit mit_praefix zeigte die
    # Fusszeile der englischen Startseite bis zum 2026-08-25 auf
    # /en/datenschutz, /en/nutzungsbedingungen und /en/system-audit - drei
    # Adressen, die es nicht gab.
    p_start = sprachen.seiten_link("/", sprache)
    p_hilfe = sprachen.seiten_link("/hilfe", sprache)
    p_kontakt = sprachen.seiten_link("/kontakt", sprache)
    p_datenschutz = sprachen.seiten_link("/datenschutz", sprache)
    p_nutzung = sprachen.seiten_link("/nutzungsbedingungen", sprache)
    p_widerruf = sprachen.seiten_link("/widerruf", sprache)
    p_impressum = sprachen.seiten_link("/impressum", sprache)
    p_systemaudit = sprachen.seiten_link("/system-audit", sprache)
    T = landingtexte.texte(
        sprache,
        seiten=AUDIT_MAX_PAGES,
        datenschutz=p_datenschutz,
        systemaudit=p_systemaudit,
        portal=_portal_link("", sprache),
        beispiel=BEISPIEL_REPORT,
        mail=ANBIETER["mail"],
        stand=RECHTSSTAND,
        anzahl=bezahlung.PRUEFUNGEN_JE_KAUF,
        preis=html.escape(bezahlung.preis_text()),
    )
    # Die Sprache des Reports, vorbelegt mit der Sprache der Seite. Solange
    # der Report nur eine Sprache kann, entfaellt die Auswahl ganz.
    if len(REPORTSPRACHEN) > 1:
        optionen = "".join(
            '<option value="{0}"{1}>{2}</option>'.format(
                kuerzel, " selected" if kuerzel == sprache else "",
                html.escape(T[f"sprache.{kuerzel}"]))
            for kuerzel in REPORTSPRACHEN)
        sprachwahl = f"""<div class="reportsprache">
                  <label for="sprache">{T['scan.reportsprache']}</label>
                  <select id="sprache" name="sprache"
                          aria-describedby="sprache-hint">{optionen}</select>
                  <p class="field-hint" id="sprache-hint">{T['scan.reportsprache_hinweis']}</p>
                </div>"""
    else:
        sprachwahl = ""
    import optionenformular
    optionen_feld = optionenformular.feld(sprache)
    return f"""
    <!doctype html>
    <html lang="{sprachen.HTML_LANG[sprache]}">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>{HOME_TITEL}</title>
      {FAVICON_LINKS}
      {_head_meta(HOME_TITEL, META_BESCHREIBUNG, "/", sprache)}
      <script type="application/ld+json">{_jsonld()}</script>
      <style>
        /* Hell ist der Standard. Dunkel gibt es nur über den Umschalter,
           deshalb bewusst kein prefers-color-scheme. Kontraste geprüft:
           Fließtext #41464d auf #ffffff 9.0:1, Links #0369a1 auf #ffffff
           5.9:1, weiße Schrift auf dem Knopf #0369a1 ebenfalls 5.9:1. */
        {TOKENS_CSS}
        * {{ box-sizing: border-box; }}
        body {{ margin:0; font-family: Arial, Helvetica, sans-serif; background:var(--plane);
                color:var(--ink-2); line-height:1.65; }}
        a {{ color:var(--link); }}
        a:hover {{ color:var(--link-hover); }}
        h1, h2, h3, h4 {{ color:var(--ink); line-height:1.2; }}

        /* Kopfleiste mit Sprungmarken */
        .topbar {{ position:sticky; top:0; z-index:20; background:var(--plane);
                   border-bottom:1px solid var(--line); }}
        .topbar-inner {{ max-width:1180px; margin:0 auto; padding:10px 20px;
                         display:flex; align-items:center; gap:14px; flex-wrap:wrap; }}
        .topbar .brand {{ font-weight:700; color:var(--ink); text-decoration:none;
                          font-size:1.02rem; margin-right:auto; }}
        /* Nur auf schmalen Schirmen sichtbar, siehe Medienabfrage unten. */
        .mobil-konto {{ display:none; }}
        .topnav {{ display:flex; gap:2px; flex-wrap:wrap; }}
        .topnav a {{ font-size:0.9rem; text-decoration:none; color:var(--ink-2);
                     padding:6px 10px; border-radius:999px; }}
        .topnav a:hover {{ background:var(--surface-2); color:var(--ink); }}
        .topbar .btn.small {{ padding:7px 14px; font-size:0.9rem; }}
        .theme-toggle {{ border:1px solid var(--line-strong); background:var(--surface);
                         color:var(--ink-2); border-radius:999px; padding:6px 13px;
                         font:inherit; font-size:0.88rem; cursor:pointer; width:auto; }}
        .theme-toggle:hover {{ color:var(--ink); }}
        {sprachen.UMSCHALTER_CSS}

        .container {{ max-width:1180px; margin:0 auto; padding:44px 20px 80px; }}
        .hero {{ display:grid; grid-template-columns:1.05fr 0.95fr; gap:36px; align-items:start; }}
        /* Formular, Zusicherung und der sekundaere Weg stehen in einer
           Spalte: So folgen sie auch auf dem Telefon direkt aufeinander,
           statt dass die Erklaerung den Scan nach unten schiebt. */
        .hero-scan .cta-row {{ margin-top:14px; }}
        .eyebrow {{ display:inline-block; background:var(--surface-2); color:var(--link);
                    border:1px solid var(--line-strong); border-radius:999px; padding:6px 12px;
                    font-size:12px; letter-spacing:0.08em; text-transform:uppercase; }}
        h1 {{ font-size:clamp(1.95rem, 4vw, 3rem); margin:18px 0 16px; max-width:16ch; }}
        p.lead {{ color:var(--ink-2); font-size:1.08rem; line-height:1.7; max-width:60ch; }}
        /* Die Zusicherungen stehen als eine Zeile unter dem Formular und
           beantworten die drei Fragen, die sonst vom Absenden abhalten. */
        p.reassure {{ margin:16px 0 0; color:var(--ink-3); font-size:0.92rem; }}
        p.reassure b {{ color:var(--ink-2); font-weight:700; }}
        .cta-row {{ display:flex; flex-wrap:wrap; gap:12px; margin-top:24px; }}
        .btn {{ display:inline-flex; align-items:center; justify-content:center;
                border-radius:11px; padding:13px 20px; text-decoration:none; font-weight:700; }}
        .btn.primary {{ background:var(--cta); color:var(--cta-ink); }}
        .btn.primary:hover {{ background:var(--link-hover); color:var(--cta-ink); }}
        .btn.secondary {{ background:var(--surface); border:1px solid var(--line-strong);
                          color:var(--link); }}
        .btn.secondary:hover {{ background:var(--surface-2); }}
        /* Die Formularkarte ist das dominante Element der ersten
           Bildschirmhöhe – deshalb kräftigerer Rand als bei den übrigen
           Karten der Seite. */
        .card {{ background:var(--surface); border:1px solid var(--line); border-radius:18px;
                 padding:24px; }}
        .card.scan {{ border:2px solid var(--line-strong); background:var(--plane); }}
        .card.scan h2 {{ font-size:1.3rem; margin:0 0 4px; }}
        .card.scan .field-hint.oben {{ margin:0 0 18px; }}
        .form-grid {{ display:grid; gap:16px; }}
        label {{ display:block; font-weight:700; margin-bottom:8px; color:var(--ink); }}
        input[type=text], input[type=email], select, textarea {{
          width:100%; border:1px solid var(--line-strong); background:var(--plane);
          color:var(--ink); border-radius:11px; padding:13px 15px; font-size:1rem;
          font-family:inherit; }}
        textarea {{ min-height:130px; resize:vertical; }}
        button[type=submit] {{ width:100%; border:none; border-radius:11px;
          background:var(--cta); color:var(--cta-ink); font-size:1rem; font-weight:700;
          padding:15px 20px; cursor:pointer; }}
        button[type=submit]:hover {{ background:var(--link-hover); }}
        .field-hint {{ margin:6px 0 0; color:var(--ink-3); font-size:0.86rem; line-height:1.5;
                       max-width:60ch; }}
        .consent {{ display:flex; gap:10px; align-items:flex-start; }}
        .consent input {{ width:20px; height:20px; flex:none; margin-top:2px; }}
        .consent label {{ font-weight:400; color:var(--ink-2); line-height:1.55;
                          font-size:0.92rem; margin:0; }}
        .grid-3 {{ display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:18px;
                   margin-top:24px; }}
        /* Zwei Spalten statt drei: Die beiden Wege stehen sich gegenueber,
           eine dritte Spalte gaebe es nicht. */
        .grid-3.zwei {{ grid-template-columns:repeat(2, minmax(0,1fr)); }}
        .mini .btn {{ margin-top:14px; }}
        .mini {{ background:var(--surface); border:1px solid var(--line); border-radius:16px;
                 padding:20px; }}
        .mini h3 {{ margin-top:0; font-size:1.05rem; }}
        .mini p {{ margin:10px 0 0; }}
        .mini ul {{ margin:12px 0 0 18px; padding:0; line-height:1.75; }}
        .mini li {{ margin:6px 0; }}
        .status {{ margin-top:18px; background:var(--ok-bg); color:var(--ok-ink);
                   border:1px solid var(--ok-line); border-radius:11px; padding:13px 15px; }}
        .kaufbox {{ margin-top:14px; background:var(--surface-2);
          border:1px solid var(--line); border-radius:14px; padding:16px 18px; }}
        .kaufbox p {{ margin:0 0 12px; }}
        .kaufbox .zustimmung {{ display:flex; gap:9px; align-items:flex-start;
          font-size:0.9rem; color:var(--ink-2); margin-bottom:12px; }}
        .kaufbox .zustimmung input {{ margin-top:3px; flex:none; }}
        .error {{ margin-top:18px; background:var(--err-bg); color:var(--err-ink);
                  border:1px solid var(--err-line); border-radius:11px; padding:13px 15px; }}
        /* Bewusst nicht in der Akzentfarbe: Die Spende ist kein Handlungsziel
           der Seite und soll sich vom Scan-Knopf unterscheiden. Dunkle
           Schrift auf dem Gold der Marke, Kontrast 11.6:1.
           inline-flex statt inline-block, seit er in der Knopfreihe unter
           dem Formular steht: Sonst sitzt er dort einen Hauch tiefer als
           der Knopf daneben, weil die beiden anders ausgerichtet sind. */
        .paypal {{ display:inline-flex; align-items:center; background:#ffc439;
                   border:1px solid #e0a800; color:#0b0b0b;
                   text-decoration:none; border-radius:11px; padding:11px 17px; font-weight:700; }}
        .paypal:hover {{ background:#f0b429; color:#0b0b0b; }}
        .hint {{ color:var(--ink-3); font-size:0.86rem; line-height:1.55; }}
        .ohne-abstand {{ margin-top:0; }}
        .abstand-oben {{ margin-top:10px; }}

        .section {{ margin-top:76px; }}
        .section > h2 {{ font-size:clamp(1.5rem, 3vw, 2.1rem); margin:0 0 10px; max-width:24ch; }}
        .section > p.intro {{ color:var(--ink-2); font-size:1.05rem; max-width:70ch; margin:0 0 24px; }}
        .section > p.nachtrag {{ color:var(--ink-2); max-width:70ch; margin:24px 0 0; }}

        /* Der Beleg-Auszug: nachgebaut aus dem Beispiel-Report, damit man
           die Form eines Befundes sieht, ohne die Seite zu verlassen. */
        .excerpt {{ margin-top:24px; background:var(--surface); border:1px solid var(--line);
                    border-radius:16px; overflow:hidden; max-width:70ch; }}
        .excerpt-head {{ display:flex; flex-wrap:wrap; gap:6px 16px; align-items:baseline;
                         padding:14px 20px; border-bottom:1px solid var(--line);
                         background:var(--surface-2); font-size:0.9rem; color:var(--ink-3); }}
        .excerpt-head b {{ color:var(--ink); font-size:1rem; }}
        .excerpt-body {{ padding:18px 20px; }}
        .excerpt-body h3 {{ margin:10px 0 6px; font-size:1.05rem; }}
        .excerpt-body p {{ margin:0; }}
        .badge {{ display:inline-block; border-radius:999px; padding:3px 11px; font-size:0.74rem;
                  font-weight:700; letter-spacing:0.05em; text-transform:uppercase;
                  background:var(--err-bg); color:var(--err-ink); border:1px solid var(--err-line); }}
        .excerpt dl {{ margin:16px 0 0; }}
        .excerpt dt {{ font-size:0.72rem; letter-spacing:0.09em; text-transform:uppercase;
                       color:var(--ink-3); margin-top:14px; }}
        .excerpt dd {{ margin:4px 0 0; color:var(--ink-2); }}
        .excerpt-meta {{ margin:18px 0 0; padding-top:12px; border-top:1px solid var(--line);
                         color:var(--ink-3); font-size:0.84rem; }}

        /* Aufklappbar statt weggelassen: Was unten steht, ist belegpflichtig
           und darf nicht verschwinden – es muss nur nicht sofort im Weg
           stehen. Die Zusammenfassung ist ein Touch-Ziel von 46 px. */
        details.mehr {{ margin-top:18px; }}
        details.mehr > summary {{ cursor:pointer; font-weight:700; color:var(--link);
                                  list-style:none; padding:10px 0; }}
        details.mehr > summary::-webkit-details-marker {{ display:none; }}
        details.mehr > summary::before {{ content:"+ "; }}
        details.mehr[open] > summary::before {{ content:"– "; }}
        details.mehr[open] > summary {{ margin-bottom:4px; }}
        details.mehr ul {{ margin:0 0 0 18px; padding:0; line-height:1.7; max-width:70ch; }}
        details.mehr li {{ margin:6px 0; }}

        .phases {{ display:grid; grid-template-columns:repeat(5, minmax(0,1fr)); gap:12px; }}
        .phase {{ background:var(--surface); border:1px solid var(--line); border-radius:14px;
                  padding:16px; font-size:0.86rem; }}
        .phase h3 {{ margin:0; font-size:0.98rem; }}
        .phase .window {{ margin:4px 0 10px; color:var(--link); font-size:0.82rem; }}
        .phase .goal {{ color:var(--ink-2); line-height:1.55; margin:0 0 10px; }}
        .phase .items {{ margin:6px 0 0 16px; padding:0; line-height:1.5; }}
        .phase .items li {{ margin-bottom:6px; }}
        .phase .hint {{ margin:0; }}
        .phase details.mehr {{ margin-top:6px; }}
        .phase details.mehr > summary {{ font-size:0.86rem; padding:9px 0; }}
        .calc {{ margin-top:22px; background:var(--surface); border:1px solid var(--line);
                 border-radius:14px; padding:18px 20px; color:var(--ink-2); max-width:70ch; }}
        .calc strong {{ color:var(--ink); }}
        .calc p {{ margin:0 0 10px; }}
        .calc p:last-child {{ margin-bottom:0; }}

        .steps {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(230px,1fr));
                  gap:16px; list-style:none; margin:0; padding:0; }}
        .steps li {{ background:var(--surface); border:1px solid var(--line);
                     border-radius:14px; padding:18px; }}
        .steps .step {{ display:inline-flex; align-items:center; justify-content:center;
                        width:30px; height:30px; border-radius:999px; background:var(--surface-2);
                        border:1px solid var(--line-strong); color:var(--link);
                        font-weight:700; margin-bottom:10px; }}
        .steps h3 {{ margin:0 0 6px; font-size:1.02rem; }}
        .steps p {{ margin:0; color:var(--ink-2); }}
        code {{ background:var(--surface-2); border:1px solid var(--line);
                border-radius:5px; padding:1px 5px; font-size:0.92em;
                overflow-wrap:anywhere; }}
        details.optionen {{ border:1px solid var(--line); border-radius:12px;
                            padding:10px 14px; background:var(--surface); }}
        details.optionen summary {{ cursor:pointer; font-weight:600; }}
        details.optionen fieldset {{ border:0; padding:0; margin:12px 0 0; }}
        details.optionen legend {{ font-weight:600; margin-bottom:6px; }}
        .optionen-wahl {{ display:block; margin:4px 0; font-weight:400; }}
        .optionen-frage {{ margin:8px 0; }}
        .optionen-frage select {{ width:100%; }}
        .honest {{ margin-top:20px; border-left:3px solid var(--link); padding:4px 0 4px 16px;
                   color:var(--ink-2); max-width:70ch; }}

        footer.legal {{ margin-top:72px; border-top:1px solid var(--line); padding-top:20px;
                        color:var(--ink-3); font-size:0.92rem; }}
        footer.legal p {{ max-width:70ch; }}

        a:focus-visible, button:focus-visible, input:focus-visible, textarea:focus-visible,
        select:focus-visible, summary:focus-visible {{ outline:3px solid var(--link); outline-offset:2px; }}
        .skip {{ position:absolute; left:-9999px; top:0; background:var(--ink); color:var(--plane);
                 padding:12px 18px; border-radius:0 0 12px 0; font-weight:700; z-index:30; }}
        .skip:focus {{ left:0; }}
        @media (prefers-reduced-motion: reduce) {{ * {{ animation:none !important;
                 transition:none !important; scroll-behavior:auto !important; }} }}
        @media (max-width: 1100px) {{ .phases {{ grid-template-columns:repeat(2, minmax(0,1fr)); }} }}
        @media (max-width: 900px) {{
          .hero, .grid-3 {{ grid-template-columns:1fr; }}
          /* Auf schmalen Geraeten kommt das Formular vor die Aufzaehlung der
             Zusicherungen – oben soll der Scan stehen, nicht die Erklaerung. */
          .hero {{ gap:24px; }}
          h1 {{ max-width:none; }}
        }}
        @media (max-width: 640px) {{
          .phases {{ grid-template-columns:1fr; }}
          .container {{ padding:30px 16px 56px; }}
          .topbar-inner {{ padding:10px 16px; gap:10px; }}
          /* Auf schmalen Schirmen nur kleiner Text: Die Pillen sahen aus
             wie Knoepfe und konkurrierten mit denen daneben. */
          .topnav {{ order:3; width:100%; overflow-x:auto; flex-wrap:nowrap;
                     gap:0; }}
          .topnav a {{ white-space:nowrap; background:none; padding:4px 9px;
                       font-size:0.82rem; border-radius:0; }}
          .topnav a:hover {{ background:none; text-decoration:underline; }}
          /* Anmelden und Konto anlegen wandern unter das Formular: Ganz oben
             standen sie vor dem, weswegen jemand die Seite oeffnet. */
          .topbar .btn.small {{ display:none; }}
          .mobil-konto {{ display:flex; gap:10px; margin-top:16px; }}
          .mobil-konto .btn {{ flex:1; }}
          .section {{ margin-top:48px; }}
          .card {{ padding:20px 18px; }}
          .cta-row {{ flex-direction:column; }}
          .cta-row .btn {{ width:100%; }}
          p.lead {{ font-size:1rem; }}
          .mini, .steps li {{ padding:18px 16px; }}
          .excerpt-body {{ padding:16px; }}
          .excerpt-head {{ padding:12px 16px; }}
          footer.legal {{ margin-top:48px; }}
        }}
        @media (max-width: 380px) {{
          .container {{ padding:24px 13px 48px; }}
          .phase {{ padding:14px 13px; }}
        }}
      </style>
    </head>
    <body>
      <a class="skip" href="#inhalt">{T['skip']}</a>
      {topbar}
      <main class="container" id="inhalt">
        <div class="hero">
          <div>
            <p class="eyebrow">{T['eyebrow']}</p>
            <h1>{T['h1']}</h1>
            <p class="lead">{T['lead']}</p>
          </div>
          <div class="hero-scan">
          <div class="card scan" id="anfrage">
            <h2 class="ohne-abstand">{T['scan.titel']}</h2>
            <p class="field-hint oben">{T['scan.ein_scan']}</p>
            <form method="post" action="{p_start}">
              {_csrf_feld()}
              <div class="form-grid">
                <div>
                  <label for="domain">{T['scan.domain']}</label>
                  <input id="domain" name="domain" type="text" placeholder="beispiel.de" required>
                </div>
                <div>
                  <label for="email">{T['scan.email']}</label>
                  <input id="email" name="email" type="email" placeholder="du@beispiel.de"
                         aria-describedby="email-hint" required>
                  <p class="field-hint" id="email-hint">{T['scan.email_hinweis']}</p>
                </div>
                <div class="consent">
                  <input id="consent" name="consent" type="checkbox" value="ja" required>
                  <label for="consent">{T['scan.consent']}</label>
                </div>
                {optionen_feld}
                {sprachwahl}
                <button type="submit">{T['scan.absenden']}</button>
              </div>
            </form>
            {error_box}
            {success_box}
          </div>
          <p class="reassure">{T['scan.reassure']}</p>
          <!-- Auf schmalen Schirmen stehen Anmelden und Konto anlegen hier
             statt in der Kopfleiste - nach dem Formular, nicht davor. -->
          <div class="mobil-konto">
            <a class="btn primary" href="{_portal_link('/anmelden', sprache)}">{T['scan.anmelden']}</a>
            <a class="btn primary" href="{_portal_link('/registrieren', sprache)}">{T['scan.registrieren']}</a>
          </div>
          </div>
        </div>

        <p class="honest">{T['honest.oben']}</p>

        <section class="section" id="report">
          <h2>{T['report.h2']}</h2>
          <p class="intro">{T['report.intro']}</p>
          <div class="grid-3">
            <div class="mini">
              <h3>{T['report.status.h3']}</h3>
              <p>{T['report.status.p']}</p>
            </div>
            <div class="mini">
              <h3>{T['report.prio.h3']}</h3>
              <p>{T['report.prio.p']}</p>
            </div>
            <div class="mini">
              <h3>{T['report.massnahmen.h3']}</h3>
              <p>{T['report.massnahmen.p']}</p>
            </div>
          </div>
          <details class="mehr">
            <summary>{T['report.mehr']}</summary>
            <ul>
              <li>{T['report.li1']}</li>
              <li>{T['report.li2']}</li>
              <li>{T['report.li3']}</li>
              <li>{T['report.li4']}</li>
              <li>{T['report.li5']}</li>
              <li>{T['report.li6']}</li>
              <li>{T['report.li7']}</li>
              <li>{T['report.li8']}</li>
              <li>{T['report.li9']}</li>
            </ul>
          </details>
        </section>

        <section class="section" id="beispiel">
          <h2>{T['beispiel.h2']}</h2>
          <p class="intro">{T['beispiel.intro']}</p>
          <div class="excerpt">
            <p class="excerpt-head">{T['beispiel.kopf']}</p>
            <div class="excerpt-body">
              <p class="badge">{T['beispiel.badge']}</p>
              <h3>{T['beispiel.befund']}</h3>
              <p>{T['beispiel.befund_p']}</p>
              <dl>
                <dt>{T['beispiel.dt_beleg']}</dt>
                <dd>{T['beispiel.dd_beleg']}</dd>
                <dt>{T['beispiel.dt_empfehlung']}</dt>
                <dd>{T['beispiel.dd_empfehlung']}</dd>
              </dl>
              <p class="excerpt-meta">{T['beispiel.meta']}</p>
            </div>
          </div>
          <div class="cta-row">
            <a class="btn secondary" href="{BEISPIEL_REPORT}">{T['beispiel.knopf']}</a>
          </div>
        </section>

        <section class="section" id="pruefung">
          <h2>{T['pruefung.h2']}</h2>
          <p class="intro">{T['pruefung.intro']}</p>
          <div class="grid-3">
            <div class="mini">
              <h3>{T['pruefung.sicherheit.h3']}</h3>
              <p>{T['pruefung.sicherheit.p']}</p>
            </div>
            <div class="mini">
              <h3>{T['pruefung.pfade.h3']}</h3>
              <p>{T['pruefung.pfade.p']}</p>
            </div>
            <div class="mini">
              <h3>{T['pruefung.datenschutz.h3']}</h3>
              <p>{T['pruefung.datenschutz.p']}</p>
            </div>
            <div class="mini">
              <h3>{T['pruefung.seo.h3']}</h3>
              <p>{T['pruefung.seo.p']}</p>
            </div>
            <div class="mini">
              <h3>{T['pruefung.geo.h3']}</h3>
              <p>{T['pruefung.geo.p']}</p>
            </div>
            <div class="mini">
              <h3>{T['pruefung.performance.h3']}</h3>
              <p>{T['pruefung.performance.p']}</p>
            </div>
            <div class="mini">
              <h3>{T['pruefung.mail.h3']}</h3>
              <p>{T['pruefung.mail.p']}</p>
            </div>
            <div class="mini">
              <h3>{T['pruefung.a11y.h3']}</h3>
              <p>{T['pruefung.a11y.p']}</p>
            </div>
            <div class="mini">
              <h3>{T['pruefung.betrieb.h3']}</h3>
              <p>{T['pruefung.betrieb.p']}</p>
            </div>
          </div>
          <p class="honest">{T['pruefung.honest']}</p>
          <details class="mehr">
            <summary>{T['pruefung.ladezeit.summary']}</summary>
            <p class="intro">{T['pruefung.ladezeit.p']}</p>
          </details>
        </section>

        <section class="section" id="ablauf">
          <h2>{T['ablauf.h2']}</h2>
          <ol class="steps">
            <li>
              <span class="step" aria-hidden="true">1</span>
              <h3>{T['ablauf.1.h3']}</h3>
              <p>{T['ablauf.1.p']}</p>
            </li>
            <li>
              <span class="step" aria-hidden="true">2</span>
              <h3>{T['ablauf.2.h3']}</h3>
              <p>{T['ablauf.2.p']}</p>
            </li>
            <li>
              <span class="step" aria-hidden="true">3</span>
              <h3>{T['ablauf.3.h3']}</h3>
              <p>{T['ablauf.3.p']}</p>
            </li>
            <li>
              <span class="step" aria-hidden="true">4</span>
              <h3>{T['ablauf.4.h3']}</h3>
              <p>{T['ablauf.4.p']}</p>
            </li>
          </ol>
        </section>

        <section class="section" id="wege">
          <h2>{T['wege.h2']}</h2>
          <div class="grid-3 zwei">
            <div class="mini">
              <h3>{T['wege.einmal.h3']}</h3>
              <p>{T['wege.einmal.p']}</p>
              <p class="hint abstand-oben">{T['wege.einmal.hint']}</p>
              <a class="btn secondary" href="#anfrage">{T['wege.einmal.knopf']}</a>
            </div>
            <div class="mini">
              <h3>{T['wege.konto.h3']}</h3>
              <p>{T['wege.konto.p']}</p>
              <ul>
                <li>{T['wege.konto.li1']}</li>
                <li>{T['wege.konto.li2']}</li>
                <li>{T['wege.konto.li3']}</li>
                <li>{T['wege.konto.li4']}</li>
                <li>{T['wege.konto.li5']}</li>
                <li>{T['wege.konto.li6']}</li>
              </ul>
              <a class="btn primary" href="{_portal_link('/registrieren', sprache)}">{T['wege.konto.knopf']}</a>
            </div>
          </div>
        </section>

        <section class="section" id="umsetzung">
          <h2>{T['umsetzung.h2']}</h2>
          <p class="intro">{T['umsetzung.intro']}</p>
          <p class="honest">{T['umsetzung.honest']}</p>
          <p class="nachtrag">{T['umsetzung.nachtrag']}</p>
        </section>

        <section class="section" id="backend">
          <h2>{T['backend.h2']}</h2>
          <p class="intro">{T['backend.intro']}</p>
          <div class="grid-3">
            <div class="mini">
              <h3>{T['backend.zusatz.h3']}</h3>
              <ul>
                <li>{T['backend.zusatz.li1']}</li>
                <li>{T['backend.zusatz.li2']}</li>
                <li>{T['backend.zusatz.li3']}</li>
                <li>{T['backend.zusatz.li4']}</li>
                <li>{T['backend.zusatz.li5']}</li>
              </ul>
            </div>
            <div class="mini">
              <h3>{T['backend.systeme.h3']}</h3>
              <ul>
                <li>{T['backend.systeme.li1']}</li>
                <li>{T['backend.systeme.li2']}</li>
                <li>{T['backend.systeme.li3']}</li>
                <li>{T['backend.systeme.li4']}</li>
              </ul>
              <p class="hint abstand-oben">{T['backend.systeme.hint']}</p>
            </div>
            <div class="mini">
              <h3>{T['backend.umgang.h3']}</h3>
              <ul>
                <li>{T['backend.umgang.li1']}</li>
                <li>{T['backend.umgang.li2']}</li>
                <li>{T['backend.umgang.li3']}</li>
                <li>{T['backend.umgang.li4']}</li>
                <li>{T['backend.umgang.li5']}</li>
              </ul>
            </div>
          </div>
          <div class="calc">
            <p>{T['backend.calc']}</p>
          </div>
        </section>

        <section class="section" id="phasen">
          <h2>{T['phasen.h2']}</h2>
          <p class="intro">{T['phasen.intro']}</p>
          <div class="phases">{phase_cards}</div>
        </section>

        <section class="section" id="preise">
          <h2>{T['preise.h2']}</h2>
          <p class="intro">{T['preise.intro']}</p>
          <div class="calc">
            <p>{T['preise.kontingent']}</p>
            <p>{T['preise.grenze']}</p>
          </div>
          <div class="cta-row">
            <a class="btn secondary" href="#anfrage">{T['preise.knopf']}</a>
          </div>
        </section>

        <footer class="legal">
          <p>{T['fuss.rechtsstand']}</p>
          <p>{T['fuss.zahlen']}</p>
          <p><a href="{_portal_link('', sprache)}">{T['fuss.portal']}</a> ·
            <a href="{p_systemaudit}">{T['fuss.systemaudit']}</a> ·
            <a href="{p_hilfe}">{T['fuss.hilfe']}</a> ·
            <a href="{p_kontakt}">{T['fuss.kontakt']}</a> ·
            <a href="{p_datenschutz}">{T['fuss.datenschutz']}</a> ·
            <a href="{p_nutzung}">{T['fuss.nutzungsbedingungen']}</a> ·
            <a href="{p_widerruf}">{T['fuss.widerruf']}</a> ·
            <a href="{p_impressum}">{T['fuss.impressum']}</a> ·
            <a href="{BEISPIEL_REPORT}">{T['fuss.beispiel']}</a></p>
          <p>{ANBIETER["name"]} · {ANBIETER["strasse"]} · {ANBIETER["ort"]} ·
            <a href="mailto:{ANBIETER["mail"]}">{ANBIETER["mail"]}</a></p>
        </footer>
      </main>
      {theme_script}
      {matomo.schnipsel()}
    </body>
    </html>
    """


# Der Umschalter merkt sich die Wahl; ohne Wahl bleibt es hell. Kein
# prefers-color-scheme, weil hell ausdrücklich der Standard ist.
THEME_JS = """
(function () {
  var key = 'wsa-theme';
  var knopf = document.getElementById('theme-toggle');
  function setzen(modus) {
    document.documentElement.setAttribute('data-theme', modus);
    knopf.textContent = modus === 'dark' ? 'Hell' : 'Dunkel';
    knopf.setAttribute('aria-pressed', modus === 'dark' ? 'true' : 'false');
  }
  var gespeichert = 'light';
  try { gespeichert = localStorage.getItem(key) || 'light'; } catch (e) {}
  setzen(gespeichert);
  knopf.addEventListener('click', function () {
    var neu = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem(key, neu); } catch (e) {}
    setzen(neu);
  });
})();
"""
THEME_SCRIPT = f"<script>{THEME_JS}</script>"

# Beschriftet aus der Sicht dessen, der die Seite zum ersten Mal sieht:
# „Audit Start" als Beschriftung, „Der Report" statt der internen
# Produktsprache. Die Sprungmarken #anfrage und #backend bleiben, weil das
# Portal und die Hilfeseite darauf verweisen.
# Seit der Zweisprachigkeit stehen hier Schluessel statt Beschriftungen; die
# Texte liegen in sprachen.py nebeneinander, damit beim Aendern auffaellt,
# wenn eine Sprache stehen bleibt.
# Kurze Beschriftungen, seit dem 2026-08-25: Neun Punkte mit teils vier
# Woertern brauchten auf mittleren Schirmen zwei Zeilen. „Ablauf" ist dabei
# herausgefallen - der Abschnitt bleibt, nur der Menuepunkt entfaellt.
MENU = [
    ("/#anfrage", "menue.anfrage"),
    ("/#report", "menue.report"),
    ("/#wege", "menue.wege"),
    ("/#preise", "menue.preise"),
    ("/#backend", "menue.backend"),
    (BEISPIEL_REPORT, "menue.beispiel"),
    ("/hilfe", "menue.hilfe"),
    ("/kontakt", "menue.kontakt"),
]


def _topbar(aktiv: str = "", sprache: str = sprachen.STANDARD) -> str:
    """Kopfleiste mit Sprungmarken, den beiden Portalknöpfen und Umschalter.

    Der Knopf „System Audit" ist am 2026-08-22 gewichen. Er führte auf ein
    Anfrageformular, während dieselbe Prüfung inzwischen im Portal
    selbstbedient läuft – wer ein Konto anlegt, kommt direkt daran. Zwei
    Knöpfe statt einem: Anmelden für alle, die schon ein Konto haben, und
    Konto anlegen als der Weg, der die Backend-Prüfung freischaltet.

    Beide zweitrangig, seit dem 2026-08-23: Als primäre Knöpfe standen sie
    in derselben Farbe wie der Scan-Knopf und nahmen ihm die erste
    Bildschirmhöhe. Das Konto ist der zweite Schritt, nicht der erste.
    """

    sprache = sprachen.normalisieren(sprache)

    def uebersetzt(pfad: str) -> str:
        """Dasselbe Ziel in der Sprache dieser Seite.

        Die Sprungmarke bleibt aussen vor: `/#preise` wird zu `/en#preise`
        und nicht zu `/en/#preise` mit doppeltem Schraegstrich.

        `seiten_link` und nicht `mit_praefix`: Der Beispiel-Report gibt es
        nur auf Deutsch – er kommt aus dem Pruefwerkzeug. Bis zum
        2026-08-25 stand im englischen Menue ein Verweis auf
        /en/website-audit, und der lief in ein 404.
        """
        weg, raute, marke = pfad.partition("#")
        weg = sprachen.seiten_link(weg or "/", sprache)
        return f"{weg}#{marke}" if raute else weg

    punkte = "".join(
        '<a href="{}"{}>{}</a>'.format(
            uebersetzt(ziel), ' aria-current="page"' if ziel == aktiv else "",
            html.escape(sprachen.t(schluessel, sprache)))
        for ziel, schluessel in MENU)

    # Der Umschalter zeigt auf dieselbe Seite in der anderen Sprache, nicht
    # auf die Startseite: Wer auf der Widerrufsbelehrung steht und umschaltet,
    # will die Widerrufsbelehrung lesen, nicht neu suchen.
    hier = aktiv if aktiv.startswith("/") else "/"
    weg, raute, marke = hier.partition("#")
    if (weg or "/") in ENGLISCH_FERTIG:
        ziele = {}
        for code in sprachen.SPRACHEN:
            ziel = sprachen.mit_praefix(weg or "/", code)
            ziele[code] = f"{ziel}#{marke}" if raute else ziel
        umschalter = sprachen.umschalter(sprache, ziele)
    else:
        umschalter = ""

    return f"""
      <div class="topbar">
        <div class="topbar-inner">
          <a class="brand" href="{sprachen.mit_praefix('/', sprache)}">websecureaudit</a>
          <nav class="topnav" aria-label="{html.escape(sprachen.t('menue.titel', sprache))}">{punkte}</nav>
          {umschalter}
          <a class="btn secondary small" href="{_portal_link('/anmelden', sprache)}">{html.escape(sprachen.t('kopf.anmelden', sprache))}</a>
          <a class="btn secondary small" href="{_portal_link('/registrieren', sprache)}">{html.escape(sprachen.t('kopf.registrieren', sprache))}</a>
          <button class="theme-toggle" id="theme-toggle" type="button"
                  aria-pressed="false">{html.escape(sprachen.t('kopf.dunkel', sprache))}</button>
        </div>
      </div>
    """


SITE_URL = "https://websecureaudit.de"


def _portal_link(pfad: str, sprache: str) -> str:
    """Ein Verweis ins Portal, das die Sprache der Seite übernimmt.

    Das Portal kennt kein `/en/`-Präfix, sondern `?sprache=` (siehe
    `_sprache_ermitteln` in portal/portal.py). Wer auf der englischen
    Verkaufsseite „Sign in" drückt, soll nicht auf einer deutschen
    Anmeldeseite landen. Auf Deutsch bleibt die Adresse ohne Zusatz – sonst
    überschriebe der Verweis eine Wahl, die jemand im Portal getroffen hat.
    """
    ziel = f"{PORTAL_URL}{pfad}"
    if sprachen.normalisieren(sprache) != sprachen.STANDARD:
        ziel += f"?{sprachen.FELD}={sprachen.normalisieren(sprache)}"
    return ziel

# Das Portal ist eine eigene App auf einer eigenen Subdomain. Von der
# Verkaufsseite fuehrte bis zum 2026-08-19 kein einziger Verweis dorthin –
# wer sich anmelden wollte, musste die Adresse kennen.
PORTAL_URL = os.getenv("PORTAL_URL", "https://app.websecureaudit.de")

# Als SVG, damit ein einziges Bild von 16 px bis zum Kachelsymbol reicht.
# Bewusst grob: Ein Schild mit Haken bleibt auch bei 16 px lesbar.
FAVICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" \
aria-label="websecureaudit">
  <rect width="64" height="64" rx="14" fill="#0369a1"/>
  <path d="M32 11 L51 18.5 V33 C51 43.5 42.5 51 32 54 C21.5 51 13 43.5 13 33 V18.5 Z"
        fill="#ffffff"/>
  <path d="M23.5 32.5 l6.5 6.5 L44 26" fill="none" stroke="#0369a1" stroke-width="5.5"
        stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""

# Pfade, deren Inhalt auf Englisch vorliegt. Der Umschalter erscheint nur
# dort, `/en/<pfad>` antwortet nur dort, und nur diese Pfade stehen doppelt
# in der Sitemap. Eine Seite, die hier fehlt, bleibt einsprachig - das ist
# besser als eine englische Kopfleiste ueber deutschem Fliesstext, und es
# haelt jeden Zwischenstand auslieferbar. Beim Uebersetzen einer Seite
# kommt ihr Pfad hier dazu; das ist der Schalter, nicht das Vorhandensein
# einer Funktion.
# Die uebersetzten Seiten stehen in sprachen.py, weil das Portal sie
# ebenfalls kennen muss. Dazu kommen hier die beiden POST-Ziele, auf die
# die Formulare der englischen Startseite zeigen: Ohne sie liefe ein
# Absenden in ein 404, weil der Riegel jede englische Adresse abweist, die
# hier fehlt. Beide rendern die Startseite und sind mit ihr uebersetzt.
ENGLISCH_FERTIG: set[str] = sprachen.ENGLISCHE_SEITEN | {"/kaufen", "/bezahlt",
                                                          "/pruefung-bestaetigen"}

# In welchen Sprachen der Report ausgeliefert werden kann. Noch nur Deutsch:
# Die 175 Befundtexte im Werkzeug sind deutsch, und ein Auswahlfeld, das
# Englisch anbietet und Deutsch schickt, waere schlimmer als keins. Die
# Auswahl auf der Seite erscheint erst, wenn hier mehr als eine Sprache
# steht - dieselbe Regel wie bei ENGLISCH_FERTIG.
REPORTSPRACHEN: tuple[str, ...] = ("de",)

# Seiten, die in den Index gehören. Der Beispiel-Report fehlt bewusst: Er
# trägt noindex und ist ein Beleg, keine Landeseite.
SITEMAP_PAGES = ["/", "/system-audit", BEISPIEL_REPORT, "/hilfe", "/kontakt",
                 "/datenschutz",
                 "/nutzungsbedingungen", "/widerruf",
                 "/auftragsverarbeitung", "/impressum"]
SITEMAP_STAND = "2026-08-16"
DATENSCHUTZ_STAND = "18. Oktober 2026"
# Dasselbe Datum fuer die englischen Gefaelligkeitsuebersetzungen.
DATENSCHUTZ_STAND_EN = "18 October 2026"
SECURITY_TXT_EXPIRES = "2027-08-16T00:00:00.000Z"
META_BESCHREIBUNG = ("Kostenloser Website-Scan: Security-Header, TLS, Consent, "
                    "technisches SEO, Core Web Vitals und KI-Sichtbarkeit. Report "
                    "mit Belegen und Prioritäten – ohne Konto.")

FAVICON_LINKS = ('<link rel="icon" href="/favicon.svg" type="image/svg+xml">'
                 '<link rel="apple-touch-icon" href="/favicon.svg">')


def _robots_txt() -> str:
    """Alles offen, auch fuer KI-Crawler.

    Bis zum 2026-08-25 standen hier zwei Disallow-Zeilen fuer
    /beispiel-report und /preview. Das war ein Eigentor: Beide Seiten
    tragen `noindex` – und ein noindex hinter einem Disallow wird nie
    gelesen, weil der Crawler das Dokument gar nicht erst abruft. Google
    darf die URL dann trotzdem indexieren, allein aus den fuenf Verweisen
    auf der Startseite, und zeigt sie als nackten Treffer ohne Inhalt.

    Ohne die Sperre holt der Crawler die Seite, liest das noindex und
    laesst sie sauber aus dem Index. KI-Crawler koennen den Musterreport
    dabei als Beleg lesen, was fuer das Angebot eher spricht.
    """
    return ("User-agent: *\n"
            "Allow: /\n"
            "\n"
            f"Sitemap: {SITE_URL}/sitemap.xml\n")


def _sitemap_xml() -> str:
    adressen = []
    for pfad in SITEMAP_PAGES:
        adressen.append((pfad, pfad))
        if pfad in ENGLISCH_FERTIG:
            adressen.append((sprachen.mit_praefix(pfad, "en"), pfad))
    eintraege = "".join(
        f"  <url><loc>{SITE_URL}{adresse}</loc>"
        f"<lastmod>{SITEMAP_STAND}</lastmod>"
        f"<priority>{'1.0' if quelle == '/' else '0.6'}</priority></url>\n"
        for adresse, quelle in adressen)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{eintraege}"
            "</urlset>\n")


ANBIETER = {
    "name": "Len Messerschmidt e.K.",
    "strasse": "Norderreihe 21",
    "ort": "22767 Hamburg",
    "land": "Deutschland",
    "mail": "info@websecureaudit.de",
    "inhaber": "Len Messerschmidt",
    "registergericht": "Amtsgericht Hamburg",
    "registernummer": "HRA 131627",
    "ust_id": "DE349346603",
}



def _security_txt() -> str:
    """RFC 9116 – definierter Meldeweg für Sicherheitsforscher."""
    return (f"Contact: mailto:{ANBIETER['mail']}\n"
            f"Expires: {SECURITY_TXT_EXPIRES}\n"
            "Preferred-Languages: de, en\n"
            f"Canonical: {SITE_URL}/.well-known/security.txt\n")


def _llms_txt() -> str:
    """Kuratierte Übersicht für KI-Systeme (llmstxt.org)."""
    return f"""# websecureaudit

> Automatisiertes Website-Audit für Sicherheit, Datenschutz, SEO, KI-Sichtbarkeit
> und rechtliche Pflichtangaben. Domain eingeben, Bericht als PDF per E-Mail
> erhalten. Anbieter: {ANBIETER['name']}, {ANBIETER['ort']}.

## Kernseiten

- [Startseite]({SITE_URL}/): Formular für den kostenlosen Website-Scan, was im
  Report steht, was der Scan prüft, Ablauf, Konto-Nutzen, Phasen und Preise.
- [System Audit]({SITE_URL}/system-audit): Kostenpflichtiges Audit mit Lesezugang
  zum Backend – Shopsysteme, CMS, CRM, eigene Webanwendungen. Vorgehensweise in
  sechs Schritten und Anfrageformular.
- [Hilfe]({SITE_URL}/hilfe): Ablauf, Voraussetzungen, alle 17 Prüfbereiche,
  Erklärung des Freigabeurteils, Rechenweg der Kostenindikation, Grenzen der
  Prüfung.
- [Kontakt]({SITE_URL}/kontakt): E-Mail und Anschrift.

## Rechtliches

- [Datenschutzerklärung]({SITE_URL}/datenschutz): Welche Daten Prüfung und
  Portal verarbeiten, Speicherdauern, Schutz hinterlegter Zugangsdaten,
  cookiefreie Reichweitenmessung mit selbst betriebenem Matomo, Rechte.
- [Nutzungsbedingungen]({SITE_URL}/nutzungsbedingungen): Wer prüfen lassen darf,
  was der Bericht leistet und was nicht, Haftung.
- [Auftragsverarbeitung]({SITE_URL}/auftragsverarbeitung): Vertrag nach Art. 28
  DSGVO für hinterlegte Backend-Zugänge.
- [Impressum]({SITE_URL}/impressum)

## Fakten

- Prüfung passiv und lesend, ohne Anmeldung und ohne Eingriff.
- Geprüft wird in diesen Feldern: Security-Header und Cookies, TLS und
  Zertifikat, öffentlich erreichbare Pfade, Authentifizierung und Session,
  Aktualität von Core und Bibliotheken, technisches SEO, GEO und
  KI-Sichtbarkeit, Geo-Targeting und Mehrsprachigkeit, Performance und Core
  Web Vitals, mobile Nutzbarkeit, E-Mail-Zustellbarkeit (SPF, DKIM, DMARC),
  Barrierefreiheit nach BFSG, Consent und § 25 TDDDG, Pflichtangaben,
  Datenschutz-Indikatoren, NIS2 und DSA, KI-Governance nach AI Act.
- Kostenlose Prüfung: bis zu 8 Seiten, Ergebnis in wenigen Minuten per E-Mail.
- Ein kostenloser Scan je Domain innerhalb von 24 Stunden; ein Konto ist dafür
  nicht nötig. Weitere Prüfungen im selben Zeitraum sind kostenpflichtig.
- Ein kostenloses Konto speichert Reports, vergleicht Läufe und prüft wiederholt.
- Die E-Mail-Adresse muss zur geprüften Domain gehören.
- Rechtsstand der geprüften Normen: {RECHTSSTAND}.
- Rechtliche Einordnungen sind technische Indikatoren, keine Rechtsberatung.
"""


def _jsonld() -> str:
    """Organization mit Anschrift – macht Anbieter und Standort für Such- und
    KI-Systeme maschinenlesbar."""
    daten = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebSite",
                "@id": f"{SITE_URL}/#website",
                "url": f"{SITE_URL}/",
                "name": "websecureaudit",
                "inLanguage": "de-DE",
                "publisher": {"@id": f"{SITE_URL}/#organization"},
            },
            {
                "@type": "ProfessionalService",
                "@id": f"{SITE_URL}/#organization",
                "name": "websecureaudit",
                "url": f"{SITE_URL}/",
                "email": ANBIETER["mail"],
                "legalName": ANBIETER["name"],
                "areaServed": "DE",
                "address": {
                    "@type": "PostalAddress",
                    "streetAddress": ANBIETER["strasse"],
                    "postalCode": ANBIETER["ort"].split(" ")[0],
                    "addressLocality": " ".join(ANBIETER["ort"].split(" ")[1:]),
                    "addressCountry": "DE",
                },
                "description": META_BESCHREIBUNG,
                "knowsAbout": ["Websicherheit", "DSGVO", "TDDDG", "BFSG", "NIS2",
                               "AI Act", "SEO", "KI-Sichtbarkeit"],
            },
        ],
    }
    return json.dumps(daten, ensure_ascii=False, indent=2)


def _json_ld(titel: str, beschreibung: str, pfad: str) -> str:
    """Strukturierte Daten für Suchmaschinen und KI-Systeme.

    Ohne sie müssen KI-Systeme Fakten wie Anbieter, Anschrift und Angebot
    aus dem Fließtext raten – der eigene Bericht führt das als HOCH.

    Aufgenommen wird **nur, was belegt ist**. Keine Gründungsjahre, keine
    Öffnungszeiten, keine Telefonnummer: Die gibt es nicht, und erfundene
    strukturierte Daten sind schlimmer als fehlende – sie wandern in
    Wissensgraphen und lassen sich schwer zurückholen.
    """
    a = ANBIETER
    plz, _, stadt = a["ort"].partition(" ")
    organisation = {
        # Mehrere Typen, weil alle drei zutreffen: ProfessionalService ist
        # die genaueste Angabe, LocalBusiness und Organization sind ihre
        # Oberbegriffe. Auswertende Systeme prüfen oft nur auf die
        # Oberbegriffe – wer nur den Untertyp angibt, fällt dort durch.
        "@type": ["ProfessionalService", "LocalBusiness", "Organization"],
        "@id": f"{SITE_URL}/#anbieter",
        "name": "websecureaudit",
        "legalName": a["name"],
        "url": SITE_URL,
        "email": a["mail"],
        "description": ("Automatisiertes Website-Audit für Sicherheit, "
                        "Datenschutz, Barrierefreiheit, SEO und die "
                        "Sichtbarkeit in KI-Systemen."),
        "address": {
            "@type": "PostalAddress",
            "streetAddress": a["strasse"],
            "postalCode": plz,
            "addressLocality": stadt,
            "addressCountry": "DE",
        },
        "areaServed": {"@type": "Country", "name": "Deutschland"},
        "availableLanguage": {"@type": "Language", "name": "Deutsch"},
    }
    if bezahlung.aktiv():
        organisation["makesOffer"] = {
            "@type": "Offer",
            "name": f"{bezahlung.PRUEFUNGEN_JE_KAUF} weitere Website-Prüfungen",
            "price": f"{bezahlung.PREIS_CENT / 100:.2f}",
            "priceCurrency": "EUR",
        }
    knoten = [organisation, {
        "@type": "WebSite",
        "@id": f"{SITE_URL}/#website",
        "url": SITE_URL,
        "name": "websecureaudit",
        "inLanguage": "de-DE",
        "publisher": {"@id": f"{SITE_URL}/#anbieter"},
    }]
    # Brotkrumen nur auf Unterseiten – auf der Startseite waeren sie ein
    # Pfad mit einem einzigen Element.
    if pfad and pfad != "/":
        knoten.append({
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Start",
                 "item": SITE_URL},
                {"@type": "ListItem", "position": 2, "name": titel,
                 "item": f"{SITE_URL}{pfad}"},
            ],
        })
    daten = {"@context": "https://schema.org", "@graph": knoten}
    # ensure_ascii: Umlaute bleiben lesbar. </ wird entschaerft, damit ein
    # Wert das Skript-Element nicht vorzeitig schliessen kann.
    roh = json.dumps(daten, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{roh}</script>'


def _hreflang(pfad: str) -> str:
    """Verweist jede Seite auf ihre Entsprechung in der anderen Sprache.

    Ohne das haelt Google die deutsche und die englische Fassung fuer zwei
    Seiten, die dasselbe sagen, und sucht sich eine aus. `x-default` zeigt
    auf die deutsche: Sie ist die Fassung ohne Praefix und die aeltere.
    """
    # Nur fuer Seiten, die es wirklich zweisprachig gibt. Ein hreflang auf
    # eine Adresse, die 404 liefert, ist schlechter als gar keins: Google
    # meldet es als Fehler und misstraut den uebrigen Angaben gleich mit.
    if pfad not in ENGLISCH_FERTIG:
        return ""
    zeilen = []
    for sprache in sprachen.SPRACHEN:
        ziel = f"{SITE_URL}{sprachen.mit_praefix(pfad, sprache)}"
        zeilen.append(f'<link rel="alternate" hreflang="{sprache}" '
                      f'href="{html.escape(ziel)}">')
    zeilen.append(f'<link rel="alternate" hreflang="x-default" '
                  f'href="{html.escape(SITE_URL + pfad)}">')
    return "".join(zeilen)


def _head_meta(titel: str, beschreibung: str, pfad: str,
               sprache: str = sprachen.STANDARD) -> str:
    """Kanonische URL, Beschreibung und Vorschaudaten – für jede Seite eigen."""
    sprache = sprachen.normalisieren(sprache)
    # Kanonisch ist die Seite in ihrer eigenen Sprache, nicht die deutsche:
    # Sonst zeigte die englische Fassung auf die deutsche und verschwaende
    # sich selbst aus dem Index.
    url = f"{SITE_URL}{sprachen.mit_praefix(pfad, sprache)}"
    nachweis = (f'<meta name="google-site-verification" '
                f'content="{html.escape(GOOGLE_SITE_VERIFICATION)}">'
                if GOOGLE_SITE_VERIFICATION else "")
    return (nachweis
            + f'<meta name="description" content="{html.escape(beschreibung)}">'
            f'<link rel="canonical" href="{html.escape(url)}">'
            + _hreflang(pfad) +
            f'<meta property="og:type" content="website">'
            f'<meta property="og:site_name" content="websecureaudit">'
            f'<meta property="og:locale" content="{sprachen.OG_LOCALE[sprache]}">'
            f'<meta property="og:title" content="{html.escape(titel)}">'
            f'<meta property="og:description" content="{html.escape(beschreibung)}">'
            f'<meta property="og:url" content="{html.escape(url)}">'
            f'<meta name="twitter:card" content="summary">'
            f'<meta name="twitter:title" content="{html.escape(titel)}">'
            f'<meta name="twitter:description" content="{html.escape(beschreibung)}">'
            + _json_ld(titel, beschreibung,
                       sprachen.mit_praefix(pfad, sprache)))



def _titel_tag(title: str) -> str:
    """Der Seitentitel, wie er in der Trefferliste steht.

    Vorher hing an jedem Titel derselbe 40 Zeichen lange Zusatz
    „– Website-Audit für Sicherheit und Recht". Das machte sprechende Titel
    zu lang (73 Zeichen bei der Auftragsverarbeitung, abgeschnitten wird das
    Ende) und half kurzen nicht: „Datenschutzerklärung" bleibt mit oder ohne
    Zusatz unter dem, was 50–60 Zeichen an Relevanz hergeben.

    Ein mechanischer Zusatz löst das nicht – deshalb trägt jede Seite ihren
    eigenen Titel über `seo_titel`. Der Rückfallweg hier gilt nur, wo keiner
    gesetzt ist.
    """
    ZUSATZ = " – websecureaudit"
    voll = title + ZUSATZ
    return f"<title>{html.escape(voll if len(voll) <= 60 else title)}</title>"


def _doc_page(title: str, body: str, aktiv: str = "",
              beschreibung: str = "", pfad: str = "",
              seo_titel: str = "", sprache: str = sprachen.STANDARD) -> str:
    """Gemeinsames Gerüst für Impressum, Datenschutz, Hilfe, Kontakt und
    System-Audit – gleiche Farbwerte und derselbe Umschalter wie die
    Startseite.

    `sprache` steuert nur das Gerüst: Kopfleiste, `lang`, kanonische URL und
    hreflang. Der Rumpf kommt fertig herein und bringt seine Sprache selbst
    mit – wer eine Seite uebersetzt, uebersetzt den Rumpf.
    """
    sprache = sprachen.normalisieren(sprache)
    return f"""
    <!doctype html>
    <html lang="{sprachen.HTML_LANG[sprache]}">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      {_titel_tag(seo_titel or title)}
      {FAVICON_LINKS}
      {_head_meta(title + " – websecureaudit", beschreibung or META_BESCHREIBUNG, pfad or aktiv or "/", sprache)}
      <style>
        {TOKENS_CSS}
        * {{ box-sizing:border-box; }}
        body {{ margin:0; font-family:Arial, Helvetica, sans-serif; background:var(--plane);
                color:var(--ink-2); line-height:1.7; }}
        a {{ color:var(--link); }}
        a:hover {{ color:var(--link-hover); }}
        .topbar {{ position:sticky; top:0; z-index:20; background:var(--plane);
                   border-bottom:1px solid var(--line); }}
        .topbar-inner {{ max-width:1180px; margin:0 auto; padding:10px 20px;
                         display:flex; align-items:center; gap:14px; flex-wrap:wrap; }}
        .topbar .brand {{ font-weight:700; color:var(--ink); text-decoration:none;
                          font-size:1.02rem; margin-right:auto; }}
        .topnav {{ display:flex; gap:2px; flex-wrap:wrap; }}
        .topnav a {{ font-size:0.9rem; text-decoration:none; color:var(--ink-2);
                     padding:6px 10px; border-radius:999px; }}
        .topnav a:hover {{ background:var(--surface-2); color:var(--ink); }}
        .btn {{ display:inline-flex; align-items:center; justify-content:center;
                border-radius:11px; padding:13px 20px; text-decoration:none; font-weight:700;
                background:var(--cta); color:var(--cta-ink); }}
        .btn:hover {{ background:var(--link-hover); color:var(--cta-ink); }}
        .btn.small {{ padding:7px 14px; font-size:0.9rem; }}
        .btn.secondary {{ background:var(--surface); border:1px solid var(--line-strong);
                          color:var(--link); }}
        .btn.secondary:hover {{ background:var(--surface-2); color:var(--link-hover); }}
        .theme-toggle {{ border:1px solid var(--line-strong); background:var(--surface);
                         color:var(--ink-2); border-radius:999px; padding:6px 13px;
                         font:inherit; font-size:0.88rem; cursor:pointer; }}
        {sprachen.UMSCHALTER_CSS}
        .wrap {{ max-width:820px; margin:0 auto; padding:36px 20px 64px; }}
        h1 {{ font-size:clamp(1.8rem,4vw,2.6rem); line-height:1.2; margin:0 0 8px;
              color:var(--ink); }}
        h2 {{ font-size:1.25rem; margin:36px 0 8px; color:var(--ink); }}
        h3 {{ font-size:1.02rem; margin:24px 0 4px; color:var(--ink); }}
        p, li {{ color:var(--ink-2); }}
        ul, ol {{ padding-left:22px; }}
        li {{ margin-bottom:6px; }}
        address {{ font-style:normal; background:var(--surface); border:1px solid var(--line);
                   border-radius:12px; padding:16px 18px; display:inline-block; }}
        table {{ border-collapse:collapse; width:100%; margin-top:8px; background:var(--surface); }}
        th, td {{ text-align:left; padding:10px 12px; border-bottom:1px solid var(--line);
                  vertical-align:top; color:var(--ink-2); }}
        th {{ width:34%; color:var(--ink); }}
        .note {{ background:var(--surface); border-left:3px solid var(--link);
                 padding:12px 16px; margin:18px 0; }}
        code {{ background:var(--surface-2); border:1px solid var(--line); border-radius:5px;
                padding:1px 5px; }}
        .card {{ background:var(--surface); border:1px solid var(--line); border-radius:18px;
                 padding:24px; margin-top:18px; }}
        .form-grid {{ display:grid; gap:16px; }}
        label {{ display:block; font-weight:700; margin-bottom:8px; color:var(--ink); }}
        input[type=text], input[type=email], textarea {{
          width:100%; border:1px solid var(--line-strong); background:var(--plane);
          color:var(--ink); border-radius:11px; padding:13px 15px; font-size:1rem;
          font-family:inherit; }}
        textarea {{ min-height:140px; resize:vertical; }}
        button[type=submit] {{ width:100%; border:none; border-radius:11px; background:var(--cta);
          color:var(--cta-ink); font-size:1rem; font-weight:700; padding:14px 20px; cursor:pointer; }}
        button[type=submit]:hover {{ background:var(--link-hover); }}
        .field-hint {{ margin:6px 0 0; color:var(--ink-3); font-size:0.86rem; line-height:1.5; }}
        .field-hint.inline {{ display:inline; margin:0; }}
        .ohne-abstand {{ margin-top:0; }}
        .abstand-oben {{ margin-top:10px; }}
        .consent {{ display:flex; gap:10px; align-items:flex-start; }}
        .consent input {{ width:20px; height:20px; flex:none; margin-top:2px; }}
        .consent label {{ font-weight:400; color:var(--ink-2); font-size:0.92rem; margin:0; }}
        .status {{ margin-top:18px; background:var(--ok-bg); color:var(--ok-ink);
                   border:1px solid var(--ok-line); border-radius:11px; padding:13px 15px; }}
        .error {{ margin-top:18px; background:var(--err-bg); color:var(--err-ink);
                  border:1px solid var(--err-line); border-radius:11px; padding:13px 15px; }}
        .steps {{ display:grid; gap:14px; list-style:none; margin:0; padding:0; }}
        .steps li {{ background:var(--surface); border:1px solid var(--line);
                     border-radius:14px; padding:18px; }}
        .steps .step {{ display:inline-flex; align-items:center; justify-content:center;
                        width:30px; height:30px; border-radius:999px; background:var(--surface-2);
                        border:1px solid var(--line-strong); color:var(--link); font-weight:700;
                        margin-bottom:8px; }}
        footer {{ border-top:1px solid var(--line); margin-top:48px; padding-top:18px;
                  font-size:0.9rem; color:var(--ink-3); }}
        a:focus-visible, button:focus-visible, input:focus-visible,
        textarea:focus-visible {{ outline:3px solid var(--link); outline-offset:2px; }}
        @media (max-width: 640px) {{
          .topbar-inner {{ padding:10px 16px; gap:10px; }}
          /* Auf schmalen Schirmen nur kleiner Text: Die Pillen sahen aus
             wie Knoepfe und konkurrierten mit denen daneben. */
          .topnav {{ order:3; width:100%; overflow-x:auto; flex-wrap:nowrap;
                     gap:0; }}
          .topnav a {{ white-space:nowrap; background:none; padding:4px 9px;
                       font-size:0.82rem; border-radius:0; }}
          .topnav a:hover {{ background:none; text-decoration:underline; }}
          /* Anmelden und Konto anlegen wandern unter das Formular: Ganz oben
             standen sie vor dem, weswegen jemand die Seite oeffnet. */
          .topbar .btn.small {{ display:none; }}
          .mobil-konto {{ display:flex; gap:10px; margin-top:16px; }}
          .mobil-konto .btn {{ flex:1; }}
          .wrap {{ padding:26px 16px 48px; }}
          h2 {{ margin-top:28px; }}
          address {{ display:block; }}
          /* Zweispaltige Tabellen stapeln statt zu quetschen. */
          table, tbody, tr, th, td {{ display:block; width:100%; }}
          tr {{ border-bottom:1px solid var(--line); padding:6px 0; }}
          th, td {{ border:0; padding:6px 12px; }}
          th {{ padding-bottom:0; font-weight:700; }}
        }}
      </style>
    </head>
    <body>
      {_topbar(aktiv, sprache)}
      <main class="wrap">
        <h1>{html.escape(title)}</h1>
        {body}
        <footer>
          <p>{html.escape(sprachen.t("seite.rechtsstand", sprache))}: {RECHTSSTAND} ·
            <a href="{sprachen.mit_praefix("/", sprache)}">{html.escape(sprachen.t("seite.zurueck", sprache))}</a></p>
        </footer>
      </main>
      {THEME_SCRIPT}
      {matomo.schnipsel()}
    </body>
    </html>
    """


def _rechtspfade(sprache: str) -> dict[str, str]:
    """Die Querverweise zwischen den Rechtstexten, in der richtigen Sprache.

    `seiten_link` und nicht `mit_praefix`: Solange nicht alle uebersetzt
    sind, muessen die uebrigen auf die deutsche Adresse zeigen.
    """
    return {name: sprachen.seiten_link(pfad, sprache) for name, pfad in (
        ("datenschutz", "/datenschutz"),
        ("nutzung", "/nutzungsbedingungen"),
        ("avv", "/auftragsverarbeitung"),
        ("widerruf", "/widerruf"),
        ("impressum", "/impressum"))}


def _englischer_rechtstext(name: str, pfad: str, rumpf: str,
                           sprache: str) -> str:
    """Gemeinsames Geruest der englischen Rechtstexte samt Vorbehalt."""
    kopf = rechtstexte.KOEPFE[name]
    return _doc_page(kopf["titel"], rechtstexte.mit_vorbehalt(pfad, rumpf),
                     pfad=pfad, aktiv=pfad, beschreibung=kopf["beschreibung"],
                     seo_titel=kopf["seo_titel"], sprache=sprache)


def _impressum_html(sprache: str = sprachen.STANDARD) -> str:
    a = ANBIETER
    if sprachen.normalisieren(sprache) != sprachen.STANDARD:
        # seiten_link: Das Anfrageformular gibt es noch nicht auf
        # Englisch, ein /en/system-audit waere ein 404.
        return _englischer_rechtstext(
            "impressum", "/impressum",
            rechtstexte.impressum(a, sprachen.seiten_link("/system-audit",
                                                          sprache)),
            sprache)
    return _doc_page("Impressum", f"""
        <h2>Angaben gemäß § 5 DDG</h2>
        <address>
          {html.escape(a["name"])}<br>
          {html.escape(a["strasse"])}<br>
          {html.escape(a["ort"])}
        </address>
        <p>Inhaber: {html.escape(a["inhaber"])}</p>

        <h2>Kontakt</h2>
        <p>E-Mail: <a href="mailto:{a["mail"]}">{a["mail"]}</a><br>
           Zweiter Kontaktweg: <a href="/system-audit">Anfrageformular</a><br>
           Postanschrift: siehe oben</p>
        <p>Eine Telefonnummer wird nicht vorgehalten; Anfragen werden schriftlich
           beantwortet, in der Regel innerhalb von zwei Werktagen.</p>

        <h2>Eintragung im Handelsregister</h2>
        <p>Registergericht: {html.escape(a["registergericht"])}<br>
           Registernummer: {html.escape(a["registernummer"])}</p>

        <h2>Umsatzsteuer-Identifikationsnummer</h2>
        <p>Umsatzsteuer-Identifikationsnummer gemäß § 27 a
           Umsatzsteuergesetz:<br>
           {html.escape(a["ust_id"])}</p>

        <h2>Verantwortlich für den Inhalt nach § 18 Abs. 2 MStV</h2>
        <p>{html.escape(a["inhaber"])}, Anschrift wie oben.</p>

        <h2>Verbraucherstreitbeilegung / Universalschlichtungsstelle</h2>
        <p>Zur Teilnahme an einem Streitbeilegungsverfahren vor einer
           Verbraucherschlichtungsstelle sind wir nicht verpflichtet und nicht
           bereit.</p>

        <h2>Haftung für Inhalte und Prüfergebnisse</h2>
        <p>Die automatisierte Prüfung wertet öffentlich abrufbare Merkmale einer
           Website aus. Die Ergebnisse sind technische Indikatoren und ersetzen
           weder eine manuelle Sicherheitsprüfung noch eine Rechtsberatung. Für
           Entscheidungen, die allein auf dem Bericht beruhen, wird keine Haftung
           übernommen.</p>
    """, pfad="/impressum", aktiv="/impressum",
        beschreibung="Anbieter, Anschrift, Kontakt und Registerangaben nach § 5 DDG, Verantwortliche nach § 18 MStV sowie Hinweise zur Haftung für Prüfergebnisse.",
        seo_titel="Impressum und Anbieterkennzeichnung – websecureaudit", sprache=sprache)


def _datenschutz_html(sprache: str = sprachen.STANDARD) -> str:
    a = ANBIETER
    if sprachen.normalisieren(sprache) != sprachen.STANDARD:
        return _englischer_rechtstext(
            "datenschutz", "/datenschutz",
            rechtstexte.datenschutz(a, _rechtspfade(sprache),
                                    DATENSCHUTZ_STAND_EN), sprache)
    return _doc_page("Datenschutzerklärung", f"""
        <h2>1. Verantwortlicher</h2>
        <address>
          {html.escape(a["name"])}<br>
          {html.escape(a["strasse"])}<br>
          {html.escape(a["ort"])}<br>
          E-Mail: <a href="mailto:{a["mail"]}">{a["mail"]}</a>
        </address>

        <h2>2. Diese Erklärung gilt für zwei Angebote</h2>
        <ul>
          <li><strong>websecureaudit.de</strong> – die öffentliche Seite mit der
              kostenlosen Einzelprüfung. Dafür brauchen Sie kein Konto.</li>
          <li><strong>app.websecureaudit.de</strong> – das Kundenportal mit Konto,
              wiederholten Prüfungen und gespeichertem Verlauf.</li>
        </ul>
        <p>Wer nur die kostenlose Prüfung nutzt, den betreffen die Abschnitte 4
           und 5 nicht: Ohne Registrierung entsteht kein Konto. Gespeichert
           werden dann Ihre Anfrage und der Prüflauf nach Abschnitt 3; wie
           lange, steht in Abschnitt 6.</p>

        <h2>3. Daten der kostenlosen Prüfung</h2>
        <table>
          <tr><th>Daten</th><td>Wozu, auf welcher Grundlage, wie lange</td></tr>
          <tr><th>Domain, die Sie eingeben</th>
              <td>Um die Prüfung durchzuführen. Grundlage: Ihre Einwilligung
                  (Art. 6 Abs. 1 lit. a DSGVO). Die Domain steht in Ihrer Anfrage
                  und im Prüflauf (beide unten) und wird mit diesen
                  gespeichert.</td></tr>
          <tr><th>Ihre E-Mail-Adresse</th>
              <td>Um Ihnen die Bestätigungsmail und den Bericht zu schicken.
                  Grundlage: Ihre Einwilligung (Art. 6 Abs. 1 lit. a DSGVO). Sie
                  steht in Ihrer Anfrage und als Empfänger am Prüflauf. Die
                  versandten Mails verbleiben zusätzlich in unserem Postausgang,
                  solange sie dort abgelegt sind.</td></tr>
          <tr><th>Ihre Anfrage</th>
              <td>Domain, E-Mail-Adresse, gewählte Optionen, Zeitpunkt und
                  Bearbeitungsstand, dazu ein Prüfwert des Bestätigungslinks –
                  nicht der Link selbst. Damit die Prüfung erst nach Ihrer
                  Bestätigung beginnt und die Grenzen unten greifen. Grundlage:
                  Ihre Einwilligung (Art. 6 Abs. 1 lit. a DSGVO) und unser
                  berechtigtes Interesse an der Begrenzung von Missbrauch
                  (Art. 6 Abs. 1 lit. f DSGVO). Anfragen, die nie bestätigt
                  werden, löschen wir nach 48 Stunden automatisch. Für
                  bestätigte Anfragen ist derzeit keine automatische Löschfrist
                  eingerichtet; auf eine formlose E-Mail löschen wir sie.</td></tr>
          <tr><th>Prüflauf und Ergebnisdatei</th>
              <td>Nach der Prüfung legen wir den Lauf ab: Domain, Zeitpunkt,
                  Ergebnisnote, Anzahl der Befunde, die Empfängeradresse und das
                  vollständige Prüfergebnis als Datei. Das Ergebnis beschreibt
                  die geprüfte Website; personenbezogene Daten enthält es nur,
                  soweit sie dort öffentlich stehen – etwa eine Kontaktadresse im
                  Impressum. Wozu: damit nachvollziehbar bleibt, welcher Bericht
                  an wen ging, und damit Sie ihn im Portal wiederfinden, wenn Sie
                  später mit derselben Adresse ein Konto anlegen und die Domain
                  nachweisen. Grundlage: berechtigtes Interesse (Art. 6 Abs. 1
                  lit. f DSGVO). Speicherdauer: 24 Monate (Abschnitt 6).
                  Widersprechen Sie per formloser E-Mail, löschen wir den Lauf
                  früher.</td></tr>
          <tr><th>IP-Adresse beim Absenden des Formulars</th>
              <td>Um Missbrauch zu begrenzen (höchstens drei Anfragen pro Stunde
                  je IP-Adresse und je Empfängeradresse). Maßgeblich ist die
                  Adresse, die unser eigener vorgeschalteter Server übermittelt –
                  nicht eine Angabe, die der Browser selbst mitschickt.
                  Grundlage: berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO).
                  Die Adresse wird ausschließlich im Arbeitsspeicher gehalten und
                  nach einer Stunde verworfen – sie wird weder in eine Datei noch
                  in die Datenbank geschrieben.</td></tr>
          <tr><th>Verbindungsdaten beim Aufruf der Seite</th>
              <td>Technisch notwendige Daten, die unser Hoster beim Ausliefern der
                  Seite verarbeitet. Grundlage: berechtigtes Interesse am sicheren
                  Betrieb (Art. 6 Abs. 1 lit. f DSGVO).</td></tr>
        </table>
        <p><strong>Erst bestätigen, dann prüfen (Double-Opt-in).</strong> Damit
           ein Bericht nur an Berechtigte geht, muss Ihre E-Mail-Adresse zur
           geprüften Domain gehören. Wir schicken zuerst eine Bestätigungsmail an
           diese Adresse; geprüft wird erst, wenn Sie den Link darin anklicken.
           Der Link gilt 24 Stunden und genau einmal. Wer eine fremde Domain
           eingibt, erhält also nichts, solange niemand mit Zugriff auf deren
           Postfach zustimmt.</p>
        <p>Reine Endungen wie <code>de</code>, <code>co.uk</code> oder
           <code>github.io</code> und Domains von Freemail-Diensten wie
           <code>gmail.com</code> oder <code>gmx.de</code> nimmt das Formular
           nicht als Ziel an: Dort gehört ein Postfach nicht zur geprüften
           Website. An dieselbe Adresse gehen höchstens fünf Anfragen in 24
           Stunden; zusätzlich gilt eine Obergrenze für alle Anfragen über das
           Formular. Hinterlegte Zugangsdaten aus dem Portal (Abschnitt 5)
           verwendet eine Prüfung über das Formular nie.</p>

        <h2>4. Daten im Kundenportal</h2>
        <p>Mit der Registrierung entsteht ein Konto. Rechtsgrundlage ist hier
           durchgehend die Erfüllung des Nutzungsvertrags beziehungsweise die
           Durchführung vorvertraglicher Maßnahmen auf Ihre Anfrage
           (Art. 6 Abs. 1 lit. b DSGVO), soweit unten nichts anderes steht.</p>
        <table>
          <tr><th>Daten</th><td>Wozu und auf welcher Grundlage</td></tr>
          <tr><th>E-Mail-Adresse</th>
              <td>Ihr eindeutiges Kennzeichen für die Anmeldung, Empfänger der
                  Bestätigungs-, Passwort- und Berichtsmails. Versucht jemand,
                  sich mit Ihrer Adresse und einem Passwort anzumelden, obwohl
                  Ihr Konto noch keins hat, schicken wir an diese Adresse einen
                  Link, mit dem Sie eins festlegen. Denselben Link erhalten Sie
                  über „Passwort vergessen“ und über den Knopf „Passwort
                  zurücksetzen“ in den Kontoeinstellungen. Insgesamt gehen
                  höchstens drei Mails mit Link pro Stunde an ein Konto.</td></tr>
          <tr><th>Benutzername</th>
              <td>Freiwillige Angabe, nur Anzeigename in der Anrede. Sie können
                  das Feld leer lassen.</td></tr>
          <tr><th>Passwort</th>
              <td>Wir speichern <strong>nicht Ihr Passwort</strong>, sondern nur
                  einen Prüfwert daraus (PBKDF2 mit Zufallssalz). Aus ihm lässt
                  sich das Passwort nicht zurückrechnen. Auch wir können es nicht
                  einsehen.</td></tr>
          <tr><th>Sprache der Oberfläche</th>
              <td>Deutsch oder Englisch, am Konto gespeichert, damit Berichte
                  und Mails in Ihrer Sprache ankommen. Sie ändern sie über den
                  Umschalter „DE | EN“ oder in den Kontoeinstellungen.</td></tr>
          <tr><th>Anmeldezeitpunkt, Registrierungszeitpunkt</th>
              <td>Nachvollziehbarkeit des Kontos und Ihre eigene Kontrolle über
                  aktive Sitzungen.</td></tr>
          <tr><th>Fehlgeschlagene Anmeldeversuche</th>
              <td>Nach fünf Fehlversuchen wird das Konto 15 Minuten gesperrt.
                  Das schützt Ihr Konto vor dem systematischen Durchprobieren von
                  Passwörtern. Grundlage: berechtigtes Interesse
                  (Art. 6 Abs. 1 lit. f DSGVO). Der Zähler wird bei der nächsten
                  erfolgreichen Anmeldung zurückgesetzt.</td></tr>
          <tr><th>Zweiter Faktor (freiwillig)</th>
              <td>Richten Sie einen Passkey oder eine Authenticator-App ein,
                  speichern wir beim Passkey nur dessen öffentlichen Schlüssel,
                  bei der App das gemeinsame Geheimnis verschlüsselt (wie in
                  Abschnitt 5) und den Zeitabschnitt des zuletzt angenommenen
                  Codes – jeder Code gilt einmal. Dazu kommen der Name, den Sie
                  vergeben, sowie Einrichtungs- und letzter Nutzungszeitpunkt.
                  Wiederherstellungscodes liegen nur als Prüfwert vor.</td></tr>
          <tr><th>Fehlversuche beim zweiten Faktor</th>
              <td>Wir zählen sie je Sitzung und je Konto. Nach fünf in einer
                  Sitzung endet diese; nach fünf am Konto – über alle Sitzungen
                  hinweg – ist der zweite Faktor 15 Minuten gesperrt, und wir
                  schicken Ihnen darüber eine Mail an die Adresse des Kontos.
                  Das schützt vor dem Durchprobieren von Codes, wenn jemand Ihr
                  Passwort kennt. Grundlage: berechtigtes Interesse
                  (Art. 6 Abs. 1 lit. f DSGVO). Der Zähler wird bei der nächsten
                  erfolgreichen Bestätigung zurückgesetzt.</td></tr>
          <tr><th>Sitzungen</th>
              <td>Damit Sie angemeldet bleiben. Gespeichert wird nur ein Prüfwert
                  des Sitzungstokens, nicht das Token selbst. Sie sehen Ihre
                  aktiven Sitzungen auf der Kontoseite.</td></tr>
          <tr><th>Ihre Domains und deren Nachweis</th>
              <td>Domainname, Nachweisverfahren und Zeitpunkt der Bestätigung.
                  Der Nachweis ist Pflicht, bevor eine Domain wiederholt geprüft
                  werden darf – er stellt sicher, dass niemand fremde Seiten unter
                  seiner Kennung überwachen lässt. Ist er älter als 30 Tage,
                  prüfen wir ihn vor der nächsten geplanten Prüfung und vor dem
                  Einsatz eines hinterlegten Zugangs erneut; dazu rufen wir den
                  DNS-Eintrag oder die Nachweisdatei Ihrer Domain ab. Gelingt
                  das nicht, entfällt der Nachweis, und die wiederholte Prüfung
                  pausiert, bis Sie die Domain erneut nachweisen. Mit dem
                  Nachweis ordnen wir Ihrem Konto frühere Läufe dieser Domain aus
                  der kostenlosen Prüfung zu, die an die Adresse Ihres Kontos
                  gingen.</td></tr>
          <tr><th>Prüfaufträge und Prüfläufe</th>
              <td>Zeitpunkt, Ergebnisnote, Anzahl der Befunde und der Verweis auf
                  die Ergebnisdatei. Daraus entstehen der Verlauf und der
                  Vergleich zweier Läufe.</td></tr>
          <tr><th>Ergebnisdateien</th>
              <td>Das vollständige Prüfergebnis liegt als Datei auf demselben
                  Server. Es beschreibt <em>Ihre Website</em>; personenbezogene
                  Daten enthält es nur, soweit sie auf der geprüften Seite
                  öffentlich stehen – etwa eine Kontaktadresse im Impressum.</td></tr>
        </table>

        <h2>5. Hinterlegte Zugangsdaten zu Ihrem eigenen System</h2>
        <p>Im Portal können Sie zu einer nachgewiesenen Domain einen Zugang zu
           Ihrem Redaktionssystem oder Shop hinterlegen, etwa ein
           WordPress-Anwendungspasswort. Erst damit sieht die Prüfung, was von
           außen unsichtbar bleibt: genaue Erweiterungsversionen, ausstehende
           Updates, Benutzerrollen.</p>
        <p><strong>Das ist das Empfindlichste, was wir speichern – und wir
           behandeln es entsprechend.</strong></p>
        <table>
          <tr><th>Freiwillig</th>
              <td>Ohne hinterlegten Zugang läuft die Prüfung weiter, nur ohne
                  diese Innenansicht. Sie können den Zugang jederzeit im Portal
                  entfernen; er wird dann sofort und endgültig gelöscht.</td></tr>
          <tr><th>Nur für nachgewiesene Domains</th>
              <td>Ohne bestätigten Domain-Nachweis nimmt das Formular keinen
                  Zugang an. Sonst wäre es ein Weg, fremde Zugangsdaten unter
                  einer beliebigen Kennung abzulegen.</td></tr>
          <tr><th>Verschlüsselt gespeichert</th>
              <td>Das Geheimnis steht ausschließlich als Chiffretext in der
                  Datenbank (Fernet: AES-128 im CBC-Modus, abgesichert mit
                  HMAC-SHA256). Der Schlüssel dazu liegt getrennt davon in der
                  Serverumgebung und nicht in der Datenbank. Wer die Datenbank
                  erbeutet, hat damit noch keinen Ihrer Zugänge.</td></tr>
          <tr><th>Wird nie wieder angezeigt</th>
              <td>Ein einmal gespeichertes Geheimnis gibt das Portal nicht mehr
                  aus – auch Ihnen nicht. Wer es vergisst, trägt ein neues ein.
                  Ein Formular, das gespeicherte Zugangsdaten wieder anzeigt, wäre
                  ein Auslesekanal für jeden, der eine Sitzung übernimmt.</td></tr>
          <tr><th>Nicht im Datenexport</th>
              <td>Der Export nach Art. 20 DSGVO nennt, <em>dass</em> ein Zugang
                  hinterlegt ist und welcher Art er ist – nicht das Geheimnis
                  selbst. Ein Export ist eine Datei, die per Mail weiterwandert;
                  dort hat ein lebender Schlüssel nichts verloren.</td></tr>
          <tr><th>Wozu verwendet</th>
              <td>Ausschließlich für Prüfläufe Ihrer eigenen Domain, die Ihr
                  Konto angestoßen hat – im Portal oder als wiederkehrende
                  Prüfung. Eine Prüfung über das Formular der Startseite und
                  Läufe eines anderen Kontos, das dieselbe Domain nachgewiesen
                  hat, erhalten den Zugang nie. Ist Ihr Domain-Nachweis älter als
                  30 Tage, wird er vor dem Einsatz neu geprüft; scheitert das,
                  bleibt der Zugang ungenutzt. Die Prüfung liest: Sie verändert
                  keine Inhalte, installiert nichts und löscht nichts.</td></tr>
          <tr><th>Nur an Ihre eigene Seite</th>
              <td>Der Zugang geht nur an Adressen mit genau dem Schema, dem Host
                  und dem Port Ihrer nachgewiesenen Seite; bei Weiterleitungen
                  wird jeder Schritt einzeln geprüft. Externe Links, fremde
                  Dateien, Formularziele anderer Server und die Ladezeitmessung
                  von Google erhalten ihn nicht. Ein Shopify-Zugang geht nur an
                  die Verwaltungsschnittstelle Ihres Shops unter
                  <code>myshopify.com</code>.</td></tr>
          <tr><th>Grundlage</th>
              <td>Erfüllung des Prüfauftrags (Art. 6 Abs. 1 lit. b DSGVO).</td></tr>
        </table>
        <p><strong>Unsere Empfehlung:</strong> Hinterlegen Sie ein
           Anwendungspasswort, nicht Ihr Administratorkennwort. Ein
           Anwendungspasswort lässt sich einzeln widerrufen, öffnet nur die
           Programmierschnittstelle und nicht die Verwaltungsoberfläche, und es
           funktioniert neben einer Zwei-Faktor-Anmeldung. Das
           Administratorkennwort bleibt möglich, weil ältere Installationen
           nichts anderes können – der schlechtere Weg ist es trotzdem.</p>
        <p>Sieht die Prüfung über diesen Zugang personenbezogene Daten aus Ihrer
           Installation, etwa die Benutzerkonten Ihrer eigenen Redaktion, dann
           sind <em>Sie</em> dafür der Verantwortliche und wir Ihr
           Auftragsverarbeiter. Für diesen Fall gilt der
           <a href="/auftragsverarbeitung">Vertrag zur Auftragsverarbeitung</a>
           nach Art. 28 DSGVO, den Sie beim Hinterlegen eines Zugangs
           schließen.</p>

        <h2>6. Wie lange wir speichern</h2>
        <table>
          <tr><th>Daten</th><td>Speicherdauer</td></tr>
          <tr><th>Konto</th>
              <td>Bis Sie es löschen. Wir löschen nicht von uns aus, solange Sie
                  es nutzen.</td></tr>
          <tr><th>Prüfläufe und Berichte</th>
              <td><strong>24 Monate</strong> ab dem Zeitpunkt des Laufs – auch
                  bei der kostenlosen Prüfung, dort samt Empfängeradresse. Danach
                  löscht ein täglicher Auftrag die Ergebnisdatei und den
                  Verlaufseintrag. Das geschieht automatisch, ohne dass Sie etwas
                  tun müssen.</td></tr>
          <tr><th>Anfrage über das Formular, nie bestätigt</th>
              <td>48 Stunden, danach löscht sie der tägliche Auftrag.</td></tr>
          <tr><th>Anfrage über das Formular, bestätigt</th>
              <td>Derzeit ohne automatische Löschfrist; auf eine formlose
                  E-Mail löschen wir sie.</td></tr>
          <tr><th>Bestätigungslink der kostenlosen Prüfung</th>
              <td>24 Stunden, danach ungültig. Er gilt genau einmal.</td></tr>
          <tr><th>Domain-Nachweis</th>
              <td>Bis Sie die Domain entfernen oder das Konto löschen. Ist er
                  älter als 30 Tage, wird er vor dem nächsten Einsatz erneut
                  geprüft und entfällt, wenn das scheitert.</td></tr>
          <tr><th>Hinterlegter Zugang</th>
              <td>Bis Sie ihn entfernen, die Domain entfernen oder das Konto
                  löschen – je nachdem, was zuerst eintritt.</td></tr>
          <tr><th>Sitzung</th>
              <td>30 Tage, oder bis Sie sich abmelden.</td></tr>
          <tr><th>Bestätigungslink für die Registrierung</th>
              <td>24 Stunden, danach ungültig. Er gilt genau einmal.</td></tr>
          <tr><th>Link zum Festlegen oder Zurücksetzen des Passworts</th>
              <td>60 Minuten, danach ungültig. Er gilt genau einmal.</td></tr>
          <tr><th>Sperre nach Fehlversuchen</th>
              <td>15 Minuten – beim Passwort wie beim zweiten Faktor.</td></tr>
          <tr><th>IP-Adresse zur Missbrauchsgrenze</th>
              <td>Eine Stunde, nur im Arbeitsspeicher.</td></tr>
        </table>
        <p>Löschen Sie Ihr Konto, bleiben die Prüfläufe als anonyme Zeilen
           bestehen: Sie hängen dann an keiner Person mehr, weder Konto noch
           E-Mail-Adresse stehen noch daran. Wollen Sie auch die Berichte selbst
           entfernen, löschen Sie vorher die jeweilige Domain im Portal – damit
           gehen die zugehörigen Berichte mit.</p>

        <h2>7. Auskunft, Export und Löschung – direkt im Portal</h2>
        <p>Sie müssen uns dafür nicht schreiben. Auf der Kontoseite finden Sie:</p>
        <ul>
          <li><strong>Datenexport</strong> – alle zu Ihrem Konto gespeicherten
              Daten als JSON-Datei, in einem gängigen und maschinenlesbaren
              Format (Art. 15 und Art. 20 DSGVO). Ohne den Passwort-Prüfwert und
              ohne hinterlegte Geheimnisse: Beides sind Zugangsmittel und keine
              Auskunft über Ihre Person.</li>
          <li><strong>Konto löschen</strong> – löscht Konto, Sitzungen, Domains
              und hinterlegte Zugänge sofort und unwiderruflich (Art. 17 DSGVO).
              Eine Rückfrage per Mail gibt es nicht; die Bestätigung im Formular
              ist die letzte Gelegenheit umzukehren.</li>
          <li><strong>Sitzungen einsehen</strong> – welche Anmeldungen gerade
              aktiv sind.</li>
        </ul>

        <h2>8. Reichweitenmessung mit Matomo</h2>
        <p>Wir messen, welche Seiten aufgerufen werden – <strong>ohne Cookies,
           ohne Einwilligungsbanner und ohne dass Ihre Adresse vollständig
           irgendwo ankommt</strong>. Dafür setzen wir Matomo ein, eine
           quelloffene Software, die wir selbst betreiben. Es ist kein Google
           Analytics und kein Dienst eines fremden Unternehmens.</p>
        <table>
          <tr><th>Keine Cookies</th>
              <td>Matomo läuft hier im cookiefreien Betrieb
                  (<code>disableCookies</code>). Auf Ihrem Gerät wird nichts
                  gespeichert und nichts ausgelesen. Deshalb greift § 25 TDDDG
                  nicht, und deshalb gibt es kein Einwilligungsbanner.</td></tr>
          <tr><th>Adresse gekürzt, bevor sie uns verlässt</th>
              <td>Ihre IP-Adresse wird auf unserem Webserver gekürzt – bei IPv4
                  auf die ersten zwei Blöcke (<code>203.0.113.42</code> wird zu
                  <code>203.0.0.0</code>), bei IPv6 auf die ersten 48 Bit. Erst
                  diese gekürzte Fassung erreicht die Auswertung. Die
                  vollständige Adresse wird nirgends gespeichert. Das ist keine
                  Einstellung, die sich versehentlich ändern lässt, sondern in
                  der Software so festgelegt.</td></tr>
          <tr><th>Auf unserer eigenen Domain</th>
              <td>Der Zähler wird von <code>websecureaudit.de</code> selbst
                  ausgeliefert und die Messwerte gehen an
                  <code>websecureaudit.de</code>. Ihr Browser baut keine
                  Verbindung zu einer fremden Domain auf. Der Server, der die
                  Auswertung führt, ist unser eigener und steht ebenfalls in
                  Deutschland.</td></tr>
          <tr><th>Do Not Track wird beachtet</th>
              <td>Haben Sie in Ihrem Browser „Do Not Track“ aktiviert, wird
                  nicht gemessen. Sie müssen dafür nichts weiter tun.</td></tr>
          <tr><th>Was erhoben wird</th>
              <td>Aufgerufene Seite, Verweisquelle, Zeitpunkt, gekürzte
                  IP-Adresse, Browsertyp, Betriebssystem und Bildschirmgröße.
                  Keine Namen, keine Adressen, keine Formulareingaben. Unser
                  Server reicht nur eine feste Liste von Messwerten an die
                  Auswertung weiter; eine Besucherkennung, Ortsangaben oder einen
                  Zeitpunkt, die ein Browser mitschicken könnte, verwirft
                  er.</td></tr>
          <tr><th>Grundlage und Dauer</th>
              <td>Berechtigtes Interesse an einer bedarfsgerechten Gestaltung
                  der Website (Art. 6 Abs. 1 lit. f DSGVO). Die Messdaten werden
                  nach 12 Monaten gelöscht.</td></tr>
          <tr><th>Widerspruch</th>
              <td>Aktivieren Sie „Do Not Track“, oder schreiben Sie uns eine
                  formlose E-Mail an
                  <a href="mailto:{a["mail"]}">{a["mail"]}</a>
                  (Art. 21 DSGVO).</td></tr>
        </table>
        <p><strong>Warum wir das offenlegen, obwohl es unauffällig wäre:</strong>
           Wir prüfen fremde Websites unter anderem darauf, ob sie ihre
           Messwerkzeuge korrekt angeben. Was wir dort verlangen, gilt hier
           zuerst.</p>

        <h2>8a. Cookies</h2>
        <p><strong>websecureaudit.de setzt keine Cookies</strong> und speichert
           nichts auf Ihrem Gerät – auch die Reichweitenmessung nicht, siehe
           oben. Es sind keine Werbewerkzeuge eingebunden, und es werden keine
           Inhalte von fremden Servern nachgeladen: keine externen
           Schriftarten, keine CDN-Skripte, keine eingebetteten Karten oder
           Videos.</p>
        <p><strong>app.websecureaudit.de setzt höchstens zwei Cookies.</strong>
           Sobald Sie sich anmelden: <code>wsa_sitzung</code>. Es enthält Ihr
           Sitzungstoken, gilt 30 Tage, ist für Skripte im Browser nicht lesbar
           (HttpOnly), wird nur über HTTPS übertragen (Secure) und nicht an
           fremde Seiten mitgeschickt (SameSite=Lax). Beim Abmelden wird es
           gelöscht.</p>
        <p>Wählen Sie eine Sprache – über den Umschalter „DE | EN“, in den
           Kontoeinstellungen oder über einen Verweis von der englischen
           Website –, merkt sich das Portal sie im Cookie
           <code>wsa_sprache</code>. Es enthält nur „de“ oder „en“, keine
           Kennung, gilt ein Jahr, ist für Skripte nicht lesbar (HttpOnly),
           wird nur über HTTPS übertragen (Secure) und nicht an fremde Seiten
           mitgeschickt (SameSite=Lax).</p>
        <p>Ein Einwilligungsbanner gibt es deshalb auf beiden Seiten nicht,
           und zwar aus zwei getrennten Gründen. Die Reichweitenmessung
           speichert nichts auf Ihrem Gerät und liest nichts davon aus –
           § 25 TDDDG setzt aber genau das voraus und greift hier deshalb
           nicht. Und die beiden Cookies im Portal sind nach § 25 Abs. 2 Nr. 2
           TDDDG einwilligungsfrei, weil sie unbedingt erforderlich sind, damit
           der ausdrücklich gewünschte Dienst bereitgestellt werden kann –
           ohne das Anmeldecookie gibt es keine Anmeldung, und das
           Sprachcookie wird nur gesetzt, wenn Sie eine Sprache wählen, um
           Ihnen die Seiten in dieser Sprache auszuliefern. Etwas anderes
           speichern wir nicht auf Ihrem Gerät.</p>
        <p>Der PayPal-Spendenknopf ist ein gewöhnlicher Link. Erst wenn Sie ihn
           anklicken, gelangen Sie zu PayPal; dort gelten die Datenschutzhinweise
           von PayPal.</p>

        <h2>8b. Wenn Sie weitere Prüfungen kaufen</h2>
        <p>Kaufen Sie zusätzliche Prüfungen, wird die Zahlung über
           <strong>PayPal</strong> abgewickelt. Dabei werden folgende Daten
           verarbeitet:</p>
        <table>
          <tr><th>An PayPal übermittelt</th>
              <td>Betrag, Währung und die geprüfte Domain als Verwendungszweck.
                  <strong>Ihre Zahlungsdaten geben Sie ausschließlich bei
                  PayPal ein</strong> – Kontonummern oder Kartendaten erreichen
                  uns nie.</td></tr>
          <tr><th>Bei uns gespeichert</th>
              <td>Die Bestellnummer von PayPal, die Domain, der Betrag, der
                  Zahlungsstatus und der Zeitpunkt. Damit weisen wir nach,
                  wofür die Prüfungen freigeschaltet wurden.</td></tr>
          <tr><th>Grundlage</th>
              <td>Erfüllung des Kaufvertrags (Art. 6 Abs. 1 lit. b DSGVO) und
                  handels- sowie steuerrechtliche Aufbewahrungspflichten
                  (Art. 6 Abs. 1 lit. c DSGVO).</td></tr>
          <tr><th>Speicherdauer</th>
              <td>Zahlungsbelege <strong>10 Jahre</strong> nach § 147 AO und
                  § 257 HGB. Diese Frist geht der Löschung auf Verlangen vor –
                  wir dürfen sie nicht abkürzen.</td></tr>
          <tr><th>Drittland</th>
              <td>PayPal ist ein Anbieter mit Sitz außerhalb des EWR
                  (PayPal (Europe) S.à r.l. et Cie, S.C.A., Luxemburg, mit
                  Konzernverbindungen in die USA). Die Übermittlung stützt sich
                  auf Art. 49 Abs. 1 lit. b DSGVO: Sie ist für die Erfüllung
                  des Vertrags erforderlich, den Sie mit uns schließen. Es
                  gelten zusätzlich die Datenschutzhinweise von PayPal.</td></tr>
        </table>
        <p>Nutzen Sie nur die kostenlose Prüfung, entsteht keiner dieser
           Datensätze.</p>

        <h2>9. Verarbeitungszwecke im Überblick</h2>
        <ul>
          <li>Durchführung der angefragten Prüfung einer Domain</li>
          <li>Zustellung des Berichts an die angegebene E-Mail-Adresse</li>
          <li>Führung eines Kontos mit Verlauf und wiederholten Prüfungen</li>
          <li>Nachweis, dass eine Domain Ihnen zuzurechnen ist</li>
          <li>Bearbeitung von Anfragen über das Formular für das System-Audit</li>
          <li>Begrenzung von Missbrauch und sicherer Betrieb</li>
          <li>Cookiefreie Reichweitenmessung zur Gestaltung der Website</li>
          <li>Abwicklung des Kaufs weiterer Prüfungen</li>
        </ul>
        <p>Eine darüber hinausgehende Verarbeitung findet nicht statt. Es erfolgt
           keine automatisierte Entscheidungsfindung und kein Profiling. Wir
           verwenden Ihre Adresse nicht für Werbung und geben sie nicht weiter.</p>

        <h2>10. Datenschutzbeauftragter</h2>
        <p>Ein Datenschutzbeauftragter ist nicht bestellt: Die Voraussetzungen des
           Art. 37 DSGVO und des § 38 BDSG liegen nicht vor. Für alle Fragen zum
           Datenschutz erreichen Sie den Verantwortlichen direkt unter
           <a href="mailto:{a["mail"]}">{a["mail"]}</a>.</p>

        <h2>11. Empfänger</h2>
        <p>Website, Portal, Datenbank und Postfach werden bei der Mittwald CM
           Service GmbH &amp; Co. KG, Königsberger Straße 4–6, 32339 Espelkamp,
           betrieben. Das Unternehmen ist als Auftragsverarbeiter nach Art. 28
           DSGVO tätig; ein entsprechender Vertrag besteht. Die Server stehen in
           Deutschland.</p>
        <p>Eine Weitergabe Ihrer Daten an weitere Dritte findet nicht statt. Wir
           verkaufen keine Daten.</p>

        <h2>12. Drittlandübermittlung</h2>
        <p>Für die kostenlose Prüfung, das Portal und die Reichweitenmessung
           findet eine Übermittlung personenbezogener Daten in ein Drittland
           außerhalb der EU beziehungsweise des EWR <strong>nicht</strong>
           statt. Website, Portal, Prüfung, Auswertung und Postfach laufen
           vollständig in Deutschland.</p>
        <p>Drei Berührungspunkte mit Anbietern außerhalb des EWR nennen wir der
           Vollständigkeit halber:</p>
        <ul>
          <li><strong>Beim Kauf weiterer Prüfungen</strong> werden Zahlungsdaten
              an PayPal übermittelt – siehe Abschnitt 8b. Das betrifft nur, wer
              tatsächlich kauft.</li>
        </ul>
        <ul>
          <li>Der <strong>Spendenknopf</strong> verweist auf PayPal. Es ist ein
              gewöhnlicher Link: Solange Sie ihn nicht anklicken, werden keine
              Daten an PayPal übertragen.</li>
          <li>Für die Messung der Ladezeit kann die Prüfung die
              <strong>PageSpeed-Insights-Schnittstelle von Google</strong>
              abrufen. Übermittelt wird dabei ausschließlich die Adresse der zu
              prüfenden, öffentlich erreichbaren Seite – keine Daten über Sie,
              keine E-Mail-Adresse, keine IP-Adresse eines Besuchers. Ist die
              Schnittstelle nicht eingerichtet, unterbleibt der Abruf, und der
              Bericht weist das aus.</li>
        </ul>

        <h2>13. Was bei der Prüfung passiert</h2>
        <p>Die Prüfung ruft die angegebene Domain so ab, wie es auch ein Besucher
           oder eine Suchmaschine täte: rein lesend, ohne Eingriff in das System.
           Es werden keine Schwachstellen ausgenutzt. Haben Sie einen Zugang nach
           Abschnitt 5 hinterlegt, meldet sich die Prüfung zusätzlich an Ihrem
           eigenen System an – ebenfalls ausschließlich lesend.</p>
        <p>Der Bericht geht per Mail an die bestätigte Adresse. Das
           Prüfergebnis bleibt – bei der kostenlosen Prüfung wie im Portal –
           nach Abschnitt 6 erhalten; das PDF erzeugen wir für den Versand und
           legen es nicht gesondert ab.</p>

        <h2>14. Datensicherheit</h2>
        <ul>
          <li>Alle Verbindungen laufen ausschließlich über HTTPS.</li>
          <li>Passwörter liegen nur als PBKDF2-Prüfwert mit Zufallssalz vor.</li>
          <li>Sitzungs- und Einmal-Token stehen nur als Prüfwert in der Datenbank.</li>
          <li>Links zum Bestätigen und zum Festlegen eines Passworts tragen ihr
              Token in der Adresse; im Zugriffsprotokoll des Servers wird es
              unkenntlich gemacht, ebenso versehentlich in der Adresse
              übertragene Passwörter.</li>
          <li>Jedes Konto braucht ein Passwort; ohne Passwort erreicht ein Konto
              nur die Seite, auf der es eines festlegt. Wer sein Passwort ändert
              oder festlegt, beendet damit alle anderen Sitzungen.</li>
          <li>Der zweite Faktor ist gegen Durchprobieren begrenzt; jeder Code
              der Authenticator-App gilt nur einmal.</li>
          <li>Hinterlegte Zugänge sind verschlüsselt; der Schlüssel liegt getrennt
              von der Datenbank. Sie gehen nur an Ihre nachgewiesene Seite.</li>
          <li>Formulare sind gegen seitenübergreifende Anfragefälschung
              geschützt (CSRF-Token).</li>
          <li>Die Prüfung verweigert Ziele im internen Netz, damit sie nicht als
              Werkzeug gegen fremde Systeme missbraucht werden kann.</li>
        </ul>

        <h2>15. Ihre Rechte</h2>
        <ul>
          <li>Auskunft über die zu Ihnen verarbeiteten Daten (Art. 15 DSGVO)</li>
          <li>Berichtigung (Art. 16) und Löschung (Art. 17)</li>
          <li>Einschränkung der Verarbeitung (Art. 18)</li>
          <li>Datenübertragbarkeit (Art. 20)</li>
          <li>Widerspruch gegen Verarbeitungen auf Grundlage berechtigter
              Interessen (Art. 21)</li>
          <li>Widerruf einer erteilten Einwilligung mit Wirkung für die Zukunft
              (Art. 7 Abs. 3) – eine formlose E-Mail genügt</li>
        </ul>
        <p>Für Auskunft, Export und Löschung nutzen Sie am schnellsten die
           Kontoseite im Portal (Abschnitt 7). Für alles Übrige genügt eine
           E-Mail an <a href="mailto:{a["mail"]}">{a["mail"]}</a>.</p>
        <p>Beschwerderecht bei einer Aufsichtsbehörde, für uns zuständig:
           Der Hamburgische Beauftragte für Datenschutz und Informationsfreiheit,
           Ludwig-Erhard-Straße 22, 20459 Hamburg.</p>

        <h2>16. Stand</h2>
        <p>Diese Erklärung hat den Stand {DATENSCHUTZ_STAND}. Ändert sich etwas an
           der Verarbeitung, ändern wir sie mit.</p>
    """, pfad="/datenschutz", aktiv="/datenschutz",
        beschreibung="Welche Daten Prüfung und Portal verarbeiten, wie hinterlegte Zugangsdaten geschützt sind, wie lange wir speichern und welche Rechte Sie haben.",
        seo_titel="Datenschutzerklärung: Daten, Fristen und Ihre Rechte", sprache=sprache)


def _nutzungsbedingungen_html(sprache: str = sprachen.STANDARD) -> str:
    a = ANBIETER
    if sprachen.normalisieren(sprache) != sprachen.STANDARD:
        return _englischer_rechtstext(
            "nutzungsbedingungen", "/nutzungsbedingungen",
            rechtstexte.nutzungsbedingungen(
                a, _rechtspfade(sprache), bezahlung.PRUEFUNGEN_JE_KAUF,
                html.escape(bezahlung.preis_text()), DATENSCHUTZ_STAND_EN),
            sprache)
    return _doc_page("Nutzungsbedingungen", f"""
        <p>Diese Bedingungen gelten für die kostenlose Prüfung auf
           websecureaudit.de und für das Kundenportal auf
           app.websecureaudit.de.</p>

        <h2>1. Anbieter</h2>
        <address>
          {html.escape(a["name"])}<br>
          {html.escape(a["strasse"])}<br>
          {html.escape(a["ort"])}<br>
          E-Mail: <a href="mailto:{a["mail"]}">{a["mail"]}</a>
        </address>

        <h2>2. Was der Dienst leistet</h2>
        <p>Der Dienst prüft eine Website automatisiert auf technische Merkmale
           aus den Bereichen Sicherheit, Datenschutz, Auffindbarkeit,
           Erreichbarkeit und gesetzliche Pflichtangaben und erstellt daraus
           einen Bericht.</p>
        <p><strong>Der Bericht ist keine Rechtsberatung.</strong> Er benennt
           technische Beobachtungen und ordnet sie ein. Ob ein Befund im
           Einzelfall rechtlich erheblich ist, klärt eine Rechtsberatung – wir
           erbringen keine.</p>
        <p><strong>Der Bericht ist auch keine Garantie für Sicherheit.</strong>
           Eine automatisierte Prüfung von außen findet, wonach sie sucht. Ein
           Bericht ohne Befund bedeutet nicht, dass eine Seite sicher ist. Die
           genannten Aufwände und Kosten sind Spannen zur Budgetplanung und kein
           Angebot.</p>

        <h2>3. Wer eine Prüfung beauftragen darf</h2>
        <p>Sie dürfen nur Websites prüfen lassen, die Ihnen gehören oder für die
           Sie eine Berechtigung des Inhabers haben. Das ist keine Formalie: Eine
           Prüfung erzeugt Last auf einem fremden System.</p>
        <p>Deshalb gilt technisch:</p>
        <ul>
          <li>Bei der kostenlosen Prüfung muss Ihre E-Mail-Adresse zur geprüften
              Domain gehören. Geprüft wird erst, wenn Sie den Link in unserer
              Bestätigungsmail an diese Adresse anklicken (Double-Opt-in).</li>
          <li>Reine Endungen (etwa <code>co.uk</code> oder
              <code>github.io</code>) und Domains von Freemail-Diensten (etwa
              <code>gmail.com</code>) lassen sich über das Formular nicht
              prüfen.</li>
          <li>Im Portal ist ein Domain-Nachweis Pflicht, bevor eine Domain
              wiederholt geprüft werden darf. Er wird regelmäßig erneut
              geprüft; entfällt er, pausiert die wiederholte Prüfung.</li>
        </ul>
        <p>Prüfungen fremder Seiten ohne Berechtigung sind untersagt und können
           strafbar sein.</p>

        <h2>4. Konto</h2>
        <ul>
          <li>Ein Konto ist für die kostenlose Einzelprüfung nicht nötig.</li>
          <li>Die Angaben bei der Registrierung müssen zutreffen; die
              E-Mail-Adresse muss Ihnen gehören.</li>
          <li>Sie halten Ihr Passwort geheim und melden uns einen Verdacht auf
              Missbrauch. Wir empfehlen ein Passwort, das Sie nirgends sonst
              verwenden.</li>
          <li>Ein Konto ist persönlich. Die Weitergabe der Anmeldedaten an Dritte
              ist nicht gestattet.</li>
          <li>Sie können Ihr Konto jederzeit selbst löschen. Wir können ein Konto
              sperren, wenn es gegen diese Bedingungen verstößt; bei geringfügigen
              Verstößen weisen wir vorher darauf hin.</li>
        </ul>

        <h2>5. Hinterlegte Zugangsdaten</h2>
        <p>Hinterlegen Sie im Portal einen Zugang zu Ihrem Redaktions- oder
           Shopsystem, gilt zusätzlich der
           <a href="/auftragsverarbeitung">Vertrag zur Auftragsverarbeitung</a>.
           Sie sichern zu, dass Sie zur Erteilung dieses Zugangs berechtigt
           sind.</p>
        <p>Wir empfehlen ausdrücklich ein Anwendungspasswort statt des
           Administratorkennworts: Es lässt sich einzeln widerrufen und öffnet
           nur die Programmierschnittstelle. Wie wir den Zugang schützen, steht in
           Abschnitt 5 der <a href="/datenschutz">Datenschutzerklärung</a>.</p>

        <h2>6. Faire Nutzung</h2>
        <p>Der Dienst ist auf normale Nutzung ausgelegt. Es gelten
           Mengengrenzen – eine kostenlose Prüfung je Domain und 24 Stunden,
           dazu eine Obergrenze je Stunde und Absender gegen schubweise
           Anfragen und höchstens fünf Anfragen über das Formular je
           Empfängeradresse und 24 Stunden. Nicht gestattet sind automatisierte Massenabfragen, Versuche,
           die Grenzen zu umgehen, sowie jede Nutzung, die den Betrieb oder
           fremde Systeme beeinträchtigt.</p>

        <h2>7. Verfügbarkeit</h2>
        <p>Der Dienst wird ohne zugesicherte Verfügbarkeit bereitgestellt. Wartung,
           Störungen und Weiterentwicklung können zu Unterbrechungen führen. Die
           kostenlose Prüfung ist eine freiwillige Leistung; ein Anspruch auf sie
           besteht nicht.</p>

        <h2>8. Preise und Kontingent</h2>
        <p><strong>Eine Prüfung je Domain und 24 Stunden ist kostenlos.</strong>
           Das ist bewusst so gesetzt: Jede Prüfung erzeugt Last auf einer
           fremden Seite und Rechenzeit bei uns, und wer dieselbe Domain
           fünfmal am Tag prüft, bekommt fünfmal fast dasselbe Ergebnis.</p>
        <p>Reicht das nicht, können Sie <strong>{bezahlung.PRUEFUNGEN_JE_KAUF} weitere
           Prüfungen für {html.escape(bezahlung.preis_text())}</strong> kaufen. Einmalig, kein Abo, keine Anmeldung. Sie
           gelten für die Domain, für die Sie sie gekauft haben, und verfallen
           nicht. Sie können den Kauf beliebig oft wiederholen.</p>
        <p>Der Preis ist ein Endpreis. Nach § 19 UStG wird keine Umsatzsteuer
           ausgewiesen.</p>
        <p>Bezahlt wird über PayPal. Der Vertrag kommt zustande, wenn PayPal die
           Zahlung bestätigt; die Prüfungen stehen unmittelbar danach bereit.
           Zum Widerruf siehe die <a href="/widerruf">Widerrufsbelehrung</a>.</p>
        <p><strong>Scheitert eine bezahlte Prüfung aus einem Grund, der bei uns
           liegt, wird sie zurückgebucht</strong> – automatisch, ohne dass Sie
           sich melden müssen.</p>
        <p>Kostenpflichtige Leistungen darüber hinaus – etwa das System-Audit
           mit Zugang – kommen nur durch eine gesonderte Vereinbarung in
           Textform zustande, in der Umfang und Preis vorher genannt sind. Aus
           der Nutzung des Portals allein entstehen keine Kosten.</p>

        <h2>9. Rechte an den Berichten</h2>
        <p>Der Bericht zu Ihrer Domain gehört Ihnen. Sie dürfen ihn frei
           verwenden, weitergeben und Dritten vorlegen, etwa Ihrer Agentur oder
           Ihrem Dienstleister. Die zugrundeliegende Software und die Prüftexte
           bleiben beim Anbieter.</p>

        <h2>10. Haftung</h2>
        <p>Wir haften unbeschränkt bei Vorsatz und grober Fahrlässigkeit sowie
           für Schäden aus der Verletzung des Lebens, des Körpers oder der
           Gesundheit. Bei einfacher Fahrlässigkeit haften wir nur bei Verletzung
           einer Pflicht, deren Erfüllung die ordnungsgemäße Durchführung
           überhaupt erst ermöglicht und auf deren Einhaltung Sie regelmäßig
           vertrauen dürfen, und der Höhe nach begrenzt auf den vorhersehbaren,
           vertragstypischen Schaden. Die Haftung nach dem
           Produkthaftungsgesetz bleibt unberührt.</p>
        <p>Für Entscheidungen, die Sie auf Grundlage eines Berichts treffen,
           haften wir nicht – siehe Abschnitt 2.</p>

        <h2>11. Änderungen</h2>
        <p>Wir können diese Bedingungen ändern, wenn sich der Dienst oder die
           Rechtslage ändert. Über wesentliche Änderungen informieren wir
           Kontoinhaber mindestens 14 Tage vorher per E-Mail. Widersprechen Sie,
           können Sie Ihr Konto bis zum Wirksamwerden löschen.</p>

        <h2>12. Schlussbestimmungen</h2>
        <p>Es gilt deutsches Recht. Sind Sie Verbraucher, bleiben die zwingenden
           Verbraucherschutzvorschriften Ihres Aufenthaltsstaats unberührt. Wir
           sind weder verpflichtet noch bereit, an einem Streitbeilegungsverfahren
           vor einer Verbraucherschlichtungsstelle teilzunehmen.</p>
        <p>Stand: {DATENSCHUTZ_STAND}. Verwandte Seiten:
           <a href="/datenschutz">Datenschutzerklärung</a> ·
           <a href="/auftragsverarbeitung">Auftragsverarbeitung</a> ·
           <a href="/impressum">Impressum</a></p>
    """, pfad="/nutzungsbedingungen", aktiv="/nutzungsbedingungen",
        beschreibung="Wer eine Prüfung beauftragen darf, was der Bericht leistet und was nicht, das Kontingent je 24 Stunden, Preise und Haftung.",
        seo_titel="Nutzungsbedingungen: Kontingent, Preise und Haftung", sprache=sprache)


def _auftragsverarbeitung_html(sprache: str = sprachen.STANDARD) -> str:
    """Art. 28 DSGVO – gilt, sobald ein Kunde einen Backend-Zugang hinterlegt.

    Ab diesem Moment sehen wir Daten aus seiner Installation, die nicht ihm
    selbst gehören, sondern seinen Redakteuren und Kunden. Er ist dafür der
    Verantwortliche, wir sind sein Auftragsverarbeiter – und dann verlangt
    Art. 28 Abs. 3 diesen Vertrag in Textform.
    """
    a = ANBIETER
    if sprachen.normalisieren(sprache) != sprachen.STANDARD:
        return _englischer_rechtstext(
            "auftragsverarbeitung", "/auftragsverarbeitung",
            rechtstexte.auftragsverarbeitung(a, _rechtspfade(sprache),
                                             DATENSCHUTZ_STAND_EN), sprache)
    return _doc_page("Vertrag zur Auftragsverarbeitung", f"""
        <p><strong>Kurz gesagt:</strong> Diesen Vertrag brauchen Sie nur, wenn
           Sie im Portal einen Zugang zu Ihrem Redaktionssystem oder Shop
           hinterlegen. Nutzen Sie nur die Prüfung von außen, sehen wir
           ausschließlich das, was ohnehin öffentlich ist – dann ist hier nichts
           zu regeln und dieser Vertrag kommt nicht zur Anwendung.</p>

        <h2>1. Parteien</h2>
        <table>
          <tr><th>Verantwortlicher</th>
              <td>Der Inhaber des Portalkontos, im Folgenden
                  „Auftraggeber“.</td></tr>
          <tr><th>Auftragsverarbeiter</th>
              <td>{html.escape(a["name"])}, {html.escape(a["strasse"])},
                  {html.escape(a["ort"])},
                  <a href="mailto:{a["mail"]}">{a["mail"]}</a>,
                  im Folgenden „Auftragnehmer“.</td></tr>
        </table>
        <p>Der Vertrag kommt zustande, indem der Auftraggeber im Portal einen
           Zugang zu seinem System hinterlegt und dabei diesen Vertrag bestätigt.
           Er gilt in Textform nach Art. 28 Abs. 9 DSGVO.</p>

        <h2>2. Gegenstand und Dauer</h2>
        <p><strong>Gegenstand</strong> ist die automatisierte technische Prüfung
           der Website und des dahinterliegenden Redaktions- oder Shopsystems des
           Auftraggebers, soweit dafür der hinterlegte Zugang verwendet wird.</p>
        <p><strong>Dauer:</strong> Der Vertrag läuft, solange ein Zugang
           hinterlegt ist. Er endet automatisch, sobald der Auftraggeber den
           Zugang entfernt, die Domain entfernt oder sein Konto löscht.</p>

        <h2>3. Art und Zweck der Verarbeitung</h2>
        <p>Der Auftragnehmer meldet sich mit dem hinterlegten Zugang an der
           Installation des Auftraggebers an und liest dort technische Angaben
           aus: installierte Erweiterungen und deren Versionen, ausstehende
           Aktualisierungen, Konfigurationswerte sowie Benutzerkonten und deren
           Rollen. Daraus entsteht der Prüfbericht.</p>
        <p><strong>Die Verarbeitung ist rein lesend.</strong> Der Auftragnehmer
           verändert keine Inhalte, installiert nichts, löscht nichts und legt
           keine Benutzer an.</p>

        <h2>4. Art der Daten und Kreis der Betroffenen</h2>
        <table>
          <tr><th>Art der personenbezogenen Daten</th>
              <td>Benutzernamen, Anzeigenamen, E-Mail-Adressen, Rollen und
                  Berechtigungen sowie Zeitpunkte der letzten Anmeldung aus der
                  Installation des Auftraggebers.</td></tr>
          <tr><th>Kreis der betroffenen Personen</th>
              <td>Beschäftigte, Redakteure und sonstige Nutzer mit einem
                  Benutzerkonto in der Installation des Auftraggebers.</td></tr>
        </table>
        <p>Der Auftragnehmer erhebt aus der Installation <strong>keine
           Inhaltsdaten</strong>: keine Bestellungen, keine Kundendatensätze,
           keine Zahlungsdaten, keine Nachrichten. Er ruft ausschließlich die
           technischen Verwaltungsschnittstellen ab, die für die Prüfung
           nötig sind.</p>

        <h2>5. Weisungsrecht</h2>
        <p>Der Auftragnehmer verarbeitet die Daten ausschließlich auf
           dokumentierte Weisung des Auftraggebers. Die Weisung ergibt sich aus
           diesem Vertrag und aus den Einstellungen, die der Auftraggeber im
           Portal vornimmt – insbesondere daraus, welche Domain er hinterlegt und
           mit welchem Intervall er prüfen lässt. Weitere Weisungen erteilt er in
           Textform an <a href="mailto:{a["mail"]}">{a["mail"]}</a>.</p>
        <p>Hält der Auftragnehmer eine Weisung für rechtswidrig, teilt er dies
           mit und darf ihre Ausführung aussetzen.</p>

        <h2>6. Vertraulichkeit</h2>
        <p>Der Auftragnehmer arbeitet ohne Beschäftigte; die Verarbeitung erfolgt
           allein durch den unter Nummer 1 genannten Inhaber, der zur
           Vertraulichkeit verpflichtet ist. Werden künftig Personen
           hinzugezogen, verpflichtet der Auftragnehmer sie zuvor
           schriftlich zur Vertraulichkeit nach Art. 28 Abs. 3 lit. b DSGVO.</p>

        <h2>7. Technische und organisatorische Maßnahmen (Art. 32 DSGVO)</h2>
        <table>
          <tr><th>Verschlüsselte Ablage der Zugangsdaten</th>
              <td>Der hinterlegte Zugang steht ausschließlich als Chiffretext in
                  der Datenbank (Fernet: AES-128/CBC mit HMAC-SHA256). Der
                  Schlüssel liegt in der Serverumgebung, nicht in der Datenbank.
                  Beides müsste getrennt erbeutet werden.</td></tr>
          <tr><th>Kein Rücklesen</th>
              <td>Ein gespeichertes Geheimnis wird über die Oberfläche nicht
                  wieder ausgegeben und erscheint nicht im Datenexport.</td></tr>
          <tr><th>Zugangskontrolle</th>
              <td>Anmeldung mit E-Mail und Passwort, Passwörter nur als
                  PBKDF2-Prüfwert mit Zufallssalz, Sperre nach fünf
                  Fehlversuchen, Sitzungstoken nur als Prüfwert gespeichert.</td></tr>
          <tr><th>Berechtigungsprüfung</th>
              <td>Ein Zugang kann nur zu einer Domain hinterlegt werden, deren
                  Zugehörigkeit der Auftraggeber zuvor nachgewiesen hat.</td></tr>
          <tr><th>Übertragungskontrolle</th>
              <td>Ausschließlich HTTPS, sowohl im Portal als auch beim Abruf der
                  Installation des Auftraggebers.</td></tr>
          <tr><th>Eingabekontrolle</th>
              <td>Formulare sind gegen seitenübergreifende Anfragefälschung
                  gesichert (CSRF-Token).</td></tr>
          <tr><th>Trennungskontrolle</th>
              <td>Jeder Datensatz hängt an genau einem Konto; die Abfragen sind
                  auf das angemeldete Konto begrenzt.</td></tr>
          <tr><th>Verfügbarkeit</th>
              <td>Tägliche Sicherung der Datenbank und der Ergebnisdateien durch
                  den Hoster.</td></tr>
          <tr><th>Löschkonzept</th>
              <td>Prüfergebnisse werden nach 24 Monaten automatisch gelöscht;
                  hinterlegte Zugänge sofort auf Verlangen.</td></tr>
        </table>
        <p>Die Maßnahmen unterliegen dem technischen Fortschritt. Der
           Auftragnehmer darf sie anpassen, solange das Schutzniveau nicht
           unterschritten wird.</p>

        <h2>8. Unterauftragsverarbeiter</h2>
        <p>Der Auftraggeber stimmt der Beauftragung des folgenden
           Unterauftragsverarbeiters zu:</p>
        <table>
          <tr><th>Mittwald CM Service GmbH &amp; Co. KG</th>
              <td>Königsberger Straße 4–6, 32339 Espelkamp, Deutschland –
                  Betrieb von Server, Datenbank und Postfach. Serverstandort
                  Deutschland.</td></tr>
        </table>
        <p>Weitere Unterauftragsverarbeiter setzt der Auftragnehmer nur nach
           vorheriger Information des Auftraggebers ein. Der Auftraggeber kann
           einer Änderung binnen 14 Tagen aus wichtigem Grund widersprechen; in
           diesem Fall darf jede Seite den Vertrag kündigen.</p>

        <h2>9. Unterstützung des Auftraggebers</h2>
        <p>Der Auftragnehmer unterstützt den Auftraggeber im Rahmen des
           Zumutbaren bei:</p>
        <ul>
          <li>Anfragen betroffener Personen nach Art. 12 bis 23 DSGVO,</li>
          <li>der Sicherheit der Verarbeitung nach Art. 32 DSGVO,</li>
          <li>der Meldung von Verletzungen des Schutzes personenbezogener Daten
              nach Art. 33 und 34 DSGVO,</li>
          <li>einer Datenschutz-Folgenabschätzung nach Art. 35 und 36 DSGVO.</li>
        </ul>
        <p>Wendet sich eine betroffene Person unmittelbar an den Auftragnehmer,
           leitet er die Anfrage unverzüglich an den Auftraggeber weiter und
           beantwortet sie nicht selbst.</p>

        <h2>10. Meldung von Verletzungen</h2>
        <p>Der Auftragnehmer meldet dem Auftraggeber jede ihm bekannt gewordene
           Verletzung des Schutzes personenbezogener Daten
           <strong>unverzüglich, spätestens innerhalb von 24 Stunden</strong>
           nach Kenntnis, per E-Mail an die im Konto hinterlegte Adresse. Die
           Meldung beschreibt Art und Umfang der Verletzung sowie die ergriffenen
           Maßnahmen.</p>

        <h2>11. Löschung und Rückgabe</h2>
        <p>Der Auftraggeber kann den hinterlegten Zugang jederzeit selbst im
           Portal entfernen; er wird damit sofort gelöscht. Mit dem Ende des
           Vertrags löscht der Auftragnehmer alle hinterlegten Zugangsdaten. Eine
           Rückgabe kommt nicht in Betracht, weil das Geheimnis
           konstruktionsbedingt nicht wieder ausgegeben wird und beim
           Auftraggeber ohnehin vorliegt.</p>
        <p>Prüfberichte bleiben nach der in der Datenschutzerklärung genannten
           Frist von 24 Monaten erhalten oder werden auf Verlangen des
           Auftraggebers vorher gelöscht.</p>

        <h2>12. Nachweise und Kontrollen</h2>
        <p>Der Auftragnehmer weist die Einhaltung dieses Vertrags auf Anfrage in
           Textform nach. Der Auftraggeber ist berechtigt, sich von der Einhaltung
           zu überzeugen; Kontrollen sind mit angemessener Frist anzukündigen und
           dürfen den Betrieb nicht unangemessen stören. Der öffentlich
           einsehbare Selbstprüfbericht des Auftragnehmers gilt als erster
           Nachweis.</p>

        <h2>13. Drittland</h2>
        <p>Eine Verarbeitung außerhalb der EU beziehungsweise des EWR findet
           nicht statt.</p>

        <h2>14. Haftung und Schlussbestimmungen</h2>
        <p>Es gilt Art. 82 DSGVO. Im Übrigen gelten die Nutzungsbedingungen des
           Portals. Änderungen bedürfen der Textform. Sollte eine Bestimmung
           unwirksam sein, bleibt der übrige Vertrag wirksam.</p>
        <p>Stand: {DATENSCHUTZ_STAND}. Verwandte Seiten:
           <a href="/datenschutz">Datenschutzerklärung</a> ·
           <a href="/nutzungsbedingungen">Nutzungsbedingungen</a></p>
    """, pfad="/auftragsverarbeitung", aktiv="/auftragsverarbeitung",
        beschreibung="Vertrag zur Auftragsverarbeitung für hinterlegte Backend-Zugänge: Gegenstand, Weisungen, technische Maßnahmen, Unterauftragsverarbeiter und Löschung.",
        seo_titel="Auftragsverarbeitung nach Art. 28 DSGVO – websecureaudit", sprache=sprache)


def _widerruf_html(sprache: str = sprachen.STANDARD) -> str:
    a = ANBIETER
    if sprachen.normalisieren(sprache) != sprachen.STANDARD:
        return _englischer_rechtstext(
            "widerruf", "/widerruf",
            rechtstexte.widerruf(a, _rechtspfade(sprache)), sprache)
    return _doc_page("Widerrufsbelehrung", f"""
        <p>Diese Belehrung gilt für den <strong>kostenpflichtigen Kauf weiterer
           Prüfungen</strong>. Die kostenlose Prüfung über das Formular ist kein
           entgeltlicher Vertrag – dafür gibt es nichts zu widerrufen.</p>

        <h2>Widerrufsrecht</h2>
        <p>Sie haben das Recht, binnen vierzehn Tagen ohne Angabe von Gründen
           diesen Vertrag zu widerrufen. Die Widerrufsfrist beträgt vierzehn Tage
           ab dem Tag des Vertragsschlusses.</p>
        <p>Um Ihr Widerrufsrecht auszuüben, müssen Sie uns
           ({html.escape(a["name"])}, {html.escape(a["strasse"])},
           {html.escape(a["ort"])},
           <a href="mailto:{a["mail"]}">{a["mail"]}</a>) mittels einer
           eindeutigen Erklärung (z. B. ein mit der Post versandter Brief oder
           eine E-Mail) über Ihren Entschluss, diesen Vertrag zu widerrufen,
           informieren. Sie können dafür das
           <a href="#muster">Muster-Widerrufsformular</a> verwenden, das aber
           nicht vorgeschrieben ist.</p>
        <p>Zur Wahrung der Widerrufsfrist reicht es aus, dass Sie die Mitteilung
           über die Ausübung des Widerrufsrechts vor Ablauf der Widerrufsfrist
           absenden.</p>

        <h2>Folgen des Widerrufs</h2>
        <p>Wenn Sie diesen Vertrag widerrufen, haben wir Ihnen alle Zahlungen,
           die wir von Ihnen erhalten haben, unverzüglich und spätestens binnen
           vierzehn Tagen ab dem Tag zurückzuzahlen, an dem die Mitteilung über
           Ihren Widerruf dieses Vertrags bei uns eingegangen ist. Für diese
           Rückzahlung verwenden wir dasselbe Zahlungsmittel, das Sie bei der
           ursprünglichen Transaktion eingesetzt haben, es sei denn, mit Ihnen
           wurde ausdrücklich etwas anderes vereinbart; in keinem Fall werden
           Ihnen wegen dieser Rückzahlung Entgelte berechnet.</p>

        <h2>Vorzeitiges Erlöschen des Widerrufsrechts</h2>
        <p>Das Widerrufsrecht erlischt bei einem Vertrag über die Bereitstellung
           digitaler Inhalte, die nicht auf einem körperlichen Datenträger
           geliefert werden, <strong>wenn wir mit der Ausführung begonnen
           haben</strong>, nachdem Sie</p>
        <ol>
          <li>ausdrücklich zugestimmt haben, dass wir mit der Ausführung des
              Vertrags vor Ablauf der Widerrufsfrist beginnen, und</li>
          <li>Ihre Kenntnis davon bestätigt haben, dass Sie durch Ihre Zustimmung
              mit Beginn der Ausführung des Vertrags Ihr Widerrufsrecht
              verlieren (§ 356 Abs. 5 BGB).</li>
        </ol>
        <p><strong>Was das praktisch heißt.</strong> Beim Kauf setzen Sie ein
           Häkchen mit genau diesen beiden Erklärungen. Die gekauften Prüfungen
           stehen danach sofort bereit. <strong>Solange Sie keine davon genutzt
           haben, erstatten wir trotzdem</strong> – darauf haben Sie zwar streng
           genommen keinen Anspruch mehr, aber wir halten es für richtig.
           Schreiben Sie uns einfach.</p>

        <h2 id="muster">Muster-Widerrufsformular</h2>
        <p class="mono-block">An {html.escape(a["name"])},
           {html.escape(a["strasse"])}, {html.escape(a["ort"])},
           {a["mail"]}:<br><br>
           Hiermit widerrufe(n) ich/wir (*) den von mir/uns (*) abgeschlossenen
           Vertrag über den Kauf der folgenden Waren (*)/die Erbringung der
           folgenden Dienstleistung (*)<br><br>
           Bestellt am (*)/erhalten am (*): ____________<br>
           Name des/der Verbraucher(s): ____________<br>
           Anschrift des/der Verbraucher(s): ____________<br>
           Geprüfte Domain: ____________<br>
           Unterschrift (nur bei Mitteilung auf Papier): ____________<br>
           Datum: ____________<br><br>
           (*) Unzutreffendes streichen.</p>

        <p>Verwandte Seiten:
           <a href="/nutzungsbedingungen">Nutzungsbedingungen</a> ·
           <a href="/datenschutz">Datenschutzerklärung</a> ·
           <a href="/impressum">Impressum</a></p>
    """, pfad="/widerruf", aktiv="/widerruf",
        beschreibung="Widerrufsrecht beim Kauf weiterer Prüfungen, wann es nach § 356 Abs. 5 BGB erlischt, Folgen des Widerrufs und das Musterformular zum Abschreiben.",
        seo_titel="Widerrufsrecht und Muster-Widerrufsformular für Käufe", sprache=sprache)


def _kontakt_html(sprache: str = sprachen.STANDARD) -> str:
    a = ANBIETER
    T = seitentexte.texte(
        seitentexte.KONTAKT, sprache, mail=a["mail"],
        anfrage=sprachen.seiten_link("/", sprache) + "#anfrage")
    return _doc_page(T["titel"], f"""
        <p>{T['einleitung']}</p>

        <h2>{T['h_mail']}</h2>
        <p><a href="mailto:{a["mail"]}">{a["mail"]}</a></p>
        <p>{T['antwortzeit']}</p>

        <h2>{T['h_anschrift']}</h2>
        <address>
          {html.escape(a["name"])}<br>
          {html.escape(a["strasse"])}<br>
          {html.escape(a["ort"])}<br>
          {html.escape(a["land"])}
        </address>

        <h2>{T['h_start']}</h2>
        <p>{T['start']}</p>

        <div class="note">
          <p>{T['luecke']}</p>
        </div>
    """, pfad="/kontakt", aktiv="/kontakt",
        beschreibung=T["beschreibung"],
        seo_titel=T["seo_titel"], sprache=sprache)


def _hilfe_html(sprache: str = sprachen.STANDARD) -> str:
    a = ANBIETER
    T = seitentexte.texte(
        seitentexte.HILFE, sprache, mail=a["mail"], stand=RECHTSSTAND,
        beispiel=BEISPIEL_REPORT,
        backend=sprachen.seiten_link("/", sprache) + "#backend",
        kontakt=sprachen.seiten_link("/kontakt", sprache))
    bereiche = "".join(f"<li>{html.escape(b)}</li>"
                       for b in seitentexte.bereiche(sprache))
    return _doc_page(T["titel"], f"""
        <p>{T['einleitung']}</p>

        <h2>{T['h_kurz']}</h2>
        <p>{T['kurz']}</p>

        <h2>{T['h_ablauf']}</h2>
        <ol>
          <li>{T['ablauf.1']}</li>
          <li>{T['ablauf.2']}</li>
          <li>{T['ablauf.3']}</li>
        </ol>

        <h2>{T['h_voraussetzungen']}</h2>
        <ul>
          <li>{T['vor.1']}</li>
          <li>{T['vor.2']}</li>
          <li>{T['vor.3']}</li>
        </ul>

        <h2>{T['h_geprueft']}</h2>
        <ul>{bereiche}</ul>
        <p>{T['geprueft_ende']}</p>

        <h2>{T['h_ladezeit']}</h2>
        <p>{T['ladezeit.intro']}</p>
        <table>
          <tr><th>{T['ladezeit.labor_th']}</th>
              <td>{T['ladezeit.labor_td']}</td></tr>
          <tr><th>{T['ladezeit.feld_th']}</th>
              <td>{T['ladezeit.feld_td']}</td></tr>
        </table>
        <p>{T['ladezeit.torte']}</p>
        <p>{T['ladezeit.perzentil']}</p>
        <p>{T['ladezeit.wenig_verkehr']}</p>
        <p>{T['ladezeit.massnahmen']}</p>

        <h2>{T['h_systeme']}</h2>
        <p>{T['systeme.jede']}</p>
        <p>{T['systeme.erkannt']}</p>

        <h3>{T['h_gelesen']}</h3>
        <ul>
          <li>{T['gelesen.1']}</li>
          <li>{T['gelesen.2']}</li>
          <li>{T['gelesen.3']}</li>
          <li>{T['gelesen.4']}</li>
          <li>{T['gelesen.5']}</li>
          <li>{T['gelesen.6']}</li>
        </ul>

        <h3>{T['h_grenzen_aussen']}</h3>
        <p>{T['aussen.1']}</p>
        <p>{T['aussen.2']}</p>

        <h2>{T['h_freigabe']}</h2>
        <table>
          <tr><th>{T['freigabe.erteilt_th']}</th>
              <td>{T['freigabe.erteilt_td']}</td></tr>
          <tr><th>{T['freigabe.pruefung_th']}</th>
              <td>{T['freigabe.pruefung_td']}</td></tr>
          <tr><th>{T['freigabe.blockiert_th']}</th>
              <td>{T['freigabe.blockiert_td']}</td></tr>
        </table>

        <h2>{T['h_kosten']}</h2>
        <p>{T['kosten']}</p>

        <h2>{T['h_grenzen']}</h2>
        <ul>
          <li>{T['grenzen.1']}</li>
          <li>{T['grenzen.2']}</li>
          <li>{T['grenzen.3']}</li>
          <li>{T['grenzen.4']}</li>
        </ul>

        <h2>{T['h_probleme']}</h2>
        <h3>{T['problem.mail_h3']}</h3>
        <p>{T['problem.mail']}</p>
        <h3>{T['problem.adresse_h3']}</h3>
        <p>{T['problem.adresse']}</p>
        <h3>{T['problem.dns_h3']}</h3>
        <p>{T['problem.dns']}</p>
        <h3>{T['problem.blockiert_h3']}</h3>
        <p>{T['problem.blockiert']}</p>
    """, pfad="/hilfe", aktiv="/hilfe",
        beschreibung=T["beschreibung"],
        seo_titel=T["seo_titel"], sprache=sprache)


def _system_audit_html(form: dict[str, str] | None = None,
                       fehler: str = "", erfolg: str = "",
                       sprache: str = sprachen.STANDARD) -> str:
    form = form or {}

    def wert(name: str) -> str:
        return html.escape(form.get(name, ""))

    hinweis = ""
    if fehler:
        hinweis = f'<div class="error" role="alert">{html.escape(fehler)}</div>'
    elif erfolg:
        hinweis = f'<div class="status" role="status">{html.escape(erfolg)}</div>'

    T = seitentexte.texte(
        seitentexte.SYSTEMAUDIT, sprache,
        datenschutz=sprachen.seiten_link("/datenschutz", sprache),
        beispiel=BEISPIEL_REPORT, mail=ANBIETER["mail"])
    p_selbst = sprachen.seiten_link("/system-audit", sprache)
    return _doc_page(T["titel"], f"""
        <p>{T['einleitung']}</p>

        <h2>{T['h_vorgehen']}</h2>
        <ol class="steps">
          <li><span class="step" aria-hidden="true">1</span>
            <h3>{T['s1.h3']}</h3>
            <p>{T['s1.p']}</p></li>
          <li><span class="step" aria-hidden="true">2</span>
            <h3>{T['s2.h3']}</h3>
            <p>{T['s2.p']}</p></li>
          <li><span class="step" aria-hidden="true">3</span>
            <h3>{T['s3.h3']}</h3>
            <p>{T['s3.p']}</p></li>
          <li><span class="step" aria-hidden="true">4</span>
            <h3>{T['s4.h3']}</h3>
            <p>{T['s4.p']}</p></li>
          <li><span class="step" aria-hidden="true">5</span>
            <h3>{T['s5.h3']}</h3>
            <p>{T['s5.p']}</p></li>
          <li><span class="step" aria-hidden="true">6</span>
            <h3>{T['s6.h3']}</h3>
            <p>{T['s6.p']}</p></li>
        </ol>

        <h2>{T['h_ladezeit']}</h2>
        <p>{T['ladezeit.intro']}</p>
        <ul>
          <li>{T['ladezeit.labor']}</li>
          <li>{T['ladezeit.feld']}</li>
          <li>{T['ladezeit.massnahmen']}</li>
        </ul>
        <p>{T['ladezeit.wenig']}</p>

        <h2>{T['h_anfrage']}</h2>
        <div class="card">
          <form method="post" action="{p_selbst}">
            {_csrf_feld()}
            <div class="form-grid">
              <div>
                <label for="sa-name">{T['f.name']}</label>
                <input id="sa-name" name="name" type="text" value="{wert("name")}" required>
              </div>
              <div>
                <label for="sa-firma">{T['f.firma']} <span class="field-hint inline">{T['f.optional']}</span></label>
                <input id="sa-firma" name="firma" type="text" value="{wert("firma")}">
              </div>
              <div>
                <label for="sa-domain">{T['f.domain']}</label>
                <input id="sa-domain" name="domain" type="text" placeholder="beispiel.de"
                       value="{wert("domain")}" required>
              </div>
              <div>
                <label for="sa-system">{T['f.system']}</label>
                <input id="sa-system" name="system" type="text"
                       placeholder="{T['f.system_platzhalter']}"
                       value="{wert("system")}" required>
              </div>
              <div>
                <label for="sa-email">{T['f.email']}</label>
                <input id="sa-email" name="email" type="email" value="{wert("email")}" required>
              </div>
              <div>
                <label for="sa-nachricht">{T['f.nachricht']}</label>
                <textarea id="sa-nachricht" name="nachricht" aria-describedby="sa-hint"
                          required>{wert("nachricht")}</textarea>
                <p class="field-hint" id="sa-hint">{T['f.nachricht_hinweis']}</p>
              </div>
              <div class="consent">
                <input id="sa-consent" name="consent" type="checkbox" value="ja" required>
                <label for="sa-consent">{T['f.consent']}</label>
              </div>
              <button type="submit">{T['f.absenden']}</button>
            </div>
          </form>
          {hinweis}
        </div>

        <h2>{T['h_code']}</h2>
        <p>{T['code.intro']}</p>
        <ul>
          <li>{T['code.1']}</li>
          <li>{T['code.2']}</li>
          <li>{T['code.3']}</li>
          <li>{T['code.4']}</li>
          <li>{T['code.5']}</li>
        </ul>
        <p>{T['code.ergebnis']}</p>

        <h2>{T['h_bekommst']}</h2>
        <ul>
          <li>{T['b.1']}</li>
          <li>{T['b.2']}</li>
          <li>{T['b.3']}</li>
          <li>{T['b.4']}</li>
          <li>{T['b.5']}</li>
          <li>{T['b.6']}</li>
          <li>{T['b.7']}</li>
        </ul>

        <div class="note">
          <p>{T['schluss']}</p>
        </div>
    """, aktiv="/system-audit", pfad="/system-audit",
        beschreibung=T["beschreibung"],
        seo_titel=T["seo_titel"], sprache=sprache)


def _send_system_audit_request(form: dict[str, str], client_ip: str,
                               sprache: str = sprachen.STANDARD) -> str:
    """Prüft die Anfrage und schickt sie an den Anbieter.

    Die Mail selbst bleibt deutsch: Sie geht an den Anbieter, nicht an den
    Absender. Uebersetzt werden nur die Meldungen, die der Absender auf der
    Seite zu sehen bekommt.
    """
    # Feldname -> (deutscher Einschub, Schluessel fuers englische Wort)
    pflicht = {"name": ("deinen Namen", "feld.name"),
               "domain": ("die Domain", "feld.domain"),
               "system": ("das eingesetzte System", "feld.system"),
               "email": ("deine E-Mail-Adresse", "feld.email"),
               "nachricht": ("eine kurze Beschreibung", "feld.nachricht")}
    _csrf_pruefen(form)
    for feld, (text, schluessel) in pflicht.items():
        if not (form.get(feld) or "").strip():
            # Der Schluessel statt des deutschen Worts: sprachen.t setzt
            # ihn in der Zielsprache ein. Auf Deutsch bleibt der fertige
            # Satz an der Ausnahme stehen, wie ueberall.
            raise EingabeFehler(f"Bitte gib {text} an.", "sa.feld_fehlt",
                                feld=sprachen.t(schluessel, "en"))
    email = form["email"].strip()
    if email.count("@") != 1 or "." not in email.split("@")[1]:
        raise EingabeFehler("Bitte gib eine gültige E-Mail-Adresse ein.",
                            "fehler.email_ungueltig")
    if form.get("consent") != "ja":
        raise EingabeFehler("Bitte bestätige die Datenschutzbestimmungen.",
                            "fehler.consent")
    if not _smtp_configured():
        raise EingabeFehler("Der Versand ist derzeit nicht konfiguriert. Bitte "
                            f"schreib an {ANBIETER['mail']}.",
                            "sa.kein_versand", mail=ANBIETER["mail"])
    if client_ip and _rate_limited(f"sa:{client_ip}"):
        raise EingabeFehler(
            f"Es sind maximal {AUDIT_MAX_PER_WINDOW} Anfragen pro Stunde "
            "möglich. Bitte später erneut versuchen.",
            "sa.zu_viele", anzahl=AUDIT_MAX_PER_WINDOW)

    felder = [("Name", form["name"]), ("Firma", form.get("firma", "–")),
              ("Domain", form["domain"]), ("System", form["system"]),
              ("E-Mail", email), ("Absender-IP", client_ip or "unbekannt")]
    text = "\n".join(f"{k}: {v}" for k, v in felder)
    text += "\n\nNachricht:\n" + form["nachricht"].strip()
    zeilen = "".join(f"<tr><th align='left'>{html.escape(k)}</th>"
                     f"<td>{html.escape(str(v))}</td></tr>" for k, v in felder)
    koerper = _mail_frame(
        f"<h1 style='margin-top:0;'>Anfrage System-Audit</h1>"
        f"<table style='border-collapse:collapse;'>{zeilen}</table>"
        f"<h2>Nachricht</h2><p>{html.escape(form['nachricht'].strip())}</p>")
    _send_mail(ANBIETER["mail"], f"System-Audit-Anfrage: {form['domain'].strip()}",
               text, koerper, reply_to=email)
    return sprachen.t("sa.erfolg", sprache)


# Der Beispiel-Report ist ein eigenstaendiges Dokument mit eigener
# Gestaltung; er bringt nur seine eigene Abschnittsnavigation mit. Wer ihn
# ueber die Startseite oeffnete, hatte danach kein Menue mehr - nur den
# Markennamen oben links. Die Leiste hier kommt beim Ausliefern dazu, nicht
# in der Datei: Der Report bleibt regenerierbar, und
# beispielreport_erzeugen.py muss von der Verkaufsseite nichts wissen.
#
# Bewusst nicht klebend. Die Leiste des Reports ist es bereits; zwei
# klebende Leisten uebereinander fressen auf dem Telefon die halbe
# Bildschirmhoehe. Diese scrollt weg, die des Reports bleibt.
#
# Die Farben kommen aus den Token des Reports, damit sein Dunkelmodus die
# Leiste mitnimmt.
REPORT_LEISTE_CSS = """
.wsa-leiste { border-bottom:1px solid var(--border); background:var(--surface-2); }
.wsa-leiste-inner { max-width:1120px; margin:0 auto; padding:9px 24px;
  display:flex; align-items:center; gap:10px 16px; flex-wrap:wrap; }
.wsa-leiste-marke { font-weight:640; font-size:14px; color:var(--ink);
  text-decoration:none; letter-spacing:-.02em; }
.wsa-leiste-marke:hover { text-decoration:underline; }
.wsa-leiste-nav { display:flex; gap:2px; flex-wrap:wrap; margin-right:auto; }
.wsa-leiste-nav a { font-size:12.5px; text-decoration:none; color:var(--ink-2);
  padding:6px 9px; border-radius:99px; white-space:nowrap; }
.wsa-leiste-nav a:hover { background:var(--surface); color:var(--ink); }
.wsa-leiste-cta { font-size:12.5px; font-weight:700; text-decoration:none;
  color:#ffffff; background:#0369a1; border-radius:99px; padding:8px 15px;
  white-space:nowrap; }
.wsa-leiste-cta:hover { background:#075985; color:#ffffff; }
.wsa-leiste a:focus-visible { outline:3px solid var(--accent); outline-offset:2px; }
@media (max-width: 640px) {
  .wsa-leiste-inner { padding:9px 16px; }
  .wsa-leiste-nav { width:100%; overflow-x:auto; flex-wrap:nowrap; }
  .wsa-leiste-cta { width:100%; text-align:center; padding:11px 15px; }
}
@media print { .wsa-leiste { display:none; } }
"""


def _report_leiste() -> str:
    return f"""<div class="wsa-leiste">
  <div class="wsa-leiste-inner">
    <a class="wsa-leiste-marke" href="{SITE_URL}/">websecureaudit</a>
    <nav class="wsa-leiste-nav" aria-label="Hauptmenü">
      <a href="{SITE_URL}/#report">Der Report</a>
      <a href="{SITE_URL}/#pruefung">Was geprüft wird</a>
      <a href="{SITE_URL}/#preise">Preise</a>
      <a href="{SITE_URL}/hilfe">Hilfe</a>
      <a href="{SITE_URL}/kontakt">Kontakt</a>
    </nav>
    <a class="wsa-leiste-cta" href="{SITE_URL}/#anfrage">Website kostenlos scannen</a>
  </div>
</div>
"""


def _beispiel_report_html() -> str | None:
    """Der echte, gerenderte Beispiel-Report – der Beleg für jede Zahl auf
    der Landingpage. Fehlt die Datei, greift die alte Kurzvorschau.

    Beim Ausliefern kommt die Leiste der Verkaufsseite dazu; siehe
    `REPORT_LEISTE_CSS`. Bleibt einer der beiden Anker aus, wird der Report
    unveraendert ausgeliefert - lieber ohne Leiste als kaputt.
    """
    path = Path(__file__).resolve().parent / "beispielreport.html"
    try:
        report = path.read_text(encoding="utf-8")
    except OSError:
        _LOG.warning("beispielreport.html nicht gefunden: %s", path)
        return None
    if "</style>" in report and "<body>" in report:
        report = report.replace("</style>", REPORT_LEISTE_CSS + "</style>", 1)
        report = report.replace("<body>", "<body>\n" + _report_leiste(), 1)
    else:
        _LOG.warning("beispielreport.html ohne <style>/<body> – Leiste entfällt")
    return _report_kopf_fuer_den_index(report)


# Die Vorlage setzt „noindex, nofollow" – und das bleibt dort auch so:
# Ein Kundenbericht listet offene Luecken und gehoert in keinen Index.
# Der Musterreport ist der eine Bericht, der oeffentlich sein soll. Die
# Ausnahme steht deshalb hier, an der Stelle des Auslieferns, und nicht
# in der Vorlage.
INDEX_META = (
    '<meta name="robots" content="index, nofollow">'
    '<link rel="canonical" href="%s%s">'
    '<meta name="description" content="Ein vollständiger Beispiel-Report: '
    'Security-Header, TLS, Consent, technisches SEO, Core Web Vitals und '
    'KI-Sichtbarkeit an einem erfundenen Shop – mit Belegen, Schweregraden '
    'und Aufwandsschätzung.">')


def _report_kopf_fuer_den_index(report: str) -> str:
    """Macht den Musterreport indexierbar – ohne den Verweisen zu folgen.

    `index` statt `noindex`, aber `nofollow` bleibt: Der Bericht verweist
    achtzehnmal auf den geprueften Shop, und der ist erfunden. Am
    2026-08-25 loeste `mustersecurereport.de` nicht auf. Ein Crawler
    liefe dort in achtzehn tote Verweise; die eigenen Seiten der Leiste
    stehen ohnehin in der Sitemap und sind von ueberall verlinkt.

    Bleibt die Zeile der Vorlage aus, wird nichts erfunden: Dann ist der
    Bericht lieber nicht im Index als aus Versehen darin.
    """
    marke = '<meta name="robots" content="noindex, nofollow">'
    if marke not in report:
        _LOG.warning("beispielreport.html ohne robots-Zeile – bleibt wie er ist")
        return report
    return report.replace(marke, INDEX_META % (SITE_URL, BEISPIEL_REPORT), 1)


def _preview_page_html() -> str:
    return """
    <!doctype html>
    <html lang="de">
    <head>
      <meta charset="utf-8">
      <title>Preview – WebSecureAudit</title>
      <style>
        body { font-family: Arial, sans-serif; background: #f8fafc; color:#0f172a; margin:0; padding:30px; }
        .wrap { max-width: 1000px; margin:0 auto; background:#fff; border-radius:18px; padding:28px; box-shadow:0 20px 40px rgba(15,23,42,0.08); }
        h1,h2,h3 { color:#0f172a; }
        .meta { color:#475569; }
        .paypal { display:inline-block; margin-top:20px; background:#0070ba; color:#fff; text-decoration:none; border-radius:12px; padding:12px 18px; font-weight:700; }
        ul { line-height:1.8; }
      </style>
    </head>
    <body>
      <div class="wrap">
        <p class="meta">Preview / Beispiel-Output</p>
        <h1>Website-Audit</h1>
        <p><strong>Domain:</strong> example.de</p>
        <p><strong>Ergebnis:</strong> REVIEW_REQUIRED</p>
        <p><strong>Gesamtnote:</strong> 71/100</p>
        <p><strong>Letzte Prüfung:</strong> 2026-08-16</p>
        <h2>Sicherheit</h2>
        <ul>
          <li>HSTS oder sichere Cookie-Flags fehlen</li>
          <li>CSP fehlt oder ist nur Report-Only</li>
          <li>Mixed Content und Form-Übertragung in HTTP</li>
        </ul>
        <h2>SEO &amp; GEO</h2>
        <ul>
          <li>Meta Description fehlt</li>
          <li>llms.txt nicht vorhanden</li>
          <li>robots.txt oder Sitemap fehlen</li>
        </ul>
        <h2>Datenschutz &amp; DSGVO</h2>
        <ul>
          <li>Consent-Mechanik vor Tracking nicht sauber</li>
          <li>Kontakt- und Datenschutz-Links unvollständig</li>
          <li>Nachweise zur Verarbeitung fehlen teilweise</li>
        </ul>
        <a class="paypal" href="https://www.paypal.com/donate/?business=Len.Messerschmidt%40outlook.com&no_note=1&currency_code=EUR" target="_blank" rel="noopener noreferrer">PayPal unterstützen</a>
      </div>
    </body>
    </html>
    """


def create_app() -> WebSecureAuditApp:
    app = WebSecureAuditApp()

    @app.route("/", methods=("GET", "POST"))
    def landing_page(form: dict[str, str]) -> Response:
        if form.get(METHODE_FELD) == "POST":
            domain = (form.get("domain") or "").strip()
            email = (form.get("email") or "").strip()
            client_ip = form.get(CLIENT_IP_FIELD, "")
            try:
                _csrf_pruefen(form)
                checked_domain = _validate_domain(domain)
                # Die Regel "Adresse muss zur Domain gehoeren" gilt ohne
                # Ausnahme, auch fuer die Adresse ohne Tagesgrenze. Sie
                # gehoert zur eigenen Domain und braucht die Umgehung nicht.
                checked_email = _validate_email_for_domain(email, checked_domain)
                if form.get("consent") != "ja":
                    raise EingabeFehler("Bitte bestätige die "
                                        "Datenschutzbestimmungen.",
                                        "fehler.consent")
                from webaudit.optionen import Optionen
                message = _queue_audit(checked_domain, checked_email, client_ip,
                                       _sprache(form),
                                       Optionen.aus_formular(form).to_dict())
                return Response(_landing_page_html(sprache=_sprache(form), success_msg=message), 200)
            except KontingentAus as exc:
                return Response(_landing_page_html(
                    sprache=_sprache(form),
                    form_error=_fehlertext(exc, _sprache(form)),
                    kauf_domain=exc.domain), 200)
            except ValueError as exc:
                return Response(_landing_page_html(
                    sprache=_sprache(form),
                    form_error=_fehlertext(exc, _sprache(form))), 200)
        return Response(_landing_page_html(sprache=_sprache(form)), 200)

    @app.route("/pruefung-bestaetigen", methods=("GET", "POST"))
    def pruefung_bestaetigen(form: dict[str, str]) -> Response:
        """Double-Opt-in: Erst dieser Klick gibt die Pruefung frei."""
        import auftraege

        sprache = _sprache(form)
        token = (form.get("t") or "").strip()
        if form.get(METHODE_FELD) != "POST":
            return Response(_bestaetigung_html(token, sprache), 200,
                            {"Cache-Control": "no-store",
                             "X-Robots-Tag": "noindex"})
        try:
            _csrf_pruefen(form)
            auftrag = auftraege.formular_bestaetigen(token)
        except auftraege.KontingentErschoepft as exc:
            return Response(_bestaetigung_html(
                token, sprache, fehler=_fehlertext(exc, sprache),
                kauf_domain=auftraege.formular_vorschau(token)["domain"]
                if auftraege.formular_vorschau(token) else ""), 200)
        except auftraege.BestaetigungUngueltig:
            return Response(_bestaetigung_html(
                token, sprache, fehler=sprachen.t("optin.ungueltig", sprache)), 200)
        except ValueError as exc:
            return Response(_bestaetigung_html(
                token, sprache, fehler=_fehlertext(exc, sprache)), 200)
        return Response(_bestaetigung_html(
            token, sprache, erfolg=sprachen.t(
                "erfolg.eingereicht", sprache, domain=auftrag["domain"],
                empfaenger=auftrag["empfaenger"])), 200)

    @app.route("/kaufen", methods=("POST",))
    def kaufen(form: dict[str, str]) -> Response:
        """Legt die Bestellung an und leitet zu PayPal weiter."""
        try:
            _csrf_pruefen(form)
        except ValueError as exc:
            return Response(_landing_page_html(
                sprache=_sprache(form),
                form_error=_fehlertext(exc, _sprache(form))), 200)
        try:
            domain = _validate_domain(form.get("domain", ""))
        except ValueError as exc:
            return Response(_landing_page_html(
                sprache=_sprache(form),
                form_error=_fehlertext(exc, _sprache(form))), 200)
        if form.get("sofort") != "ja":
            return Response(_landing_page_html(
                sprache=_sprache(form),
                form_error=sprachen.t("kauf.sofort_fehlt", _sprache(form)),
                kauf_domain=domain), 200)
        try:
            _, ziel = bezahlung.bestellung_anlegen(
                domain, form.get("email", ""),
                rueckkehr=f"{SITE_URL}{sprachen.mit_praefix('/bezahlt', _sprache(form))}",
                abbruch=f"{SITE_URL}{sprachen.mit_praefix('/', _sprache(form))}?abgebrochen=1")
        except bezahlung.ZahlungFehler as exc:
            _LOG.warning("Bestellung fuer %s scheiterte: %s", domain, exc)
            return Response(_landing_page_html(
                sprache=_sprache(form),
                form_error=sprachen.t("kauf.start_fehl", _sprache(form)),
                kauf_domain=domain), 200)
        return Response("", 303, {"Location": ziel})

    @app.route("/bezahlt", methods=("GET",))
    def bezahlt(form: dict[str, str]) -> Response:
        """Der Rücksprung von PayPal. Bestätigt und schreibt gut."""
        order_id = form.get("token") or form.get("order_id") or ""
        if not order_id:
            return Response(_landing_page_html(
                sprache=_sprache(form),
                form_error=sprachen.t("kauf.ohne_nummer", _sprache(form))), 200)
        try:
            erfolg, domain, stand = bezahlung.gutschreiben(order_id)
        except bezahlung.ZahlungFehler as exc:
            _LOG.warning("Rueckkehr zu %s nicht verwertbar: %s", order_id, exc)
            return Response(_landing_page_html(
                sprache=_sprache(form),
                form_error=sprachen.t("kauf.nicht_bestaetigt", _sprache(form))), 200)
        if not erfolg:
            return Response(_landing_page_html(
                sprache=_sprache(form),
                form_error=sprachen.t("kauf.nicht_abgeschlossen", _sprache(form))), 200)
        return Response(_landing_page_html(
            sprache=_sprache(form),
            success_msg=sprachen.t("kauf.bezahlt", _sprache(form),
                                   domain=domain, stand=stand)), 200)

    @app.route("/paypal-meldung", methods=("POST",))
    def paypal_meldung(form: dict[str, str]) -> Response:
        """Webhook von PayPal – die Absicherung für abgebrochene Rücksprünge.

        Antwortet immer 200: PayPal wiederholt sonst tagelang, auch wenn die
        Meldung für uns gar nicht bestimmt war.
        """
        rumpf = form.get(ROHTEXT_FELD, "")
        kopfzeilen = json.loads(form.get(KOPFZEILEN_FELD, "{}") or "{}")
        try:
            bezahlung.webhook_verarbeiten(kopfzeilen, rumpf)
        except Exception:  # noqa: BLE001
            _LOG.exception("PayPal-Meldung nicht verarbeitet")
        return Response("", 200, content_type="text/plain; charset=utf-8")

    @app.route("/stat.js", methods=("GET",))
    def stat_js(form: dict[str, str]) -> Response:
        """Der Zähler, von dieser Domain ausgeliefert statt von Matomo."""
        inhalt = matomo.js()
        if inhalt is None:
            return Response("", 404)
        antwort = Response("", 200,
                           {"Cache-Control": "public, max-age=86400"},
                           content_type="application/javascript; charset=utf-8")
        antwort.data = inhalt
        return antwort

    @app.route("/stat", methods=("GET", "POST"))
    def stat(form: dict[str, str]) -> Response:
        """Nimmt einen Messaufruf entgegen und reicht ihn weiter.

        Antwortet immer 204, auch wenn die Weitergabe scheitert: Was der
        Browser mit einer Fehlermeldung anfangen sollte, ist nicht
        ersichtlich – und eine gescheiterte Messung ist folgenlos.
        """
        matomo.zaehlen(form, form.get(CLIENT_IP_FIELD, ""))
        return Response("", 204, {"Cache-Control": "no-store"})

    @app.route("/favicon.svg", methods=("GET",))
    def favicon(form: dict[str, str]) -> Response:
        return Response(FAVICON_SVG, 200, content_type="image/svg+xml")

    @app.route("/.well-known/security.txt", methods=("GET",))
    def security_txt(form: dict[str, str]) -> Response:
        return Response(_security_txt(), 200, content_type="text/plain; charset=utf-8")

    @app.route("/llms.txt", methods=("GET",))
    def llms_txt(form: dict[str, str]) -> Response:
        return Response(_llms_txt(), 200, content_type="text/plain; charset=utf-8")

    @app.route("/robots.txt", methods=("GET",))
    def robots(form: dict[str, str]) -> Response:
        return Response(_robots_txt(), 200, content_type="text/plain; charset=utf-8")

    @app.route("/sitemap.xml", methods=("GET",))
    def sitemap(form: dict[str, str]) -> Response:
        return Response(_sitemap_xml(), 200,
                        content_type="application/xml; charset=utf-8")

    @app.route("/system-audit", methods=("GET", "POST"))
    def system_audit(form: dict[str, str]) -> Response:
        if form.get(METHODE_FELD) == "POST":
            try:
                meldung = _send_system_audit_request(
                    form, form.get(CLIENT_IP_FIELD, ""), _sprache(form))
                return Response(_system_audit_html(sprache=_sprache(form), erfolg=meldung), 200)
            except ValueError as exc:
                return Response(_system_audit_html(
                    form, sprache=_sprache(form),
                    fehler=_fehlertext(exc, _sprache(form))), 200)
            except Exception:  # noqa: BLE001 - Versandfehler nicht durchreichen
                _LOG.exception("System-Audit-Anfrage konnte nicht versendet werden")
                return Response(_system_audit_html(
                    form, sprache=_sprache(form),
                    fehler=sprachen.t("sa.versand_fehl", _sprache(form),
                                      mail=ANBIETER["mail"])), 200)
        return Response(_system_audit_html(sprache=_sprache(form)), 200)

    @app.route("/impressum", methods=("GET",))
    def impressum(form: dict[str, str]) -> Response:
        return Response(_impressum_html(sprache=_sprache(form)), 200)

    @app.route("/datenschutz", methods=("GET",))
    def datenschutz(form: dict[str, str]) -> Response:
        return Response(_datenschutz_html(sprache=_sprache(form)), 200)

    @app.route("/widerruf", methods=("GET",))
    def widerruf(form: dict[str, str]) -> Response:
        return Response(_widerruf_html(sprache=_sprache(form)), 200)

    @app.route("/nutzungsbedingungen", methods=("GET",))
    def nutzungsbedingungen(form: dict[str, str]) -> Response:
        return Response(_nutzungsbedingungen_html(sprache=_sprache(form)), 200)

    @app.route("/auftragsverarbeitung", methods=("GET",))
    def auftragsverarbeitung(form: dict[str, str]) -> Response:
        return Response(_auftragsverarbeitung_html(sprache=_sprache(form)), 200)

    @app.route("/kontakt", methods=("GET",))
    def kontakt(form: dict[str, str]) -> Response:
        return Response(_kontakt_html(sprache=_sprache(form)), 200)

    @app.route("/hilfe", methods=("GET",))
    def hilfe(form: dict[str, str]) -> Response:
        return Response(_hilfe_html(sprache=_sprache(form)), 200)

    @app.route(BEISPIEL_REPORT, methods=("GET",))
    def beispiel_report(form: dict[str, str]) -> Response:
        report = _beispiel_report_html()
        if report is None:
            return Response(_preview_page_html(), 200)
        return Response(report, 200)

    # Die alten Pfade bleiben als dauerhafte Weiterleitung. 301 statt 302:
    # Nur damit gibt Google die Verweise, die auf die alte Adresse zeigen,
    # an die neue weiter - und traegt die alte aus dem Index aus.
    def _umleitung(ziel: str):
        def weiter(form: dict[str, str]) -> Response:
            return Response("", 301, {"Location": ziel})
        return weiter

    for _alt, _neu in ALTE_PFADE.items():
        app.route(_alt, methods=("GET",))(_umleitung(_neu))

    return app


def main() -> None:
    _load_env_file()
    app = create_app()
    # Schluessel beim Start pruefen, ohne den Start aufzuhalten
    threading.Thread(target=lambda: _psi_gesundheit(erzwingen=True),
                     daemon=True, name="psi-gesundheit").start()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")))


if __name__ == "__main__":
    main()
