"""HTML-Report (eine einzige, in sich geschlossene Datei)."""
from __future__ import annotations

import html as html_mod
import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup

from ..models import Category, ScanResult, Severity

TEMPLATES = Path(__file__).parent / "templates"

# Statusfarben aus einer gegen Farbfehlsichtigkeit validierten Palette.
# Warnung (Gelb) und Ernst (Orange) liegen dicht beieinander – deshalb trägt
# jede Schwere zusätzlich ein Kürzel und das ausgeschriebene Wort.
SEVERITY_COLOR = {
    "blocker": "#d03b3b", "critical": "#d03b3b", "high": "#ec835a",
    "medium": "#fab219", "low": "#2a78d6", "conditional": "#4a3aa7",
    "info": "#898781", "ok": "#0ca30c",
}
SEVERITY_GLYPH = {
    "blocker": "⛔", "critical": "!", "high": "▲", "medium": "◆",
    "low": "•", "conditional": "?", "info": "i", "ok": "✓",
}
# Nachweisstufen. „observed" heißt technisch beobachtet, „declared" eine
# Selbstauskunft ohne Artefakt, „evidenced" ein hinterlegtes Dokument,
# „verified" zusätzlich manuell bestätigt.
STATUS_LABEL = {
    "observed": "OBSERVED · technisch beobachtet",
    "declared": "DECLARED · Selbstauskunft",
    "evidenced": "EVIDENCED · Dokument hinterlegt",
    "verified": "VERIFIED · manuell bestätigt",
}
VERDICT_STYLE = {
    "PASS": ("#0ca30c", "#e7f6e7", "✓"),
    "REVIEW_REQUIRED": ("#fab219", "#fdf3dd", "?"),
    "BLOCKED": ("#d03b3b", "#fbeceb", "⛔"),
}


def _md(text: str) -> Markup:
    """Sehr kleine Markdown-Teilmenge: **fett**, `code`, URLs."""
    escaped = html_mod.escape(text or "")
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"`([^`]+)`", r'<span class="mono">\1</span>', escaped)
    escaped = re.sub(r"(?<!\w)(https?://[A-Za-z0-9._~:/?#\[\]@!$'()*+,=%-]+)",
                     r'<a href="\1">\1</a>', escaped)
    return Markup(escaped)


def _money(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


STUFEN = [(85, "sehr-gut"), (70, "gut"), (50, "mittel"), (30, "schwach")]


def _score_stufe(score: int) -> str:
    """Name der Farbstufe – die Vorlage setzt daraus eine Klasse.

    Farbwerte gehoeren ins Stylesheet, nicht in ein style-Attribut: Sonst
    braucht die Seite 'unsafe-inline' in der CSP, nur um vier Balken
    einzufaerben.
    """
    for schwelle, name in STUFEN:
        if score >= schwelle:
            return name
    return "kritisch"


def _score_color(score: int) -> str:
    if score >= 85:
        return "#0ca30c"
    if score >= 70:
        return "#7cb342"
    if score >= 50:
        return "#fab219"
    if score >= 30:
        return "#ec835a"
    return "#d03b3b"


# Umfang des Rings in der Gesamtauswertung: 2 * pi * r bei r = 84.
RING = 527.79


def donut_segments(counts: dict, legend) -> list[dict]:
    """Zerlegt die Befundzahlen in Ringsegmente für die Gesamtauswertung.

    Ein Ring statt einer einzelnen Zahl: Die Note sagt, wie gut es steht,
    die Verteilung sagt, woraus sie sich zusammensetzt – neun Blocker
    wiegen anders als neunzig kleine Hinweise.
    """
    gesamt = sum(counts.get(key, 0) for key, _, _ in legend)
    if not gesamt:
        return []

    LUECKE = 1.6          # kleine Trennung zwischen den Segmenten
    segmente, versatz = [], 0.0
    for key, label, farbe in legend:
        anzahl = counts.get(key, 0)
        if not anzahl:
            continue
        laenge = anzahl / gesamt * RING
        sichtbar = max(laenge - LUECKE, 1.0)
        segmente.append({
            "key": key,
            "label": label,
            "color": farbe,
            "count": anzahl,
            "share": round(anzahl / gesamt * 100),
            "dash": f"{sichtbar:.2f} {RING - sichtbar:.2f}",
            "offset": f"{-versatz:.2f}",
        })
        versatz += laenge
    return segmente


def _verdict_text(result: ScanResult, summary: dict) -> str:
    c = summary["counts"]
    stack = result.stack
    platform = stack.platform
    if stack.ecommerce:
        platform += f" / {stack.ecommerce}"
    teile = [f"Geprüft wurde eine **{platform}**-Anwendung auf "
             f"{result.meta.get('pages_scanned', 0)} Seiten."]
    if c["blocker"]:
        teile.append(f"**{c['blocker']} Befunde blockieren die Freigabe** "
                     f"und stehen in Phase G des Maßnahmenplans.")
    elif c["critical"]:
        teile.append(f"**{c['critical']} kritische Befunde** erfordern sofortiges Handeln.")
    elif c["high"]:
        teile.append(f"Keine Blocker, aber {c['high']} Befunde mit hoher Priorität, "
                     f"die vor der Freigabe zu bewerten sind.")
    else:
        teile.append("Weder Blocker noch hochpriorisierte Probleme gefunden.")
    if c["conditional"]:
        teile.append(f"{c['conditional']} Kontrollen hängen von Angaben ab, die "
                     f"eine Website nicht preisgibt.")
    ai = summary["scores"].get("geo_ai", 100)
    if ai < 70:
        teile.append(f"Der größte ungenutzte Hebel liegt mit {ai} von 100 Punkten "
                     f"bei der Sichtbarkeit in KI-Systemen.")
    return " ".join(teile)


def _environment() -> Environment:
    env = Environment(loader=FileSystemLoader(str(TEMPLATES)),
                      autoescape=True, trim_blocks=True, lstrip_blocks=True)
    env.globals["money"] = _money
    env.globals["score_color"] = _score_color
    env.globals["score_stufe"] = _score_stufe
    env.filters["md"] = _md
    return env


def render_html(result: ScanResult, summary: dict, plan: dict, claude: dict,
                version: str = "1.0") -> str:
    from ..controls import LEGAL_BASELINE, STANDARDS
    from ..scope import QUESTIONS

    env = _environment()

    def sort_key(f):
        return (-f.severity.weight, f.id)

    by_category = {
        c.key: sorted([f for f in result.findings if f.category is c], key=sort_key)
        for c in Category
    }
    scope_data = result.meta.get("scope", {})
    verdict = (result.gate.verdict if result.gate else "REVIEW_REQUIRED")
    v_color, v_bg, v_mark = VERDICT_STYLE.get(verdict, VERDICT_STYLE["REVIEW_REQUIRED"])

    legend = [(s.key, s.label_de, SEVERITY_COLOR[s.key])
              for s in (Severity.BLOCKER, Severity.CRITICAL, Severity.HIGH,
                        Severity.MEDIUM, Severity.LOW, Severity.CONDITIONAL,
                        Severity.OK)]
    donut = donut_segments(summary["counts"], legend)

    template = env.get_template("report.html.j2")
    return template.render(
        result=result, summary=summary, plan=plan, claude=claude,
        by_category=by_category, stack=result.stack, version=version,
        verdict_text=_verdict_text(result, summary), gate=result.gate,
        verdict_color=v_color, verdict_bg=v_bg, verdict_mark=v_mark,
        severity_glyph=SEVERITY_GLYPH, status_label=STATUS_LABEL,
        severity_label={s.key: s.label_de for s in Severity},
        severity_legend=legend, donut=donut,
        scope=scope_data, scope_questions=QUESTIONS,
        scope_confirmed=[k for k in scope_data
                         if k not in ("evidence", "accepted_risks", "inferred")
                         and scope_data.get(k) not in (None, "unknown")
                         and k not in (scope_data.get("inferred") or {})],
        standards=STANDARDS, baseline=LEGAL_BASELINE,
        # Markup: eigenes Stylesheet, kein Fremdinhalt. Ohne das würde das
        # Autoescaping Anführungszeichen ersetzen und damit Schriftnamen und
        # Attributselektoren zerstören.
        tokens_css=Markup((TEMPLATES / "_tokens.css").read_text(encoding="utf-8")),
        report_css=Markup((TEMPLATES / "_report.css").read_text(encoding="utf-8")),
    )
