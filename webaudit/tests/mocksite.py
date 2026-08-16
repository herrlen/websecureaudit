"""Test-Webserver mit absichtlich eingebauten Mängeln.

Start:  python tests/mocksite.py 8099
Dient als Zielsystem für die Verifikation des Scanners.
"""
from __future__ import annotations

import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOME = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Mustershop</title>
<meta name="generator" content="WordPress 5.9.3">
<link rel="stylesheet" href="/wp-content/themes/mustertheme/style.css?ver=1.2.0">
<script src="/wp-includes/js/jquery/jquery.min.js?ver=1.12.4"></script>
<script src="/wp-includes/js/jquery/jquery-migrate.min.js?ver=3.0.1"></script>
<script src="/wp-content/plugins/contact-form-7/includes/js/index.js?ver=5.4.1"></script>
<script src="/wp-content/plugins/woocommerce/assets/js/frontend/cart.js?ver=6.1.0"></script>
<script src="http://cdn.example.org/legacy/tracker.js"></script>
<script src="https://www.googletagmanager.com/gtag/js?id=UA-12345-6"></script>
<script src="https://cdn.botpress.cloud/webchat/v1/inject.js"></script>
<!-- websecure:ignore WS-101 Platzhalter fuer den Testlauf, kein echter Schluessel -->
<script>fetch("https://api.openai.com/v1/chat/completions",{headers:{Authorization:"Bearer sk-proj-AAAAAAAAAAAAAAAAAAAAAAAAAAAA"}});</script>
<link href="https://fonts.googleapis.com/css2?family=Inter" rel="stylesheet">
</head>
<body>
<div class="header"><a href="/produkte">Produkte</a> <a href="/kontakt">Kontakt</a>
<a href="/login">Anmelden</a></div>
<div class="content">
<h1>Willkommen</h1>
<h1>Noch eine H1</h1>
<h4>Direkt zu h4 gesprungen</h4>
<p>Kurzer Text.</p>
<img src="/bild.jpg">
<img src="/bild2.jpg">
<form method="post" action="http://example.org/anmelden">
  <input type="text" name="benutzer">
  <input type="password" name="passwort">
  <button type="submit">Anmelden</button>
</form>
</div>
</body>
</html>"""

PRODUKTE = """<!DOCTYPE html>
<html lang="de">
<head><meta charset="utf-8"><title>Produkte – Mustershop</title>
<meta name="description" content="Unsere Produkte im Überblick: Auswahl, Preise und Verfügbarkeit auf einen Blick.">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="canonical" href="http://127.0.0.1/produkte">
</head>
<body><main><h1>Produkte</h1>
<ul><li>Produkt A</li><li>Produkt B</li><li>Produkt C</li></ul>
<p>""" + ("Beschreibender Fließtext mit vielen Wörtern. " * 60) + """</p>
</main></body></html>"""

ROBOTS = """User-agent: *
Disallow: /wp-admin/

User-agent: GPTBot
Disallow: /

User-agent: ClaudeBot
Disallow: /
"""

LOGIN = """<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><title>Anmelden</title></head>
<body><h1>Anmelden</h1>
<form method="post" action="/login">
  <label for="u">Benutzer</label><input id="u" type="text" name="user">
  <label for="p">Passwort</label>
  <input id="p" type="password" name="pass" maxlength="20" autocomplete="off">
  <button type="submit">Anmelden</button>
</form>
<a href="https://idp.example/oauth2/authorize?response_type=token&client_id=x&redirect_uri=https://127.0.0.1/cb">Mit SSO anmelden</a>
</body></html>"""

ROUTES: dict[str, tuple[int, str, str]] = {
    "/login": (200, "text/html; charset=utf-8", LOGIN),
    "/": (200, "text/html; charset=utf-8", HOME),
    "/produkte": (200, "text/html; charset=utf-8", PRODUKTE),
    "/kontakt": (200, "text/html; charset=utf-8",
                 "<html lang='de'><head><title>Kontakt</title></head>"
                 "<body><h1>Kontakt</h1></body></html>"),
    "/robots.txt": (200, "text/plain", ROBOTS),
    "/.env": (200, "text/plain",
              "APP_KEY=base64:geheim\nDB_PASSWORD=supersecret123\n"),
    "/wp-content/debug.log": (200, "text/plain",
                              "PHP Notice: Undefined index in /var/www/html/x.php"),
    "/xmlrpc.php": (200, "text/plain",
                    "XML-RPC server accepts POST requests only."),
    "/readme.html": (200, "text/html", "<h1>WordPress</h1>"),
}


class Handler(BaseHTTPRequestHandler):
    server_version = "nginx/1.14.0"
    sys_version = ""

    def log_message(self, *args):  # stumm
        pass

    def _send(self, code: int, ctype: str, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Powered-By", "PHP/7.4.3")
        self.send_header("Set-Cookie", "PHPSESSID=abc123; Path=/")
        self.send_header("Set-Cookie", "wordpress_logged_in_x=1; Path=/")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ROUTES:
            code, ctype, body = ROUTES[path]
            self._send(code, ctype, body)
        else:
            self._send(404, "text/html", "<h1>404</h1>")

    do_HEAD = do_GET

    def do_POST(self):
        self._send(200, "text/html", "ok")


def serve(port: int = 8099) -> None:
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8099)
