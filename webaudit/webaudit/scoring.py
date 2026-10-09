"""Bewertung: Scores je Kategorie und Gesamtnote."""
from __future__ import annotations

from .models import Category, Finding, ScanResult, Severity

# Punktabzug je Fund
DEDUCTION = {
    Severity.BLOCKER: 45,
    Severity.CRITICAL: 35,
    Severity.HIGH: 18,
    Severity.MEDIUM: 8,
    Severity.LOW: 3,
    Severity.CONDITIONAL: 4,
    Severity.INFO: 0,
    Severity.OK: 0,
}

# Gewichtung der Kategorien für die Gesamtnote
WEIGHTS = {
    Category.SECURITY: 0.16,
    Category.AUTH: 0.08,
    Category.CURRENCY: 0.10,
    Category.CONSENT: 0.10,
    Category.PRIVACY: 0.09,
    Category.LEGAL: 0.07,
    Category.AI_GOVERNANCE: 0.05,
    Category.AI_SECURITY: 0.05,
    Category.EVIDENCE: 0.05,
    Category.NIS2: 0.03,
    Category.DSA: 0.02,
    Category.SEO: 0.07,
    Category.GEO_AI: 0.05,
    Category.GEO_LOCAL: 0.02,
    Category.PERFORMANCE: 0.03,
    # Etwas hoeher als Performance: Der weit ueberwiegende Teil der Zugriffe
    # kommt vom Telefon, und eine Seite, die dort nicht bedienbar ist, nuetzt
    # auch mit guten Ladezeiten nichts.
    Category.MOBILE: 0.04,
    Category.ACCESSIBILITY: 0.03,
    Category.BACKEND: 0.03,
}
DEFAULT_WEIGHT = 0.03

# Gruppen für die Report-Darstellung
GROUP_LABELS = {
    "security": "Sicherheit",
    "legal": "Recht & Datenschutz",
    "ai": "KI-Governance",
    "geo": "KI-Sichtbarkeit (GEO)",
    "currency": "Aktualität",
    "visibility": "Sichtbarkeit & Qualität",
    "evidence": "Nachweise",
}

GRADES = [
    (90, "A", "Sehr gut", "#16a34a"),
    (80, "B", "Gut", "#65a30d"),
    (65, "C", "Befriedigend", "#ca8a04"),
    (50, "D", "Ausreichend", "#ea580c"),
    (0, "E", "Kritisch", "#dc2626"),
]


def category_score(findings: list[Finding], category: Category) -> int:
    # Nur belegte Mängel: Klärungen, bedingte Punkte und die Checkliste
    # bewerten Nichtwissen, nicht die Website.
    relevant = [f for f in findings if f.category is category
                and f.klasse == "befund"]
    if not relevant:
        return 100
    score = 100 - sum(DEDUCTION[f.severity] for f in relevant)
    return max(0, min(100, score))


def grade(score: float) -> tuple[str, str, str]:
    for threshold, letter, label, color in GRADES:
        if score >= threshold:
            return letter, label, color
    return "E", "Kritisch", "#dc2626"


def summarize(result: ScanResult) -> dict:
    scores = {c: category_score(result.findings, c) for c in Category}
    # Nachweise bleiben aussen vor: Ob ein Dokument existiert, laesst sich von
    # aussen nicht pruefen. Eine Note dafuer waere eine Bewertung des
    # Nichtwissens – die Liste ist eine Checkliste, keine Messung.
    present = {c: s for c, s in scores.items()
               if c is not Category.EVIDENCE
               and any(f.category is c and f.klasse == "befund"
                       for f in result.findings)}
    weight_of = lambda cat: WEIGHTS.get(cat, DEFAULT_WEIGHT)  # noqa: E731
    total_weight = sum(weight_of(c) for c in present) or 1
    overall = sum(scores[c] * weight_of(c) for c in present) / total_weight

    counts = {s.key: len([f for f in result.findings if f.severity is s
                          and f.klasse == "befund"]) for s in Severity}
    # Klärungen behalten ihren Platz unter "conditional"
    counts["conditional"] = len(result.nach_klasse("klaerung"))
    counts["bedingt"] = len(result.nach_klasse("bedingt"))
    counts["checkliste"] = len([f for f in result.nach_klasse("manual_check")
                                if f.is_issue])
    letter, label, color = grade(overall)

    # Reihenfolge nach Gewicht der Gruppe, nicht alphabetisch
    GROUP_ORDER = ["security", "legal", "ai", "currency", "visibility", "geo",
                   "evidence"]
    groups: dict[str, list[str]] = {}
    for c in present:
        # KI-Sichtbarkeit steht als eigene Teilnote neben „KI-Governance“: Bis
        # 1.19 hieß der Governance-Wert nur „KI 96“, während der Text „63 von
        # 100 bei KI-Sichtbarkeit“ sagte – zwei Zahlen, ein Name.
        gruppe = "geo" if c is Category.GEO_AI else c.group
        groups.setdefault(gruppe, []).append(c.key)
    group_scores = {
        group: round(sum(scores[Category.from_key(k)] for k in keys) / len(keys))
        for group, keys in groups.items()
    }
    reihenfolge = [g for g in GROUP_ORDER if g in group_scores]
    reihenfolge += [g for g in group_scores if g not in reihenfolge]
    return {
        "overall": round(overall),
        "grade": letter,
        "grade_label": label,
        "grade_color": color,
        "scores": {c.key: scores[c] for c in Category},
        "score_labels": {c.key: c.label_de for c in Category},
        "counts": counts,
        "issue_count": len(result.befunde),
        "categories_present": [c.key for c in present],
        "groups": {g: {"label": GROUP_LABELS.get(g, g), "score": group_scores[g],
                       "categories": groups[g]}
                   for g in reihenfolge},
    }
