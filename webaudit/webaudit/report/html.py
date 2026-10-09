"""HTML-Report (eine einzige, in sich geschlossene Datei)."""
from __future__ import annotations

import copy
import html as html_mod
import math
import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup

from .. import befundtexte, einsteiger, vermarktung
from ..models import Category, ScanResult, Severity
from ..sprachhilfen import plattform_name, plural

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


# Ampelfarben der PageSpeed-Stufen. Dieselben drei, die Google in der
# eigenen Oberflaeche zeigt – ein vierter Farbton waere nur Verwirrung.
STUFEN_FARBE = {"gut": "#0ca30c", "mittel": "#fab219", "schlecht": "#d03b3b",
                "unbekannt": "#898781"}
STUFEN_LABEL = {"gut": "gut", "mittel": "verbesserungswürdig",
                "schlecht": "schlecht", "unbekannt": "nicht bewertet"}


def torten_stuecke(anteile: list[dict], radius: float = 54.0,
                   cx: float = 60.0, cy: float = 60.0) -> list[dict]:
    """Echte Tortenstuecke als SVG-Pfade.

    Bewusst eine Torte und kein Ring: Der Ring in der Gesamtauswertung zeigt
    die Verteilung der Befunde. Wenn hier daneben ein zweiter Ring staende,
    laesen sich beide als dasselbe – die Torte ist auf einen Blick etwas
    anderes.
    """
    gesamt = sum(a.get("anteil", 0) for a in anteile)
    if gesamt <= 0:
        return []
    stuecke, winkel = [], -90.0        # bei 12 Uhr beginnen
    for a in anteile:
        anteil = a.get("anteil", 0)
        if not anteil:
            continue
        bruch = anteil / gesamt
        bogen = bruch * 360.0
        if bruch >= 0.999:
            # Ein einziges Stueck deckt den Kreis. Als Bogen liessen sich
            # Anfang und Ende nicht unterscheiden, deshalb zwei Halbboegen.
            d = (f"M {cx} {cy - radius} "
                 f"A {radius} {radius} 0 1 1 {cx} {cy + radius} "
                 f"A {radius} {radius} 0 1 1 {cx} {cy - radius} Z")
        else:
            x1 = cx + radius * math.cos(math.radians(winkel))
            y1 = cy + radius * math.sin(math.radians(winkel))
            ende = winkel + bogen
            x2 = cx + radius * math.cos(math.radians(ende))
            y2 = cy + radius * math.sin(math.radians(ende))
            gross = 1 if bogen > 180 else 0
            d = (f"M {cx} {cy} L {x1:.2f} {y1:.2f} "
                 f"A {radius} {radius} 0 {gross} 1 {x2:.2f} {y2:.2f} Z")
        stuecke.append({
            "d": d,
            "anteil": anteil,
            "stufe": a.get("stufe", "unbekannt"),
            "label": a.get("label", STUFEN_LABEL.get(a.get("stufe"), "")),
            "farbe": STUFEN_FARBE.get(a.get("stufe"), "#898781"),
        })
        winkel += bogen
    return stuecke


def psi_aufbereiten(psi: dict | None) -> dict | None:
    """Ergaenzt die Rohdaten um alles, was nur die Darstellung braucht.

    Die Rechnerei gehoert nicht in die Vorlage: Ein Jinja-Template, das
    Bogenwinkel ausrechnet, laesst sich weder testen noch lesen.
    """
    if not psi:
        return None
    # Tiefe Kopie: Die Darstellungsfelder unten wuerden sonst in
    # result.meta["psi"] landen und von dort in die abgelegte
    # Ergebnisdatei – Farbwerte haben in den Messdaten nichts zu suchen.
    psi = copy.deepcopy(psi)
    if not psi.get("abgerufen"):
        return psi

    # Der Punktestand als Ringabschnitt – hier passt der Ring, weil es ein
    # Anteil an einem Ganzen ist und kein Vergleich mehrerer Gruppen.
    punkte = psi.get("punkte") or 0
    laenge = RING * punkte / 100
    psi["ring"] = {"dash": f"{laenge:.2f} {RING - laenge:.2f}",
                   "farbe": STUFEN_FARBE.get(psi.get("stufe"), "#898781")}

    for m in psi.get("labor") or []:
        m["farbe"] = STUFEN_FARBE.get(m.get("stufe"), "#898781")

    feld = psi.get("feld") or {}
    for m in feld.get("metriken") or []:
        m["farbe"] = STUFEN_FARBE.get(m.get("stufe"), "#898781")
        m["torte"] = torten_stuecke(m.get("verteilung") or [])
    return psi


def _verdict_text(result: ScanResult, summary: dict) -> str:
    c = summary["counts"]
    plattform = plattform_name(result.stack)
    seiten = plural(len(result.pages) or result.meta.get("pages_scanned", 0),
                    "Seite", "Seiten")
    teile = [f"Geprüft wurde eine **{plattform}**-Website auf {seiten}."
             if plattform != "keine bekannte Plattform" else
             f"Geprüft wurde eine Website auf {seiten}."]
    if c["blocker"]:
        teile.append(f"**{plural(c['blocker'], 'Befund blockiert', 'Befunde blockieren')}"
                     f" die Freigabe** und {'steht' if c['blocker'] == 1 else 'stehen'}"
                     f" in Phase G des Maßnahmenplans.")
    elif c["critical"]:
        teile.append(f"**{plural(c['critical'], 'kritischer Befund', 'kritische Befunde')}**"
                     f" {'erfordert' if c['critical'] == 1 else 'erfordern'} sofortiges Handeln.")
    elif c["high"]:
        teile.append(f"Keine Blocker, aber "
                     f"{plural(c['high'], 'Befund', 'Befunde')} mit hoher Priorität, "
                     f"die vor der Freigabe zu bewerten sind.")
    else:
        teile.append("Weder Blocker noch hochpriorisierte Probleme gefunden.")
    if c["conditional"]:
        teile.append(f"{plural(c['conditional'], 'Frage ist', 'Fragen sind')} "
                     f"offen, die eine Website nicht beantwortet – sie stehen als "
                     f"Klärung im Bericht.")
    # Dieselbe Zahl wie die Teilnote „KI-Sichtbarkeit (GEO)“ im Überblick
    if "geo" in summary.get("groups", {}):
        ai = summary["groups"]["geo"]["score"]
        if ai < 70:
            teile.append(f"Der größte ungenutzte Hebel liegt mit {ai} von 100 "
                         f"Punkten bei der Sichtbarkeit in KI-Systemen.")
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
                version: str = "1.0", sprache: str = "de") -> str:
    """Der Bericht als HTML.

    `sprache` steuert die Befundtexte und die Beschriftungen der
    Aufzaehlungen. Der Rumpf der Vorlage ist derzeit deutsch – deshalb
    steht REPORTSPRACHEN in app.py noch auf ("de",) und die Sprachwahl
    erscheint nicht.
    """
    from ..controls import LEGAL_BASELINE, STANDARDS
    from ..scope import QUESTIONS

    env = _environment()

    def sort_key(f):
        return (-f.severity.weight, f.id)

    from . import einordnung
    from . import kosten as kosten_mod
    by_category = {
        c.key: sorted([f for f in result.findings if f.category is c
                       and f.klasse != "manual_check"], key=sort_key)
        for c in Category
    }
    scope_data = result.meta.get("scope", {})
    verdict = (result.gate.verdict if result.gate else "REVIEW_REQUIRED")
    v_color, v_bg, v_mark = VERDICT_STYLE.get(verdict, VERDICT_STYLE["REVIEW_REQUIRED"])

    legend = [(s.key, s.label(sprache), SEVERITY_COLOR[s.key])
              for s in (Severity.BLOCKER, Severity.CRITICAL, Severity.HIGH,
                        Severity.MEDIUM, Severity.LOW, Severity.CONDITIONAL,
                        Severity.OK)]
    donut = donut_segments(summary["counts"], legend)
    psi = psi_aufbereiten(result.meta.get("psi"))

    template = env.get_template("report.html.j2")
    return template.render(
        result=result, summary=summary, plan=plan, claude=claude,
        by_category=by_category, stack=result.stack, version=version,
        checkliste=einordnung.checkliste(result.findings),
        plural=plural, plattform_name=plattform_name,
        einsteiger_modus=result.meta.get("modus") == "einsteiger",
        erklaerung=lambda f: einsteiger.erklaerung(f, result.stack),
        schritte=lambda f: einsteiger.schritte(f, result.stack),
        prompt=lambda f: einsteiger.prompt(f, result.stack, result.target),
        glossar=einsteiger.glossar(result.findings),
        angebot=vermarktung.laden(),
        kosten_zeilen=kosten_mod.zeilen(plan), kosten_formel=kosten_mod.formel(plan),
        posten_titel=kosten_mod.posten_titel,
        etikett=einordnung.etikett, aufwand_text=einordnung.aufwand_text,
        verdict_text=_verdict_text(result, summary), gate=result.gate,
        verdict_color=v_color, verdict_bg=v_bg, verdict_mark=v_mark,
        severity_glyph=SEVERITY_GLYPH, status_label=STATUS_LABEL,
        severity_label={s.key: s.label(sprache) for s in Severity},
        sprache=sprache,
        # Die Vorlage liest die Befundtexte hierueber statt direkt vom
        # Objekt – so greift der Katalog aus befundtexte.py.
        btext=lambda befund, feld: befundtexte.text(befund, feld, sprache),
        kategorie_label={c.key: c.label(sprache) for c in Category},
        severity_legend=legend, donut=donut, psi=psi,
        stufen_farbe=STUFEN_FARBE, stufen_label=STUFEN_LABEL,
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
