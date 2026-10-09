"""Wie viele Belegzeilen ein Bericht je Befund zeigt.

Die Prüfungen liefern immer die vollständige Liste. Gekürzt wird nur hier,
und nie stillschweigend: Bis 1.19 zeigte das PDF drei Zeilen je Befund –
„4 veraltete Plugins“ mit drei Namen, ein Zitierbarkeitsbefund nur mit
„Erfüllt“-Zeilen.

Regeln:
- Sicherheit, Zugriff, Aktualität, Backend und KI-Sicherheit: nie kürzen.
  Wer ein Update einspielen soll, braucht jede Zeile.
- Sonst höchstens BEISPIELE Zeilen, dann „und X weitere“; die
  vollständige Liste steht im Anhang.
"""
from __future__ import annotations

from ..models import Category, Finding

BEISPIELE = 5

NIE_KUERZEN = {Category.SECURITY, Category.AUTH, Category.CURRENCY,
               Category.BACKEND, Category.AI_SECURITY}


def wird_gekuerzt(finding: Finding, n: int = BEISPIELE) -> bool:
    return finding.category not in NIE_KUERZEN and len(finding.evidence) > n


def sichtbar(finding: Finding, n: int = BEISPIELE) -> list[str]:
    """Die Zeilen für den Befundteil, gegebenenfalls mit Hinweis am Ende."""
    if not wird_gekuerzt(finding, n):
        return list(finding.evidence)
    rest = len(finding.evidence) - n
    return list(finding.evidence[:n]) + [
        f"und {rest} weitere – vollständige Liste im Anhang"]


def anhang(findings: list[Finding], n: int = BEISPIELE) -> list[Finding]:
    """Befunde, deren vollständige Belegliste in den Anhang gehört."""
    return [f for f in findings if f.is_issue and wird_gekuerzt(f, n)]
