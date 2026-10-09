"""Was sich von außen nicht prüfen lässt, ist Checkliste – kein Befund.

Ob ein Verarbeitungsverzeichnis existiert, ob Sessions nach dem Login
rotieren, ob hinter dem ersten Faktor ein zweiter abgefragt wird: Ein
Crawler sieht es nicht. Bis 1.19 standen solche Punkte mit Schweregrad
HOCH, 4–24 Stunden Aufwand und Punktabzug im Bericht. Jetzt stehen sie in
„Checkliste & Nachweise“: ohne Schweregrad, ohne Note, ohne
Umsetzungskosten (Dokumente kommen optional ins Dokumentationspaket).
"""
from __future__ import annotations

from .models import Finding

# Genaue IDs und Präfixe
MANUELL = (
    "evid.",                    # alle Nachweise
    "auth.session.rotation",    # Session-Rotation und Logout
    "auth.admin.no_mfa",        # MFA kann hinter dem ersten Faktor liegen
)


def einordnen(findings: list[Finding]) -> None:
    for f in findings:
        if f.klasse != "befund":
            continue
        if any(f.id == m or (m.endswith(".") and f.id.startswith(m))
               for m in MANUELL):
            f.klasse = "manual_check"
