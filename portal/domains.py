"""Domains und ihr Nachweis (AP 5 im Projektplan).

Eine E-Mail an eine Adresse der Domain reicht für einen einzelnen Bericht.
Für ein Dauerrecht – wiederholte Prüfungen, Zugriff auf alle zurückliegenden
Berichte – ist das zu wenig: Postfächer wechseln den Besitzer, Mitarbeiter
gehen, Weiterleitungen bleiben. Deshalb wird der Nachweis technisch geführt,
wie bei der Google Search Console:

* **DNS**: ein TXT-Eintrag unter `_websecureaudit.<domain>`
* **Datei**: eine Datei unter `/.well-known/` auf der Domain

Beides kann nur einlösen, wer die Domain oder den Server verwaltet. Der
Nachweis wird nicht einmalig geglaubt: Vor jeder geplanten Prüfung belegt
ihn `nachweis.erneuern_wenn_alt` neu, sobald er älter als
`NACHWEIS_GUELTIG_TAGE` ist; hinterlegte Zugänge greifen nur mit frischem
Nachweis. Wer eine Domain abgibt, verliert damit auch den Zugriff.
"""
from __future__ import annotations

import logging
import re
import secrets
from datetime import datetime, timezone

from sqlalchemy import func

import datenbank
import meldungen

_LOG = logging.getLogger("portal.domains")

TXT_NAME = "_websecureaudit"
DATEI_ORDNER = "/.well-known/"
VERFAHREN = ("dns", "datei")
MAX_DOMAINS = 25


class DomainFehler(meldungen.MitSchluessel):
    """Vom Nutzer behebbar – die Meldung geht direkt auf die Seite.

    Traegt neben dem deutschen Text einen Schluessel, damit die
    Route sie in der Sprache der Seite ausgeben kann.
    """


def _jetzt() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def namen_pruefen(name: str) -> str:
    """Normalisiert den Domainnamen und weist Unsinn ab."""
    name = (name or "").strip().lower()
    name = re.sub(r"^https?://", "", name).split("/")[0].split(":")[0]
    name = name.removeprefix("www.").strip(".")
    if not name or len(name) > 253:
        raise DomainFehler("Bitte gib eine Domain ein.", "m.domain_fehlt")
    if re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+",
                    name) is None:
        raise DomainFehler("Das sieht nicht nach einer Domain aus. Erwartet wird "
                           "etwas wie beispiel.de – ohne https:// und ohne Pfad.", "m.domain_form")
    # Ziele im privaten Netz gehören nicht in ein Konto und werden auch nicht
    # geprüft; dieselbe Grenze gilt schon beim Scan.
    from webaudit.http import ZielNichtErlaubt, pruefe_ziel
    try:
        pruefe_ziel(f"https://{name}/")
    except ZielNichtErlaubt:
        raise DomainFehler("Diese Domain ist nicht öffentlich erreichbar oder "
                           "zeigt in ein privates Netz.", "m.domain_privat")
    return name


def neuer_nachweiswert() -> str:
    """Das Geheimnis, das im TXT-Eintrag oder in der Datei stehen muss.

    An einer Stelle, weil die Registrierung die erste Domain selbst anlegt
    – ohne den Umweg ueber `hinzufuegen`, das eine eigene Sitzung oeffnet
    und das noch nicht festgeschriebene Konto nicht saehe.
    """
    return f"websecureaudit-nachweis={secrets.token_hex(16)}"


def hinzufuegen(konto_id: int, name: str, verfahren: str = "dns") -> dict:
    if verfahren not in VERFAHREN:
        raise DomainFehler("Unbekanntes Nachweisverfahren.", "m.verfahren_unbekannt")
    name = namen_pruefen(name)
    with datenbank.sitzung() as sitzung:
        vorhanden = (sitzung.query(datenbank.Domain)
                     .filter(datenbank.Domain.konto_id == konto_id,
                             datenbank.Domain.name == name).first())
        if vorhanden is not None:
            raise DomainFehler("Diese Domain ist in deinem Konto schon hinterlegt.", "m.domain_doppelt")
        anzahl = (sitzung.query(datenbank.Domain)
                  .filter(datenbank.Domain.konto_id == konto_id).count())
        if anzahl >= MAX_DOMAINS:
            raise DomainFehler(f"Mehr als {MAX_DOMAINS} Domains sind derzeit "
                               f"nicht möglich. Bitte meld dich bei uns.", "m.domain_zu_viele",
                               anzahl=MAX_DOMAINS)
        domain = datenbank.Domain(
            konto_id=konto_id, name=name, nachweis_verfahren=verfahren,
            # Der Wert ist das Geheimnis des Nachweises; er wird nicht neu
            # erzeugt, damit ein einmal gesetzter Eintrag gültig bleibt.
            nachweis_wert=neuer_nachweiswert())
        sitzung.add(domain)
        sitzung.commit()
        return _als_dict(domain)


def _als_dict(domain) -> dict:
    return {
        "id": domain.id,
        "intervall": domain.intervall,
        "naechste_pruefung": domain.naechste_pruefung,
        "name": domain.name,
        "verfahren": domain.nachweis_verfahren,
        "wert": domain.nachweis_wert,
        "bestaetigt_am": domain.nachweis_bestaetigt_am,
        "nachgewiesen": domain.nachweis_bestaetigt_am is not None,
        "txt_name": f"{TXT_NAME}.{domain.name}",
        "datei_pfad": f"{DATEI_ORDNER}{TXT_NAME}.txt",
    }


def liste(konto_id: int) -> list[dict]:
    with datenbank.sitzung() as sitzung:
        zeilen = (sitzung.query(datenbank.Domain)
                  .filter(datenbank.Domain.konto_id == konto_id)
                  .order_by(datenbank.Domain.name).all())
        return [_als_dict(d) for d in zeilen]


def holen(konto_id: int, domain_id: int) -> dict:
    with datenbank.sitzung() as sitzung:
        domain = (sitzung.query(datenbank.Domain)
                  .filter(datenbank.Domain.id == domain_id,
                          datenbank.Domain.konto_id == konto_id).first())
        if domain is None:
            raise DomainFehler("Diese Domain gehört nicht zu deinem Konto.", "m.domain_fremd")
        return _als_dict(domain)


def entfernen(konto_id: int, domain_id: int) -> None:
    with datenbank.sitzung() as sitzung:
        domain = (sitzung.query(datenbank.Domain)
                  .filter(datenbank.Domain.id == domain_id,
                          datenbank.Domain.konto_id == konto_id).first())
        if domain is None:
            return
        # Die Berichte bleiben, verlieren aber die Zuordnung zum Konto.
        (sitzung.query(datenbank.Lauf)
         .filter(datenbank.Lauf.konto_id == konto_id,
                 datenbank.Lauf.domain_name == domain.name)
         .update({datenbank.Lauf.konto_id: None}))
        sitzung.delete(domain)
        sitzung.commit()


def intervall_setzen(konto_id: int, domain_id: int, intervall: str) -> None:
    """Stellt die Wiederholung ein.

    Ohne Nachweis bleibt sie aus: Eine Domain, die uns nicht gehoert,
    wiederholt zu scannen waere zudringlich.
    """
    with datenbank.sitzung() as sitzung:
        domain = (sitzung.query(datenbank.Domain)
                  .filter(datenbank.Domain.id == domain_id,
                          datenbank.Domain.konto_id == konto_id).first())
        if domain is None:
            raise DomainFehler("Diese Domain gehört nicht zu deinem Konto.", "m.domain_fremd")
        if intervall != "aus" and domain.nachweis_bestaetigt_am is None:
            raise DomainFehler("Erst der Nachweis, dann die Wiederholung.", "m.erst_nachweis")
        domain.intervall = intervall
        # Beim Einschalten sofort faellig, damit der erste Lauf nicht eine
        # Woche auf sich warten laesst.
        domain.naechste_pruefung = None if intervall != "aus" else None
        sitzung.commit()


def _als_dict_erweitert(domain) -> dict:
    daten = _als_dict(domain)
    daten["intervall"] = domain.intervall
    daten["naechste_pruefung"] = domain.naechste_pruefung
    return daten


# --------------------------------------------------------------------------
# Die eigentliche Prüfung
# --------------------------------------------------------------------------

def _txt_eintraege(name: str) -> list[str]:
    import nachweis
    return nachweis.txt_eintraege(name)


def _datei_inhalt(domain: str) -> str:
    import nachweis
    return nachweis.datei_inhalt(domain)


def pruefen(konto_id: int, domain_id: int) -> dict:
    """Prüft den Nachweis und schreibt das Ergebnis fort.

    Gibt das Ergebnis als dict zurück, damit die Seite sagen kann, *was*
    gefunden wurde – „nicht bestätigt" ohne Begründung ist bei DNS die
    schlechteste aller Antworten.
    """
    domain = holen(konto_id, domain_id)
    erwartet = domain["wert"]
    gefunden: list[str] = []

    import nachweis

    treffer, gefunden, wo = nachweis.belegen(
        domain["name"], domain["verfahren"], erwartet,
        txt=_txt_eintraege, datei=_datei_inhalt)

    zugeordnet = 0
    with datenbank.sitzung() as sitzung:
        zeile = sitzung.get(datenbank.Domain, domain_id)
        if treffer:
            zeile.nachweis_bestaetigt_am = _jetzt()
            # Frühere Läufe ohne Konto übernehmen – aber nur die, die an die
            # Adresse dieses Kontos gingen. Bis 2026-10-17 ging jeder Lauf
            # ohne Konto an den nächsten Nachweiser, auch Berichte eines
            # früheren Besitzers (dessen Domain entfernt oder Konto gelöscht
            # wurde, setzt konto_id auf NULL) und Formularberichte an
            # Kolleginnen. Wer einen Bericht nicht bekommen hat, soll ihn
            # über einen Nachweis nicht nachträglich lesen können.
            konto = sitzung.get(datenbank.Konto, konto_id)
            if konto is not None:
                zugeordnet = (sitzung.query(datenbank.Lauf)
                              .filter(datenbank.Lauf.domain_name == zeile.name,
                                      datenbank.Lauf.konto_id.is_(None),
                                      func.lower(func.trim(datenbank.Lauf.empfaenger))
                                      == konto.email.strip().lower())
                              .update({datenbank.Lauf.konto_id: konto_id},
                                      synchronize_session=False))
        sitzung.commit()

    return {"bestaetigt": treffer, "wo": wo, "erwartet": erwartet,
            "gefunden": gefunden, "zugeordnete_laeufe": zugeordnet}
