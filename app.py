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
import smtplib
import socket
import tempfile
import threading
import time
from email.message import EmailMessage
from pathlib import Path
from typing import Callable

import speicher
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

# Rechtsstand, auf den sich die geprüften Normen beziehen.
RECHTSSTAND = "2026-08-16"
BEISPIEL_REPORT = "/beispiel-report"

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




# Ohne Sitzung und ohne Datenbank: Das Token ist ein HMAC über ein
# Zeitfenster. Es bindet das Formular an diese Seite, ohne Zustand zu halten.
_CSRF_SECRET = os.getenv("CSRF_SECRET", "").encode("utf-8") or os.urandom(32)
CSRF_FIELD = "_token"
CSRF_FENSTER_S = 7200


def _csrf_token(versatz: int = 0) -> str:
    fenster = int(time.time() // CSRF_FENSTER_S) - versatz
    return hmac.new(_CSRF_SECRET, str(fenster).encode("ascii"),
                    hashlib.sha256).hexdigest()[:32]


def _csrf_feld() -> str:
    return f'<input type="hidden" name="{CSRF_FIELD}" value="{_csrf_token()}">'


def _csrf_pruefen(form: dict[str, str]) -> None:
    gesendet = form.get(CSRF_FIELD, "")
    # Das vorige Fenster bleibt gültig, sonst schlägt ein Formular fehl, das
    # beim Ausfüllen die Stunde überschreitet.
    if not any(hmac.compare_digest(gesendet, _csrf_token(v)) for v in (0, 1)):
        raise ValueError("Das Formular ist abgelaufen. Bitte laden Sie die Seite "
                         "neu und senden Sie es erneut.")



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
        "X-Frame-Options": "SAMEORIGIN",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": ("geolocation=(), camera=(), microphone=(), "
                               "payment=(), usb=(), interest-cohort=()"),
        "Cross-Origin-Opener-Policy": "same-origin",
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
        handler = self.routes.get((method, path))
        if handler is None:
            return Response("Not found", 404)
        return handler(form or {})

    def run(self, host: str = "127.0.0.1", port: int = 8000) -> None:
        import http.server
        import socketserver

        class Handler(http.server.BaseHTTPRequestHandler):
            def _antwort(self, response):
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
                self.wfile.write(response.data)

            def _kanonisch(self, parsed):
                """www und Großschreibung auf eine Variante ziehen – sonst
                liefern zwei Hosts denselben Inhalt."""
                host = (self.headers.get("Host") or "").split(":")[0].lower()
                if host.startswith("www."):
                    ziel = f"https://{host[4:]}{self.path}"
                    return Response("", 301, {"Location": ziel})
                return None

            def do_GET(self):
                parsed = urlparse(self.path)
                umleitung = self._kanonisch(parsed)
                if umleitung is not None:
                    return self._antwort(umleitung)
                response = self.server.app.dispatch("GET", parsed.path, {})
                self._antwort(response)

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0") or 0)
                if length > MAX_BODY_BYTES:
                    return self._antwort(Response(
                        _landing_page_html(form_error="Die Anfrage ist zu groß."), 413))
                raw = self.rfile.read(max(0, length)).decode("utf-8", errors="replace")
                form = {}
                for key, values in parse_qs(raw, keep_blank_values=True).items():
                    form[key] = values[0]
                # Vom Client gesendete Werte dürfen die IP nicht überschreiben.
                forwarded = self.headers.get("X-Forwarded-For", "")
                form[CLIENT_IP_FIELD] = (forwarded.split(",")[0].strip()
                                         or self.client_address[0])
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


def _normalize_domain(value: str) -> str:
    domain = (value or "").strip().lower()
    domain = domain.replace("https://", "").replace("http://", "")
    domain = domain.strip("/")
    return domain


def _validate_domain(value: str) -> str:
    domain = _normalize_domain(value)
    if not domain:
        raise ValueError("Bitte geben Sie eine Domain ein.")
    if re.fullmatch(r"[a-z0-9.-]+", domain) is None:
        raise ValueError("Bitte geben Sie eine gültige Domain ein.")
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
        raise ValueError("Bitte geben Sie eine gültige E-Mail-Adresse ein.")
    mail_domain = email.split("@")[1].lower().strip(".")
    domain = domain.lower()
    # Zulässig: exakt die Domain oder eine Subdomain davon (mail.example.de
    # für example.de) sowie umgekehrt www.example.de → example.de.
    naked = domain[4:] if domain.startswith("www.") else domain
    if mail_domain == naked or mail_domain.endswith("." + naked):
        return email
    raise ValueError(
        f"Die E-Mail-Adresse muss zur geprüften Domain gehören – also auf "
        f"@{naked} enden. So stellen wir sicher, dass der Bericht nur an "
        f"jemanden geht, der die Domain betreut.")


def _assert_scannable(domain: str) -> None:
    """Nur öffentlich erreichbare Ziele prüfen.

    Ohne diese Sperre wäre das Formular ein Werkzeug, um aus dem Hosting
    heraus interne Adressen abzuklopfen (SSRF).
    """
    try:
        infos = socket.getaddrinfo(domain, None)
    except socket.gaierror:
        raise ValueError("Diese Domain ist im DNS nicht auflösbar.")
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        if not address.is_global or address.is_multicast:
            raise ValueError("Diese Adresse wird nicht geprüft.")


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


def _backend_zugang(config, domain: str) -> dict | None:
    """Setzt einen hinterlegten Backend-Zugang in die Scan-Konfiguration.

    Die CMS-Pruefung laeuft nur, wenn der Kunde in seinem Profil Zugangsdaten
    fuer eine nachgewiesene Domain abgelegt hat. Ohne Datenbank oder ohne
    Schluessel passiert hier schlicht nichts – der Scan laeuft dann wie
    bisher von aussen.

    Das entschluesselte Geheimnis bleibt in der Konfiguration und darf
    nirgends protokolliert werden.
    """
    try:
        import zugaenge
    except ImportError:
        return None
    try:
        zugang = zugaenge.fuer_scan(domain)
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


def _run_audit(domain: str, empfaenger: str = "") -> tuple[bytes, dict, dict]:
    """Prüft die Domain und liefert (PDF, Kennzahlen, Mailfassungen)."""
    from webaudit import __version__ as webaudit_version
    from webaudit import claudeplan, scoring
    from webaudit.config import Config
    from webaudit.report import render_email_html, render_email_text
    from webaudit.roadmap import build as build_roadmap
    from webaudit.scanner import scan

    config = Config(max_pages=AUDIT_MAX_PAGES, user_agent=AUDIT_USER_AGENT,
                    nur_oeffentliche_ziele=True)
    zugang = _backend_zugang(config, domain)
    result = scan(f"https://{domain}", config)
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
                                   empfaenger=empfaenger)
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
        }
    return pdf, summary, mail


def _audit_worker() -> None:
    """Arbeitet die Prüfaufträge nacheinander ab.

    Bewusst ein einzelner Worker: ein Scan erzeugt Last auf einer fremden
    Seite, mehrere gleichzeitig wären weder höflich noch nötig.
    """
    while True:
        domain, recipient = _audit_queue.get()
        try:
            report, summary, mail = _run_audit(domain, recipient)
            _send_report_mail(recipient, domain, report, summary, mail)
            _LOG.info("Bericht für %s versendet (%s/100)", domain, summary["overall"])
        except Exception as exc:  # noqa: BLE001 - der Worker darf nie sterben
            _LOG.exception("Prüfung für %s fehlgeschlagen", domain)
            try:
                _send_failure_mail(recipient, domain, str(exc))
            except Exception:  # noqa: BLE001
                _LOG.exception("Fehlermeldung an %s nicht zustellbar", recipient)
        finally:
            _audit_queue.task_done()


def _ensure_worker() -> None:
    global _worker
    with _worker_lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_audit_worker,
                                       name="audit-worker", daemon=True)
            _worker.start()


def _queue_audit(domain: str, recipient: str, client_ip: str = "") -> str:
    """Nimmt einen Prüfauftrag an; gibt die Bestätigung für die Seite zurück."""
    if not _smtp_configured():
        raise ValueError("Der Versand ist derzeit nicht konfiguriert. "
                         "Bitte versuchen Sie es später erneut.")
    _assert_scannable(domain)
    for key in (f"ip:{client_ip}" if client_ip else "", f"mail:{recipient.lower()}"):
        if key and _rate_limited(key):
            raise ValueError(f"Es sind maximal {AUDIT_MAX_PER_WINDOW} Prüfungen "
                             f"pro Stunde möglich. Bitte später erneut versuchen.")

    import auftraege
    import datenbank

    if datenbank.ist_konfiguriert():
        # Der Auftrag steht in der Datenbank und ueberlebt einen Neustart.
        # Abgearbeitet wird er vom Cronjob, der jede Minute nachsieht.
        try:
            auftraege.einreihen(domain, recipient, art="formular")
            return (f"Der Bericht für {domain} wird jetzt erstellt und in wenigen "
                    f"Minuten an {recipient} gesendet.")
        except auftraege.KontingentErschoepft as exc:
            raise ValueError(str(exc))
        except Exception:  # noqa: BLE001 - Warteschlange bleibt der Rueckfallweg
            _LOG.exception("Auftrag fuer %s ging nicht in die Datenbank", domain)

    _ensure_worker()
    try:
        _audit_queue.put_nowait((domain, recipient))
    except queue.Full:
        raise ValueError("Es warten derzeit zu viele Prüfungen. "
                         "Bitte versuchen Sie es in einigen Minuten erneut.")
    return (f"Der Bericht für {domain} wird jetzt erstellt und in wenigen "
            f"Minuten an {recipient} gesendet.")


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
               reply_to: str = "") -> None:
    """Verschickt eine Mail; wirft bei Fehlern, damit der Worker es protokolliert."""
    smtp_host = os.getenv("MAIL_HOST")
    smtp_user = os.getenv("MAIL_USER")
    smtp_password = os.getenv("MAIL_PASSWORD")
    smtp_port = int(os.getenv("MAIL_PORT", "587"))
    mail_from = os.getenv("MAIL_FROM", smtp_user or "noreply@websecureaudit.de")

    message = EmailMessage()
    # Zeilenumbrueche aus Formulardaten wuerden sonst eigene Kopfzeilen
    # erzeugen (Header-Injection).
    subject = _kopfzeile(subject)
    recipient = _kopfzeile(recipient)
    reply_to = _kopfzeile(reply_to)
    message["Subject"] = subject
    message["From"] = mail_from
    message["To"] = recipient
    if reply_to:
        message["Reply-To"] = reply_to
    message.set_content(text)
    message.add_alternative(html_body, subtype="html")
    if attachment:
        filename, content = attachment
        message.add_attachment(content, maintype="application", subtype="pdf",
                               filename=filename)

    with smtplib.SMTP(smtp_host, smtp_port, timeout=60) as server:
        if os.getenv("MAIL_USE_TLS", "true").lower() == "true":
            server.starttls()
        if smtp_user and smtp_password:
            server.login(smtp_user, smtp_password)
        server.send_message(message)


def _mail_frame(inner: str) -> str:
    return f"""
        <html>
          <body style="font-family: Arial, sans-serif; background:#f8fafc; color:#0f172a; padding:24px;">
            <div style="max-width:640px; margin:0 auto; background:#fff; border-radius:16px; padding:24px; border:1px solid #e2e8f0;">
              {inner}
              <hr style="border:0; border-top:1px solid #e2e8f0; margin:24px 0;" />
              <p style="font-size:13px; color:#475569;">
                Diese Prüfung ist automatisiert und ersetzt kein manuelles Sicherheitsaudit.
                Unterstützen können Sie das Projekt per
                <a href="{PAYPAL_DONATE_URL}">PayPal</a>.
              </p>
            </div>
          </body>
        </html>
        """


def _subject(domain: str, summary: dict, verdict: str) -> str:
    """Betreff nennt den Entscheid, nicht nur eine Zahl – erkennbar, ohne zu
    alarmieren."""
    blockers = summary["counts"].get("blocker", 0)
    if blockers:
        return (f"Website-Audit {domain} – {blockers} Blocker vor der Freigabe")
    if verdict == "PASS":
        return f"Website-Audit {domain} – freigegeben, {summary['overall']}/100"
    high = summary["counts"].get("high", 0)
    return (f"Website-Audit {domain} – {summary['overall']}/100, "
            f"{high} Punkte mit hoher Priorität")


def _send_report_mail(recipient: str, domain: str, report_pdf: bytes,
                      summary: dict, mail: dict) -> None:
    _send_mail(recipient, _subject(domain, summary, mail["verdict"]),
               mail["text"], mail["html"],
               attachment=(f"go-live-audit-{domain}.pdf", report_pdf))


def _send_failure_mail(recipient: str, domain: str, reason: str) -> None:
    safe_domain = html.escape(domain)
    subject = f"WebSecureAudit – Prüfung für {domain} nicht möglich"
    text = (f"Die Prüfung von {domain} konnte nicht abgeschlossen werden.\n\n"
            f"Grund: {reason}\n\n"
            f"Häufigste Ursache: Die Seite war nicht erreichbar oder hat die "
            f"Prüfung blockiert.")
    inner = f"""
              <h1 style="margin-top:0;">Prüfung für {safe_domain} nicht möglich</h1>
              <p>Die Analyse konnte nicht abgeschlossen werden.</p>
              <p style="color:#b91c1c;"><strong>Grund:</strong> {html.escape(reason)}</p>
              <p>Häufigste Ursache ist eine nicht erreichbare Seite oder eine
              Firewall, die automatisierte Zugriffe blockiert. Sie können es
              später erneut versuchen.</p>
    """
    _send_mail(recipient, subject, text, _mail_frame(inner))


def _phase_cards_html() -> str:
    """Baut die fünf Phasenkarten aus LANDING_PHASES."""
    cards = []
    for phase in LANDING_PHASES:
        items = "".join(f"<li>{html.escape(i)}</li>" for i in phase["items"])
        cards.append(f"""
          <article class="phase">
            <header>
              <h3>{html.escape(phase["name"])}</h3>
              <p class="window">{html.escape(phase["window"])}</p>
            </header>
            <p class="goal">{html.escape(phase["goal"])}</p>

            <h4>Was drin ist</h4>
            <p class="hint">{html.escape(phase["count"])} im Beispiel-Report:</p>
            <ul class="items">{items}</ul>
          </article>""")
    return "".join(cards)


def _landing_page_html(form_error: str | None = None, success_msg: str | None = None) -> str:
    error_box = "" if not form_error else f'<div class="error" role="alert">{html.escape(form_error)}</div>'
    success_box = "" if not success_msg else f'<div class="status" role="status">{html.escape(success_msg)}</div>'
    phase_cards = _phase_cards_html()
    topbar = _topbar("/")
    theme_script = THEME_SCRIPT
    return f"""
    <!doctype html>
    <html lang="de">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Website-Audit: Sicherheit, Datenschutz und KI-Sichtbarkeit prüfen</title>
      {FAVICON_LINKS}
      {_head_meta("Website-Audit: Sicherheit, Datenschutz und KI-Sichtbarkeit", META_BESCHREIBUNG, "/")}
      <script type="application/ld+json">{_jsonld()}</script>
      <style>
        /* Hell ist der Standard. Dunkel gibt es nur über den Umschalter,
           deshalb bewusst kein prefers-color-scheme. Kontraste geprüft:
           Fließtext #41464d auf #ffffff 9.0:1, Links #0369a1 auf #ffffff
           5.9:1, weiße Schrift auf dem Knopf #0369a1 ebenfalls 5.9:1. */
        :root {{
          --plane:#ffffff; --surface:#f8fafc; --surface-2:#eef2f7;
          --ink:#0b0b0b; --ink-2:#41464d; --ink-3:#6b7280;
          --line:#e2e8f0; --line-strong:#cbd5e1;
          --link:#0369a1; --link-hover:#075985;
          --cta:#0369a1; --cta-ink:#ffffff;
          --ok-bg:#e7f6e7; --ok-ink:#0a5c0a; --ok-line:#8fd08f;
          --err-bg:#fbeceb; --err-ink:#a02020; --err-line:#e8a3a0;
        }}
        :root[data-theme="dark"] {{
          --plane:#0f172a; --surface:#141d33; --surface-2:#1c2540;
          --ink:#f1f5f9; --ink-2:#cbd5e1; --ink-3:#94a3b8;
          --line:#243049; --line-strong:#33415c;
          --link:#7dd3fc; --link-hover:#bae6fd;
          --cta:#0284c7; --cta-ink:#ffffff;
          --ok-bg:#0d2a16; --ok-ink:#b7f0c2; --ok-line:#1f5c33;
          --err-bg:#2c1214; --err-ink:#fecaca; --err-line:#7f2a2a;
        }}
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
        .topnav {{ display:flex; gap:2px; flex-wrap:wrap; }}
        .topnav a {{ font-size:0.9rem; text-decoration:none; color:var(--ink-2);
                     padding:6px 10px; border-radius:999px; }}
        .topnav a:hover {{ background:var(--surface-2); color:var(--ink); }}
        .topbar .btn.small {{ padding:7px 14px; font-size:0.9rem; }}
        .theme-toggle {{ border:1px solid var(--line-strong); background:var(--surface);
                         color:var(--ink-2); border-radius:999px; padding:6px 13px;
                         font:inherit; font-size:0.88rem; cursor:pointer; width:auto; }}
        .theme-toggle:hover {{ color:var(--ink); }}

        .container {{ max-width:1180px; margin:0 auto; padding:44px 20px 80px; }}
        .hero {{ display:grid; grid-template-columns:1.15fr 0.85fr; gap:32px; align-items:start; }}
        .eyebrow {{ display:inline-block; background:var(--surface-2); color:var(--link);
                    border:1px solid var(--line-strong); border-radius:999px; padding:6px 12px;
                    font-size:12px; letter-spacing:0.08em; text-transform:uppercase; }}
        h1 {{ font-size:clamp(2.1rem, 4.4vw, 3.4rem); margin:18px 0 16px; }}
        p.lead {{ color:var(--ink-2); font-size:1.08rem; line-height:1.7; }}
        .cta-row {{ display:flex; flex-wrap:wrap; gap:12px; margin-top:24px; }}
        .btn {{ display:inline-flex; align-items:center; justify-content:center;
                border-radius:11px; padding:13px 20px; text-decoration:none; font-weight:700; }}
        .btn.primary {{ background:var(--cta); color:var(--cta-ink); }}
        .btn.primary:hover {{ background:var(--link-hover); color:var(--cta-ink); }}
        .btn.secondary {{ background:var(--surface); border:1px solid var(--line-strong);
                          color:var(--link); }}
        .btn.secondary:hover {{ background:var(--surface-2); }}
        .card {{ background:var(--surface); border:1px solid var(--line); border-radius:18px;
                 padding:24px; }}
        .form-grid {{ display:grid; gap:16px; }}
        label {{ display:block; font-weight:700; margin-bottom:8px; color:var(--ink); }}
        input[type=text], input[type=email], select, textarea {{
          width:100%; border:1px solid var(--line-strong); background:var(--plane);
          color:var(--ink); border-radius:11px; padding:13px 15px; font-size:1rem;
          font-family:inherit; }}
        textarea {{ min-height:130px; resize:vertical; }}
        button[type=submit] {{ width:100%; border:none; border-radius:11px;
          background:var(--cta); color:var(--cta-ink); font-size:1rem; font-weight:700;
          padding:14px 20px; cursor:pointer; }}
        button[type=submit]:hover {{ background:var(--link-hover); }}
        .field-hint {{ margin:6px 0 0; color:var(--ink-3); font-size:0.86rem; line-height:1.5; }}
        .consent {{ display:flex; gap:10px; align-items:flex-start; }}
        .consent input {{ width:20px; height:20px; flex:none; margin-top:2px; }}
        .consent label {{ font-weight:400; color:var(--ink-2); line-height:1.55;
                          font-size:0.92rem; margin:0; }}
        .grid-3 {{ display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:18px;
                   margin-top:24px; }}
        .mini {{ background:var(--surface); border:1px solid var(--line); border-radius:16px;
                 padding:20px; }}
        .mini h3 {{ margin-top:0; font-size:1.05rem; }}
        .mini ul {{ margin:12px 0 0 18px; padding:0; line-height:1.75; }}
        .audit-section {{ margin-top:72px; }}
        .audit-grid {{ display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:20px; }}
        .audit-grid section {{ background:var(--surface); border:1px solid var(--line);
                               border-radius:16px; padding:20px; }}
        .audit-grid h3 {{ margin-top:0; font-size:1.05rem; }}
        .status {{ margin-top:18px; background:var(--ok-bg); color:var(--ok-ink);
                   border:1px solid var(--ok-line); border-radius:11px; padding:13px 15px; }}
        .error {{ margin-top:18px; background:var(--err-bg); color:var(--err-ink);
                  border:1px solid var(--err-line); border-radius:11px; padding:13px 15px; }}
        /* Bewusst nicht in der Akzentfarbe: Die Spende ist kein Handlungsziel
           der Seite und soll sich vom Audit-Knopf unterscheiden. Dunkle
           Schrift auf dem Gold der Marke, Kontrast 11.6:1. */
        .paypal {{ display:inline-block; margin-top:22px; background:#ffc439;
                   border:1px solid #e0a800; color:#0b0b0b;
                   text-decoration:none; border-radius:11px; padding:11px 17px; font-weight:700; }}
        .paypal:hover {{ background:#f0b429; color:#0b0b0b; }}
        .hint {{ color:var(--ink-3); font-size:0.86rem; line-height:1.55; }}
        .ohne-abstand {{ margin-top:0; }}
        .abstand-oben {{ margin-top:10px; }}
        .field-hint.inline {{ display:inline; }}

        .section {{ margin-top:76px; }}
        .section > h2 {{ font-size:clamp(1.6rem, 3vw, 2.2rem); margin:0 0 10px; }}
        .section > p.intro {{ color:var(--ink-2); font-size:1.05rem; max-width:70ch; margin:0 0 24px; }}
        .phases {{ display:grid; grid-template-columns:repeat(5, minmax(0,1fr)); gap:12px; }}
        .phase {{ background:var(--surface); border:1px solid var(--line); border-radius:14px;
                  padding:16px; font-size:0.86rem; }}
        .phase h3 {{ margin:0; font-size:0.98rem; }}
        .phase .window {{ margin:4px 0 10px; color:var(--link); font-size:0.82rem; }}
        .phase .goal {{ color:var(--ink-2); line-height:1.55; margin:0 0 14px; }}
        .phase h4 {{ margin:14px 0 5px; font-size:0.72rem; letter-spacing:0.09em;
                     text-transform:uppercase; color:var(--ink-3); }}
        .phase .items {{ margin:6px 0 0 16px; padding:0; line-height:1.5; }}
        .phase .items li {{ margin-bottom:6px; }}
        .phase .hint {{ margin:6px 0 0; }}
        .calc {{ margin-top:22px; background:var(--surface); border:1px solid var(--line);
                 border-radius:14px; padding:18px 20px; color:var(--ink-2); }}
        .calc strong {{ color:var(--ink); }}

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
                border-radius:5px; padding:1px 5px; font-size:0.92em; }}
        .honest {{ margin-top:20px; border-left:3px solid var(--link); padding:4px 0 4px 16px;
                   color:var(--ink-2); }}

        footer.legal {{ margin-top:72px; border-top:1px solid var(--line); padding-top:20px;
                        color:var(--ink-3); font-size:0.92rem; }}

        a:focus-visible, button:focus-visible, input:focus-visible, textarea:focus-visible,
        select:focus-visible {{ outline:3px solid var(--link); outline-offset:2px; }}
        .skip {{ position:absolute; left:-9999px; top:0; background:var(--ink); color:var(--plane);
                 padding:12px 18px; border-radius:0 0 12px 0; font-weight:700; z-index:30; }}
        .skip:focus {{ left:0; }}
        @media (prefers-reduced-motion: reduce) {{ * {{ animation:none !important;
                 transition:none !important; scroll-behavior:auto !important; }} }}
        @media (max-width: 1100px) {{ .phases {{ grid-template-columns:repeat(2, minmax(0,1fr)); }} }}
        @media (max-width: 900px) {{ .hero, .grid-3, .audit-grid {{ grid-template-columns:1fr; }} }}
        @media (max-width: 640px) {{
          .phases {{ grid-template-columns:1fr; }}
          .container {{ padding:30px 16px 56px; }}
          .topbar-inner {{ padding:10px 16px; gap:10px; }}
          .topnav {{ order:3; width:100%; overflow-x:auto; flex-wrap:nowrap; }}
          .topnav a {{ white-space:nowrap; background:var(--surface-2); }}
          .section {{ margin-top:48px; }}
          .card {{ padding:20px 18px; }}
          .cta-row {{ flex-direction:column; }}
          .cta-row .btn {{ width:100%; }}
          p.lead {{ font-size:1rem; }}
          .mini, .audit-grid section, .steps li {{ padding:18px 16px; }}
          footer.legal {{ margin-top:48px; }}
        }}
        @media (max-width: 380px) {{
          .container {{ padding:24px 13px 48px; }}
          .phase {{ padding:14px 13px; }}
        }}
      </style>
    </head>
    <body>
      <a class="skip" href="#inhalt">Direkt zum Inhalt</a>
      {topbar}
      <main class="container" id="inhalt">
        <div class="hero">
          <div>
            <h1>Aus dem Befund wird ein Plan – mit Phasen und Kostenrahmen.</h1>
            <p class="lead">Passive Prüfung ohne Eingriff in Ihr System. Sie bekommen ein
              Freigabeurteil, einen Phasenplan mit Kostenindikation und fertige
              Aufgabenpakete, die Claude abarbeiten kann.</p>

            <div class="cta-row">
              <a class="btn primary" href="{BEISPIEL_REPORT}">Beispiel-Report</a>
            </div>
          </div>
          <div class="card" id="anfrage">
            <h2 class="ohne-abstand">Audit anfragen</h2>
            <form method="post" action="/">
              {_csrf_feld()}
              <div class="form-grid">
                <div>
                  <label for="domain">Domain</label>
                  <input id="domain" name="domain" type="text" placeholder="beispiel.de" required>
                </div>
                <div>
                  <label for="email">E-Mail</label>
                  <input id="email" name="email" type="email" placeholder="sie@beispiel.de"
                         aria-describedby="email-hint" required>
                  <p class="field-hint" id="email-hint">Muss zur geprüften Domain gehören –
                    wir schicken den Bericht nur an ein Postfach dieser Domain.</p>
                </div>
                <div class="consent">
                  <input id="consent" name="consent" type="checkbox" value="ja" required>
                  <label for="consent">Ich habe die
                    <a href="/datenschutz">Datenschutzbestimmungen</a> gelesen und bin
                    damit einverstanden, dass meine Domain geprüft und der Bericht an
                    meine E-Mail-Adresse geschickt wird.</label>
                </div>
                <button type="submit">Audit anfragen</button>
              </div>
            </form>
            {error_box}
            {success_box}
            <a class="paypal" href="{PAYPAL_DONATE_URL}" target="_blank" rel="noopener noreferrer">PayPal spenden</a>
          </div>
        </div>

        <section class="section" id="umsetzung">
          <h2>So läuft die Behebung</h2>
          <p class="intro">Der Report endet nicht mit einer Liste, sondern mit Aufgaben,
            die jemand abarbeiten kann – und mit einem Lauf, der prüft, ob es gewirkt hat.</p>
          <ol class="steps">
            <li>
              <span class="step" aria-hidden="true">1</span>
              <h3>Scan</h3>
              <p>Passiver Abruf der Seite. Kein Eingriff, keine Last, kein Login nötig.</p>
            </li>
            <li>
              <span class="step" aria-hidden="true">2</span>
              <h3>Report mit Freigabeurteil</h3>
              <p>Freigegeben, Prüfung nötig oder blockiert – mit Beleg zu jedem Befund.</p>
            </li>
            <li>
              <span class="step" aria-hidden="true">3</span>
              <h3>Aufgabenpakete für Claude</h3>
              <p>Ein Ordner <code>claude-fixes/</code> mit Projektplan, Prompts,
                Dateilisten und <code>run.sh</code>.</p>
            </li>
            <li>
              <span class="step" aria-hidden="true">4</span>
              <h3>Verifikationslauf</h3>
              <p>Erneuter Scan mit <code>--expect-resolved</code>: Er bestätigt technisch,
                dass der Befund weg ist.</p>
            </li>
          </ol>
          <p class="honest" id="backend-hinweis"><strong>Was von außen sichtbar ist, hat
            eine Grenze.</strong> Die kostenlose Prüfung sieht nur, was ein Besucher auch
            sieht – Seiten, Header, Zertifikat, ausgelieferte Skripte. Alles hinter einer
            Anmeldung bleibt zu: Benutzerkonten, Plugin-Stände, Datenbank,
            Server-Konfiguration. Dafür gibt es das
            <a href="#backend">Backend-Audit</a>.</p>
          <p class="honest"><strong>Automatisierbar heißt „Claude erstellt den Entwurf",
            nicht „läuft ohne Aufsicht durch".</strong> Rechtliche Einordnungen, Nachweise
            und Freigaben bleiben beim Menschen. Die 98 % im Beispiel sind der Anteil der
            Befunde, für die ein Aufgabenpaket erzeugt wird – nicht der Anteil, der sich
            von selbst erledigt.</p>
        </section>

        <div class="grid-3">
          <div class="mini">
            <h3>Was wird gecrawlt?</h3>
            <ul>
              <li>HTTPS/TLS und SSL-Zertifikat</li>
              <li>Security Headers, CSP, Cookies, CORS</li>
              <li>Open Graph, Canonical, Sitemap, Robots</li>
              <li>llms.txt + KI-Crawler-Sichtbarkeit</li>
              <li>Datenschutz- und Consent-Prüfung</li>
            </ul>
          </div>
          <div class="mini">
            <h3>Was bekommt der Kunde?</h3>
            <ul>
              <li>Audit-Freigabe, Review oder Blocker</li>
              <li>Maßnahmen mit Aufwandsschätzung</li>
              <li>Technische Belege und Empfehlungen</li>
              <li>Phasenplan und Kostenindikator</li>
              <li>E-Mail mit Ergebnis und PayPal-Link</li>
            </ul>
          </div>
          <div class="mini">
            <h3>Warum wichtig?</h3>
            <ul>
              <li>Wiederkehrende Prüfung für neue Projekte</li>
              <li>DSGVO- und TDDDG-Compliance</li>
              <li>SEO/GEO-Performance im Blick</li>
              <li>KI/AI-Act und technische Sicherheit</li>
            </ul>
          </div>
        </div>

        <div class="audit-section">
          <h2>Beispiel-Inhalt des Audit-Reports</h2>
          <div class="audit-grid">
            <section>
              <h3>Sicherheit</h3>
              <ul>
                <li>HSTS, X-Frame-Options und CSP-Prüfung</li>
                <li>Cookie-Sicherheit, Mixed Content und CSRF</li>
                <li>Offene Dateien wie .env, .git, .bak und Debug-Logs</li>
              </ul>
            </section>
            <section>
              <h3>SEO &amp; GEO</h3>
              <ul>
                <li>Title, Description, Canonical und Open Graph</li>
                <li>hreflang, strukturierte Daten und Sitemap</li>
                <li>llms.txt, KI-Crawler-Blockaden und Sichtbarkeit</li>
              </ul>
            </section>
            <section>
              <h3>Datenschutz &amp; DSGVO</h3>
              <ul>
                <li>Consent-Mechanik, Tracking vor Einwilligung</li>
                <li>Impressum, Kontaktwege und Datenschutzhinweise</li>
                <li>Nachweise für Aufzeichnungen und Rechteeinsicht</li>
              </ul>
            </section>
          </div>
        </div>

        <section class="section" id="backend">
          <h2>Backend-Audit – auf Anfrage und kostenpflichtig</h2>
          <p class="intro">Die kostenlose Prüfung ist passiv: Sie meldet sich nirgends an
            und sieht deshalb nur die Außenseite. Wer wissen will, wie es hinter der
            Anmeldung aussieht, braucht ein Audit mit Zugang – und das läuft über eine
            Anfrage, nicht über das Formular.</p>
          <div class="grid-3">
            <div class="mini">
              <h3>Was dabei zusätzlich geprüft wird</h3>
              <ul>
                <li>Benutzerkonten, Rollen und verwaiste Zugänge</li>
                <li>Plugin- und Theme-Stände samt bekannter Schwachstellen</li>
                <li>Ausstehende Updates und ihre Dringlichkeit</li>
                <li>Systemdiagnose und Konfigurationsfehler</li>
                <li>Datenverarbeitung, die von außen nicht sichtbar ist</li>
              </ul>
            </div>
            <div class="mini">
              <h3>Für welche Systeme</h3>
              <ul>
                <li>Shopsysteme – WooCommerce, Shopware, Shopify, Magento, PrestaShop
                  und andere</li>
                <li>Content-Management – WordPress, TYPO3, Drupal, Joomla, Contao
                  und andere</li>
                <li>CRM- und Portalsysteme mit Weboberfläche</li>
                <li>Eigene Webanwendungen, unabhängig von der Technik</li>
              </ul>
              <p class="hint abstand-oben">Der Zugang passt sich dem System an:
                Konto mit Leserechten, API-Token, Basic-Auth oder Session-Cookie. Leserechte
                genügen – es wird nichts geändert, nichts installiert, nichts gelöscht.</p>
            </div>
            <div class="mini">
              <h3>Wie wir damit umgehen</h3>
              <ul>
                <li>Zugang nur für den vereinbarten Zeitraum, danach von Ihnen entzogen</li>
                <li>Eigenes Konto für die Prüfung, kein geteiltes Admin-Passwort</li>
                <li>Zugangsdaten kommen nie über dieses Formular</li>
                <li>Umfang, Aufwand und Preis werden vorher schriftlich vereinbart</li>
              </ul>
            </div>
          </div>
          <p class="calc">
            <strong>Anfragen:</strong> Schreiben Sie an
            <a href="mailto:{ANBIETER["mail"]}">{ANBIETER["mail"]}</a> mit der Domain und
            dem eingesetzten System. Sie bekommen einen Vorschlag über Umfang und Preis;
            der Zugang wird erst danach eingerichtet.
            <strong>Kostenpflichtig, keine Selbstbedienung.</strong>
          </p>
        </section>

        <section class="section" id="phasen">
          <h2>Die fünf Phasen</h2>
          <p class="intro">Jeder Befund landet in genau einer Phase. Die Fenster und Ziele
            stammen aus dem Werkzeug selbst, die Zahlen aus dem
            <a href="{BEISPIEL_REPORT}#plan">Beispiel-Report</a>.</p>
          <div class="phases">{phase_cards}</div>
        </section>

        <footer class="legal">
          <p>Rechtsstand der geprüften Normen: <strong>{RECHTSSTAND}</strong>. Die
            rechtlichen Einordnungen im Report sind technische Indikatoren und ersetzen
            keine Rechtsberatung.</p>
          <p>Alle Zahlen auf dieser Seite stammen aus dem
            <a href="{BEISPIEL_REPORT}">Beispiel-Report</a>. Aufwände und Kosten sind
            Spannen zur Budgetplanung, kein Angebot.</p>
          <p><a href="{PORTAL_URL}">Portal</a> ·
            <a href="/system-audit">System Audit</a> · <a href="/hilfe">Hilfe</a> ·
            <a href="/kontakt">Kontakt</a> ·
            <a href="/datenschutz">Datenschutz</a> · <a href="/impressum">Impressum</a> ·
            <a href="{BEISPIEL_REPORT}">Beispiel-Report</a></p>
          <p>{ANBIETER["name"]} · {ANBIETER["strasse"]} · {ANBIETER["ort"]} ·
            <a href="mailto:{ANBIETER["mail"]}">{ANBIETER["mail"]}</a></p>
        </footer>
      </main>
      {theme_script}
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

MENU = [
    ("/#anfrage", "Audit anfragen"),
    ("/#umsetzung", "Ablauf"),
    ("/#backend", "Backend-Audit"),
    ("/#phasen", "Phasen"),
    ("/beispiel-report", "Beispiel-Report"),
    ("/hilfe", "Hilfe"),
    ("/kontakt", "Kontakt"),
]


def _topbar(aktiv: str = "") -> str:
    """Kopfleiste mit Sprungmarken, System-Audit-Knopf und Umschalter."""
    punkte = "".join(
        '<a href="{}"{}>{}</a>'.format(
            ziel, ' aria-current="page"' if ziel == aktiv else "",
            html.escape(text))
        for ziel, text in MENU)
    return f"""
      <div class="topbar">
        <div class="topbar-inner">
          <a class="brand" href="/">websecureaudit</a>
          <nav class="topnav" aria-label="Hauptmenü">{punkte}</nav>
          <a class="btn small" href="{PORTAL_URL}">Anmelden</a>
          <a class="btn primary small" href="/system-audit">System Audit</a>
          <button class="theme-toggle" id="theme-toggle" type="button"
                  aria-pressed="false">Dunkel</button>
        </div>
      </div>
    """


SITE_URL = "https://websecureaudit.de"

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

# Seiten, die in den Index gehören. Der Beispiel-Report fehlt bewusst: Er
# trägt noindex und ist ein Beleg, keine Landeseite.
SITEMAP_PAGES = ["/", "/system-audit", "/hilfe", "/kontakt", "/datenschutz",
                 "/impressum"]
SITEMAP_STAND = "2026-08-16"
SECURITY_TXT_EXPIRES = "2027-08-16T00:00:00.000Z"
META_BESCHREIBUNG = ("Automatisiertes Website-Audit: Sicherheit, Datenschutz, SEO, KI-Sichtbarkeit und Pflichtangaben. Domain eingeben, Bericht als PDF per E-Mail.")

FAVICON_LINKS = ('<link rel="icon" href="/favicon.svg" type="image/svg+xml">'
                 '<link rel="apple-touch-icon" href="/favicon.svg">')


def _robots_txt() -> str:
    return ("User-agent: *\n"
            "Allow: /\n"
            "Disallow: /beispiel-report\n"
            "Disallow: /preview\n"
            "\n"
            f"Sitemap: {SITE_URL}/sitemap.xml\n")


def _sitemap_xml() -> str:
    eintraege = "".join(
        f"  <url><loc>{SITE_URL}{pfad}</loc>"
        f"<lastmod>{SITEMAP_STAND}</lastmod>"
        f"<priority>{'1.0' if pfad == '/' else '0.6'}</priority></url>\n"
        for pfad in SITEMAP_PAGES)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{eintraege}"
            "</urlset>\n")


ANBIETER = {
    "name": "Len Messerschmidt",
    "strasse": "Norderreihe 21",
    "ort": "22767 Hamburg",
    "land": "Deutschland",
    "mail": "info@websecureaudit.de",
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

- [Startseite]({SITE_URL}/): Was geprüft wird, die fünf Phasen bis zur Freigabe,
  Formular für das kostenlose Audit.
- [System Audit]({SITE_URL}/system-audit): Kostenpflichtiges Audit mit Lesezugang
  zum Backend – Shopsysteme, CMS, CRM, eigene Webanwendungen. Vorgehensweise in
  sechs Schritten und Anfrageformular.
- [Hilfe]({SITE_URL}/hilfe): Ablauf, Voraussetzungen, alle 17 Prüfbereiche,
  Erklärung des Freigabeurteils, Rechenweg der Kostenindikation, Grenzen der
  Prüfung.
- [Kontakt]({SITE_URL}/kontakt): E-Mail und Anschrift.

## Rechtliches

- [Datenschutzerklärung]({SITE_URL}/datenschutz): Keine Cookies, kein Tracking.
- [Impressum]({SITE_URL}/impressum)

## Fakten

- Prüfung passiv und lesend, ohne Anmeldung und ohne Eingriff.
- Kostenlose Prüfung: bis zu 8 Seiten, Ergebnis in wenigen Minuten per E-Mail.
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
                "founder": ANBIETER["name"],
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


def _head_meta(titel: str, beschreibung: str, pfad: str) -> str:
    """Kanonische URL, Beschreibung und Vorschaudaten – für jede Seite eigen."""
    url = f"{SITE_URL}{pfad}"
    return (f'<meta name="description" content="{html.escape(beschreibung)}">'
            f'<link rel="canonical" href="{html.escape(url)}">'
            f'<meta property="og:type" content="website">'
            f'<meta property="og:site_name" content="websecureaudit">'
            f'<meta property="og:locale" content="de_DE">'
            f'<meta property="og:title" content="{html.escape(titel)}">'
            f'<meta property="og:description" content="{html.escape(beschreibung)}">'
            f'<meta property="og:url" content="{html.escape(url)}">'
            f'<meta name="twitter:card" content="summary">'
            f'<meta name="twitter:title" content="{html.escape(titel)}">'
            f'<meta name="twitter:description" content="{html.escape(beschreibung)}">')



def _doc_page(title: str, body: str, aktiv: str = "",
              beschreibung: str = "", pfad: str = "") -> str:
    """Gemeinsames Gerüst für Impressum, Datenschutz, Hilfe, Kontakt und
    System-Audit – gleiche Farbwerte und derselbe Umschalter wie die
    Startseite."""
    return f"""
    <!doctype html>
    <html lang="de">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>{html.escape(title)} – Website-Audit für Sicherheit und Recht</title>
      {FAVICON_LINKS}
      {_head_meta(title + " – websecureaudit", beschreibung or META_BESCHREIBUNG, pfad or aktiv or "/")}
      <style>
        :root {{
          --plane:#ffffff; --surface:#f8fafc; --surface-2:#eef2f7;
          --ink:#0b0b0b; --ink-2:#41464d; --ink-3:#6b7280;
          --line:#e2e8f0; --line-strong:#cbd5e1;
          --link:#0369a1; --link-hover:#075985;
          --cta:#0369a1; --cta-ink:#ffffff;
          --ok-bg:#e7f6e7; --ok-ink:#0a5c0a; --ok-line:#8fd08f;
          --err-bg:#fbeceb; --err-ink:#a02020; --err-line:#e8a3a0;
        }}
        :root[data-theme="dark"] {{
          --plane:#0f172a; --surface:#141d33; --surface-2:#1c2540;
          --ink:#f1f5f9; --ink-2:#cbd5e1; --ink-3:#94a3b8;
          --line:#243049; --line-strong:#33415c;
          --link:#7dd3fc; --link-hover:#bae6fd;
          --cta:#0284c7; --cta-ink:#ffffff;
          --ok-bg:#0d2a16; --ok-ink:#b7f0c2; --ok-line:#1f5c33;
          --err-bg:#2c1214; --err-ink:#fecaca; --err-line:#7f2a2a;
        }}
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
        .theme-toggle {{ border:1px solid var(--line-strong); background:var(--surface);
                         color:var(--ink-2); border-radius:999px; padding:6px 13px;
                         font:inherit; font-size:0.88rem; cursor:pointer; }}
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
          .topnav {{ order:3; width:100%; overflow-x:auto; flex-wrap:nowrap; }}
          .topnav a {{ white-space:nowrap; background:var(--surface-2); }}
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
      {_topbar(aktiv)}
      <main class="wrap">
        <h1>{html.escape(title)}</h1>
        {body}
        <footer>
          <p>Rechtsstand: {RECHTSSTAND} · <a href="/">Zurück zur Startseite</a></p>
        </footer>
      </main>
      {THEME_SCRIPT}
    </body>
    </html>
    """


def _impressum_html() -> str:
    a = ANBIETER
    return _doc_page("Impressum", f"""
        <h2>Angaben nach § 5 DDG</h2>
        <address>
          {html.escape(a["name"])}<br>
          {html.escape(a["strasse"])}<br>
          {html.escape(a["ort"])}<br>
          {html.escape(a["land"])}
        </address>

        <h2>Kontakt</h2>
        <p>E-Mail: <a href="mailto:{a["mail"]}">{a["mail"]}</a><br>
           Zweiter Kontaktweg: <a href="/system-audit">Anfrageformular</a><br>
           Postanschrift: siehe oben</p>
        <p>Eine Telefonnummer wird nicht vorgehalten; Anfragen werden schriftlich
           beantwortet, in der Regel innerhalb von zwei Werktagen.</p>

        <h2>Vertretungsberechtigte Person</h2>
        <p>{html.escape(a["name"])} (Einzelunternehmen, keine Eintragung im
           Handelsregister).</p>

        <h2>Verantwortlich für den Inhalt nach § 18 Abs. 2 MStV</h2>
        <p>{html.escape(a["name"])}, Anschrift wie oben.</p>

        <h2>Verbraucherstreitbeilegung</h2>
        <p>Wir sind nicht verpflichtet und nicht bereit, an einem
           Streitbeilegungsverfahren vor einer Verbraucherschlichtungsstelle
           teilzunehmen (§ 36 VSBG).</p>

        <h2>Haftung für Inhalte und Prüfergebnisse</h2>
        <p>Die automatisierte Prüfung wertet öffentlich abrufbare Merkmale einer
           Website aus. Die Ergebnisse sind technische Indikatoren und ersetzen
           weder eine manuelle Sicherheitsprüfung noch eine Rechtsberatung. Für
           Entscheidungen, die allein auf dem Bericht beruhen, wird keine Haftung
           übernommen.</p>
    """, pfad="/impressum", aktiv="/impressum",
        beschreibung="Impressum von websecureaudit: Anbieter, Anschrift und Kontakt nach § 5 DDG.")


def _datenschutz_html() -> str:
    a = ANBIETER
    return _doc_page("Datenschutzerklärung", f"""
        <h2>1. Verantwortlicher</h2>
        <address>
          {html.escape(a["name"])}<br>
          {html.escape(a["strasse"])}<br>
          {html.escape(a["ort"])}<br>
          E-Mail: <a href="mailto:{a["mail"]}">{a["mail"]}</a>
        </address>

        <h2>2. Welche Daten wir verarbeiten</h2>
        <table>
          <tr><th>Daten</th><td>Wozu, auf welcher Grundlage, wie lange</td></tr>
          <tr><th>Domain, die Sie eingeben</th>
              <td>Um die Prüfung durchzuführen. Grundlage: Ihre Einwilligung
                  (Art. 6 Abs. 1 lit. a DSGVO). Die Domain wird nur für die Dauer
                  der Prüfung verarbeitet und nicht dauerhaft gespeichert.</td></tr>
          <tr><th>Ihre E-Mail-Adresse</th>
              <td>Um Ihnen den Bericht zu schicken. Grundlage: Ihre Einwilligung
                  (Art. 6 Abs. 1 lit. a DSGVO). Sie verbleibt in unserem
                  Postausgang, solange die Nachricht dort abgelegt ist.</td></tr>
          <tr><th>IP-Adresse beim Absenden des Formulars</th>
              <td>Um Missbrauch zu begrenzen (höchstens drei Prüfungen pro Stunde).
                  Grundlage: berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO).
                  Die Adresse wird ausschließlich im Arbeitsspeicher gehalten und
                  nach einer Stunde verworfen – sie wird nicht in eine Datei
                  geschrieben.</td></tr>
          <tr><th>Verbindungsdaten beim Aufruf der Seite</th>
              <td>Technisch notwendige Daten, die unser Hoster beim Ausliefern der
                  Seite verarbeitet. Grundlage: berechtigtes Interesse am sicheren
                  Betrieb (Art. 6 Abs. 1 lit. f DSGVO).</td></tr>
        </table>

        <h2>3. Verarbeitungszwecke im Überblick</h2>
        <ul>
          <li>Durchführung der angefragten Prüfung einer Domain</li>
          <li>Zustellung des Berichts an die angegebene E-Mail-Adresse</li>
          <li>Bearbeitung von Anfragen über das Formular für das System-Audit</li>
          <li>Begrenzung von Missbrauch und sicherer Betrieb der Website</li>
        </ul>
        <p>Eine darüber hinausgehende Verarbeitung findet nicht statt. Es erfolgt
           keine automatisierte Entscheidungsfindung und kein Profiling.</p>

        <h2>4. Datenschutzbeauftragter</h2>
        <p>Ein Datenschutzbeauftragter ist nicht bestellt: Die Voraussetzungen des
           Art. 37 DSGVO und des § 38 BDSG liegen nicht vor. Für alle Fragen zum
           Datenschutz erreichen Sie den Verantwortlichen direkt unter
           <a href="mailto:{a["mail"]}">{a["mail"]}</a>.</p>

        <h2>5. Drittlandübermittlung</h2>
        <p>Eine Übermittlung personenbezogener Daten in ein Drittland außerhalb der
           EU beziehungsweise des EWR findet <strong>nicht</strong> statt. Website,
           Prüfung und Postfach laufen vollständig in Deutschland.</p>
        <p>Der Spendenknopf verweist auf PayPal, einen Anbieter mit Sitz außerhalb
           des EWR. Es handelt sich um einen gewöhnlichen Link: Solange Sie ihn nicht
           anklicken, werden keine Daten an PayPal übertragen. Nach dem Klick gilt
           die Datenschutzerklärung von PayPal.</p>

        <h2>6. Keine Cookies, kein Tracking</h2>
        <p>Diese Website setzt <strong>keine Cookies</strong> und speichert nichts
           auf Ihrem Gerät. Es sind keine Analyse-, Werbe- oder Reichweitenmess-
           werkzeuge eingebunden, und es werden keine Inhalte von fremden Servern
           nachgeladen – keine externen Schriftarten, keine CDN-Skripte, keine
           eingebetteten Karten oder Videos. Deshalb gibt es hier auch kein
           Einwilligungsbanner: Nach § 25 TDDDG ist eines nur nötig, wenn
           Informationen auf dem Endgerät gespeichert oder ausgelesen werden.
           Genau das passiert hier nicht.</p>
        <p>Der PayPal-Spendenknopf ist ein gewöhnlicher Link. Erst wenn Sie ihn
           anklicken, gelangen Sie zu PayPal; dort gelten die
           Datenschutzhinweise von PayPal.</p>

        <h2>7. Empfänger</h2>
        <p>Die Website und das Postfach werden bei der Mittwald CM Service GmbH &amp;
           Co. KG, Königsberger Straße 4–6, 32339 Espelkamp, betrieben. Das
           Unternehmen ist als Auftragsverarbeiter nach Art. 28 DSGVO tätig. Eine
           Weitergabe Ihrer Daten an weitere Dritte findet nicht statt.</p>

        <h2>8. Was bei der Prüfung passiert</h2>
        <p>Die Prüfung ruft die angegebene Domain so ab, wie es auch ein Besucher
           oder eine Suchmaschine täte: rein lesend, ohne Anmeldung, ohne Eingriff
           in das System. Es werden keine Schwachstellen ausgenutzt und keine
           Daten aus der geprüften Seite dauerhaft gespeichert. Der erzeugte
           Bericht wird Ihnen zugeschickt und danach verworfen.</p>
        <p>Damit ein Bericht nur an Berechtigte geht, muss Ihre E-Mail-Adresse zur
           geprüften Domain gehören.</p>

        <h2>9. Ihre Rechte</h2>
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
        <p>Beschwerderecht bei einer Aufsichtsbehörde, für uns zuständig:
           Der Hamburgische Beauftragte für Datenschutz und Informationsfreiheit,
           Ludwig-Erhard-Straße 22, 20459 Hamburg.</p>
    """, pfad="/datenschutz", aktiv="/datenschutz",
        beschreibung="Datenschutzerklärung: welche Daten verarbeitet werden, warum es kein Cookie-Banner gibt und welche Rechte Sie haben.")


def _kontakt_html() -> str:
    a = ANBIETER
    return _doc_page("Kontakt", f"""
        <p>Fragen zum Bericht, zu einem einzelnen Befund oder zur Zusammenarbeit
           beantworten wir per E-Mail.</p>

        <h2>E-Mail</h2>
        <p><a href="mailto:{a["mail"]}">{a["mail"]}</a></p>
        <p>Wir antworten in der Regel innerhalb von zwei Werktagen. Wenn es um
           einen konkreten Bericht geht, nennen Sie bitte die geprüfte Domain und
           das Datum der Prüfung – beides steht im Kopf des Berichts.</p>

        <h2>Anschrift</h2>
        <address>
          {html.escape(a["name"])}<br>
          {html.escape(a["strasse"])}<br>
          {html.escape(a["ort"])}<br>
          {html.escape(a["land"])}
        </address>

        <h2>Prüfung anfordern</h2>
        <p>Eine Prüfung starten Sie direkt über das
           <a href="/#anfrage">Formular auf der Startseite</a>. Dafür brauchen Sie
           keine Anmeldung; die E-Mail-Adresse muss lediglich zur geprüften Domain
           gehören.</p>

        <div class="note">
          <p><strong>Sicherheitslücke gefunden?</strong> Wenn Sie ein Problem an
             dieser Seite selbst entdecken, schreiben Sie bitte an
             <a href="mailto:{a["mail"]}">{a["mail"]}</a>, bevor Sie es
             veröffentlichen. Wir melden uns zurück.</p>
        </div>
    """, pfad="/kontakt", aktiv="/kontakt",
        beschreibung="Kontakt zu websecureaudit: E-Mail, Anschrift und Weg zur Prüfungsanfrage.")


def _hilfe_html() -> str:
    a = ANBIETER
    bereiche = "".join(f"<li>{html.escape(b)}</li>" for b in [
        "Sicherheit: Header, Cookies, Formulare, Mixed Content",
        "Authentifizierung, Session und Zugriff",
        "TLS und Zertifikat",
        "Öffentlich erreichbare Pfade und Dateien",
        "Aktualität von Core, Plugins und Bibliotheken",
        "SEO",
        "GEO – Sichtbarkeit in KI-Systemen",
        "GEO – Geo-Targeting und Mehrsprachigkeit",
        "Performance und Core Web Vitals",
        "Barrierefreiheit / BFSG",
        "Backend und Betrieb",
        "Datenschutz / DSGVO",
        "Consent und § 25 TDDDG",
        "Pflichtangaben und Informationspflichten",
        "NIS2 / BSIG",
        "Digital Services Act",
        "KI-Governance nach AI Act und KI-Sicherheit",
    ])
    return _doc_page("Hilfe", f"""
        <p>Diese Seite erklärt, was die Prüfung tut, was Sie bekommen und wo die
           Grenzen liegen. Wenn eine Frage offenbleibt, schreiben Sie an
           <a href="mailto:{a["mail"]}">{a["mail"]}</a>.</p>

        <h2>In drei Sätzen</h2>
        <p>Sie geben eine Domain und eine dazugehörige E-Mail-Adresse ein. Wir rufen
           die Seite lesend ab, bewerten sie in 17 Prüfbereichen und erzeugen daraus
           einen Bericht mit Freigabeurteil, Einzelbefunden, Phasenplan und
           Kostenindikation. Den Bericht bekommen Sie als PDF per E-Mail.</p>

        <h2>Ablauf</h2>
        <ol>
          <li><strong>Formular absenden.</strong> Die Seite bestätigt sofort; die
              Prüfung läuft im Hintergrund.</li>
          <li><strong>Prüfung.</strong> Wir rufen bis zu acht Seiten der Domain ab.
              Das dauert meist unter einer Minute.</li>
          <li><strong>Bericht.</strong> Sie erhalten eine E-Mail mit dem PDF im
              Anhang. In der Mail stehen bereits Note, Freigabeurteil und die
              dringendsten Punkte.</li>
        </ol>

        <h2>Voraussetzungen</h2>
        <ul>
          <li><strong>Die E-Mail-Adresse muss zur Domain gehören.</strong> Für
              <code>beispiel.de</code> also eine Adresse, die auf
              <code>@beispiel.de</code> endet. Andernfalls bricht das Formular mit
              einer Fehlermeldung ab. So geht ein Bericht über eine Domain nur an
              jemanden, der ein Postfach dieser Domain lesen kann.</li>
          <li><strong>Die Domain muss öffentlich erreichbar sein.</strong> Adressen
              im lokalen Netz, <code>localhost</code> und interne IP-Bereiche werden
              abgewiesen.</li>
          <li><strong>Höchstens drei Prüfungen pro Stunde</strong> je Absender und
              je Empfängeradresse.</li>
        </ul>

        <h2>Was geprüft wird</h2>
        <ul>{bereiche}</ul>
        <p>Wie das im Ergebnis aussieht, zeigt der
           <a href="/beispiel-report">Beispiel-Report</a>.</p>

        <h2>Welche Systeme lassen sich prüfen?</h2>
        <p><strong>Jede Website, die über HTTP oder HTTPS erreichbar ist</strong> – die
           eingesetzte Technik spielt für den größten Teil der Prüfung keine Rolle.
           Header, Zertifikat, Consent, Pflichtangaben, SEO und Barrierefreiheit werden
           unabhängig davon bewertet, womit die Seite gebaut wurde.</p>
        <p>Für Versions- und Aktualitätsprüfungen muss das System erkannt werden. Erkannt
           werden derzeit unter anderem WordPress und WooCommerce, Shopify, Shopware,
           TYPO3, Drupal, Joomla, Contao, PrestaShop und Laravel, dazu verbreitete
           Frontend-Bibliotheken wie React, Vue, Nuxt, Alpine, htmx und jQuery sowie
           vorgelagerte Dienste wie Cloudflare, Akamai oder Netlify. Wird nichts davon
           erkannt, läuft die Prüfung trotzdem – nur die systemspezifischen Befunde
           entfallen.</p>

        <h3>Was gelesen und ausgewertet wird</h3>
        <ul>
          <li>HTML der abgerufenen Seiten</li>
          <li>HTTP-Header und Cookies</li>
          <li><code>robots.txt</code>, <code>sitemap.xml</code>, <code>llms.txt</code></li>
          <li>Strukturierte Daten (JSON-LD) und Metaangaben</li>
          <li>Eingebundene Skripte und deren Versionsangaben</li>
          <li>TLS-Zertifikat und Verbindungsparameter</li>
        </ul>

        <h3>Was von außen nicht geht</h3>
        <p>Nicht jede Syntax lässt sich analysieren – ausgewertet wird, was der Server
           ausliefert. <strong>Quelltext, der auf dem Server bleibt, ist unsichtbar:</strong>
           PHP, Python, Java, Datenbankinhalte, Konfigurationsdateien. Ebenso alles hinter
           einer Anmeldung: Benutzerkonten, Plugin-Stände, Systemdiagnose. Reine APIs ohne
           HTML-Oberfläche und native Apps sind ebenfalls kein Ziel dieser Prüfung.</p>
        <p>Genau dafür gibt es das <a href="/#backend">Backend-Audit</a>: mit einem
           Lesezugang zum jeweiligen System – Shopsystem, CMS, CRM oder eigene
           Webanwendung, gleich welcher Technik. Je nach System ist das ein Konto mit
           Leserechten, ein API-Token, Basic-Auth oder ein Session-Cookie. Für WordPress,
           WooCommerce und Shopify läuft ein Teil der Prüfung automatisiert; bei allen
           anderen Systemen wird der Zugang für die manuelle Durchsicht genutzt. Das ist
           <strong>kostenpflichtig und läuft nur über eine Anfrage</strong>, nicht über das
           Formular auf der Startseite. Zugangsdaten schicken Sie bitte nie über das
           Formular; Umfang und Preis werden vorher vereinbart, der Zugang gilt nur für
           den vereinbarten Zeitraum und braucht lediglich Leserechte.</p>

        <h2>Das Freigabeurteil verstehen</h2>
        <table>
          <tr><th>Freigabe erteilt</th>
              <td>Kein Befund steht der Freigabe entgegen.</td></tr>
          <tr><th>Freigabe nach Prüfung</th>
              <td>Keine Blocker, aber Punkte, die vor der Freigabe jemand bewerten
                  muss.</td></tr>
          <tr><th>Freigabe blockiert</th>
              <td>Mindestens ein Befund verhindert die Freigabe – etwa ein
                  fehlendes Impressum oder eine fehlende Datenschutzerklärung.</td></tr>
        </table>

        <h2>Aufwände und Kosten im Bericht</h2>
        <p>Jeder Befund bekommt eine Aufwandsspanne, die mit dem Stundensatz des
           passenden Gewerks multipliziert wird – Backend 110 €, Frontend 100 €,
           DevOps 125 €, SEO 95 €, Projektmanagement 115 €. Dazu kommen
           Projektmanagement und ein Risikozuschlag von 15 %. Das Ergebnis ist eine
           <strong>Indikation für die Budgetplanung, kein Angebot</strong>.</p>

        <h2>Grenzen</h2>
        <ul>
          <li>Die Prüfung ist <strong>passiv</strong>: lesender Abruf, keine
              Anmeldung, kein Ausnutzen von Schwachstellen. Sie ersetzt keinen
              Penetrationstest.</li>
          <li>Rechtliche Einordnungen sind <strong>technische Indikatoren</strong>
              und ersetzen keine Rechtsberatung.</li>
          <li>Automatisierbar heißt: Für den Befund lässt sich ein Aufgabenpaket
              erzeugen, das ein Entwurf ist. Freigaben, fachliche und rechtliche
              Bewertungen bleiben beim Menschen.</li>
          <li>Geprüft wird der Zustand zum Zeitpunkt des Abrufs. Rechtsstand der
              hinterlegten Normen: {RECHTSSTAND}.</li>
        </ul>

        <h2>Wenn etwas nicht klappt</h2>
        <h3>Die E-Mail kommt nicht an</h3>
        <p>Sehen Sie zuerst im Spam-Ordner nach; der Absender ist
           <code>{a["mail"]}</code>. Kommt nach 15 Minuten nichts an, schreiben Sie
           uns mit der geprüften Domain.</p>
        <h3>„Die E-Mail-Adresse muss zur geprüften Domain gehören"</h3>
        <p>Das ist die Eigentumsprüfung. Nutzen Sie eine Adresse der Domain. Haben
           Sie keine, melden Sie sich per <a href="/kontakt">Kontakt</a>.</p>
        <h3>„Diese Domain ist im DNS nicht auflösbar"</h3>
        <p>Tippfehler oder die Domain ist nicht öffentlich erreichbar. Geben Sie sie
           ohne <code>https://</code> und ohne Pfad ein, also <code>beispiel.de</code>.</p>
        <h3>Die Prüfung meldet, die Seite sei nicht erreichbar</h3>
        <p>Häufig blockiert eine Firewall oder ein Bot-Schutz automatisierte
           Zugriffe. Unser Abruf weist sich als <code>WebSecureAudit</code> aus und
           kann in der Konfiguration zugelassen werden.</p>
    """, pfad="/hilfe", aktiv="/hilfe",
        beschreibung="Hilfe zum Website-Audit: Ablauf, Voraussetzungen, alle 17 Prüfbereiche, Freigabeurteil und Grenzen der Prüfung.")


def _system_audit_html(form: dict[str, str] | None = None,
                       fehler: str = "", erfolg: str = "") -> str:
    form = form or {}

    def wert(name: str) -> str:
        return html.escape(form.get(name, ""))

    hinweis = ""
    if fehler:
        hinweis = f'<div class="error" role="alert">{html.escape(fehler)}</div>'
    elif erfolg:
        hinweis = f'<div class="status" role="status">{html.escape(erfolg)}</div>'

    return _doc_page("System Audit", f"""
        <p>Das kostenlose Audit prüft, was von außen sichtbar ist. Das System-Audit geht
           mit einem Lesezugang hinter die Anmeldung – für Shopsysteme, CMS, CRM und
           eigene Webanwendungen. Es ist kostenpflichtig und beginnt immer mit einer
           Anfrage, nie mit einem Zugang.</p>

        <h2>Vorgehensweise</h2>
        <ol class="steps">
          <li><span class="step" aria-hidden="true">1</span>
            <h3>Anfrage</h3>
            <p>Sie schildern kurz, um welches System es geht und worum es Ihnen dabei
               geht. Zugangsdaten gehören <strong>nicht</strong> in dieses Formular.</p></li>
          <li><span class="step" aria-hidden="true">2</span>
            <h3>Vorgespräch und Angebot</h3>
            <p>Wir klären den Umfang und was geprüft werden soll. Sie erhalten ein
               schriftliches Angebot mit Aufwand und Preis. Erst danach geht es weiter.</p></li>
          <li><span class="step" aria-hidden="true">3</span>
            <h3>Zugang einrichten</h3>
            <p>Sie legen ein eigenes Konto mit Leserechten an – kein geteiltes
               Admin-Passwort. Je nach System auch API-Token, Basic-Auth oder
               Session-Cookie. Der Zugang gilt nur für den vereinbarten Zeitraum.</p></li>
          <li><span class="step" aria-hidden="true">4</span>
            <h3>Prüfung</h3>
            <p>Öffentlicher Teil automatisiert, Backend je nach System automatisiert oder
               manuell. Es wird nur gelesen: nichts geändert, nichts installiert,
               nichts gelöscht.</p></li>
          <li><span class="step" aria-hidden="true">5</span>
            <h3>Bericht und Besprechung</h3>
            <p>Sie erhalten den Bericht mit Freigabeurteil, Einzelbefunden, Phasenplan
               und Kostenindikation – auf Wunsch mit Durchsprache.</p></li>
          <li><span class="step" aria-hidden="true">6</span>
            <h3>Zugang entziehen</h3>
            <p>Nach Abschluss löschen Sie das Konto beziehungsweise widerrufen den Token.
               Das ist Teil des Ablaufs, keine Bitte am Rande.</p></li>
        </ol>

        <h2>Anfrage stellen</h2>
        <div class="card">
          <form method="post" action="/system-audit">
            {_csrf_feld()}
            <div class="form-grid">
              <div>
                <label for="sa-name">Name</label>
                <input id="sa-name" name="name" type="text" value="{wert("name")}" required>
              </div>
              <div>
                <label for="sa-firma">Firma <span class="field-hint inline">(optional)</span></label>
                <input id="sa-firma" name="firma" type="text" value="{wert("firma")}">
              </div>
              <div>
                <label for="sa-domain">Domain</label>
                <input id="sa-domain" name="domain" type="text" placeholder="beispiel.de"
                       value="{wert("domain")}" required>
              </div>
              <div>
                <label for="sa-system">Eingesetztes System</label>
                <input id="sa-system" name="system" type="text"
                       placeholder="WooCommerce, Shopware, TYPO3, eigene Anwendung …"
                       value="{wert("system")}" required>
              </div>
              <div>
                <label for="sa-email">E-Mail</label>
                <input id="sa-email" name="email" type="email" value="{wert("email")}" required>
              </div>
              <div>
                <label for="sa-nachricht">Worum geht es?</label>
                <textarea id="sa-nachricht" name="nachricht" aria-describedby="sa-hint"
                          required>{wert("nachricht")}</textarea>
                <p class="field-hint" id="sa-hint">Bitte keine Zugangsdaten, keine
                  Passwörter, keine Token. Der Zugang wird später separat vereinbart.</p>
              </div>
              <div class="consent">
                <input id="sa-consent" name="consent" type="checkbox" value="ja" required>
                <label for="sa-consent">Ich habe die
                  <a href="/datenschutz">Datenschutzbestimmungen</a> gelesen und bin damit
                  einverstanden, dass meine Angaben zur Bearbeitung dieser Anfrage
                  verarbeitet werden.</label>
              </div>
              <button type="submit">Anfrage senden</button>
            </div>
          </form>
          {hinweis}
        </div>

        <h2>Code-Analyse</h2>
        <p>Von außen ist der Quelltext unsichtbar – die häufigsten schweren Fehler
           stecken aber genau dort. Liegt der Code vor (Repository-Zugang oder
           Archiv), wird er zusätzlich gegen einen festen Regelkatalog geprüft:</p>
        <ul>
          <li><strong>Geheimnisse im Code</strong> – Schlüssel, Token, Passwörter,
            versehentlich eingecheckte <code>.env</code>-Dateien</li>
          <li><strong>SQL ohne Platzhalter</strong>, unescapte Ausgaben, fehlende
            Eingabebereinigung – die Wege zu SQL-Injection und XSS</li>
          <li><strong>Fehlende Rechte- und Nonce-Prüfungen</strong> vor
            schreibenden Aktionen</li>
          <li><strong>Tracking vor der Einwilligung</strong> im Template</li>
          <li><strong>Entwicklungsartefakte</strong> im Auslieferungsstand:
            Debug-Ausgaben, Testzugänge, offene Konfiguration</li>
        </ul>
        <p>Das Ergebnis ist eine Liste mit Datei und Zeile, dazu die Regel, die
           verletzt wurde – nachvollziehbar und wiederholbar prüfbar.</p>

        <h2>Was Sie bekommen</h2>
        <ul>
          <li>Bericht über den öffentlichen und den angemeldeten Teil</li>
          <li>Befunde aus der Code-Analyse mit Datei und Zeile, sofern Code vorliegt</li>
          <li>Benutzerkonten, Rollen und verwaiste Zugänge</li>
          <li>Plugin- und Theme-Stände samt bekannter Schwachstellen</li>
          <li>Ausstehende Updates mit Dringlichkeit</li>
          <li>Konfigurationsfehler und Systemdiagnose</li>
          <li>Phasenplan mit Aufwand und Kostenindikation</li>
        </ul>

        <div class="note">
          <p>Wie ein Bericht aussieht, zeigt der
             <a href="/beispiel-report">Beispiel-Report</a>. Fragen vorab beantworten wir
             unter <a href="mailto:{ANBIETER["mail"]}">{ANBIETER["mail"]}</a>.</p>
        </div>
    """, aktiv="/system-audit", pfad="/system-audit",
        beschreibung=("System-Audit mit Lesezugang für Shopsysteme, CMS, CRM und eigene "
                      "Webanwendungen: Vorgehensweise in sechs Schritten und Anfrage."))


def _send_system_audit_request(form: dict[str, str], client_ip: str) -> str:
    """Prüft die Anfrage und schickt sie an den Anbieter."""
    pflicht = {"name": "Ihren Namen", "domain": "die Domain",
               "system": "das eingesetzte System", "email": "Ihre E-Mail-Adresse",
               "nachricht": "eine kurze Beschreibung"}
    _csrf_pruefen(form)
    for feld, text in pflicht.items():
        if not (form.get(feld) or "").strip():
            raise ValueError(f"Bitte geben Sie {text} an.")
    email = form["email"].strip()
    if email.count("@") != 1 or "." not in email.split("@")[1]:
        raise ValueError("Bitte geben Sie eine gültige E-Mail-Adresse ein.")
    if form.get("consent") != "ja":
        raise ValueError("Bitte bestätigen Sie die Datenschutzbestimmungen.")
    if not _smtp_configured():
        raise ValueError("Der Versand ist derzeit nicht konfiguriert. Bitte schreiben "
                         f"Sie an {ANBIETER['mail']}.")
    if client_ip and _rate_limited(f"sa:{client_ip}"):
        raise ValueError(f"Es sind maximal {AUDIT_MAX_PER_WINDOW} Anfragen pro Stunde "
                         "möglich. Bitte später erneut versuchen.")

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
    return ("Danke, Ihre Anfrage ist angekommen. Wir melden uns in der Regel "
            "innerhalb von zwei Werktagen.")


def _beispiel_report_html() -> str | None:
    """Der echte, gerenderte Beispiel-Report – der Beleg für jede Zahl auf
    der Landingpage. Fehlt die Datei, greift die alte Kurzvorschau."""
    path = Path(__file__).resolve().parent / "beispielreport.html"
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        _LOG.warning("beispielreport.html nicht gefunden: %s", path)
        return None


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
        if form:
            domain = (form.get("domain") or "").strip()
            email = (form.get("email") or "").strip()
            client_ip = form.get(CLIENT_IP_FIELD, "")
            try:
                _csrf_pruefen(form)
                checked_domain = _validate_domain(domain)
                checked_email = _validate_email_for_domain(email, checked_domain)
                if form.get("consent") != "ja":
                    raise ValueError("Bitte bestätigen Sie die "
                                     "Datenschutzbestimmungen.")
                message = _queue_audit(checked_domain, checked_email, client_ip)
                return Response(_landing_page_html(success_msg=message), 200)
            except ValueError as exc:
                return Response(_landing_page_html(form_error=str(exc)), 200)
        return Response(_landing_page_html(), 200)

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
        if form:
            try:
                meldung = _send_system_audit_request(form, form.get(CLIENT_IP_FIELD, ""))
                return Response(_system_audit_html(erfolg=meldung), 200)
            except ValueError as exc:
                return Response(_system_audit_html(form, fehler=str(exc)), 200)
            except Exception:  # noqa: BLE001 - Versandfehler nicht durchreichen
                _LOG.exception("System-Audit-Anfrage konnte nicht versendet werden")
                return Response(_system_audit_html(form, fehler=(
                    "Die Anfrage konnte gerade nicht versendet werden. Bitte "
                    f"schreiben Sie an {ANBIETER['mail']}.")), 200)
        return Response(_system_audit_html(), 200)

    @app.route("/impressum", methods=("GET",))
    def impressum(form: dict[str, str]) -> Response:
        return Response(_impressum_html(), 200)

    @app.route("/datenschutz", methods=("GET",))
    def datenschutz(form: dict[str, str]) -> Response:
        return Response(_datenschutz_html(), 200)

    @app.route("/kontakt", methods=("GET",))
    def kontakt(form: dict[str, str]) -> Response:
        return Response(_kontakt_html(), 200)

    @app.route("/hilfe", methods=("GET",))
    def hilfe(form: dict[str, str]) -> Response:
        return Response(_hilfe_html(), 200)

    @app.route("/beispiel-report", methods=("GET",))
    def beispiel_report(form: dict[str, str]) -> Response:
        report = _beispiel_report_html()
        if report is None:
            return Response(_preview_page_html(), 200)
        return Response(report, 200)

    # Alter Pfad, damit bestehende Links nicht ins Leere laufen.
    @app.route("/preview", methods=("GET",))
    def preview_page(form: dict[str, str]) -> Response:
        return beispiel_report(form)

    return app


def main() -> None:
    _load_env_file()
    app = create_app()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")))


if __name__ == "__main__":
    main()
