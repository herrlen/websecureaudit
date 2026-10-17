"""Schutz des Prüfformulars der Startseite gegen Fremdscans und Missbrauch.

Sicherheitsprüfung vom 17.10.2026, Befund 8: Das Formular nahm Top-Level-
und Public-Suffix-Domains an (``co.uk``, ``github.io``), ein Freemail-
Postfach erfüllte die Regel „Adresse gehört zur Domain“ für ``gmail.com``
trivial, und die Absender-IP kam aus dem ersten, frei fälschbaren Wert von
``X-Forwarded-For``.

Bewusst ohne neue Abhängigkeit: Die vollständige Public Suffix List hat
über 9000 Einträge und müsste gepflegt werden. Hier steht, was für ein
Prüfformular zählt – einteilige TLDs, die üblichen zweiteiligen
Länder-Suffixe (``co.uk``, ``com.au`` …) und die gängigen Hosting-Suffixe,
unter denen Fremde Subdomains bekommen. Eine Lücke in dieser Liste heißt
nur, dass eine Suffix-Domain geprüft werden kann, deren Postfach jemand
lesen muss; der Bericht geht weiterhin nur an eine Adresse dieser Domain,
und seit dem 17.10. erst nach Klick auf den Bestätigungslink.
"""
from __future__ import annotations

import ipaddress
import os
import re

# Zweiteilige Länder-Suffixe nach dem Muster <sld>.<cc>: co.uk, com.au,
# org.br, ac.jp, gov.de … Die zweite Ebene ist dort keine Domain eines
# Einzelnen.
_LAENDER_SLD = re.compile(
    r"^(co|com|net|org|gov|edu|ac|or|ne|go|gob|gouv|nic|mil|ltd|plc|sch|gv)"
    r"\.([a-z]{2})$")
# Länder ohne solche Suffixe: Dort ist org.de oder net.ch eine gewöhnliche
# Domain (com.de steht oben als privates Suffix).
_OHNE_SLD = frozenset({"de", "ch", "li", "eu", "io", "co", "me", "tv", "cc"})

# Häufige Suffixe, die das Muster nicht trifft (Auszug aus der Public
# Suffix List, ICANN- und PRIVATE-Abschnitt).
PUBLIC_SUFFIXES = frozenset({
    # ICANN, mehrteilig
    "com.de", "co.com", "uk.com", "eu.com", "de.com", "us.com", "gb.net",
    "kiwi.nz", "geek.nz", "school.nz", "police.uk", "nhs.uk", "nhs.net",
    "k12.ca.us", "lib.ca.us", "ac.at", "gv.at", "or.at", "co.at",
    "blogspot.de", "blogspot.com",
    # PRIVATE: Hosting, unter dem Fremde eigene Subdomains bekommen
    "github.io", "githubusercontent.com", "gitlab.io", "bitbucket.io",
    "herokuapp.com", "herokussl.com", "netlify.app", "netlify.com",
    "vercel.app", "now.sh", "pages.dev", "workers.dev", "web.app",
    "firebaseapp.com", "appspot.com", "cloudfunctions.net",
    "azurewebsites.net", "azurestaticapps.net", "cloudapp.net",
    "cloudfront.net", "amazonaws.com", "elasticbeanstalk.com",
    "s3.amazonaws.com", "onrender.com", "fly.dev", "railway.app",
    "glitch.me", "repl.co", "replit.dev", "surge.sh", "wixsite.com",
    "weebly.com", "squarespace.com", "myshopify.com", "wordpress.com",
    "wpcomstaging.com", "jimdofree.com", "jimdosite.com", "webflow.io",
    "strikingly.com", "carrd.co", "tumblr.com", "ngrok.io", "ngrok-free.app",
    "duckdns.org", "dyndns.org", "no-ip.org", "ddns.net", "myfritz.net",
    "goip.de", "dynv6.net", "servebeer.com", "sytes.net",
})

# Postfächer, die jeder bekommt. Als Prüfziel ausgeschlossen: Sonst erfüllt
# max@gmail.com die Regel „Adresse gehört zur Domain“ für gmail.com.
FREEMAIL = frozenset({
    "gmail.com", "googlemail.com", "gmx.de", "gmx.net", "gmx.at", "gmx.ch",
    "gmx.com", "gmx.eu", "web.de", "t-online.de", "magenta.de",
    "outlook.com", "outlook.de", "hotmail.com", "hotmail.de", "live.com",
    "live.de", "msn.com", "yahoo.com", "yahoo.de", "ymail.com",
    "icloud.com", "me.com", "mac.com", "aol.com", "aol.de", "proton.me",
    "protonmail.com", "pm.me", "posteo.de", "posteo.net", "mailbox.org",
    "freenet.de", "arcor.de", "mail.de", "email.de", "online.de",
    "1und1.de", "vodafone.de", "kabelmail.de", "tutanota.com",
    "tutanota.de", "tuta.io", "tuta.com", "zoho.com", "yandex.com",
    "yandex.ru", "mail.ru", "inbox.ru", "gmx.fr", "laposte.net",
    "orange.fr", "libero.it", "seznam.cz", "wp.pl", "o2.pl", "onet.pl",
    "bluewin.ch", "a1.net", "chello.at", "fastmail.com", "hey.com",
})


def _ohne_www(domain: str) -> str:
    domain = (domain or "").strip().lower().rstrip(".")
    return domain[4:] if domain.startswith("www.") else domain


def ist_public_suffix(domain: str) -> bool:
    """Ist die Domain selbst ein öffentliches Suffix (keine eigene Domain)?"""
    domain = _ohne_www(domain)
    if "." not in domain:
        return True
    if domain in PUBLIC_SUFFIXES:
        return True
    treffer = _LAENDER_SLD.match(domain)
    return bool(treffer) and treffer.group(2) not in _OHNE_SLD


def ist_freemail(domain: str) -> bool:
    """Gehört die Domain (oder eine übergeordnete) zu einem Freemail-Dienst?"""
    domain = _ohne_www(domain)
    teile = domain.split(".")
    return any(".".join(teile[i:]) in FREEMAIL for i in range(len(teile) - 1))


def proxy_stufen() -> int:
    """Wie viele vertrauenswürdige Proxys vor der App stehen (Standard 1).

    Annahme für mittwald (Stand 17.10.2026): genau ein Proxy, der die Adresse
    des Clients **anhängt**. Was davor in X-Forwarded-For steht, hat der
    Client selbst geschickt und ist wertlos.
    """
    try:
        return max(0, int(os.getenv("PROXY_STUFEN", "1")))
    except ValueError:
        return 1


def client_ip(weitergeleitet: str, direkt: str, stufen: int | None = None) -> str:
    """Die Adresse des Clients aus Sicht des eigenen Proxys.

    Bei `stufen` vertrauenswürdigen Proxys ist es der `stufen`-te Wert von
    rechts in X-Forwarded-For – der erste Eintrag, den einer unserer Proxys
    geschrieben hat. Ohne Kopfzeile oder ohne Proxy (stufen=0): die
    Gegenstelle der Verbindung. Unbrauchbare Werte fallen auf sie zurück.
    """
    stufen = proxy_stufen() if stufen is None else stufen
    werte = [w.strip() for w in (weitergeleitet or "").split(",") if w.strip()]
    if stufen <= 0 or not werte:
        return direkt
    kandidat = werte[-stufen] if len(werte) >= stufen else werte[0]
    try:
        return str(ipaddress.ip_address(kandidat))
    except ValueError:
        return direkt
