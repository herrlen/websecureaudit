"""WebSecureAudit landing page for websecureaudit.de."""
from __future__ import annotations

import html
import os
import re
import smtplib
from email.message import EmailMessage
from typing import Callable
from urllib.parse import parse_qs, urlparse

PAYPAL_DONATE_URL = (
    "https://www.paypal.com/donate/?business=Len.Messerschmidt%40outlook.com"
    "&no_note=1&currency_code=EUR"
)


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
                parsed = urlparse(self.path)
                response = self.server.app.dispatch("POST", parsed.path, form)
                self.send_response(response.status_code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(response.data)))
                self.end_headers()
                self.wfile.write(response.data)

            def log_message(self, format, *args):
                return

        class Server(socketserver.TCPServer):
            allow_reuse_address = True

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


def _demo_report(domain: str) -> str:
    return f"""
    <h1>Go-Live-Audit</h1>
    <p><strong>Domain:</strong> {html.escape(domain)}</p>
    <p><strong>Ergebnis:</strong> REVIEW_REQUIRED</p>
    <p><strong>Gesamtnote:</strong> 71/100</p>
    <div class="audit-grid">
      <section>
        <h2>Sicherheit</h2>
        <ul>
          <li>HSTS, X-Frame-Options und CSP prüfen</li>
          <li>Cookie-Sicherheit, CSRF und Mixed Content prüfen</li>
          <li>Offene Dateien wie .env, .git, .bak und Debug-Logs prüfen</li>
        </ul>
      </section>
      <section>
        <h2>SEO &amp; GEO</h2>
        <ul>
          <li>Title, Description, Canonical, Open Graph, hreflang</li>
          <li>llms.txt, Sitemap, robots.txt und strukturierte Daten</li>
          <li>KI-Crawler-Sichtbarkeit und Indexierungsregeln prüfen</li>
        </ul>
      </section>
      <section>
        <h2>Datenschutz &amp; DSGVO</h2>
        <ul>
          <li>Consent-Mechanik und Tracker vor Einwilligung prüfen</li>
          <li>Impressum, Kontaktwege und Datenschutzhinweise prüfen</li>
          <li>Nachweise für Verarbeitung, Betroffenenrechte und Logging prüfen</li>
        </ul>
      </section>
    </div>
    <h2>Empfohlene Maßnahmen</h2>
    <ul>
      <li>Security Headers ergänzen und CSP in Report-Only prüfen</li>
      <li>llms.txt und Sitemap ergänzen</li>
      <li>Consent-Mechanik und Nachweisdokumente korrigieren</li>
    </ul>
    """


def _send_email(recipient: str, domain: str, html_report: str) -> tuple[bool, str]:
    smtp_host = os.getenv("MAIL_HOST")
    smtp_user = os.getenv("MAIL_USER")
    smtp_password = os.getenv("MAIL_PASSWORD")
    smtp_port = int(os.getenv("MAIL_PORT", "587"))
    mail_from = os.getenv("MAIL_FROM", smtp_user or "noreply@websecureaudit.de")

    if not smtp_host or (smtp_user and not smtp_password):
        return False, "SMTP ist nicht konfiguriert; der Bericht wurde als Demo ausgegeben."

    message = EmailMessage()
    message["Subject"] = f"WebSecureAudit – Ergebnis für {domain}"
    message["From"] = mail_from
    message["To"] = recipient
    message.set_content("Der vollständige WebSecureAudit-Bericht liegt im HTML-Teil dieser E-Mail vor.")
    message.add_alternative(
        """
        <html>
          <body style="font-family: Arial, sans-serif; background:#f8fafc; color:#0f172a; padding:24px;">
            <div style="max-width:900px; margin:0 auto; background:#fff; border-radius:16px; padding:24px; border:1px solid #e2e8f0;">
              <h1>WebSecureAudit – Ergebnis</h1>
              <p><strong>Domain:</strong> """ + html.escape(domain) + """</p>
              <p>Im Bericht sind Sicherheit, SEO/GEO, Datenschutz und Nachweise zusammengefasst.</p>
              <p><a href="""" + PAYPAL_DONATE_URL + """" target="_blank">PayPal unterstützen</a></p>
              <hr />
              """ + html_report + """
              <hr />
              <p>Spendenkonto: Len.Messerschmidt@outlook.com</p>
            </div>
          </body>
        </html>
        """,
        subtype="html",
    )

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
            if os.getenv("MAIL_USE_TLS", "true").lower() == "true":
                server.starttls()
            if smtp_user and smtp_password:
                server.login(smtp_user, smtp_password)
            server.send_message(message)
        return True, "Audit wurde erfolgreich an die E-Mail-Adresse versendet."
    except Exception as exc:  # pragma: no cover - SMTP-Verbindung kann lokal fehlen
        return False, f"E-Mail-Versand fehlgeschlagen: {exc}"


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
            try:
                checked_domain = _validate_domain(domain)
                if "@" not in email:
                    raise ValueError("Bitte geben Sie eine gültige E-Mail-Adresse ein.")
                report = _demo_report(checked_domain)
                message = _send_email(email, checked_domain, report)
                return Response(_landing_page_html(success_msg=f"{message[1]} ({checked_domain})"), 200)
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
