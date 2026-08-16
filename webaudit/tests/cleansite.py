"""Saubere Firmenseite: kein Tracking vor Consent, Impressum, Datenschutz, Live-Chat."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import sys

HEAD = """<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="canonical" href="http://127.0.0.1:8100/">
<meta name="description" content="Muster GmbH – Maschinenbau aus Hannover. Beratung, Konstruktion und Fertigung von Sondermaschinen seit 1998.">"""
FOOTER = """<footer><a href="/impressum">Impressum</a> <a href="/datenschutz">Datenschutz</a>
<a href="/cookie-einstellungen">Cookie-Einstellungen</a></footer>"""
HOME = f"""<!DOCTYPE html><html lang="de"><head>{HEAD}<title>Muster GmbH – Sondermaschinenbau</title>
<script src="https://static.zdassets.com/ekr/snippet.js"></script>
<script type="text/plain" data-cookieconsent="statistics" src="https://www.googletagmanager.com/gtag/js?id=G-X"></script>
<script src="https://consent.cookiebot.com/uc.js"></script>
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Organization","name":"Muster GmbH","address":{{"@type":"PostalAddress","streetAddress":"Musterweg 1","postalCode":"30159","addressLocality":"Hannover"}}}}</script>
</head><body><main><h1>Sondermaschinen aus Hannover</h1>
<p>{'Ausführlicher Text über Konstruktion und Fertigung. ' * 60}</p>
<button>Alle akzeptieren</button><button>Alle ablehnen</button></main>{FOOTER}</body></html>"""
IMPRESSUM = f"""<!DOCTYPE html><html lang="de"><head>{HEAD}<title>Impressum</title></head><body><main>
<h1>Impressum</h1><p>Muster GmbH, Musterweg 1, 30159 Hannover<br>
Vertreten durch: Geschäftsführerin Anna Muster<br>Telefon: +49 511 123456<br>
E-Mail: info@muster.example<br>Handelsregister: HRB 12345, Amtsgericht Hannover<br>
Umsatzsteuer-IdNr: DE123456789</p></main>{FOOTER}</body></html>"""
DATENSCHUTZ = f"""<!DOCTYPE html><html lang="de"><head>{HEAD}<title>Datenschutz</title></head><body><main>
<h1>Datenschutzerklärung</h1><p>Verantwortlicher: Muster GmbH. Datenschutzbeauftragter: dsb@muster.example.
Zwecke der Verarbeitung und Rechtsgrundlage nach Art. 6 DSGVO, berechtigtes Interesse und Einwilligung.
Empfänger und Dienstleister: Zendesk, Cookiebot als Auftragsverarbeiter. Drittland USA mit
Standardvertragsklauseln. Speicherdauer und Löschfrist. Ihre Rechte: Auskunft, Berichtigung, Löschung,
Einschränkung, Datenübertragbarkeit, Widerspruch. Beschwerde bei der Aufsichtsbehörde. Widerruf jederzeit.
Keine automatisierte Entscheidungsfindung und kein Profiling. Kontakt: datenschutz@muster.example</p>
</main>{FOOTER}</body></html>"""
ROUTES = {"/": HOME, "/impressum": IMPRESSUM, "/datenschutz": DATENSCHUTZ,
          "/cookie-einstellungen": HOME}
class H(BaseHTTPRequestHandler):
    server_version = "nginx"; sys_version = ""
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path.split("?")[0]
        body = ROUTES.get(p)
        code = 200 if body else 404
        data = (body or "<h1>404</h1>").encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Set-Cookie", "PHPSESSID=x; Path=/; Secure; HttpOnly; SameSite=Lax")
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(data)
    do_HEAD = do_GET
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
