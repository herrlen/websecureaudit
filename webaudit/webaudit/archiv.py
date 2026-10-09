"""Ergebnisse ablegen und wieder laden.

Abgelegt wird das Ergebnis, nicht der fertige Bericht: Aus einem Archiv
entstehen HTML, PDF und E-Mail jederzeit neu. Änderungen an Vorlage, Text
oder Bewertung gelten damit rückwirkend für jeden gespeicherten Lauf – ein
abgelegtes PDF friert dagegen das Layout des Tages ein.

Zwei Dinge werden bewusst mitgespeichert statt neu berechnet:

* der **Freigabe-Entscheid**, weil er vom Scope zum Zeitpunkt des Laufs
  abhängt und nicht aus den Befunden allein folgt;
* die **Stundensätze**, weil sonst die Kostenindikation alter Berichte
  springt, sobald die Sätze angepasst werden.

Alles andere – Note, Gruppenwerte, Phasenplan – wird beim Laden neu
gerechnet und folgt damit dem aktuellen Stand des Werkzeugs.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from . import __version__
from .config import RateCard
from .golive import Gate
from .models import ScanResult

FORMAT = 1


def als_dict(result: ScanResult, rates: RateCard) -> dict[str, Any]:
    return {
        "format": FORMAT,
        "webaudit_version": __version__,
        "result": result.to_dict(),
        "gate": result.gate.to_dict() if result.gate is not None else None,
        "rates": asdict(rates),
    }


def speichern(result: ScanResult, rates: RateCard, ziel: str | Path) -> Path:
    ziel = Path(ziel)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    # Erst daneben schreiben, dann umbenennen: ein abgebrochener Schreibvorgang
    # hinterlässt sonst eine halbe Datei, die beim Laden Fehler wirft.
    temp = ziel.with_suffix(ziel.suffix + ".teil")
    temp.write_text(json.dumps(als_dict(result, rates), ensure_ascii=False,
                               indent=2), encoding="utf-8")
    temp.replace(ziel)
    return ziel


def aus_dict(daten: dict[str, Any]) -> tuple[ScanResult, RateCard]:
    if daten.get("format") != FORMAT:
        raise ValueError(f"Unbekanntes Archivformat: {daten.get('format')!r}")
    result = ScanResult.from_dict(daten["result"])
    if daten.get("gate"):
        result.gate = Gate.from_dict(daten["gate"], result)
    felder = set(RateCard.__dataclass_fields__)
    gespeichert = daten.get("rates") or {}
    rates = RateCard(**{k: v for k, v in gespeichert.items() if k in felder})
    if gespeichert and "stundensatz" not in gespeichert:
        # Archiv vor 1.20: mit den damaligen Rollen-Sätzen weiterrechnen
        rates.rollen_saetze = True
    return result, rates


def laden(quelle: str | Path) -> tuple[ScanResult, RateCard]:
    return aus_dict(json.loads(Path(quelle).read_text(encoding="utf-8")))
