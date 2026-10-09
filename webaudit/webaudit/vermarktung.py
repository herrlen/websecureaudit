"""Angebot im Bericht: CTA nach dem Kostenrahmen und am Ende, Fußzeile.

Texte und Links kommen aus der Konfiguration, nicht aus dem Code:
WEBAUDIT_VERMARKTUNG zeigt auf eine JSON-Datei; einzelne Werte lassen sich
auch per Umgebung setzen (WEBAUDIT_CTA_KONTAKT, WEBAUDIT_CTA_TERMIN,
WEBAUDIT_MARKE, WEBAUDIT_MARKE_URL). Ohne Konfiguration erscheint ein
neutraler Block mit Kontaktweg – Festpreis-Pakete nur, wenn welche
hinterlegt sind. Preise erfindet das Werkzeug nicht.

Beispiel für die JSON-Datei:

    {
      "aktiv": true,
      "titel": "Umsetzung durch uns",
      "text": "Wir setzen die Maßnahmen dieses Berichts um …",
      "pakete": [
        {"name": "Basis", "preis": "690 €", "inhalt": "Header, Updates, DMARC"},
        {"name": "Komplett", "preis": "1.490 €", "inhalt": "alle Befunde der Phase 1–2"}
      ],
      "kontakt_url": "mailto:info@websecureaudit.de",
      "kontakt_text": "Angebot anfragen",
      "termin_url": "https://cal.example/websecureaudit",
      "termin_text": "Termin vereinbaren",
      "retest": "Nach der Umsetzung prüfen wir kostenlos erneut.",
      "marke": "websecureaudit",
      "marke_url": "https://websecureaudit.de"
    }
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

_LOG = logging.getLogger("webaudit.vermarktung")


@dataclass
class Paket:
    name: str
    preis: str = ""
    inhalt: str = ""


@dataclass
class Vermarktung:
    aktiv: bool = True
    titel: str = "Umsetzung aus einer Hand"
    text: str = ("Die Maßnahmen dieses Berichts setzen wir auf Wunsch für dich "
                 "um – zum Festpreis nach Rücksprache, priorisiert nach dem "
                 "Phasenplan.")
    pakete: list[Paket] = field(default_factory=list)
    kontakt_url: str = "mailto:info@websecureaudit.de"
    kontakt_text: str = "Angebot anfragen"
    termin_url: str = ""
    termin_text: str = "Termin vereinbaren"
    retest: str = ("Nach der Umsetzung kannst du die Seite erneut prüfen lassen "
                   "– der Vergleich zeigt, was sich verbessert hat.")
    marke: str = "websecureaudit"
    marke_url: str = "https://websecureaudit.de"

    @property
    def marke_kurz(self) -> str:
        return self.marke_url.split("//")[-1].rstrip("/")


def laden() -> Vermarktung:
    v = Vermarktung()
    pfad = os.getenv("WEBAUDIT_VERMARKTUNG")
    if pfad:
        try:
            daten = json.loads(Path(pfad).read_text(encoding="utf-8"))
            for schluessel, wert in daten.items():
                if schluessel == "pakete":
                    v.pakete = [Paket(**{k: str(p.get(k, "")) for k in
                                         ("name", "preis", "inhalt")})
                                for p in wert or [] if p.get("name")]
                elif hasattr(v, schluessel):
                    setattr(v, schluessel, wert)
        except (OSError, ValueError, TypeError):
            _LOG.exception("Vermarktungs-Konfiguration %s nicht lesbar", pfad)
    for umgebung, attr in (("WEBAUDIT_CTA_KONTAKT", "kontakt_url"),
                           ("WEBAUDIT_CTA_TERMIN", "termin_url"),
                           ("WEBAUDIT_MARKE", "marke"),
                           ("WEBAUDIT_MARKE_URL", "marke_url")):
        if os.getenv(umgebung):
            setattr(v, attr, os.environ[umgebung])
    return v
