"""Mailversand für beide Anwendungen.

Zugangsdaten kommen aus der Umgebung. Kopfzeilen werden von
Steuerzeichen befreit, bevor sie gesetzt werden: Ein Zeilenumbruch aus
einem Formularfeld wuerde sonst eine eigene Kopfzeile erzeugen.
"""
from __future__ import annotations

import os
import re
import smtplib
from email.message import EmailMessage


def konfiguriert() -> bool:
    host = os.getenv("MAIL_HOST")
    user = os.getenv("MAIL_USER")
    passwort = os.getenv("MAIL_PASSWORD")
    return bool(host) and not (user and not passwort)


def _kopfzeile(wert: str) -> str:
    return re.sub(r"[\r\n\t]+", " ", wert or "").strip()


def senden(empfaenger: str, betreff: str, text: str, html: str = "",
           antwort_an: str = "") -> None:
    """Verschickt eine Mail; wirft bei Fehlern, damit der Aufrufer sie sieht."""
    host = os.getenv("MAIL_HOST")
    user = os.getenv("MAIL_USER")
    passwort = os.getenv("MAIL_PASSWORD")
    port = int(os.getenv("MAIL_PORT", "587"))
    absender = os.getenv("MAIL_FROM", user or "noreply@websecureaudit.de")

    nachricht = EmailMessage()
    nachricht["Subject"] = _kopfzeile(betreff)
    nachricht["From"] = _kopfzeile(absender)
    nachricht["To"] = _kopfzeile(empfaenger)
    if antwort_an:
        nachricht["Reply-To"] = _kopfzeile(antwort_an)
    nachricht.set_content(text)
    if html:
        nachricht.add_alternative(html, subtype="html")

    with smtplib.SMTP(host, port, timeout=30) as server:
        if os.getenv("MAIL_USE_TLS", "true").lower() == "true":
            server.starttls()
        if user and passwort:
            server.login(user, passwort)
        server.send_message(nachricht)
