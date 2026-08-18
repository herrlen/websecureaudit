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
import json
import logging
import os
import re
import secrets
import sys
import time
from pathlib import Path

from flask import (Flask, abort, g, make_response, redirect, render_template,
                   request, url_for)

# Gemeinsame Module liegen eine Ebene höher im Projekt.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import umgebung  # noqa: E402

umgebung.laden()

import anmeldung  # noqa: E402
import auftraege  # noqa: E402
import berichte  # noqa: E402
import domains  # noqa: E402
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


SITZUNGS_COOKIE = "wsa_sitzung"


@app.before_request
def _konto_ermitteln():
    g.konto = None
    token = request.cookies.get(SITZUNGS_COOKIE)
    if token and datenbank.ist_konfiguriert():
        try:
            g.konto = anmeldung.konto_zur_sitzung(token)
        except Exception:  # noqa: BLE001 - eine kaputte Sitzung sperrt nicht aus
            _LOG.exception("Sitzung konnte nicht geprueft werden")


@app.context_processor
def _vorlagenwerte():
    return {"csrf_token": csrf_token, "csrf_feld": CSRF_FELD,
            "seite_url": SEITE_URL, "portal_url": PORTAL_URL,
            "konto": getattr(g, "konto", None)}


def _csp_mit_hashes(seite: str) -> str:
    """CSP für eine Seite mit eigenen Inline-Blöcken.

    Für Skripte werden Hashes gesetzt – die kennen wir vollständig. Für
    Stile bleibt es bei 'unsafe-inline' und **ohne** Hashes: Sobald in
    style-src ein Hash oder eine Nonce steht, ignoriert der Browser
    'unsafe-inline' und blockt damit auch die style-Attribute an einzelnen
    Elementen. Genau daran hingen die Farben der Balken und der Punkte in
    der Legende – sie waren grau, weil die CSP sie verworfen hat.
    """
    skripte = [_hash_von(t) for t in
               re.findall(r"<script[^>]*>(.*?)</script>", seite, re.S)]
    return "; ".join([
        "default-src 'self'",
        "script-src 'self' " + " ".join(skripte),
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data:",
        "form-action 'self'",
        "frame-ancestors 'none'",
        "base-uri 'self'",
        "object-src 'none'",
    ])


def _hash_von(text: str) -> str:
    import base64
    return "'sha256-" + base64.b64encode(
        hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii") + "'"


def _anmeldung_noetig():
    if getattr(g, "konto", None) is None:
        abort(401)
    return g.konto


@app.errorhandler(401)
def _nicht_angemeldet(fehler):
    return redirect(url_for("anmelden_formular"))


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
    if getattr(g, "konto", None) is None:
        return render_template("start.html",
                               datenbank_bereit=datenbank.ist_konfiguriert())
    with datenbank.sitzung() as sitzung:
        zeilen = (sitzung.query(datenbank.Lauf)
                  .filter(datenbank.Lauf.konto_id == g.konto.id)
                  .order_by(datenbank.Lauf.zeitpunkt.desc()).limit(20).all())
        laeufe = [{"id": z.lauf_id, "domain": z.domain_name,
                   "zeitpunkt": z.zeitpunkt, "punkte": z.punkte,
                   "note": z.note, "urteil": z.urteil} for z in zeilen]
    return render_template("uebersicht.html", domains=domains.liste(g.konto.id),
                           laeufe=laeufe)


@app.route("/anmelden")
def anmelden_formular():
    if getattr(g, "konto", None) is not None:
        return redirect(url_for("start"))
    return render_template("anmelden.html")


@app.route("/anmelden", methods=["POST"])
def anmelden_absenden():
    try:
        anmeldung.link_anfordern(request.form.get("email", ""), PORTAL_URL)
    except anmeldung.AnmeldeFehler as fehler:
        return render_template("anmelden.html", fehler=str(fehler),
                               email=request.form.get("email", "")), 400
    except Exception:  # noqa: BLE001
        _LOG.exception("Anmeldelink konnte nicht verschickt werden")
        return render_template("anmelden.html", fehler=(
            "Der Link konnte gerade nicht verschickt werden. Bitte versuchen "
            "Sie es in ein paar Minuten erneut.")), 500
    return render_template("anmelden.html", gesendet=True)


@app.route("/anmelden/<token>")
def anmelden_einloesen(token: str):
    try:
        sitzungstoken = anmeldung.anmelden(token)
    except anmeldung.AnmeldeFehler as fehler:
        return render_template("anmelden.html", fehler=str(fehler)), 400
    antwort = make_response(redirect(url_for("start")))
    antwort.set_cookie(
        SITZUNGS_COOKIE, sitzungstoken, max_age=anmeldung.SITZUNG_GUELTIG_TAGE * 86400,
        httponly=True, secure=True, samesite="Lax", path="/")
    return antwort


@app.route("/abmelden", methods=["POST"])
def abmelden():
    anmeldung.abmelden(request.cookies.get(SITZUNGS_COOKIE),
                       alle=request.form.get("alle") == "ja")
    antwort = make_response(redirect(url_for("anmelden_formular")))
    antwort.delete_cookie(SITZUNGS_COOKIE, path="/")
    return antwort


@app.route("/domains")
def domain_liste():
    _anmeldung_noetig()
    return render_template("domains.html", domains=domains.liste(g.konto.id))


@app.route("/domains", methods=["POST"])
def domain_hinzufuegen():
    _anmeldung_noetig()
    try:
        neu = domains.hinzufuegen(g.konto.id, request.form.get("name", ""),
                                  request.form.get("verfahren", "dns"))
    except domains.DomainFehler as fehler:
        return render_template("domains.html", domains=domains.liste(g.konto.id),
                               fehler=str(fehler),
                               name=request.form.get("name", "")), 400
    return redirect(url_for("domain_zeigen", domain_id=neu["id"]))


@app.route("/domains/<int:domain_id>")
def domain_zeigen(domain_id: int):
    _anmeldung_noetig()
    try:
        domain = domains.holen(g.konto.id, domain_id)
    except domains.DomainFehler:
        abort(404)
    return render_template("domain.html", domain=domain)


@app.route("/domains/<int:domain_id>/pruefen", methods=["POST"])
def domain_pruefen(domain_id: int):
    _anmeldung_noetig()
    try:
        domain = domains.holen(g.konto.id, domain_id)
        ergebnis = domains.pruefen(g.konto.id, domain_id)
    except domains.DomainFehler:
        abort(404)
    return render_template("domain.html", domain=domains.holen(g.konto.id, domain_id),
                           ergebnis=ergebnis)


@app.route("/domains/<int:domain_id>/pruefung", methods=["POST"])
def domain_pruefung_starten(domain_id: int):
    """Startet eine Prüfung – nur für nachgewiesene Domains."""
    _anmeldung_noetig()
    try:
        domain = domains.holen(g.konto.id, domain_id)
    except domains.DomainFehler:
        abort(404)
    if not domain["nachgewiesen"]:
        return render_template("domain.html", domain=domain, fehler=(
            "Für diese Domain fehlt noch der Nachweis. Ohne ihn lassen wir "
            "keine wiederholten Prüfungen zu.")), 400
    try:
        auftraege.einreihen(domain["name"], g.konto.email, art="portal",
                            konto_id=g.konto.id)
    except auftraege.KontingentErschoepft as fehler:
        return render_template("domain.html", domain=domain, fehler=str(fehler)), 429
    return render_template("domain.html", domain=domain, auftrag_gestellt=True,
                           offene=auftraege.offene(g.konto.id))


@app.route("/domains/<int:domain_id>/intervall", methods=["POST"])
def domain_intervall(domain_id: int):
    """Legt fest, ob und wie oft automatisch geprüft wird."""
    _anmeldung_noetig()
    wert = request.form.get("intervall", "aus")
    if wert not in auftraege.INTERVALLE:
        abort(400)
    try:
        domains.intervall_setzen(g.konto.id, domain_id, wert)
    except domains.DomainFehler:
        abort(404)
    return redirect(url_for("domain_zeigen", domain_id=domain_id))


@app.route("/domains/<int:domain_id>/entfernen", methods=["POST"])
def domain_entfernen(domain_id: int):
    _anmeldung_noetig()
    if request.form.get("bestaetigt") == "ja":
        domains.entfernen(g.konto.id, domain_id)
    return redirect(url_for("domain_liste"))


@app.route("/berichte")
def bericht_liste():
    _anmeldung_noetig()
    alle = berichte.laeufe(g.konto.id)
    vorhandene = []
    for lauf in alle:
        if lauf["domain"] not in vorhandene:
            vorhandene.append(lauf["domain"])
    gewaehlt = request.args.get("domain") or (vorhandene[0] if vorhandene else None)
    return render_template("berichte.html", alle=alle, domainnamen=vorhandene,
                           gewaehlt=gewaehlt,
                           laeufe=[l for l in alle if l["domain"] == gewaehlt])


@app.route("/berichte/<lauf_id>")
def bericht_zeigen(lauf_id: str):
    """Der Explorer: Befunde nach Kategorien, aufklappbar und filterbar."""
    _anmeldung_noetig()
    try:
        kopf = berichte.zugriff_pruefen(g.konto.id, lauf_id)
        daten = berichte.befunde(kopf["domain"], lauf_id)
    except PermissionError:
        abort(404)
    except FileNotFoundError:
        abort(404)
    laeufe = berichte.laeufe(g.konto.id, kopf["domain"])
    vorherige = [l for l in laeufe if l["zeitpunkt"] < kopf["zeitpunkt"]]
    # Ohne Auswahl steht rechts der Überblick; sonst die gewählte Kategorie.
    gewaehlt = request.args.get("kategorie") or ""
    kategorie = next((k for k in daten["kategorien"] if k["key"] == gewaehlt), None)
    return render_template("bericht.html", kopf=kopf, daten=daten,
                           laeufe=laeufe, kategorie=kategorie,
                           vorheriger=(vorherige[0] if vorherige else None))


@app.route("/berichte/<lauf_id>/report")
def bericht_html(lauf_id: str):
    """Der vollständige Bericht, wie er auch per Mail geht."""
    _anmeldung_noetig()
    try:
        kopf = berichte.zugriff_pruefen(g.konto.id, lauf_id)
        seite = berichte.als_html(kopf["domain"], lauf_id)
    except (PermissionError, FileNotFoundError):
        abort(404)
    antwort = make_response(seite)
    # Der Bericht bringt eigenes CSS und ein eigenes Skript mit. Statt hier
    # 'unsafe-inline' zu erlauben, werden beide Bloecke gehasht - der Rest der
    # strengen Regel bleibt stehen.
    antwort.headers["Content-Security-Policy"] = _csp_mit_hashes(seite)
    return antwort


@app.route("/berichte/<lauf_id>/pdf")
def bericht_pdf(lauf_id: str):
    _anmeldung_noetig()
    try:
        kopf = berichte.zugriff_pruefen(g.konto.id, lauf_id)
        daten = berichte.als_pdf(kopf["domain"], lauf_id)
    except (PermissionError, FileNotFoundError):
        abort(404)
    antwort = make_response(daten)
    antwort.headers["Content-Type"] = "application/pdf"
    antwort.headers["Content-Disposition"] = (
        f"attachment; filename=audit-{kopf['domain']}-"
        f"{kopf['zeitpunkt'].strftime('%Y-%m-%d')}.pdf")
    return antwort


@app.route("/vergleich/<alt_id>/<neu_id>")
def bericht_vergleich(alt_id: str, neu_id: str):
    _anmeldung_noetig()
    try:
        alt = berichte.zugriff_pruefen(g.konto.id, alt_id)
        neu = berichte.zugriff_pruefen(g.konto.id, neu_id)
        if alt["domain"] != neu["domain"]:
            abort(400)
        daten = berichte.vergleich(alt["domain"], alt_id, neu_id)
    except (PermissionError, FileNotFoundError):
        abort(404)
    return render_template("vergleich.html", domain=alt["domain"], daten=daten,
                           alt=alt, neu=neu)


@app.route("/konto")
def konto():
    _anmeldung_noetig()
    return render_template("konto.html", sitzungen=anmeldung.sitzungen(g.konto.id))


@app.route("/konto/export")
def konto_export():
    _anmeldung_noetig()
    daten = anmeldung.export(g.konto.id)
    antwort = make_response(json.dumps(daten, ensure_ascii=False, indent=2))
    antwort.headers["Content-Type"] = "application/json; charset=utf-8"
    antwort.headers["Content-Disposition"] = (
        "attachment; filename=websecureaudit-konto.json")
    return antwort


@app.route("/konto/loeschen", methods=["POST"])
def konto_loeschen():
    _anmeldung_noetig()
    if request.form.get("bestaetigt") != "ja":
        return redirect(url_for("konto"))
    anmeldung.konto_loeschen(g.konto.id)
    antwort = make_response(render_template("geloescht.html"))
    antwort.delete_cookie(SITZUNGS_COOKIE, path="/")
    return antwort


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
