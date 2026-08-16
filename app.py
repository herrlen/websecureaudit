"""WebSecureAudit landing page for websecureaudit.de."""
from __future__ import annotations

import html
import ipaddress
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
    def __init__(self, body: str, status_code: int = 200, headers: dict[str, str] | None = None):
        self.status_code = status_code
        self.data = body.encode("utf-8")
        self.headers = headers or {}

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
            def do_GET(self):
                parsed = urlparse(self.path)
                response = self.server.app.dispatch("GET", parsed.path, {})
                self.send_response(response.status_code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(response.data)))
                self.end_headers()
                self.wfile.write(response.data)

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8", errors="replace")
                form = {}
                for key, values in parse_qs(raw, keep_blank_values=True).items():
                    form[key] = values[0]
                # Vom Client gesendete Werte dürfen die IP nicht überschreiben.
                forwarded = self.headers.get("X-Forwarded-For", "")
                form[CLIENT_IP_FIELD] = (forwarded.split(",")[0].strip()
                                         or self.client_address[0])
                parsed = urlparse(self.path)
                response = self.server.app.dispatch("POST", parsed.path, form)
                self.send_response(response.status_code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(response.data)))
                self.end_headers()
                self.wfile.write(response.data)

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
    from webaudit.report import (PDFNichtVerfuegbar, html_zu_pdf, render_html,
                                 render_pdf)

    with tempfile.TemporaryDirectory(prefix="websecureaudit-pdf-") as tmp:
        html_path = Path(tmp) / "report.html"
        pdf_path = Path(tmp) / "report.pdf"
        html_path.write_text(render_html(result, summary, plan, claude, version),
                             encoding="utf-8")
        try:
            return html_zu_pdf(html_path, pdf_path).read_bytes()
        except (PDFNichtVerfuegbar, FileNotFoundError):
            return render_pdf(result, summary, plan, claude, version)


def _run_audit(domain: str) -> tuple[bytes, dict, dict]:
    """Prüft die Domain und liefert (PDF, Kennzahlen, Mailfassungen)."""
    from webaudit import __version__ as webaudit_version
    from webaudit import claudeplan, scoring
    from webaudit.config import Config
    from webaudit.report import render_email_html, render_email_text
    from webaudit.roadmap import build as build_roadmap
    from webaudit.scanner import scan

    config = Config(max_pages=AUDIT_MAX_PAGES, user_agent=AUDIT_USER_AGENT)
    result = scan(f"https://{domain}", config)
    if result.errors and not result.findings:
        raise ValueError("; ".join(result.errors))

    summary = scoring.summarize(result)
    plan = build_roadmap(result, config.rates)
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
            report, summary, mail = _run_audit(domain)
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

    _ensure_worker()
    try:
        _audit_queue.put_nowait((domain, recipient))
    except queue.Full:
        raise ValueError("Es warten derzeit zu viele Prüfungen. "
                         "Bitte versuchen Sie es in einigen Minuten erneut.")
    return (f"Der Bericht für {domain} wird jetzt erstellt und in wenigen "
            f"Minuten an {recipient} gesendet.")


def _smtp_configured() -> bool:
    host = os.getenv("MAIL_HOST")
    user = os.getenv("MAIL_USER")
    password = os.getenv("MAIL_PASSWORD")
    return bool(host) and not (user and not password)


def _send_mail(recipient: str, subject: str, text: str, html_body: str,
               attachment: tuple[str, bytes] | None = None) -> None:
    """Verschickt eine Mail; wirft bei Fehlern, damit der Worker es protokolliert."""
    smtp_host = os.getenv("MAIL_HOST")
    smtp_user = os.getenv("MAIL_USER")
    smtp_password = os.getenv("MAIL_PASSWORD")
    smtp_port = int(os.getenv("MAIL_PORT", "587"))
    mail_from = os.getenv("MAIL_FROM", smtp_user or "noreply@websecureaudit.de")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = mail_from
    message["To"] = recipient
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
        return (f"Go-Live-Audit {domain} – {blockers} Blocker vor der Freigabe")
    if verdict == "PASS":
        return f"Go-Live-Audit {domain} – freigegeben, {summary['overall']}/100"
    high = summary["counts"].get("high", 0)
    return (f"Go-Live-Audit {domain} – {summary['overall']}/100, "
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


def _landing_page_html(form_error: str | None = None, success_msg: str | None = None) -> str:
    error_box = "" if not form_error else f'<div class="error">{html.escape(form_error)}</div>'
    success_box = "" if not success_msg else f'<div class="status">{html.escape(success_msg)}</div>'
    return f"""
    <!doctype html>
    <html lang="de">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>WebSecureAudit</title>
      <style>
        :root {{ --bg: #0f172a; --panel: #111827; --card: #fff; --muted: #475569; --line: #e2e8f0; --accent: #2563eb; --accent-2: #0ea5e9; --success: #16a34a; --error: #ef4444; }}
        * {{ box-sizing: border-box; }}
        body {{ margin:0; font-family: Arial, sans-serif; background: linear-gradient(180deg,#081120 0%, #0f172a 100%); color:#e2e8f0; }}
        .container {{ max-width: 1180px; margin:0 auto; padding:48px 20px 80px; }}
        .hero {{ display:grid; grid-template-columns:1.15fr 0.85fr; gap:32px; align-items:center; }}
        .eyebrow {{ display:inline-block; background:#132340; color:#7dd3fc; border:1px solid #1d4ed8; border-radius:999px; padding:7px 12px; font-size:12px; letter-spacing:0.08em; text-transform:uppercase; }}
        h1 {{ font-size:clamp(2.5rem, 5vw, 4.2rem); line-height:1.05; margin:18px 0 16px; }}
        p.lead {{ color:#cbd5e1; font-size:1.08rem; line-height:1.7; }}
        .cta-row {{ display:flex; flex-wrap:wrap; gap:14px; margin-top:24px; }}
        .btn {{ display:inline-flex; align-items:center; justify-content:center; border-radius:12px; padding:14px 20px; text-decoration:none; font-weight:700; }}
        .btn.primary {{ background:linear-gradient(135deg, var(--accent), var(--accent-2)); color:#fff; }}
        .btn.secondary {{ background:transparent; border:1px solid rgba(148,163,184,0.5); color:#e2e8f0; }}
        .card {{ background: rgba(15,23,42,0.8); border:1px solid rgba(148,163,184,0.2); border-radius:22px; padding:26px; box-shadow:0 20px 45px rgba(15,23,42,0.35); }}
        .form-grid {{ display:grid; gap:16px; }}
        label {{ display:block; font-weight:700; margin-bottom:8px; color:#dbeafe; }}
        input {{ width:100%; border:1px solid rgba(148,163,184,0.35); background:#020817; color:#f8fafc; border-radius:12px; padding:14px 16px; font-size:1rem; }}
        button {{ width:100%; border:none; border-radius:12px; background:linear-gradient(135deg, var(--accent), var(--accent-2)); color:#fff; font-size:1rem; font-weight:700; padding:14px 20px; cursor:pointer; }}
        .grid-3 {{ display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:18px; margin-top:52px; }}
        .mini {{ background: rgba(15,23,42,0.7); border:1px solid rgba(148,163,184,0.2); border-radius:18px; padding:20px; }}
        .mini h3 {{ margin-top:0; color:#f8fafc; }}
        .mini ul {{ margin:12px 0 0 18px; color:#dbeafe; line-height:1.8; }}
        .audit-section {{ margin-top:72px; }}
        .audit-grid {{ display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:22px; }}
        .audit-grid section {{ background: rgba(15,23,42,0.75); border:1px solid rgba(148,163,184,0.2); border-radius:18px; padding:22px; }}
        .audit-grid h3 {{ margin-top:0; }}
        .status {{ margin-top:18px; background: rgba(22,163,74,0.12); color:#dcfce7; border:1px solid rgba(34,197,94,0.35); border-radius:12px; padding:14px 16px; }}
        .error {{ margin-top:18px; background: rgba(239,68,68,0.12); color:#fecaca; border:1px solid rgba(239,68,68,0.35); border-radius:12px; padding:14px 16px; }}
        .paypal {{ display:inline-block; margin-top:26px; background:#fff; color:#003087; text-decoration:none; border-radius:12px; padding:12px 18px; font-weight:700; }}
        @media (max-width: 900px) {{ .hero, .grid-3, .audit-grid {{ grid-template-columns:1fr; }} }}
      </style>
    </head>
    <body>
      <div class="container">
        <div class="hero">
          <div>
            <span class="eyebrow">WebSecureAudit</span>
            <h1>Domain-Audit in Minuten – mit Ergebnis direkt per E-Mail.</h1>
            <p class="lead">Wir prüfen Sicherheit, Datenschutz, SEO/GEO, technische Aktualität und Nachweis-Compliance. Danach erhalten Sie einen strukturierten Audit-Report mit Maßnahmenplan und PayPal-Button.</p>
            <div class="cta-row">
              <a class="btn primary" href="#anfrage">Jetzt Audit anfragen</a>
              <a class="btn secondary" href="/preview">Beispiel-Report ansehen</a>
            </div>
          </div>
          <div class="card" id="anfrage">
            <h2 style="margin-top:0;">Audit anfragen</h2>
            <form method="post" action="/">
              <div class="form-grid">
                <div>
                  <label for="domain">Domain</label>
                  <input id="domain" name="domain" type="text" placeholder="beispiel.de" required>
                </div>
                <div>
                  <label for="email">E-Mail</label>
                  <input id="email" name="email" type="email" placeholder="sie@example.de" required>
                </div>
                <button type="submit">Audit anfragen</button>
              </div>
            </form>
            {error_box}
            {success_box}
            <a class="paypal" href="{PAYPAL_DONATE_URL}" target="_blank" rel="noopener noreferrer">PayPal spenden</a>
          </div>
        </div>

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
              <li>Go-Live-Check für neue Projekte</li>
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
      </div>
    </body>
    </html>
    """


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
        <h1>Go-Live-Audit</h1>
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
                checked_domain = _validate_domain(domain)
                if "@" not in email:
                    raise ValueError("Bitte geben Sie eine gültige E-Mail-Adresse ein.")
                message = _queue_audit(checked_domain, email, client_ip)
                return Response(_landing_page_html(success_msg=message), 200)
            except ValueError as exc:
                return Response(_landing_page_html(form_error=str(exc)), 200)
        return Response(_landing_page_html(), 200)

    @app.route("/preview", methods=("GET",))
    def preview_page(form: dict[str, str]) -> Response:
        return Response(_preview_page_html(), 200)

    return app


def main() -> None:
    _load_env_file()
    app = create_app()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")))


if __name__ == "__main__":
    main()
