"""Wie ein Befund im Bericht etikettiert wird – gemeinsam für HTML und PDF.

Befunde tragen ihren Schweregrad. Klärungen, bedingte Punkte und die
Checkliste tragen stattdessen ihre Klasse: Sie haben keinen Schweregrad im
Sinne eines belegten Mangels und stehen nicht in Note und Kosten.
"""
from __future__ import annotations

from ..models import Finding, Severity

ETIKETT = {
    "klaerung": ("conditional", "Klärung nötig"),
    "bedingt": ("bedingt", "Bedingt"),
    "manual_check": ("checkliste", "Checkliste"),
}

STIL = {  # Hintergrund, Schrift – für das PDF
    "bedingt": ("#eef1f6", "#3b4a63"),
    "checkliste": ("#f2f1ed", "#52514e"),
}


def etikett(f: Finding) -> tuple[str, str]:
    if f.klasse in ETIKETT:
        return ETIKETT[f.klasse]
    return f.severity.key, f.severity.label_de


def aufwand_text(f: Finding) -> str:
    if f.klasse == "befund":
        return f"Aufwand {f.effort_hours[0]}–{f.effort_hours[1]} h"
    if f.klasse == "bedingt":
        return "Nicht im Kostenrahmen – abhängig von der Klärung"
    return "Nicht im Kostenrahmen"


def checkliste(findings: list[Finding]) -> list[Finding]:
    """Die Checkliste: offene Punkte zuerst, Erledigtes und Nicht-Nötiges danach."""
    posten = [f for f in findings if f.klasse == "manual_check"]
    return sorted(posten, key=lambda f: (f.severity in (Severity.OK, Severity.INFO),
                                         -f.severity.weight, f.id))
