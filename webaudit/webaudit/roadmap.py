"""Punkt 4: Phasenplan mit Kostenindikation.

Aus den Befunden wird ein priorisierter Maßnahmenplan in vier Phasen erzeugt.
Die Kostenspanne ergibt sich aus Aufwandsschätzung × Stundensatz zuzüglich
Risikozuschlag. Die Zahlen sind eine Indikation für die Budgetplanung, kein
Angebot.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .config import RateCard
from .models import Category, Finding, ScanResult, Severity

PHASES = [
    {
        "key": "gate",
        "name": "Phase G – Freigabe & Pflichten",
        "window": "sofort",
        "goal": "Alles, was die Freigabe verhindert: Blocker "
                "schließen und offene Scope-/Nachweisfragen klären.",
    },
    {
        "key": "p0",
        "name": "Phase 0 – Sofortmaßnahmen",
        "window": "0–2 Wochen",
        "goal": "Akute Risiken schließen, bevor sie ausgenutzt werden. "
                "Alles hier ist Gefahr im Verzug.",
    },
    {
        "key": "p1",
        "name": "Phase 1 – Absicherung & Aktualität",
        "window": "2–6 Wochen",
        "goal": "Technische Basis auf einen wartbaren, aktuellen Stand bringen "
                "und die Angriffsfläche dauerhaft verkleinern.",
    },
    {
        "key": "p2",
        "name": "Phase 2 – Sichtbarkeit & Performance",
        "window": "6–14 Wochen",
        "goal": "Auffindbarkeit in klassischer Suche und KI-Systemen herstellen, "
                "Ladezeiten und Conversion verbessern.",
    },
    {
        "key": "p3",
        "name": "Phase 3 – Ausbau & Betrieb",
        "window": "3–6 Monate",
        "goal": "Feinschliff, Barrierefreiheit, Monitoring und ein Prozess, "
                "der den erreichten Stand hält.",
    },
]


@dataclass
class PhaseItem:
    finding: Finding
    hours_min: float
    hours_max: float
    cost_min: float
    cost_max: float


@dataclass
class Phase:
    key: str
    name: str
    window: str
    goal: str
    items: list[PhaseItem] = field(default_factory=list)

    @property
    def hours_min(self) -> float:
        return sum(i.hours_min for i in self.items)

    @property
    def hours_max(self) -> float:
        return sum(i.hours_max for i in self.items)

    @property
    def cost_min(self) -> float:
        return sum(i.cost_min for i in self.items)

    @property
    def cost_max(self) -> float:
        return sum(i.cost_max for i in self.items)

    @property
    def automatable(self) -> int:
        return len([i for i in self.items if i.finding.claude_fixable])


def assign_phase(finding: Finding) -> str:
    sev, cat = finding.severity, finding.category
    if sev is Severity.BLOCKER or finding.blocks_golive:
        return "gate"
    if sev is Severity.CONDITIONAL:
        return "gate"
    if sev is Severity.CRITICAL:
        return "p0"
    if sev is Severity.HIGH:
        if cat in (Category.SECURITY, Category.AUTH, Category.CURRENCY,
                   Category.BACKEND, Category.PRIVACY, Category.CONSENT,
                   Category.LEGAL, Category.AI_SECURITY, Category.AI_GOVERNANCE,
                   Category.NIS2, Category.DSA, Category.EVIDENCE):
            return "p0" if ("expo." in finding.id or "cur.php.eol" in finding.id
                            ) else "p1"
        return "p2"
    if sev is Severity.MEDIUM:
        if cat in (Category.SECURITY, Category.AUTH, Category.CURRENCY,
                   Category.BACKEND, Category.CONSENT, Category.PRIVACY,
                   Category.LEGAL, Category.AI_SECURITY):
            return "p1"
        return "p2"
    if sev is Severity.LOW:
        return "p3" if cat in (Category.ACCESSIBILITY, Category.GEO_LOCAL) else "p2"
    return "p3"


def build(result: ScanResult, rates: RateCard) -> dict:
    phases = {p["key"]: Phase(p["key"], p["name"], p["window"], p["goal"])
              for p in PHASES}

    # Nur belegte Mängel. Klärungen, bedingte Punkte und die Checkliste
    # stehen im Bericht, aber nicht im Umsetzungsplan.
    for finding in result.befunde:
        lo, hi = finding.effort_hours
        if hi <= 0:
            continue
        rate = rates.rate_for(finding.tags)
        item = PhaseItem(finding, lo, hi, lo * rate, hi * rate)
        phases[assign_phase(finding)].items.append(item)

    for phase in phases.values():
        phase.items.sort(key=lambda i: (-i.finding.severity.weight, -i.cost_max))

    # Projektmanagement- und QA-Aufschlag
    base_min = sum(p.cost_min for p in phases.values())
    base_max = sum(p.cost_max for p in phases.values())
    hours_min = sum(p.hours_min for p in phases.values())
    hours_max = sum(p.hours_max for p in phases.values())

    pm_min = base_min * rates.pm_zuschlag_min
    pm_max = base_max * rates.pm_zuschlag_max
    risk_min = (base_min + pm_min) * rates.contingency
    risk_max = (base_max + pm_max) * rates.contingency

    total_min = base_min + pm_min + risk_min
    total_max = base_max + pm_max + risk_max

    automatable = [f for f in result.befunde if f.claude_fixable and f.effort_hours[1] > 0]
    auto_hours_max = sum(f.effort_hours[1] for f in automatable)
    auto_cost_max = sum(f.effort_hours[1] * rates.rate_for(f.tags) for f in automatable)
    savings_max = auto_cost_max * rates.automation_discount

    kosten = _kosten(result, rates, hours_min, hours_max, base_min, base_max,
                     pm_min, pm_max, risk_min, risk_max, total_min, total_max)

    return {
        "kosten": kosten,
        "phases": [phases[p["key"]] for p in PHASES],
        "currency": rates.currency,
        "hours": {"min": round(hours_min, 1), "max": round(hours_max, 1)},
        "cost": {
            "base_min": round(base_min), "base_max": round(base_max),
            "pm_min": round(pm_min), "pm_max": round(pm_max),
            "risk_min": round(risk_min), "risk_max": round(risk_max),
            "total_min": round(total_min), "total_max": round(total_max),
        },
        "automation": {
            "count": len(automatable),
            "share": round(len(automatable) / max(1, len(result.befunde)) * 100),
            "hours_max": round(auto_hours_max, 1),
            "savings_max": round(savings_max),
            "discount": rates.automation_discount,
        },
        "rates": {
            "dev_backend": rates.dev_backend, "dev_frontend": rates.dev_frontend,
            "devops": rates.devops, "seo": rates.seo, "pm": rates.pm,
            "default": rates.default, "contingency": rates.contingency,
        },
    }


# Ab wie vielen Stunden die technische Umsetzung unplausibel wirkt –
# gemessen an Plattform und Umfang. Darüber: Warnung ins Log, Zuschläge und
# Matrix prüfen. Die Kundentests vom 09.10.2026 lagen realistisch bei ein bis
# drei Arbeitstagen.
PLAUSIBEL_STUNDEN = {"wordpress": 32, "woocommerce": 40, "shopify": 32,
                     "custom": 80}


def _kosten(result, rates, h_min, h_max, base_min, base_max, pm_min, pm_max,
            risk_min, risk_max, total_min, total_max) -> dict:
    """Drei getrennte Zahlen statt einer: Umsetzung, Dokumente, Bedingtes."""
    import logging

    from .aufwand import DOKUMENT, plattform

    satz = rates.stundensatz
    dokumente = [f for f in result.findings
                 if f.klasse == "manual_check" and f.is_issue
                 and f.id.startswith("evid.") and "." not in f.id[5:]]
    doku_h = (DOKUMENT[0] * len(dokumente), DOKUMENT[1] * len(dokumente))
    bedingt = [f for f in result.findings if f.klasse == "bedingt" and f.is_issue]
    bed_h = (sum(f.effort_hours[0] for f in bedingt),
             sum(f.effort_hours[1] for f in bedingt))

    plattform_ = plattform(result.stack)
    grenze = PLAUSIBEL_STUNDEN.get(plattform_, 80)
    plausibel = h_max <= grenze
    if not plausibel:
        logging.getLogger("webaudit.roadmap").warning(
            "Umsetzung %s: %.1f h über der Plausibilitätsgrenze von %s h für %s – "
            "Aufwand-Matrix und Zuschläge prüfen", result.target, h_max, grenze,
            plattform_)

    return {
        "umsetzung": {
            "stunden_min": round(h_min, 1), "stunden_max": round(h_max, 1),
            "basis_min": round(base_min), "basis_max": round(base_max),
            "pm_min": round(pm_min), "pm_max": round(pm_max),
            "risiko_min": round(risk_min), "risiko_max": round(risk_max),
            "min": round(total_min), "max": round(total_max),
            "plausibel": plausibel, "grenze_stunden": grenze,
        },
        "dokumentation": {
            "optional": True,
            "anzahl": len(dokumente),
            "stunden_min": doku_h[0], "stunden_max": doku_h[1],
            "min": round(doku_h[0] * satz), "max": round(doku_h[1] * satz),
            "posten": [f.werte.get("titel") or f.title.split(": ", 1)[-1]
                       for f in dokumente],
        },
        "bedingt": {
            "summiert": False,
            "anzahl": len(bedingt),
            "min": round(bed_h[0] * satz), "max": round(bed_h[1] * satz),
            "posten": [f.title for f in bedingt],
        },
        "formel": {
            "stundensatz": satz,
            "rollen_saetze": rates.rollen_saetze,
            "pm_min": rates.pm_zuschlag_min, "pm_max": rates.pm_zuschlag_max,
            "risiko": rates.contingency,
            "waehrung": rates.currency,
        },
    }


def to_dict(plan: dict) -> dict:
    """Serialisierbare Fassung (für JSON-Export)."""
    out = {k: v for k, v in plan.items() if k != "phases"}
    out["phases"] = [{
        "key": p.key, "name": p.name, "window": p.window, "goal": p.goal,
        "hours_min": round(p.hours_min, 1), "hours_max": round(p.hours_max, 1),
        "cost_min": round(p.cost_min), "cost_max": round(p.cost_max),
        "automatable": p.automatable,
        "items": [{
            "id": i.finding.id, "title": i.finding.title,
            "severity": i.finding.severity.key,
            "category": i.finding.category.key,
            "hours_min": i.hours_min, "hours_max": i.hours_max,
            "cost_min": round(i.cost_min), "cost_max": round(i.cost_max),
            "claude_fixable": i.finding.claude_fixable,
        } for i in p.items],
    } for p in plan["phases"]]
    return out
