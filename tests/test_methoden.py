"""GET und POST auseinanderhalten.

Zwei Routen teilen sich beide Methoden: die Startseite und `/system-audit`.
Sie unterschieden bis zum 2026-08-24 am gefüllten Formular – `if form:`.
Das trug nur, solange ein GET mit leerem Wörterbuch ankam. Seit der
Messpunkt Query, Client-IP und User-Agent auch für GET durchreicht, war es
immer gefüllt: Jeder Aufruf der Startseite lief in die POST-Verarbeitung,
scheiterte an der CSRF-Prüfung und zeigte „Das Formular ist abgelaufen“.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as anwendung          # noqa: E402

FEHLERKASTEN = 'class="error" role="alert"'
# Wortwoertlich: "abgelaufen" allein steht auch im Fliesstext der
# Seite ("ein abgelaufenes Zertifikat").
ABGELAUFEN = "Das Formular ist abgelaufen"


def _wie_ueber_http() -> dict:
    """Was der HTTP-Handler einem GET mitgibt – nie leer."""
    return {anwendung.CLIENT_IP_FIELD: "203.0.113.7", "_ua": "Mozilla/5.0"}


def test_startseite_zeigt_keinen_fehler_beim_blossen_aufruf():
    app = anwendung.create_app()
    seite = app.dispatch("GET", "/", _wie_ueber_http()).data.decode("utf-8")
    assert FEHLERKASTEN not in seite
    assert ABGELAUFEN not in seite


def test_system_audit_zeigt_keinen_fehler_beim_blossen_aufruf():
    app = anwendung.create_app()
    seite = app.dispatch("GET", "/system-audit",
                         _wie_ueber_http()).data.decode("utf-8")
    assert FEHLERKASTEN not in seite


def test_post_ohne_token_wird_weiterhin_abgewiesen():
    """Die Reparatur darf die CSRF-Prüfung nicht aushebeln."""
    app = anwendung.create_app()
    antwort = app.dispatch("POST", "/", {"domain": "beispiel.de",
                                         "email": "wer@beispiel.de",
                                         "consent": "ja"})
    seite = antwort.data.decode("utf-8")
    assert FEHLERKASTEN in seite
    assert ABGELAUFEN in seite


def test_post_mit_token_kommt_bis_zur_domainpruefung():
    """Mit gültigem Token greift die nächste Prüfung, nicht mehr die CSRF."""
    app = anwendung.create_app()
    antwort = app.dispatch("POST", "/", {
        anwendung.CSRF_FIELD: anwendung._csrf_token(),
        "domain": "kein-gueltiger-name",
        "email": "wer@beispiel.de",
        "consent": "ja"})
    seite = antwort.data.decode("utf-8")
    assert ABGELAUFEN not in seite
    assert FEHLERKASTEN in seite


def test_dispatch_benennt_die_methode():
    app = anwendung.create_app()
    gesehen = {}

    @app.route("/nur-fuer-den-test", methods=("GET", "POST"))
    def probe(form):
        gesehen.update(form)
        return anwendung.Response("", 204)

    app.dispatch("GET", "/nur-fuer-den-test")
    assert gesehen[anwendung.METHODE_FELD] == "GET"
    app.dispatch("POST", "/nur-fuer-den-test")
    assert gesehen[anwendung.METHODE_FELD] == "POST"
