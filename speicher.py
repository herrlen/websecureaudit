"""Ablage der Prüfläufe.

Erste Stufe des Kundenportals (AP 1 im Projektplan): Jeder Lauf wird als
Ergebnis-JSON abgelegt, dazu ein schlanker Index je Domain. Absichtlich noch
ohne Datenbank – die kommt in AP 2 und ersetzt nur den Index, nicht die
Ergebnisdateien. Ein Ergebnis ist 100–400 KB gross und wird immer ganz
gelesen, nie gefiltert; als Zeile in einer Tabelle waere es fehl am Platz.

Die Ergebnisse liegen ausserhalb des ausgelieferten Verzeichnisses und werden
von keiner Route bedient. Sie werden erst im Portal zugreifbar, dann mit
Anmeldung und Domain-Nachweis.
"""
from __future__ import annotations

import json
import os
import re
import logging
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

_LOG = logging.getLogger("websecureaudit.speicher")

DATEN_VERZEICHNIS = Path(os.getenv(
    "DATEN_DIR", Path(__file__).resolve().parent / "daten"))


def _domain_ordner(domain: str) -> Path:
    # Der Domainname kommt aus dem Formular und ist auf [a-z0-9.-] geprueft;
    # die zweite Pruefung hier haelt den Pfad auch dann sauber, wenn die
    # Funktion spaeter von anderer Stelle gerufen wird.
    sicher = re.sub(r"[^a-z0-9.-]", "_", (domain or "").lower()).strip(".") or "unbekannt"
    return DATEN_VERZEICHNIS / "scans" / sicher


def neue_lauf_id() -> str:
    """Zeitanteil für die Sortierung, Zufallsanteil gegen Erratbarkeit."""
    stempel = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{stempel}-{secrets.token_hex(6)}"


def ablegen(result, rates, domain: str, summary: dict,
            empfaenger: str = "", konto_id: int | None = None) -> str:
    """Legt einen Lauf ab und gibt seine ID zurück.

    `konto_id`: das Konto, das den Lauf angestossen hat (Portal oder
    wiederkehrende Pruefung). Ohne Angabe - Formular der Startseite - siehe
    `_besitzer`.
    """
    from webaudit import archiv

    lauf_id = neue_lauf_id()
    ordner = _domain_ordner(domain)
    archiv.speichern(result, rates, ordner / f"{lauf_id}.json")

    eintrag = {
        "id": lauf_id,
        "domain": domain,
        "zeitpunkt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "note": summary.get("grade"),
        "punkte": summary.get("overall"),
        "befunde": summary.get("issue_count"),
        "zaehlung": summary.get("counts", {}),
        # Für die spätere Zuordnung zu einem Konto. Mehr wird nicht abgelegt.
        "empfaenger": empfaenger,
    }
    _in_index(eintrag, ordner, result, konto_id)
    return lauf_id


def _besitzer(sitzung, domain: str, konto_id: int | None,
              empfaenger: str) -> int | None:
    """Welchem Konto der Lauf gehoert - oder None.

    Mehrere Konten koennen dieselbe Domain nachgewiesen haben. Frueher hing
    jeder Lauf am Konto mit dem aeltesten Nachweis; startete ein zweites
    Konto die Pruefung, landete der Bericht beim ersten und war fuer das
    startende unsichtbar.

    - Angestossen von einem Konto (Portal, wiederkehrende Pruefung): genau
      dieses Konto, sofern es die Domain weiterhin nachgewiesen hat.
    - Ohne Konto (Formular der Startseite): das Konto, dessen Adresse der
      Empfaenger ist und das die Domain nachgewiesen hat. Sonst niemand -
      eine fremde Anfrage gehoert nicht in irgendein Konto. Solche Laeufe
      ordnet der naechste bestaetigte Nachweis zu (portal/domains.py).
    """
    import datenbank

    if konto_id is None and empfaenger:
        konto = (sitzung.query(datenbank.Konto)
                 .filter(datenbank.Konto.email == empfaenger.strip().lower())
                 .first())
        konto_id = konto.id if konto else None
    if konto_id is None:
        return None
    nachgewiesen = (sitzung.query(datenbank.Domain)
                    .filter(datenbank.Domain.konto_id == konto_id,
                            datenbank.Domain.name == domain,
                            datenbank.Domain.nachweis_bestaetigt_am.isnot(None))
                    .first())
    return konto_id if nachgewiesen else None


def _in_index(eintrag: dict[str, Any], ordner: Path, result,
              konto_id: int | None = None) -> None:
    """Verlaufseintrag in die Datenbank – ohne Datenbank in die Datei.

    Die Dateifassung bleibt: Sie traegt lokale Starts und Tests, und sie ist
    der Rueckfallweg, wenn die Datenbank gerade nicht erreichbar ist. Ein
    Lauf darf nicht verloren gehen, nur weil der Index klemmt.
    """
    import datenbank

    if datenbank.ist_konfiguriert():
        try:
            zaehlung = eintrag.get("zaehlung") or {}
            with datenbank.sitzung() as sitzung:
                # Mit bestaetigtem Nachweis haengt der Lauf gleich am Konto -
                # sonst muesste der Nutzer nach jedem Lauf erneut den
                # Nachweis pruefen lassen.
                sitzung.add(datenbank.Lauf(
                    lauf_id=eintrag["id"],
                    domain_name=eintrag["domain"],
                    konto_id=_besitzer(sitzung, eintrag["domain"], konto_id,
                                       eintrag.get("empfaenger") or ""),
                    empfaenger=eintrag.get("empfaenger") or None,
                    punkte=eintrag.get("punkte"),
                    note=eintrag.get("note"),
                    urteil=(result.gate.verdict if getattr(result, "gate", None)
                            else None),
                    befunde=eintrag.get("befunde"),
                    blocker=zaehlung.get("blocker", 0),
                    hoch=zaehlung.get("high", 0),
                    mittel=zaehlung.get("medium", 0),
                    niedrig=zaehlung.get("low", 0),
                    ergebnis_pfad=str(
                        (ordner / f"{eintrag['id']}.json").relative_to(
                            DATEN_VERZEICHNIS)),
                ))
                sitzung.commit()
            return
        except Exception:  # noqa: BLE001 - Datei bleibt der Rueckfallweg
            _LOG.exception("Verlaufseintrag %s ging nicht in die Datenbank",
                           eintrag["id"])

    index = ordner / "index.jsonl"
    with index.open("a", encoding="utf-8") as datei:
        datei.write(json.dumps(eintrag, ensure_ascii=False) + "\n")


def laeufe(domain: str, limit: int = 50) -> list[dict[str, Any]]:
    """Die jüngsten Läufe einer Domain, neueste zuerst."""
    import datenbank

    if datenbank.ist_konfiguriert():
        try:
            with datenbank.sitzung() as sitzung:
                zeilen = (sitzung.query(datenbank.Lauf)
                          .filter(datenbank.Lauf.domain_name == domain)
                          .order_by(datenbank.Lauf.zeitpunkt.desc())
                          .limit(limit).all())
            return [{"id": z.lauf_id, "domain": z.domain_name,
                     "zeitpunkt": z.zeitpunkt.isoformat(timespec="seconds"),
                     "note": z.note, "punkte": z.punkte, "urteil": z.urteil,
                     "befunde": z.befunde,
                     "zaehlung": {"blocker": z.blocker, "high": z.hoch,
                                  "medium": z.mittel, "low": z.niedrig}}
                    for z in zeilen]
        except Exception:  # noqa: BLE001
            _LOG.exception("Verlauf fuer %s kam nicht aus der Datenbank", domain)

    index = _domain_ordner(domain) / "index.jsonl"
    if not index.exists():
        return []
    zeilen = index.read_text(encoding="utf-8").splitlines()
    eintraege = []
    for zeile in zeilen:
        try:
            eintraege.append(json.loads(zeile))
        except json.JSONDecodeError:
            continue        # eine kaputte Zeile darf den Verlauf nicht kippen
    return list(reversed(eintraege))[:limit]


def laden(domain: str, lauf_id: str):
    """Lädt einen abgelegten Lauf als (ScanResult, RateCard)."""
    from webaudit import archiv

    if not re.fullmatch(r"[0-9A-Za-z:.-]+", lauf_id or ""):
        raise ValueError("Ungültige Lauf-ID")
    pfad = _domain_ordner(domain) / f"{lauf_id}.json"
    if not pfad.is_file():
        raise FileNotFoundError(f"Kein Lauf {lauf_id} für {domain}")
    return archiv.laden(pfad)


def uebernehmen_aus_datei(domain: str) -> int:
    """Traegt Laeufe aus der Dateifassung in die Datenbank nach.

    Fuer den Umstieg und fuer den Fall, dass die Datenbank zeitweise nicht
    erreichbar war und Eintraege in der Datei gelandet sind.
    """
    import datenbank

    if not datenbank.ist_konfiguriert():
        return 0
    ordner = _domain_ordner(domain)
    index = ordner / "index.jsonl"
    if not index.exists():
        return 0

    uebernommen = 0
    with datenbank.sitzung() as sitzung:
        for zeile in index.read_text(encoding="utf-8").splitlines():
            try:
                eintrag = json.loads(zeile)
            except json.JSONDecodeError:
                continue
            vorhanden = (sitzung.query(datenbank.Lauf)
                         .filter(datenbank.Lauf.lauf_id == eintrag["id"]).first())
            if vorhanden is not None:
                continue
            zaehlung = eintrag.get("zaehlung") or {}
            sitzung.add(datenbank.Lauf(
                lauf_id=eintrag["id"], domain_name=eintrag["domain"],
                empfaenger=eintrag.get("empfaenger") or None,
                zeitpunkt=datetime.fromisoformat(eintrag["zeitpunkt"]).replace(tzinfo=None),
                punkte=eintrag.get("punkte"), note=eintrag.get("note"),
                befunde=eintrag.get("befunde"),
                blocker=zaehlung.get("blocker", 0), hoch=zaehlung.get("high", 0),
                mittel=zaehlung.get("medium", 0), niedrig=zaehlung.get("low", 0),
                ergebnis_pfad=str((ordner / f"{eintrag['id']}.json")
                                  .relative_to(DATEN_VERZEICHNIS)),
            ))
            uebernommen += 1
        sitzung.commit()
    if uebernommen:
        index.rename(index.with_suffix(".jsonl.uebernommen"))
    return uebernommen


def bereinigen(trocken: bool = False) -> list[str]:
    """Loescht Laeufe, deren Aufbewahrungsfrist abgelaufen ist.

    Aufbewahrung: siehe datenbank.AUFBEWAHRUNG_MONATE. Erst die Datei, dann
    die Zeile – bleibt eine Datei liegen, faellt das beim naechsten Lauf auf;
    eine Zeile ohne Datei waere dagegen ein toter Verweis.
    """
    import datenbank

    if not datenbank.ist_konfiguriert():
        return []
    grenze = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(
        days=datenbank.AUFBEWAHRUNG_MONATE * 30)
    geloescht = []
    with datenbank.sitzung() as sitzung:
        alt = (sitzung.query(datenbank.Lauf)
               .filter(datenbank.Lauf.zeitpunkt < grenze).all())
        for lauf in alt:
            if trocken:
                geloescht.append(lauf.lauf_id)
                continue
            datei = DATEN_VERZEICHNIS / lauf.ergebnis_pfad
            datei.unlink(missing_ok=True)
            sitzung.delete(lauf)
            geloescht.append(lauf.lauf_id)
        if not trocken:
            sitzung.commit()
    return geloescht
