"""Kundenportal von websecureaudit (AP 3 im Projektplan).

Eigene Anwendung auf app.websecureaudit.de, getrennt von der Verkaufsseite:
Das Portal wird oft neu gestartet, die Verkaufsseite soll davon nichts
merken. Beide teilen sich die Projektablage und die Datenbank, sonst nichts.

Hier steht bewusst noch keine Anmeldung – die kommt in AP 4. Was steht, ist
das Fundament: Vorlagen, Sicherheits-Kopfzeilen, CSRF, Fehlerseiten und die
Verbindung zur Ablage der Läufe.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import secrets
import sys
import time
from pathlib import Path

from flask import (Flask, abort, g, render_template, request,
                   send_from_directory)

# Gemeinsame Module liegen eine Ebene höher im Projekt.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import umgebung  # noqa: E402

umgebung.laden()

import datenbank  # noqa: E402
import speicher  # noqa: E402

_LOG = logging.getLogger("portal")

PORTAL_URL = os.getenv("PORTAL_URL", "https://app.websecureaudit.de")
SEITE_URL = os.getenv("SITE_URL", "https://websecureaudit.de")

app = Flask(__name__, template_folder="vorlagen", static_folder="statisch",
            static_url_path="/statisch")

app.config.update(
    # Sitzungs-Cookie: nur über HTTPS, nicht aus JavaScript lesbar, und es
    # verlässt die eigene Herkunft nicht bei fremden Formularen.
    SESSION_COOKIE_NAME="wsa_sitzung",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=1024 * 1024,
    SECRET_KEY=os.getenv("PORTAL_SECRET") or secrets.token_hex(32),
)

# --------------------------------------------------------------------------
# CSRF: HMAC über ein Zeitfenster, damit es ohne Zustand auskommt.
# --------------------------------------------------------------------------
_CSRF_SECRET = (os.getenv("CSRF_SECRET", "").encode("utf-8")
                or app.config["SECRET_KEY"].encode("utf-8"))
CSRF_FELD = "_token"
CSRF_FENSTER_S = 7200


def csrf_token(versatz: int = 0) -> str:
    fenster = int(time.time() // CSRF_FENSTER_S) - versatz
    return hmac.new(_CSRF_SECRET, str(fenster).encode("ascii"),
                    hashlib.sha256).hexdigest()[:32]


def csrf_pruefen() -> None:
    gesendet = request.form.get(CSRF_FELD, "")
    if not any(hmac.compare_digest(gesendet, csrf_token(v)) for v in (0, 1)):
        abort(400, "Das Formular ist abgelaufen. Bitte neu laden.")


@app.before_request
def _csrf_wache():
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        csrf_pruefen()
    g.csrf_token = csrf_token()


@app.context_processor
def _vorlagenwerte():
    return {"csrf_token": csrf_token, "csrf_feld": CSRF_FELD,
            "seite_url": SEITE_URL, "portal_url": PORTAL_URL}


# --------------------------------------------------------------------------
# Sicherheits-Kopfzeilen. Strenger als auf der Verkaufsseite: Hier gibt es
# keinen ausgelieferten Fremdbericht mit style-Attributen, deshalb braucht
# style-src kein 'unsafe-inline'.
# --------------------------------------------------------------------------
CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data:",
    "font-src 'self'",
    "connect-src 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "object-src 'none'",
    "upgrade-insecure-requests",
])


@app.after_request
def _kopfzeilen(antwort):
    antwort.headers.setdefault("Content-Security-Policy", CSP)
    antwort.headers.setdefault("X-Content-Type-Options", "nosniff")
    antwort.headers.setdefault("X-Frame-Options", "DENY")
    antwort.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    antwort.headers.setdefault("Permissions-Policy",
                               "geolocation=(), camera=(), microphone=(), payment=()")
    antwort.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    antwort.headers.setdefault("Strict-Transport-Security",
                               "max-age=31536000; includeSubDomains")
    # Das Portal gehört nicht in den Index.
    antwort.headers.setdefault("X-Robots-Tag", "noindex, nofollow")
    return antwort


# --------------------------------------------------------------------------
# Seiten
# --------------------------------------------------------------------------

@app.route("/")
def start():
    return render_template("start.html", datenbank_bereit=datenbank.ist_konfiguriert())


@app.route("/robots.txt")
def robots():
    return ("User-agent: *\nDisallow: /\n", 200,
            {"Content-Type": "text/plain; charset=utf-8"})


@app.route("/gesundheit")
def gesundheit():
    """Kurzer Selbsttest: Läuft die Anwendung, steht die Datenbank, ist die
    Ablage erreichbar? Für Überwachung und für den Blick nach einem Deploy."""
    zustand = {"anwendung": "ok"}
    try:
        with datenbank.sitzung() as sitzung:
            sitzung.execute(datenbank.text("SELECT 1"))
        zustand["datenbank"] = "ok"
    except Exception as exc:  # noqa: BLE001
        zustand["datenbank"] = f"fehler: {exc.__class__.__name__}"
    zustand["ablage"] = ("ok" if speicher.DATEN_VERZEICHNIS.is_dir()
                         else "fehlt")
    fehler = [k for k, v in zustand.items() if v != "ok"]
    return zustand, (200 if not fehler else 503)


@app.errorhandler(400)
@app.errorhandler(404)
@app.errorhandler(500)
def _fehlerseite(fehler):
    code = getattr(fehler, "code", 500)
    return render_template("fehler.html", code=code,
                           beschreibung=getattr(fehler, "description", "")), code


def main() -> None:
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")))


if __name__ == "__main__":
    main()
