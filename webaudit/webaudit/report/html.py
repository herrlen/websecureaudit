"""HTML-Report (eine einzige, in sich geschlossene Datei)."""
from __future__ import annotations

from pathlib import Path

import html as html_mod
import re

from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup

from ..models import Category, ScanResult, Severity

TEMPLATES = Path(__file__).parent / "templates"

SEVERITY_ORDER = [Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM,
                  Severity.LOW, Severity.INFO, Severity.OK]


def _md(text: str) -> Markup:
    """Sehr kleine Markdown-Teilmenge: **fett**, `code`, URLs."""
    escaped = html_mod.escape(text or "")
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    # Bewusst enge Zeichenklasse: nach dem Escapen dürfen keine Entities
    # (&…;) in das href-Attribut geraten.
    escaped = re.sub(r"(?<!\w)(https?://[A-Za-z0-9._~:/?#\[\]@!$'()*+,=%-]+)",
                     r'<a href="\1">\1</a>', escaped)
    return Markup(escaped)


def _money(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


def _score_color(score: int) -> str:
    if score >= 90:
        return "#22c55e"
    if score >= 75:
        return "#84cc16"
    if score >= 60:
        return "#eab308"
    if score >= 40:
        return "#f97316"
    return "#ef4444"


def _verdict(result: ScanResult, summary: dict) -> str:
    c = summary["counts"]
    stack = result.stack
    platform = stack.platform
    if stack.ecommerce:
        platform += f" / {stack.ecommerce}"
    groups = summary.get("groups", {})
    parts = [f"Geprüft wurde eine {platform}-Anwendung. Gruppenwerte: "
             + ", ".join(f"{g['label']} {g['score']}"
                         for g in groups.values()) + " von je 100 Punkten."]
    if c["blocker"]:
        parts.append(f"**{c['blocker']} Befunde blockieren die Produktionsfreigabe** "
                     f"– sie stehen in Phase G des Maßnahmenplans.")
    elif c["critical"]:
        parts.append(f"**{c['critical']} kritische Befunde erfordern sofortiges "
                     f"Handeln.**")
    elif c["high"]:
        parts.append(f"Es gibt keine Blocker, aber {c['high']} Befunde mit hoher "
                     f"Priorität, die vor der Freigabe zu bewerten sind.")
    else:
        parts.append("Es wurden keine Blocker und keine hochpriorisierten "
                     "Probleme gefunden.")
    if c["conditional"]:
        parts.append(f"{c['conditional']} Kontrollen hängen von Scope-Angaben ab, "
                     f"die noch fehlen – sie sind bewusst nicht als „nicht "
                     f"anwendbar“ gewertet.")
    ai = summary["scores"].get("geo_ai", 100)
    if ai < 70:
        parts.append(f"Bei der Sichtbarkeit in KI-Systemen (GEO) besteht mit "
                     f"{ai} Punkten der größte ungenutzte Hebel.")
    return " ".join(parts)


def render_html(result: ScanResult, summary: dict, plan: dict, claude: dict,
                version: str = "1.0") -> str:
    # Autoescape immer an: Titel, Belege und Evidenzen stammen aus der
    # geprüften Fremdseite und dürfen nicht als HTML interpretiert werden.
    env = Environment(loader=FileSystemLoader(str(TEMPLATES)),
                      autoescape=True, trim_blocks=True, lstrip_blocks=True)
    env.globals["money"] = _money
    env.globals["score_color"] = _score_color
    env.filters["md"] = _md

    def sort_key(f):
        return (-f.severity.weight, f.id)

    by_category = {
        c.key: sorted([f for f in result.findings if f.category is c], key=sort_key)
        for c in Category
    }
    from ..controls import LEGAL_BASELINE, STANDARDS
    from ..scope import QUESTIONS

    scope_data = result.meta.get("scope", {})
    template = env.get_template("report.html.j2")
    return template.render(
        result=result, summary=summary, plan=plan, claude=claude,
        by_category=by_category, stack=result.stack, version=version,
        verdict=_verdict(result, summary), gate=result.gate,
        scope=scope_data, scope_questions=QUESTIONS,
        standards=STANDARDS, baseline=LEGAL_BASELINE,
    )
