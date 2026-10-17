"""Domain-Nachweis belegen: TXT-Eintrag oder Datei unter /.well-known/.

Von Portal (`portal/domains.py`, Knopf „Nachweis prüfen") und Cronjob
(`auftraege.planen`, erneute Prüfung vor wiederkehrenden Läufen) genutzt;
deshalb hier im Wurzelverzeichnis und nicht unter portal/ – der Cronjob
läuft in der App der Verkaufsseite, die portal/ nicht hat.

Ein Nachweis gilt nicht für immer: Wer eine Domain abgibt, soll sie nicht
weiter wiederkehrend prüfen lassen und nicht weiter mit hinterlegtem
Zugang scannen. Nach `NACHWEIS_GUELTIG_TAGE` Tagen (Standard 30) wird er
vor dem nächsten geplanten Lauf neu belegt.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone

_LOG = logging.getLogger("portal.nachweis")

TXT_NAME = "_websecureaudit"
DATEI_ORDNER = "/.well-known/"


def gueltig_tage() -> int:
    try:
        return max(1, int(os.getenv("NACHWEIS_GUELTIG_TAGE", "30")))
    except ValueError:
        return 30


def _jetzt() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def frisch_seit() -> datetime:
    """Ab diesem Zeitpunkt gilt ein bestätigter Nachweis noch als frisch."""
    return _jetzt() - timedelta(days=gueltig_tage())


def txt_eintraege(name: str) -> list[str]:
    import dns.resolver

    try:
        antwort = dns.resolver.resolve(name, "TXT", lifetime=8.0)
    except Exception as fehler:  # noqa: BLE001 - jede DNS-Störung heißt „nicht da“
        _LOG.info("TXT-Abfrage für %s ohne Ergebnis: %s", name,
                  fehler.__class__.__name__)
        return []
    werte = []
    for eintrag in antwort:
        # Ein TXT-Eintrag kann in mehrere Zeichenketten zerfallen; DNS liefert
        # sie getrennt, gemeint ist die Verkettung.
        werte.append("".join(teil.decode("utf-8", "replace")
                             for teil in eintrag.strings))
    return werte


def datei_inhalt(domain: str) -> str:
    """Liest die Nachweisdatei – über den Client des Prüfwerkzeugs.

    Damit gilt dieselbe SSRF-Sperre wie beim Scan: einmal auflösen, jede
    Adresse prüfen, an die geprüfte IP verbinden, keine Weiterleitung.
    """
    from webaudit.config import Config
    from webaudit.http import Client

    url = f"https://{domain}{DATEI_ORDNER}{TXT_NAME}.txt"
    config = Config(timeout=10, delay=0, nur_oeffentliche_ziele=True,
                    user_agent="WebSecureAudit/1.0 (Domain-Nachweis)")
    seite = Client(config, mit_zugang=False).get(
        url, use_cache=False, allow_redirects=False, stream_limit=512)
    if seite.status != 200:
        return ""
    return seite.html[:512]


def belegen(name: str, verfahren: str, erwartet: str,
            txt=None, datei=None) -> tuple[bool, list[str], str]:
    """(Treffer, Gefundenes, Ort) für eine Domain."""
    txt = txt or txt_eintraege
    datei = datei or datei_inhalt
    if verfahren == "dns":
        ort = f"{TXT_NAME}.{name}"
        gefunden = txt(ort)
        return erwartet in gefunden, gefunden, f"TXT-Eintrag {ort}"
    inhalt = (datei(name) or "").strip()
    return (bool(erwartet) and inhalt == erwartet, [inhalt] if inhalt else [],
            f"https://{name}{DATEI_ORDNER}{TXT_NAME}.txt")


def erneuern_wenn_alt(domain, txt=None, datei=None) -> bool:
    """Belegt einen alten Nachweis neu. False heißt: nicht mehr nachgewiesen.

    `domain` ist eine Zeile `datenbank.Domain` in einer offenen Sitzung; der
    Aufrufer schreibt fest. Schlägt der Beleg fehl, verliert die Domain den
    Nachweis, und die Wiederholung wird pausiert (`intervall = "aus"`).
    Hinterlegte Zugänge greifen ohne Nachweis ohnehin nicht mehr.
    """
    if domain.nachweis_bestaetigt_am is None:
        return False
    if domain.nachweis_bestaetigt_am >= frisch_seit():
        return True
    treffer, _, _ = belegen(domain.name, domain.nachweis_verfahren,
                            domain.nachweis_wert or "", txt, datei)
    if treffer:
        domain.nachweis_bestaetigt_am = _jetzt()
        return True
    _LOG.warning("Nachweis fuer Domain %s nicht mehr belegbar – Wiederholung "
                 "pausiert", domain.id)
    domain.nachweis_bestaetigt_am = None
    domain.intervall = "aus"
    domain.naechste_pruefung = None
    return False
