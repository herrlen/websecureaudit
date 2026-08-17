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
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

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
            empfaenger: str = "") -> str:
    """Legt einen Lauf ab und gibt seine ID zurück."""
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
    index = ordner / "index.jsonl"
    with index.open("a", encoding="utf-8") as datei:
        datei.write(json.dumps(eintrag, ensure_ascii=False) + "\n")
    return lauf_id


def laeufe(domain: str, limit: int = 50) -> list[dict[str, Any]]:
    """Die jüngsten Läufe einer Domain, neueste zuerst."""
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
