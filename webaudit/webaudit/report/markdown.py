"""Markdown-Report – für Tickets, E-Mails und Versionierung im Repo."""
from __future__ import annotations

from .. import befundtexte
from . import belege
from ..models import Category, ScanResult, Severity

ICON = {Severity.BLOCKER: "⛔", Severity.CRITICAL: "🔴", Severity.HIGH: "🟠",
        Severity.MEDIUM: "🟡", Severity.LOW: "🔵", Severity.CONDITIONAL: "❔",
        Severity.INFO: "⚪", Severity.OK: "🟢"}

VERDICT_ICON = {"PASS": "✅", "REVIEW_REQUIRED": "⚠️", "BLOCKED": "⛔"}

SECTIONS = [
    ("1 · Sicherheit", [Category.SECURITY, Category.AUTH, Category.BACKEND]),
    ("2 · Aktualität / Entwicklungsstand", [Category.CURRENCY]),
    ("3 · SEO & GEO", [Category.SEO, Category.GEO_AI, Category.GEO_LOCAL,
                       Category.PERFORMANCE]),
    ("4 · Recht, Datenschutz und Compliance",
     [Category.CONSENT, Category.PRIVACY, Category.LEGAL, Category.ACCESSIBILITY,
      Category.DSA, Category.NIS2]),
    ("5 · KI: AI Act und KI-Sicherheit",
     [Category.AI_GOVERNANCE, Category.AI_SECURITY]),
    ("6 · Nachweise und Dokumentation", [Category.EVIDENCE]),
]


def _money(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def render_markdown(result: ScanResult, summary: dict, plan: dict,
                    claude: dict, sprache: str = "de") -> str:
    L: list[str] = []
    stack = result.stack
    gate = result.gate
    L += [
        f"# Website-Audit: {result.target}",
        "",
        f"**Datum:** {result.started_at[:16].replace('T', ' ')} · "
        f"**Seiten:** {result.meta.get('pages_scanned', 0)} · "
        f"**Gesamtnote:** {summary['overall']}/100 ({summary['grade']} – "
        f"{summary['grade_label']})",
        "",
    ]

    if gate is not None:
        L += [
            f"## {VERDICT_ICON.get(gate.verdict, '')} Freigabeentscheidung: "
            f"{gate.verdict} – {gate.label}",
            "",
        ]
        L += [f"- {r}" for r in gate.reasons]
        L.append("")
        if gate.blockers:
            L += ["### Blocker", ""]
            for f in gate.blockers:
                L.append(f"- ⛔ **{befundtexte.text(f, 'title', sprache)}** (`{f.id}`)"
                         + (f" – {', '.join(f.frameworks[:3])}" if f.frameworks else ""))
            L.append("")
        if gate.open_scope:
            L += ["### Unbeantwortete Scope-Fragen", "",
                  ", ".join(f"`{k}`" for k in gate.open_scope), ""]
        if gate.missing_evidence:
            L += ["### Fehlende Nachweise", ""]
            L += [f"- {e['titel']}" for e in gate.missing_evidence]
            L.append("")

    L += [
        f"**Plattform:** {stack.platform}"
        + (f" / {stack.ecommerce}" if stack.ecommerce else "")
        + (f" {stack.platform_version}" if stack.platform_version else ""),
        "",
        "| Kategorie | Score |", "|---|---|",
    ]
    for key in summary["categories_present"]:
        L.append(f"| {summary['score_labels'][key]} | {summary['scores'][key]}/100 |")
    counts = summary["counts"]
    L += [
        "",
        f"**Befunde:** ⛔ {counts['blocker']} Blocker · 🔴 {counts['critical']} kritisch · "
        f"🟠 {counts['high']} hoch · 🟡 {counts['medium']} mittel · "
        f"🔵 {counts['low']} niedrig · ❔ {counts['conditional']} Klärung",
        "",
    ]

    for title, categories in SECTIONS:
        findings = [f for f in result.findings if f.category in categories]
        if not findings:
            continue
        L += [f"## {title}", ""]
        for cat in categories:
            cat_findings = sorted([f for f in findings if f.category is cat],
                                  key=lambda f: -f.severity.weight)
            if not cat_findings:
                continue
            L += [f"### {cat.label_de}", ""]
            for f in cat_findings:
                L.append(f"#### {ICON[f.severity]} {befundtexte.text(f, 'title', sprache)}")
                L.append("")
                meta = [f"`{f.id}`",
                        f"Aufwand {f.effort_hours[0]}–{f.effort_hours[1]} h",
                        f"Sicherheit der Beobachtung {f.confidence:.0%}"]
                if f.frameworks:
                    meta.append(", ".join(f.frameworks[:4]))
                if f.claude_fixable:
                    meta.append("automatisierbar")
                if not f.automated:
                    meta.append("nicht automatisiert prüfbar")
                L.append(" · ".join(meta))
                L.append("")
                if f.summary:
                    L += [f.summary, ""]
                if f.evidence:
                    L += ["```"] + belege.sichtbar(f) + ["```", ""]
                if f.recommendation:
                    L += [f"**Empfehlung:** {f.recommendation}", ""]
                if f.manual_check:
                    L += [f"**Manuell zu prüfen:** {f.manual_check}", ""]

    L += ["## 7 · Phasenplan mit Kostenindikation", ""]
    for phase in plan["phases"]:
        if not phase.items:
            continue
        L += [f"### {phase.name} ({phase.window})", "", phase.goal, "",
              f"Aufwand {phase.hours_min:.0f}–{phase.hours_max:.0f} h · "
              f"Kosten {_money(phase.cost_min)}–{_money(phase.cost_max)} "
              f"{plan['currency']}", "",
              "| Maßnahme | Schwere | Stunden | Kosten |", "|---|---|---|---|"]
        for item in phase.items:
            L.append(f"| {befundtexte.text(item.finding, 'title', sprache)} | {item.finding.severity.label(sprache)} | "
                     f"{item.hours_min}–{item.hours_max} | "
                     f"{_money(item.cost_min)}–{_money(item.cost_max)} |")
        L.append("")
    cost = plan["cost"]
    L += [
        "### Gesamtinvestition", "",
        f"| Position | {plan['currency']} |", "|---|---|",
        f"| Umsetzung | {_money(cost['base_min'])} – {_money(cost['base_max'])} |",
        f"| Projektmanagement & QA | {_money(cost['pm_min'])} – {_money(cost['pm_max'])} |",
        f"| Risikozuschlag | {_money(cost['risk_min'])} – {_money(cost['risk_max'])} |",
        f"| **Summe** | **{_money(cost['total_min'])} – {_money(cost['total_max'])}** |",
        f"| Automatisierungseffekt | − bis {_money(plan['automation']['savings_max'])} |",
        "",
        "## 8 · Automatisierte Behebung mit Claude", "",
        f"{claude['task_count']} Arbeitsaufträge erzeugt "
        f"({claude['gated']} davon freigabepflichtig), "
        f"Automatisierungsgrad {plan['automation']['share']} %.",
        "", "**Konnektoren:**", "",
    ]
    for c in claude["connectors"]:
        L.append(f"- `{c['name']}` ({c['typ']}, "
                 f"{'erforderlich' if c['pflicht'] else 'optional'}): {c['zweck']}")
    L += ["", f"Artefakte: `{claude['dir']}`", ""]
    if claude["manual"]:
        L += ["**Manuell einzuplanen:**", ""]
        # Ueber die Befunde statt ueber die fertigen Titel – nur so greift
        # der Katalog. Aeltere Ergebnisdateien haben das Feld nicht.
        manuell = claude.get("manual_findings")
        if manuell:
            L += [f"- {befundtexte.text(f, 'title', sprache)}" for f in manuell]
        else:
            L += [f"- {m}" for m in claude["manual"]]
        L.append("")
    lang = belege.anhang(result.findings)
    if lang:
        L += ["## Anhang: Vollständige Belege", ""]
        for f in lang:
            L += [f"**{befundtexte.text(f, 'title', sprache)}** (`{f.id}`)", "",
                  "```"] + list(f.evidence) + ["```", ""]
    return "\n".join(L)
