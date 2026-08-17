"""Konfiguration aus einer .env-Datei lesen.

Von beiden Anwendungen genutzt. Echte Umgebungsvariablen gewinnen immer,
die Datei ist nur der Rückfallweg – so kann ein Deployment einen Wert
überschreiben, ohne die Datei anzufassen.
"""
from __future__ import annotations

import os
from pathlib import Path


def laden(pfad: str | Path | None = None) -> None:
    ziel = Path(pfad) if pfad else Path(__file__).resolve().parent / ".env"
    try:
        zeilen = ziel.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for zeile in zeilen:
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#") or "=" not in zeile:
            continue
        schluessel, _, wert = zeile.partition("=")
        schluessel = schluessel.strip()
        wert = wert.strip().strip('"').strip("'")
        if schluessel and schluessel not in os.environ:
            os.environ[schluessel] = wert
