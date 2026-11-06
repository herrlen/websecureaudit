"""Mailversand für beide Anwendungen.

Zugangsdaten kommen aus der Umgebung. Kopfzeilen werden von
Steuerzeichen befreit, bevor sie gesetzt werden: Ein Zeilenumbruch aus
einem Formularfeld wuerde sonst eine eigene Kopfzeile erzeugen.
"""
from __future__ import annotations

import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid


def konfiguriert() -> bool:
    host = os.getenv("MAIL_HOST")
    user = os.getenv("MAIL_USER")
    passwort = os.getenv("MAIL_PASSWORD")
    return bool(host) and not (user and not passwort)


def _kopfzeile(wert: str) -> str:
    return re.sub(r"[\r\n\t]+", " ", wert or "").strip()


def absender() -> str:
    return os.getenv("MAIL_FROM", os.getenv("MAIL_USER") or "noreply@websecureaudit.de")


def kopf_setzen(nachricht: EmailMessage, betreff: str, empfaenger: str,
                antwort_an: str = "", abmelden: str = "") -> None:
    """Kopfzeilen, an denen Spamfilter Vertrauen festmachen.

    - From mit Anzeigename (MAIL_SENDER_NAME) statt nackter Adresse
    - Message-ID und Date selbst gesetzt, mit der eigenen Domain – sonst
      ergänzt sie der Server, oft mit seinem eigenen Hostnamen
    - List-Unsubscribe nur bei wiederkehrenden Mails (`abmelden`), nicht bei
      einem angeforderten Einzelbericht
    """
    adresse = absender()
    name = os.getenv("MAIL_SENDER_NAME", "websecureaudit")
    nachricht["Subject"] = _kopfzeile(betreff)
    nachricht["From"] = formataddr((_kopfzeile(name), adresse))
    nachricht["To"] = _kopfzeile(empfaenger)
    if antwort_an:
        nachricht["Reply-To"] = _kopfzeile(antwort_an)
    nachricht["Date"] = formatdate(localtime=True)
    nachricht["Message-ID"] = make_msgid(domain=adresse.rsplit("@", 1)[-1])
    if abmelden:
        nachricht["List-Unsubscribe"] = (
            f"<{_kopfzeile(abmelden)}>, "
            f"<mailto:{adresse}?subject=Abmelden%20wiederkehrende%20Pr%C3%BCfung>")


def _lokal(host: str) -> bool:
    """Ein Mailserver auf demselben Rechner (Mailpit, Testserver)."""
    return (host or "").strip().lower() in ("localhost", "127.0.0.1", "::1")


def versenden(nachricht: EmailMessage) -> None:
    """Über den konfigurierten SMTP-Server – Envelope-From ist MAIL_FROM.

    Damit steht im Return-Path die eigene Domain, für die SPF und DKIM
    gelten, und nicht der Login-Name des Postfachs.

    TLS immer mit Zertifikatsprüfung: `starttls()` ohne Kontext nimmt in
    Python einen Kontext *ohne* Prüfung – dann reicht ein Angreifer im Netz,
    um das Postfachpasswort mitzulesen (Krypto-Audit 2026-11, F-01).
    Port 465 (oder `MAIL_USE_SSL=true`) spricht TLS von Anfang an. Ohne TLS
    gehen Zugangsdaten nur an einen Server auf demselben Rechner.
    """
    host = os.getenv("MAIL_HOST")
    user = os.getenv("MAIL_USER")
    passwort = os.getenv("MAIL_PASSWORD")
    port = int(os.getenv("MAIL_PORT", "587"))
    kontext = ssl.create_default_context()
    direkt_tls = (os.getenv("MAIL_USE_SSL", "").lower() == "true") or port == 465
    starttls = os.getenv("MAIL_USE_TLS", "true").lower() == "true"
    if direkt_tls:
        verbindung = smtplib.SMTP_SSL(host, port, timeout=60, context=kontext)
    else:
        verbindung = smtplib.SMTP(host, port, timeout=60)
    with verbindung as server:
        if starttls and not direkt_tls:
            server.starttls(context=kontext)
        if user and passwort:
            if not (direkt_tls or starttls) and not _lokal(host or ""):
                raise RuntimeError(
                    "SMTP-Zugangsdaten gehen nicht unverschlüsselt hinaus: "
                    "MAIL_USE_TLS=true oder Port 465 setzen.")
            server.login(user, passwort)
        server.send_message(nachricht, from_addr=absender())


def senden(empfaenger: str, betreff: str, text: str, html: str = "",
           antwort_an: str = "") -> None:
    """Verschickt eine Mail; wirft bei Fehlern, damit der Aufrufer sie sieht."""
    nachricht = EmailMessage()
    kopf_setzen(nachricht, betreff, empfaenger, antwort_an)
    nachricht.set_content(text)
    if html:
        nachricht.add_alternative(html, subtype="html")
    versenden(nachricht)
