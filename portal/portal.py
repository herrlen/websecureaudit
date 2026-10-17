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

from markupsafe import Markup
from flask import (Flask, abort, g, jsonify, make_response, redirect,
                   render_template, request, url_for)

# Gemeinsame Module liegen eine Ebene höher im Projekt.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import umgebung  # noqa: E402

umgebung.laden()

import anmeldung  # noqa: E402
import auftraege  # noqa: E402
import optionenformular  # noqa: E402
import berichte
import mfa  # noqa: E402
import domains  # noqa: E402
import datenbank  # noqa: E402
import meldungen  # noqa: E402
import portaltexte  # noqa: E402
import speicher  # noqa: E402
import sprachen  # noqa: E402
import zugaenge  # noqa: E402

_LOG = logging.getLogger("portal")

PORTAL_URL = os.getenv("PORTAL_URL", "https://app.websecureaudit.de")
SEITE_URL = os.getenv("SITE_URL", "https://websecureaudit.de")

app = Flask(__name__, template_folder="vorlagen", static_folder="statisch",
            static_url_path="/statisch")

# Secure-Merkmal der Cookies: aus der öffentlichen Adresse, nicht aus der
# Anfrage. Hinter dem TLS-Proxy von mittwald spricht gunicorn selbst nur
# HTTP; ob `request.is_secure` dort stimmt, hängt davon ab, von welcher
# Adresse der Proxy kommt und ob gunicorn ihm `X-Forwarded-Proto` glaubt
# (`--forwarded-allow-ips`). Das ist eine Eigenschaft des Hosters, keine
# des Codes – und ein Cookie ohne Secure fällt niemandem auf. Steht in
# `PORTAL_URL` https, ist jedes Cookie Secure. Nur ein lokales
# `PORTAL_URL=http://localhost:…` schaltet es ab, damit die Anmeldung auch
# ohne TLS ausprobiert werden kann.
COOKIE_SICHER = PORTAL_URL.strip().lower().startswith("https://")


def _proxy_stufen() -> int:
    """Wie vielen Proxys vor dem Portal `X-Forwarded-Proto/-Host` glauben.

    `PORTAL_PROXY_STUFEN=1` hinter genau einem Proxy (mittwald). Standard 0:
    Ohne Proxy davor könnte jeder Client die Kopfzeilen selbst schicken.
    Für das Secure-Merkmal der Cookies ist der Schalter nicht nötig – das
    folgt aus `PORTAL_URL` –, wohl aber dafür, dass `request.scheme` und
    `request.host` die öffentliche Adresse zeigen.
    """
    try:
        return max(0, int(os.getenv("PORTAL_PROXY_STUFEN", "0") or 0))
    except ValueError:
        return 0


if _proxy_stufen():
    from werkzeug.middleware.proxy_fix import ProxyFix

    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=0, x_proto=_proxy_stufen(),
                            x_host=_proxy_stufen())

app.config.update(
    # Sitzungs-Cookie: nur über HTTPS, nicht aus JavaScript lesbar, und es
    # verlässt die eigene Herkunft nicht bei fremden Formularen.
    SESSION_COOKIE_NAME="wsa_sitzung",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=COOKIE_SICHER,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=1024 * 1024,
    SECRET_KEY=os.getenv("PORTAL_SECRET") or secrets.token_hex(32),
)

# --------------------------------------------------------------------------
# CSRF: HMAC über Zeitfenster und Bindung, ohne Zustand auf dem Server.
#
# Mit Sitzung gebunden an den SHA-256 des Sitzungstokens. Bis 2026-10-17
# hing das Token nur an der Zeit: Wer sich selbst ein Formular holte, hatte
# ein Token, das zwei Stunden lang für jedes Konto galt (Sicherheitsprüfung
# 17.10.2026, Befund 6). Ohne Sitzung (Anmeldung, Registrierung, Passwort
# vergessen) bleibt es beim Zeitfenster – ein Vorab-Cookie wäre ein drittes
# Cookie, das die Datenschutzerklärung nicht nennt. Dort schützt
# `_herkunft_pruefen`: POSTs, die laut Browser von fremden Seiten kommen
# (Sec-Fetch-Site, Origin), weist das Portal immer ab.
# --------------------------------------------------------------------------
# Ohne feste Geheimnisse in der Umgebung wuerfelt sich jeder gunicorn-Arbeiter
# beim Start eigene aus. Ein Formular, das Arbeiter A ausgeliefert hat, passt
# dann nicht zu Arbeiter B, und rund jede zweite Absendung scheitert mit „Das
# Formular ist abgelaufen“. Am 2026-08-19 genau so passiert – der Fehler ist
# still, deshalb sagt der Dienst es jetzt selbst.
GEHEIMNISSE_FEHLEN = [name for name in ("PORTAL_SECRET", "CSRF_SECRET")
                      if not os.getenv(name)]
if GEHEIMNISSE_FEHLEN:
    _LOG.warning("%s fehlen in der Umgebung. Mit mehreren Arbeitern scheitert "
                 "damit ein Teil aller Formulare am CSRF-Token.",
                 " und ".join(GEHEIMNISSE_FEHLEN))

_CSRF_SECRET = (os.getenv("CSRF_SECRET", "").encode("utf-8")
                or app.config["SECRET_KEY"].encode("utf-8"))
CSRF_FELD = "_token"
CSRF_FENSTER_S = 7200


def _csrf_bindung() -> str:
    sitzung = request.cookies.get("wsa_sitzung")
    if sitzung:
        return "s:" + hashlib.sha256(sitzung.encode("utf-8")).hexdigest()
    return "-"


def csrf_token(versatz: int = 0) -> str:
    fenster = int(time.time() // CSRF_FENSTER_S) - versatz
    nachricht = f"{fenster}|{_csrf_bindung()}".encode("utf-8")
    return hmac.new(_CSRF_SECRET, nachricht, hashlib.sha256).hexdigest()[:32]


def _herkunft_pruefen() -> None:
    """Weist POSTs ab, die laut Browser von einer fremden Seite kommen.

    Moderne Browser senden Sec-Fetch-Site; ältere wenigstens Origin. Fehlt
    beides (curl, alte Browser), entscheidet allein das Token.
    """
    if request.headers.get("Sec-Fetch-Site", "").lower() == "cross-site":
        abort(403, "Anfrage von fremder Seite abgewiesen.")
    herkunft = request.headers.get("Origin")
    if herkunft and herkunft != "null":
        erlaubt = {PORTAL_URL.rstrip("/").lower(),
                   request.host_url.rstrip("/").lower()}
        if herkunft.rstrip("/").lower() not in erlaubt:
            abort(403, "Anfrage von fremder Seite abgewiesen.")
    elif herkunft == "null":
        abort(403, "Anfrage von fremder Seite abgewiesen.")


def csrf_pruefen() -> None:
    _herkunft_pruefen()
    gesendet = request.form.get(CSRF_FELD, "")
    if not any(hmac.compare_digest(gesendet, csrf_token(v)) for v in (0, 1)):
        abort(400, "Das Formular ist abgelaufen. Bitte neu laden.")


# Namen der Passwortfelder in den Formularen des Portals.
_PASSWORTFELDER = {"passwort", "passwort2", "alt", "neu", "neu2", "geheim",
                   "password"}


@app.before_request
def _kein_passwort_in_der_adresse():
    """Ein Passwort gehoert nie in die Adresse.

    Alle Passwortformulare senden per POST. Landet trotzdem eins per GET
    hier – altes Lesezeichen, Formular ohne `method`, Browsererweiterung –,
    wird es nicht ausgewertet: Die Seite laedt ohne Parameter neu, damit es
    nicht im Verlauf stehen bleibt. Im Zugriffsprotokoll ist es geschwaerzt
    (`zugriffsprotokoll.py`).
    """
    if request.method in ("GET", "HEAD") and _PASSWORTFELDER & set(request.args):
        return redirect(request.path, 303)
    return None


@app.before_request
def _csrf_wache():
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        csrf_pruefen()
    g.csrf_token = csrf_token()


SITZUNGS_COOKIE = "wsa_sitzung"


@app.before_request
def _konto_ermitteln():
    g.konto = None
    g.mfa_offen = False
    token = request.cookies.get(SITZUNGS_COOKIE)
    if token and datenbank.ist_konfiguriert():
        try:
            g.konto = anmeldung.konto_zur_sitzung(token)
            if g.konto is None:
                # Passwort stimmte, zweiter Faktor fehlt noch. Kein Zugriff,
                # aber die Abfrageseite muss den Fall von "gar nicht
                # angemeldet" unterscheiden koennen.
                g.mfa_offen = anmeldung.sitzung_offen(token)
        except Exception:  # noqa: BLE001 - eine kaputte Sitzung sperrt nicht aus
            _LOG.exception("Sitzung konnte nicht geprueft werden")


SPRACH_COOKIE = "wsa_sprache"

# Ob die Sprachwahl im Portal angeboten wird. Seit dem 2026-08-24 ja: Alle
# Vorlagen und alle Meldungen sind uebersetzt. Was deutsch bleibt, ist der
# Bericht selbst - seine 175 Befundtexte stehen im Pruefwerkzeug. Darauf
# weist die Berichtsansicht ausdruecklich hin, statt es zu verschweigen.
# Der Schalter bleibt stehen: Er ist der Weg zurueck, falls eine neue Seite
# einsprachig dazukommt.
PORTAL_ENGLISCH = True


@app.before_request
def _sprache_ermitteln():
    """Legt `g.sprache` fest – Konto vor Cookie, Cookie vor Deutsch.

    Warum hier kein `/en/`-Praefix wie auf der Verkaufsseite: Das Portal
    traegt `noindex`, es gibt also nichts zu indexieren und keine
    hreflang-Frage. Dafuer sind die Verweise in den Vorlagen fest
    verdrahtet (`href="/domains"`), und ein Praefix haette jeden einzelnen
    davon betroffen. Ein Cookie kostet hier nichts und traegt genauso weit.

    `?sprache=en` in der Adresse setzt das Cookie und gilt sofort. So kann
    die englische Verkaufsseite auf das englische Portal verweisen, ohne
    dass jemand erst umschalten muss.

    Das Konto schlaegt das Cookie: Wer die Sprache in seinen Einstellungen
    gewaehlt hat, hat damit die ausdrueckliche Wahl getroffen - ein Cookie
    von einem fremden Rechner soll die nicht ueberstimmen.
    """
    gewuenscht = request.args.get(sprachen.FELD)
    g.sprache_gewaehlt = bool(gewuenscht) and (
        sprachen.normalisieren(gewuenscht) == str(gewuenscht).strip().lower())
    konto = getattr(g, "konto", None)
    if konto is not None and getattr(konto, "sprache", None):
        g.sprache = sprachen.normalisieren(konto.sprache)
    elif gewuenscht:
        g.sprache = sprachen.normalisieren(gewuenscht)
    else:
        g.sprache = sprachen.normalisieren(request.cookies.get(SPRACH_COOKIE))


# Was ein Konto ohne Passwort noch darf: das Passwort festlegen, sich
# abmelden, die Sprache wechseln – und die Wege ueber einen Link, die selbst
# ein Passwort setzen. Alles andere fuehrt zuerst zum Festlegen.
_OHNE_PASSWORT_ERLAUBT = {
    "passwort_festlegen_formular", "passwort_festlegen_absenden", "abmelden",
    "konto_sprache", "passwort_neu_formular", "passwort_neu_absenden",
    "static", "robots", "gesundheit",
}


@app.before_request
def _passwort_erzwingen():
    """Jedes Konto im Portal hat ein Passwort – serverseitig durchgesetzt.

    Ein Konto ohne Passwort kommt nur noch ueber eine alte Sitzung oder einen
    Bestaetigungslink ohne Passwort herein. Ein Hinweis in der Oberflaeche
    allein liesse sich wegklicken; deshalb fuehrt jede andere Seite hierher,
    bis das Passwort steht.
    """
    konto = getattr(g, "konto", None)
    if not anmeldung.braucht_passwort(konto):
        return None
    if request.endpoint in _OHNE_PASSWORT_ERLAUBT:
        return None
    return redirect(url_for("passwort_festlegen_formular"), code=303)


@app.after_request
def _sprache_merken(antwort):
    """Haelt eine Wahl aus `?sprache=` im Cookie fest."""
    if getattr(g, "sprache_gewaehlt", False):
        antwort.set_cookie(SPRACH_COOKIE, g.sprache, max_age=60 * 60 * 24 * 365,
                           httponly=True, samesite="Lax",
                           secure=_cookie_sicher())
    return antwort


def _cookie_sicher() -> bool:
    """Secure, sobald das Portal öffentlich unter https steht – siehe
    `COOKIE_SICHER`. Eine Anfrage, die selbst über TLS kam, zählt auch."""
    return COOKIE_SICHER or request.is_secure


def _sitzung_loeschen(antwort):
    """Löscht das Sitzungs-Cookie mit denselben Merkmalen, mit denen es
    gesetzt wurde. Auch die Löschanweisung ist ein Set-Cookie und soll
    nicht ohne Secure über die Leitung gehen."""
    antwort.delete_cookie(SITZUNGS_COOKIE, path="/", secure=_cookie_sicher(),
                          httponly=True, samesite="Lax")
    return antwort


def _hier() -> str:
    """Die aktuelle Adresse ohne `?sprache=` – wohin der Umschalter zurueckkehrt."""
    try:
        args = request.args.to_dict(flat=False)
    except RuntimeError:              # ausserhalb einer Anfrage
        return "/"
    args.pop(sprachen.FELD, None)
    from urllib.parse import urlencode
    rest = urlencode(args, doseq=True)
    return request.path + (f"?{rest}" if rest else "")


def _sprach_url(code: str) -> str:
    """Dieselbe Seite mit `?sprache=<code>` – die uebrigen Parameter bleiben.

    Vorher stand im Umschalter nur `?sprache=en`; damit fiel ein Filter in
    der Berichtsliste beim Umschalten weg.
    """
    from urllib.parse import urlencode
    args = request.args.to_dict(flat=False)
    args[sprachen.FELD] = [sprachen.normalisieren(code)]
    return request.path + "?" + urlencode(args, doseq=True)


def _sicheres_ziel(ziel: str | None) -> str | None:
    """Nur Pfade dieses Portals – kein `//fremd.example`, kein Schema."""
    if not ziel or not ziel.startswith("/") or ziel.startswith("//") \
            or "\\" in ziel or any(ord(z) < 32 for z in ziel):
        return None
    return ziel


@app.context_processor
def _vorlagenwerte():
    sprache = getattr(g, "sprache", sprachen.STANDARD)
    return {"csrf_token": csrf_token, "csrf_feld": CSRF_FELD,
            "seite_url": SEITE_URL, "portal_url": PORTAL_URL,
            "konto": getattr(g, "konto", None),
            "sprache": sprache,
            "andere_sprache": sprachen.andere(sprache),
            # In den Vorlagen als {{ t("schluessel") }}.
            # Eingesetzte Werte werden maskiert (portaltexte.t_html).
            "t": lambda schluessel, **werte: portaltexte.t_html(
                schluessel, sprache, **werte),
            "seite_pfad": lambda pfad: sprachen.seiten_link(pfad, sprache),
            "portal_englisch": PORTAL_ENGLISCH,
            "sprachen_liste": sprachen.SPRACHEN,
            "sprachnamen": sprachen.SPRACHNAMEN,
            "sprach_url": _sprach_url,
            "hier": _hier(),
            # Damit eine Vorlage fragen kann, ob es zu einem Schluessel
            # ueberhaupt einen Text gibt - etwa fuer die Zugangsarten, deren
            # deutsche Quelle in zugaenge.py steht.
            "texte": portaltexte.TEXTE,
            # Berichtsmodus, Module, Scope-Fragen – dasselbe Formular wie auf
            # der Startseite
            "optionen_feld": lambda: Markup(optionenformular.feld(sprache))}


def _csp_mit_hashes(seite: str) -> str:
    """CSP für eine Seite mit eigenen Inline-Blöcken.

    Skript- **und** Stilblöcke werden gehasht. Das geht erst, seit der
    Report kein style-Attribut mehr trägt: Steht in style-src ein Hash,
    ignoriert der Browser 'unsafe-inline' – beides zusammen ergibt keinen
    Sinn, und genau daran hingen vorher die grauen Balken.
    """
    skripte = [_hash_von(t) for t in
               re.findall(r"<script[^>]*>(.*?)</script>", seite, re.S)]
    stile = [_hash_von(t) for t in
             re.findall(r"<style[^>]*>(.*?)</style>", seite, re.S)]
    return "; ".join([
        "default-src 'self'",
        ("script-src 'self' " + " ".join(skripte)).strip(),
        ("style-src 'self' " + " ".join(stile)).strip(),
        "img-src 'self' data:",
        "form-action 'self'",
        # 'self' statt 'none': Der Bericht wird in /berichte/<id>/ansicht in
        # einen Rahmen gesetzt, damit das Portalmenue stehen bleibt. Fremde
        # Herkuenfte bleiben ausgesperrt – nur darum geht es beim
        # Clickjacking-Schutz.
        "frame-ancestors 'self'",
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
    # Wer auf halbem Weg steht, gehoert zur Faktorabfrage und nicht zurueck
    # ans Anmeldeformular – dort stuende er vor demselben Passwort, das er
    # gerade richtig eingegeben hat.
    if getattr(g, "mfa_offen", False):
        return redirect(url_for("mfa_abfrage"))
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
    antwort.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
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


def _sitzung_setzen(sitzungstoken: str, ziel: str):
    """Setzt das Sitzungs-Cookie und leitet weiter.

    An einer Stelle, weil die Merkmale des Cookies zusammengehoeren: Ein
    vergessenes `secure` an einem von vier Orten faellt niemandem auf.
    """
    antwort = make_response(redirect(ziel))
    antwort.set_cookie(
        SITZUNGS_COOKIE, sitzungstoken,
        max_age=anmeldung.SITZUNG_GUELTIG_TAGE * 86400,
        httponly=True, secure=_cookie_sicher(), samesite="Lax", path="/")
    return antwort


@app.route("/registrieren")
def registrieren_formular():
    if getattr(g, "konto", None) is not None:
        return redirect(url_for("start"))
    return render_template("registrieren.html")


@app.route("/registrieren", methods=["POST"])
def registrieren_absenden():
    werte = {feld: request.form.get(feld, "")
             for feld in ("benutzername", "email", "domain")}
    passwort = request.form.get("passwort", "")
    if passwort != request.form.get("passwort2", ""):
        return render_template("registrieren.html",
                               fehler=portaltexte.t("m.pw_ungleich", g.sprache),
                               **werte), 400
    if request.form.get("einverstanden") != "ja":
        return render_template("registrieren.html", fehler=(
            "Bitte bestätige, dass du die Datenschutzerklärung gelesen "
            "haben."), **werte), 400
    try:
        anmeldung.registrieren(werte["email"], werte["benutzername"],
                               werte["domain"], passwort, PORTAL_URL,
                               g.sprache)
    except (anmeldung.AnmeldeFehler, domains.DomainFehler) as fehler:
        return render_template("registrieren.html", fehler=_text(fehler), **werte), 400
    except Exception:  # noqa: BLE001
        _LOG.exception("Registrierung fehlgeschlagen")
        return render_template("registrieren.html", fehler=(
            "Das hat gerade nicht geklappt. Bitte versuch es in ein paar "
            "Minuten erneut."), **werte), 500
    return render_template("registrieren.html", gesendet=True,
                           email=werte["email"])


@app.route("/bestaetigen/<token>")
def bestaetigen_formular(token: str):
    """Zeigt nur das Formular – ein GET loest nichts ein.

    Mail-Scanner rufen Links vorab auf; und eingeloest wird erst mit dem
    Passwort der Registrierung (siehe anmeldung.bestaetigen).
    """
    return render_template("bestaetigen.html", token=token)


@app.route("/bestaetigen/<token>", methods=["POST"])
def bestaetigen(token: str):
    csrf_pruefen()
    try:
        sitzungstoken = anmeldung.bestaetigen(token, request.form.get("passwort", ""))
    except anmeldung.AnmeldeFehler as fehler:
        return render_template("bestaetigen.html", token=token,
                               fehler=_text(fehler)), 400
    return _sitzung_setzen(sitzungstoken, url_for("domain_liste"))


@app.route("/bestaetigung", methods=["POST"])
def bestaetigung_erneut():
    email = request.form.get("email", "")
    try:
        anmeldung.bestaetigung_erneut(email, PORTAL_URL)
    except anmeldung.AnmeldeFehler as fehler:
        return render_template("anmelden.html", fehler=_text(fehler), email=email), 400
    except Exception:  # noqa: BLE001
        _LOG.exception("Bestaetigungsmail konnte nicht verschickt werden")
    return render_template("anmelden.html", bestaetigung_gesendet=True)


@app.route("/anmelden")
def anmelden_formular():
    if getattr(g, "konto", None) is not None:
        return redirect(url_for("start"))
    return render_template("anmelden.html")


# Meldungen, unter denen „Link zum Neusetzen senden“ weiterhilft.
_LINK_ANBIETEN = {"m.anmeldung_falsch", "m.zu_viele_versuche"}


@app.route("/anmelden", methods=["POST"])
def anmelden_absenden():
    email = request.form.get("email", "")
    # Zaehlt die Fehlversuche dieses Formulars, nicht die des Kontos: Jede
    # Falscheingabe soll sichtbar etwas aendern, auch wenn die Meldung
    # dieselbe bleibt. Kommt aus dem Formular, verraet also nichts.
    try:
        versuch = max(0, min(int(request.form.get("versuch", "0")), 99)) + 1
    except ValueError:
        versuch = 1
    try:
        sitzungstoken = anmeldung.anmelden(email, request.form.get("passwort", ""),
                                           PORTAL_URL)
    except anmeldung.NichtBestaetigt as fehler:
        return render_template("anmelden.html", fehler=_text(fehler),
                               email=email, unbestaetigt=True), 403
    except anmeldung.AnmeldeFehler as fehler:
        return render_template(
            "anmelden.html", fehler=_text(fehler), email=email,
            versuch=versuch,
            link_anbieten=getattr(fehler, "schluessel", "") in _LINK_ANBIETEN), 401
    except Exception:  # noqa: BLE001
        _LOG.exception("Anmeldung fehlgeschlagen")
        return render_template("anmelden.html", fehler=(
            "Die Anmeldung hat gerade nicht geklappt. Bitte versuch es "
            "in ein paar Minuten erneut.")), 500
    return _sitzung_setzen(sitzungstoken, url_for("start"))


@app.route("/passwort-vergessen")
def passwort_vergessen_formular():
    return render_template("passwort-vergessen.html")


@app.route("/passwort-vergessen", methods=["POST"])
def passwort_vergessen_absenden():
    email = request.form.get("email", "")
    try:
        anmeldung.passwort_vergessen(email, PORTAL_URL)
    except anmeldung.AnmeldeFehler as fehler:
        return render_template("passwort-vergessen.html", fehler=_text(fehler),
                               email=email), 400
    except Exception:  # noqa: BLE001
        # Auch hier keine Auskunft: Der Fehler steht im Protokoll, nicht auf
        # der Seite. Sonst waere die Fehlermeldung selbst die Antwort auf die
        # Frage, ob es das Konto gibt.
        _LOG.exception("Passwortmail konnte nicht verschickt werden")
    return render_template("passwort-vergessen.html", gesendet=True)


@app.route("/passwort-neu/<token>")
def passwort_neu_formular(token: str):
    return render_template("passwort-neu.html", token=token)


@app.route("/passwort-neu/<token>", methods=["POST"])
def passwort_neu_absenden(token: str):
    passwort = request.form.get("passwort", "")
    if passwort != request.form.get("passwort2", ""):
        return render_template("passwort-neu.html", token=token,
                               fehler=portaltexte.t("m.pw_ungleich", g.sprache)), 400
    try:
        sitzungstoken = anmeldung.passwort_setzen(token, passwort)
    except anmeldung.AnmeldeFehler as fehler:
        return render_template("passwort-neu.html", token=token,
                               fehler=_text(fehler)), 400
    return _sitzung_setzen(sitzungstoken, url_for("start"))


@app.route("/konto/passwort", methods=["POST"])
def passwort_aendern():
    _anmeldung_noetig()
    neu = request.form.get("neu", "")
    if neu != request.form.get("neu2", ""):
        return _konto_seite(
            passwort_fehler=portaltexte.t("m.pw_ungleich", g.sprache)), 400
    try:
        anmeldung.passwort_aendern(g.konto.id, request.form.get("alt", ""), neu,
                                   request.cookies.get(SITZUNGS_COOKIE))
    except anmeldung.AnmeldeFehler as fehler:
        return _konto_seite(passwort_fehler=_text(fehler)), 400
    return _konto_seite(passwort_ok=True)


@app.route("/konto/passwort-zuruecksetzen", methods=["POST"])
def passwort_zuruecksetzen():
    """Schickt den Link zum Neusetzen an die Adresse des Kontos.

    Fuer den Fall, dass das bisherige Passwort nicht mehr bekannt ist, die
    Sitzung aber noch steht. Das Neusetzen selbst laeuft ueber das Postfach
    und beendet dann alle Sitzungen, auch diese.
    """
    _anmeldung_noetig()
    try:
        anmeldung.passwort_link_schicken(g.konto.id, PORTAL_URL)
    except anmeldung.AnmeldeFehler as fehler:
        return _konto_seite(zuruecksetzen_fehler=_text(fehler)), 400
    except Exception:  # noqa: BLE001
        _LOG.exception("Passwortmail aus dem Konto konnte nicht verschickt werden")
        return _konto_seite(zuruecksetzen_fehler=portaltexte.t(
            "m.kein_versand", g.sprache)), 500
    return _konto_seite(zuruecksetzen_ok=True)


@app.route("/konto/passwort-festlegen")
def passwort_festlegen_formular():
    _anmeldung_noetig()
    if not anmeldung.braucht_passwort(g.konto):
        return redirect(url_for("konto"))
    return render_template("passwort-festlegen.html")


@app.route("/konto/passwort-festlegen", methods=["POST"])
def passwort_festlegen_absenden():
    _anmeldung_noetig()
    if not anmeldung.braucht_passwort(g.konto):
        return redirect(url_for("konto"), code=303)
    neu = request.form.get("passwort", "")
    if neu != request.form.get("passwort2", ""):
        return render_template("passwort-festlegen.html", fehler=portaltexte.t(
            "m.pw_ungleich", g.sprache)), 400
    try:
        anmeldung.erstes_passwort_setzen(g.konto.id, neu,
                                         request.cookies.get(SITZUNGS_COOKIE))
    except anmeldung.AnmeldeFehler as fehler:
        return render_template("passwort-festlegen.html",
                               fehler=_text(fehler)), 400
    return redirect(url_for("start"), code=303)


# --------------------------------------------------------------------------
# Zweiter Faktor
# --------------------------------------------------------------------------

def _halbe_sitzung():
    """Das Konto einer Sitzung, die noch vor dem zweiten Faktor steht."""
    token = request.cookies.get(SITZUNGS_COOKIE)
    konto = anmeldung.konto_zur_sitzung(token, auch_offene=True)
    if konto is None or not anmeldung.sitzung_offen(token):
        return None, None
    return konto, anmeldung._hash(token)


@app.route("/mfa")
def mfa_abfrage():
    konto, _ = _halbe_sitzung()
    if konto is None:
        return redirect(url_for("anmelden_formular"))
    return render_template("mfa.html", konto_mail=konto.email,
                           hat_passkey=any(f["art"] == "passkey"
                                           for f in mfa.faktoren(konto.id)),
                           hat_totp=any(f["art"] == "totp"
                                        for f in mfa.faktoren(konto.id)))


@app.route("/mfa/passkey-optionen", methods=["POST"])
def mfa_passkey_optionen():
    konto, token_hash = _halbe_sitzung()
    if konto is None:
        return jsonify({"fehler": "Sitzung abgelaufen"}), 401
    csrf_pruefen()
    try:
        return app.response_class(
            mfa.passkey_pruefung_vorbereiten(konto.id, token_hash),
            mimetype="application/json")
    except mfa.MfaFehler as fehler:
        return jsonify({"fehler": _text(fehler)}), 400


@app.route("/mfa", methods=["POST"])
def mfa_pruefen():
    konto, token_hash = _halbe_sitzung()
    if konto is None:
        return redirect(url_for("anmelden_formular"))
    csrf_pruefen()
    try:
        mfa.bestaetigen(konto.id, token_hash,
                        totp=request.form.get("totp", ""),
                        passkey=request.form.get("passkey", ""),
                        code=request.form.get("code", ""))
    except mfa.SitzungBeendet as fehler:
        # Die halbe Sitzung ist geloescht; das Cookie geht mit.
        return _sitzung_loeschen(app.make_response(
            (render_template("anmelden.html", fehler=_text(fehler)), 400)))
    except mfa.MfaFehler as fehler:
        return render_template("mfa.html", konto_mail=konto.email,
                               fehler=_text(fehler),
                               hat_passkey=any(f["art"] == "passkey"
                                               for f in mfa.faktoren(konto.id)),
                               hat_totp=any(f["art"] == "totp"
                                            for f in mfa.faktoren(konto.id))), 400
    return redirect(url_for("start"))


# ---- Verwaltung im angemeldeten Konto

@app.route("/konto/mfa/passkey-optionen", methods=["POST"])
def mfa_passkey_anlegen_optionen():
    _anmeldung_noetig()
    csrf_pruefen()
    token_hash = anmeldung._hash(request.cookies.get(SITZUNGS_COOKIE) or "")
    return app.response_class(
        mfa.passkey_anmeldung_vorbereiten(g.konto.id, g.konto.email, token_hash),
        mimetype="application/json")


@app.route("/konto/mfa/passkey", methods=["POST"])
def mfa_passkey_speichern():
    _anmeldung_noetig()
    csrf_pruefen()
    token_hash = anmeldung._hash(request.cookies.get(SITZUNGS_COOKIE) or "")
    try:
        mfa.passkey_speichern(g.konto.id, token_hash,
                              request.form.get("antwort", ""),
                              request.form.get("name", "Passkey"))
    except mfa.MfaFehler as fehler:
        return _konto_seite(mfa_fehler=_text(fehler)), 400
    return _konto_seite(mfa_meldung=portaltexte.t("m.passkey_hinterlegt", g.sprache),
                        codes=_codes_falls_erste(g.konto.id))


@app.route("/konto/mfa/totp", methods=["POST"])
def mfa_totp_beginnen():
    _anmeldung_noetig()
    csrf_pruefen()
    try:
        _, geheim, uri = mfa.totp_vorbereiten(g.konto.id, g.konto.email)
    except mfa.MfaFehler as fehler:
        return _konto_seite(mfa_fehler=_text(fehler)), 400
    return _konto_seite(totp_geheim=geheim, totp_qr=mfa.qr_svg(uri))


@app.route("/konto/mfa/totp/bestaetigen", methods=["POST"])
def mfa_totp_bestaetigen():
    _anmeldung_noetig()
    csrf_pruefen()
    try:
        mfa.totp_bestaetigen(g.konto.id, request.form.get("code", ""))
    except mfa.MfaFehler as fehler:
        return _konto_seite(mfa_fehler=_text(fehler)), 400
    return _konto_seite(mfa_meldung=portaltexte.t("m.app_eingerichtet", g.sprache),
                        codes=_codes_falls_erste(g.konto.id))


@app.route("/konto/mfa/entfernen", methods=["POST"])
def mfa_entfernen():
    _anmeldung_noetig()
    csrf_pruefen()
    try:
        # Erneut anmelden: Eine übernommene Sitzung allein darf den zweiten
        # Faktor nicht abschalten (Sicherheitsprüfung 17.10.2026).
        anmeldung.passwort_bestaetigen(g.konto.id, request.form.get("passwort", ""))
        mfa.faktor_entfernen(g.konto.id, int(request.form.get("faktor", "0")))
    except (mfa.MfaFehler, anmeldung.AnmeldeFehler, ValueError) as fehler:
        return _konto_seite(mfa_fehler=_text(fehler)), 400
    return _konto_seite(mfa_meldung=portaltexte.t("m.faktor_entfernt", g.sprache))


@app.route("/konto/mfa/codes", methods=["POST"])
def mfa_codes_neu():
    _anmeldung_noetig()
    csrf_pruefen()
    try:
        anmeldung.passwort_bestaetigen(g.konto.id, request.form.get("passwort", ""))
    except anmeldung.AnmeldeFehler as fehler:
        return _konto_seite(mfa_fehler=_text(fehler)), 400
    return _konto_seite(codes=mfa.codes_erzeugen(g.konto.id),
                        mfa_meldung="Neue Wiederherstellungscodes erzeugt. Die "
                                    "alten gelten nicht mehr.")


def _codes_falls_erste(konto_id: int) -> list[str] | None:
    """Beim ersten Faktor gleich Wiederherstellungscodes mitgeben.

    Wer sie erst spaeter anlegt, legt sie meistens nie an – und steht dann
    ohne Telefon vor einem Konto, in das er nicht mehr hineinkommt.
    """
    if mfa.offene_codes(konto_id):
        return None
    return mfa.codes_erzeugen(konto_id)


@app.route("/abmelden", methods=["POST"])
def abmelden():
    anmeldung.abmelden(request.cookies.get(SITZUNGS_COOKIE),
                       alle=request.form.get("alle") == "ja")
    antwort = make_response(redirect(url_for("anmelden_formular")))
    _sitzung_loeschen(antwort)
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
                               fehler=_text(fehler),
                               name=request.form.get("name", "")), 400
    return redirect(url_for("domain_zeigen", domain_id=neu["id"]))


def _domain_seite(domain_id: int, **zusatz):
    """Die Domainseite. Der Zugangsteil gibt sie mit eigener Meldung erneut aus."""
    try:
        domain = domains.holen(g.konto.id, domain_id)
    except domains.DomainFehler:
        abort(404)
    return render_template(
        "domain.html", domain=domain,
        zugang=zugaenge.holen(g.konto.id, domain_id),
        zugang_moeglich=zugaenge.verfuegbar(),
        arten=zugaenge.ARTEN, **zusatz)


@app.route("/domains/<int:domain_id>")
def domain_zeigen(domain_id: int):
    _anmeldung_noetig()
    return _domain_seite(domain_id)


@app.route("/domains/<int:domain_id>/zugang", methods=["POST"])
def zugang_speichern(domain_id: int):
    _anmeldung_noetig()
    if request.form.get("verstanden") != "ja":
        return _domain_seite(domain_id, zugang_fehler=(
            "Bitte bestätige, dass du zur Hinterlegung berechtigt "
            "sind.")), 400
    try:
        zugaenge.speichern(g.konto.id, domain_id, request.form.get("art", ""),
                           request.form.get("benutzer", ""),
                           request.form.get("geheim", ""))
    except zugaenge.ZugangFehler as fehler:
        return _domain_seite(domain_id, zugang_fehler=_text(fehler)), 400
    except Exception:  # noqa: BLE001
        # Bewusst ohne Einzelheiten: Eine Fehlermeldung, die den Chiffretext
        # oder den Schluesselzustand beschreibt, ist selbst eine Auskunft.
        _LOG.exception("Zugang konnte nicht gespeichert werden")
        return _domain_seite(domain_id, zugang_fehler=(
            "Der Zugang konnte nicht gespeichert werden. Bitte versuch es "
            "es später erneut.")), 500
    return _domain_seite(domain_id, zugang_gespeichert=True)


@app.route("/domains/<int:domain_id>/zugang/entfernen", methods=["POST"])
def zugang_entfernen(domain_id: int):
    _anmeldung_noetig()
    try:
        zugaenge.entfernen(g.konto.id, domain_id)
    except zugaenge.ZugangFehler as fehler:
        return _domain_seite(domain_id, zugang_fehler=_text(fehler)), 400
    return redirect(url_for("domain_zeigen", domain_id=domain_id))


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
        from webaudit.optionen import Optionen
        auftraege.einreihen(domain["name"], g.konto.email, art="portal",
                            konto_id=g.konto.id,
                            optionen=Optionen.aus_formular(request.form).to_dict())
    except auftraege.KontingentErschoepft as fehler:
        # Gekauft wird auf der Verkaufsseite: Dort sitzt die Anbindung an
        # PayPal, und das Guthaben haengt ohnehin an der Domain - eine
        # zweite Kaufstrecke im Portal waere dieselbe Buchhaltung doppelt.
        return render_template(
            "domain.html", domain=domain, fehler=_text(fehler),
            kauf_hinweis=f"{SEITE_URL}/#anfrage"), 429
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
    # Ohne Auswahl steht rechts der Überblick; sonst die gewählte Kategorie
    # oder – wenn nach Schwere gefiltert wurde – alle Befunde dieser Schwere
    # quer über die Bereiche. Beides zugleich waere eine Sicht zu viel: Wer
    # nach Dringlichkeit sucht, will sie gerade nicht nach Bereich zerlegt.
    gewaehlt = request.args.get("kategorie") or ""
    schwere_key = request.args.get("schwere") or ""
    schwere = next((s for s in daten["nach_schwere"] if s["key"] == schwere_key),
                   None)
    kategorie = None if schwere else next(
        (k for k in daten["kategorien"] if k["key"] == gewaehlt), None)
    return render_template("bericht.html", kopf=kopf, daten=daten,
                           laeufe=laeufe, kategorie=kategorie, schwere=schwere,
                           vorheriger=(vorherige[0] if vorherige else None))


@app.route("/berichte/<lauf_id>/ansicht")
def bericht_ansicht(lauf_id: str):
    """Der vollständige Bericht mit stehendem Portalmenü.

    Der Bericht selbst bleibt unveraendert unter /report erreichbar – er ist
    dieselbe Datei, die per Mail geht, und soll sich nicht danach richten,
    wer ihn gerade anzeigt.
    """
    _anmeldung_noetig()
    try:
        kopf = berichte.zugriff_pruefen(g.konto.id, lauf_id)
    except (PermissionError, FileNotFoundError):
        abort(404)
    antwort = make_response(render_template("bericht-voll.html", kopf=kopf))
    # frame-src, damit die Seite ihren eigenen Rahmen laden darf. Der Rest
    # der strengen Regel bleibt unangetastet.
    antwort.headers["Content-Security-Policy"] = CSP.replace(
        "default-src 'self'", "default-src 'self'; frame-src 'self'", 1)
    return antwort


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
    # DENY wuerde auch den eigenen Rahmen unter /ansicht aussperren. SAMEORIGIN
    # laesst genau den zu und sonst niemanden. Gesetzt, nicht per setdefault:
    # _kopfzeilen wuerde sonst spaeter DENY eintragen.
    antwort.headers["X-Frame-Options"] = "SAMEORIGIN"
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


def _text(fehler: Exception) -> str:
    """Die Meldung einer Ausnahme in der Sprache der Seite.

    Ohne Schluessel bleibt es beim deutschen Text - siehe meldungen.py.
    """
    return meldungen.uebersetzt(fehler, getattr(g, "sprache", sprachen.STANDARD))


def _konto_seite(**zusatz):
    """Die Kontoseite. Eigene Funktion, weil Passwortwechsel und die
    Faktorverwaltung sie mit ihren eigenen Meldungen erneut ausgeben."""
    return render_template("konto.html",
                           sitzungen=anmeldung.sitzungen(g.konto.id),
                           faktoren=mfa.faktoren(g.konto.id),
                           offene_codes=mfa.offene_codes(g.konto.id),
                           **zusatz)


@app.route("/konto")
def konto():
    _anmeldung_noetig()
    return _konto_seite()


@app.route("/konto/sprache", methods=["POST"])
def konto_sprache():
    """Speichert die Sprache am Konto.

    Am Konto und nicht im Cookie: Berichte und die Mails dazu entstehen im
    Hintergrund, wenn keine Sitzung mehr offen ist. Ein Cookie erreicht den
    Cronjob nicht.
    """
    _anmeldung_noetig()
    gewaehlt = sprachen.normalisieren(request.form.get(sprachen.FELD))
    with datenbank.sitzung() as sitzung:
        konto_zeile = sitzung.get(datenbank.Konto, g.konto.id)
        if konto_zeile is not None:
            konto_zeile.sprache = gewaehlt
            sitzung.commit()
    # Die schon geladene Kopie mitziehen, sonst zeigte die Antwort noch die
    # alte Sprache - der Vorlagenkontext steht zu diesem Zeitpunkt bereits.
    g.konto.sprache = gewaehlt
    g.sprache = gewaehlt
    # Auch ins Cookie, damit die Wahl nach dem Abmelden stehen bleibt.
    g.sprache_gewaehlt = True
    # Vom Umschalter in der Kopfleiste: zurueck auf die Seite, von der er kam.
    ziel = _sicheres_ziel(request.form.get("weiter"))
    if ziel is not None:
        return redirect(ziel, code=303)
    return _konto_seite(sprache_ok=True)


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
    _sitzung_loeschen(antwort)
    return antwort


@app.route("/robots.txt")
def robots():
    return ("User-agent: *\nDisallow: /\n", 200,
            {"Content-Type": "text/plain; charset=utf-8"})


@app.route("/gesundheit")
def gesundheit():
    """Kurzer Selbsttest: Läuft die Anwendung, steht die Datenbank, ist die
    Ablage erreichbar? Für Überwachung und für den Blick nach einem Deploy."""
    # Oeffentlich nur Zustaende, keine Fehlerklassen und keine Namen von
    # Umgebungsvariablen (Sicherheitspruefung 17.10.2026). Die Einzelheiten
    # stehen im Protokoll.
    zustand = {"anwendung": "ok"}
    try:
        with datenbank.sitzung() as sitzung:
            sitzung.execute(datenbank.text("SELECT 1"))
        zustand["datenbank"] = "ok"
    except Exception as exc:  # noqa: BLE001
        _LOG.warning("Gesundheit: Datenbank nicht erreichbar (%s)",
                     exc.__class__.__name__)
        zustand["datenbank"] = "fehler"
    zustand["ablage"] = ("ok" if speicher.DATEN_VERZEICHNIS.is_dir()
                         else "fehlt")
    if GEHEIMNISSE_FEHLEN:
        _LOG.warning("Gesundheit: %s fehlen", ", ".join(GEHEIMNISSE_FEHLEN))
    zustand["geheimnisse"] = "ok" if not GEHEIMNISSE_FEHLEN else "fehlen"
    # Kein Fehlerzustand: Ohne Schluessel laeuft das Portal weiter, nur die
    # Zugangsverwaltung bleibt zu. Das soll man aber sehen koennen.
    zustand["zugangsverwaltung"] = "ok" if zugaenge.verfuegbar() else "aus"
    fehler = [k for k, v in zustand.items()
              if v != "ok" and k != "zugangsverwaltung"]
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
