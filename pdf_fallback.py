"""PDF-Ausweichweg für dieses Hosting – bewusst außerhalb von webaudit.

webaudit erzeugt PDF über den Druckpfad des Browsers (`report.html_zu_pdf`),
damit HTML und PDF dieselbe Vorlage teilen. Das ist die richtige Bauweise und
bleibt unangetastet.

Nur: Im Container von websecureaudit.de gibt es keinen Browser. Chromium fehlt
samt Systembibliotheken (libnss3, libgbm, libxkbcommon, libatk, libcups),
Cairo/Pango für WeasyPrint ebenso, und auf geteiltem Hosting lässt sich das
nicht nachinstallieren – geprüft, nicht vermutet. Ohne diesen Ausweg könnte
der Dienst überhaupt kein PDF verschicken.

Deshalb steht dieses zweite, eigenständige Layout hier bei der Landingpage
und nicht im Werkzeug: Es ist eine Eigenheit dieses Hostings, keine
Eigenschaft von webaudit. Es folgt dem Aufbau des HTML-Reports, übernimmt
dessen Gestaltung aber nicht.
"""
from __future__ import annotations

import re
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

from webaudit.models import Category, ScanResult, Severity
from webaudit.report.html import _verdict_text

SEVERITY_COLOR = {
    "blocker": "#7f1d1d",
    "critical": "#dc2626",
    "high": "#ea580c",
    "medium": "#ca8a04",
    "low": "#2563eb",
    "conditional": "#7c3aed",
    "info": "#475569",
    "ok": "#16a34a",
}

INK = colors.HexColor("#0f172a")
MUTED = colors.HexColor("#475569")
LINE = colors.HexColor("#e2e8f0")
SOFT = colors.HexColor("#f8fafc")

PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 18 * mm
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN


def _style(name: str, size: float, leading: float, **kwargs) -> ParagraphStyle:
    return ParagraphStyle(name, fontName=kwargs.pop("font", "Helvetica"),
                          fontSize=size, leading=leading,
                          textColor=kwargs.pop("color", INK), **kwargs)


STYLES = {
    "title": _style("title", 24, 29, font="Helvetica-Bold", spaceAfter=4),
    "subtitle": _style("subtitle", 12, 16, color=MUTED, spaceAfter=18),
    "h2": _style("h2", 15, 19, font="Helvetica-Bold", spaceBefore=16, spaceAfter=7),
    "h3": _style("h3", 11.5, 15, font="Helvetica-Bold", spaceBefore=10, spaceAfter=3),
    "body": _style("body", 9.5, 13.5, spaceAfter=4),
    "small": _style("small", 8.5, 12, color=MUTED, spaceAfter=3),
    "cell": _style("cell", 9, 12),
    "cell_bold": _style("cell_bold", 9, 12, font="Helvetica-Bold"),
    "score": _style("score", 46, 50, font="Helvetica-Bold", alignment=1),
    "score_label": _style("score_label", 11, 14, alignment=1, color=MUTED),
}


def _inline(text: str) -> str:
    """Escapt Fremdtext und übersetzt die kleine Markdown-Teilmenge.

    Titel, Belege und Empfehlungen stammen teilweise von der geprüften
    Fremdseite und dürfen die Auszeichnungssprache von ReportLab nicht
    aufbrechen – deshalb wird zuerst escapt und erst danach ausgezeichnet.
    """
    out = escape(text or "")
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"`([^`]+)`", r'<font face="Courier">\1</font>', out)
    out = re.sub(r"(?<!\w)(https?://[A-Za-z0-9._~:/?#\[\]@!$&amp;'()*+,;=%-]+)",
                 r'<link href="\1" color="#1d4ed8">\1</link>', out)
    return out


def _p(text: str, style: str = "body") -> Paragraph:
    return Paragraph(_inline(text), STYLES[style])


def _chip(severity: Severity) -> str:
    color = SEVERITY_COLOR.get(severity.key, "#475569")
    return (f'<font backColor="{color}" color="#ffffff" size="8"> '
            f'{escape(severity.label_de.upper())} </font>')


def _money(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


def _table(data: list[list], widths: list[float], header: bool = True) -> Table:
    table = Table(data, colWidths=widths, hAlign="LEFT")
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]
    if header:
        style += [("LINEBELOW", (0, 0), (-1, 0), 0.9, INK)]
    table.setStyle(TableStyle(style))
    return table


# --------------------------------------------------------------------------
# Abschnitte
# --------------------------------------------------------------------------

def _cover(result: ScanResult, summary: dict, story: list) -> None:
    domain = result.target.split("//")[-1].rstrip("/")
    story.append(_p("Sicherheits- und Compliance-Bericht", "title"))
    story.append(Paragraph(
        f"{escape(domain)} &nbsp;·&nbsp; geprüft am "
        f"{escape((result.started_at or '').replace('T', ' um '))}",
        STYLES["subtitle"]))

    grade_color = summary.get("grade_color") or "#475569"
    score_cell = [
        Paragraph(f'<font color="{escape(grade_color)}">'
                  f'{summary["overall"]}</font>', STYLES["score"]),
        Paragraph(f'von 100 &nbsp;·&nbsp; Note {escape(str(summary["grade"]))}',
                  STYLES["score_label"]),
    ]
    counts = summary["counts"]
    count_rows = [[Paragraph("<b>Befunde</b>", STYLES["cell"]),
                   Paragraph("<b>Anzahl</b>", STYLES["cell"])]]
    for sev in (Severity.BLOCKER, Severity.CRITICAL, Severity.HIGH,
                Severity.MEDIUM, Severity.LOW, Severity.CONDITIONAL):
        count_rows.append([Paragraph(_chip(sev), STYLES["cell"]),
                           Paragraph(str(counts.get(sev.key, 0)), STYLES["cell_bold"])])

    left = Table([[c] for c in score_cell], colWidths=[52 * mm])
    left.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.8, LINE),
        ("BACKGROUND", (0, 0), (-1, -1), SOFT),
        ("TOPPADDING", (0, 0), (-1, 0), 14),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 14),
    ]))
    right = _table(count_rows, [38 * mm, 20 * mm])

    frame = Table([[left, right]], colWidths=[56 * mm, CONTENT_WIDTH - 56 * mm],
                  hAlign="LEFT")
    frame.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("LEFTPADDING", (0, 0), (0, 0), 0),
                               ("LEFTPADDING", (1, 0), (1, 0), 12)]))
    story.append(frame)

    story.append(Spacer(1, 10))
    story.append(_p(_verdict_text(result, summary), "body"))

    gate = result.gate
    if gate is not None:
        story.append(Spacer(1, 6))
        gate_color = colors.HexColor(getattr(gate, "color", "#475569"))
        box = Table([[Paragraph(
            f'<b>Freigabe-Entscheid: {escape(gate.label)}</b>', STYLES["cell"])]],
            colWidths=[CONTENT_WIDTH])
        box.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.8, gate_color),
            ("BACKGROUND", (0, 0), (-1, -1), SOFT),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        story.append(box)
        for reason in getattr(gate, "reasons", [])[:6]:
            story.append(_p(f"• {reason}", "small"))


def _scores(summary: dict, story: list) -> None:
    story.append(_p("Bewertung nach Bereichen", "h2"))
    rows = [[Paragraph("<b>Bereich</b>", STYLES["cell"]),
             Paragraph("<b>Punkte</b>", STYLES["cell"]),
             Paragraph("<b>Enthaltene Kategorien</b>", STYLES["cell"])]]
    for group in summary.get("groups", {}).values():
        labels = ", ".join(summary["score_labels"].get(k, k)
                           for k in group["categories"])
        rows.append([Paragraph(escape(group["label"]), STYLES["cell"]),
                     Paragraph(f'<b>{group["score"]}</b> / 100', STYLES["cell"]),
                     Paragraph(escape(labels), STYLES["cell"])])
    story.append(_table(rows, [40 * mm, 22 * mm, CONTENT_WIDTH - 62 * mm]))


def _findings(result: ScanResult, story: list) -> None:
    story.append(PageBreak())
    story.append(_p("Befunde im Einzelnen", "h2"))
    story.append(_p("Jeder Befund nennt die Beobachtung, den Beleg aus dem Scan "
                    "und die empfohlene Maßnahme. Die Quellenangaben verweisen "
                    "auf die zugrunde liegende Norm oder Dokumentation.", "small"))

    def sort_key(f):
        return (-f.severity.weight, f.id)

    for category in Category:
        items = sorted([f for f in result.findings
                        if f.category is category and f.severity is not Severity.OK],
                       key=sort_key)
        if not items:
            continue
        story.append(_p(category.label_de, "h3"))
        for finding in items:
            story.append(KeepTogether(_finding_block(finding)))


def _finding_block(finding) -> list:
    block: list = [
        Paragraph(f'{_chip(finding.severity)} &nbsp;<b>{escape(finding.title)}</b>'
                  f' <font color="#94a3b8" size="8">{escape(finding.id)}</font>',
                  STYLES["body"]),
    ]
    if finding.summary:
        block.append(_p(finding.summary, "body"))
    for item in finding.evidence[:3]:
        block.append(_p(f"Beleg: {item}", "small"))
    if finding.recommendation:
        block.append(Paragraph(f'<b>Maßnahme:</b> {_inline(finding.recommendation)}',
                               STYLES["body"]))
    if finding.manual_check:
        block.append(_p(f"Manuell zu prüfen: {finding.manual_check}", "small"))
    if finding.references:
        links = " · ".join(f'<link href="{escape(url)}" color="#1d4ed8">'
                           f'{escape(url)}</link>' for url in finding.references[:4])
        block.append(Paragraph(f"Quelle: {links}", STYLES["small"]))
    block.append(Spacer(1, 7))
    return block


def _roadmap(plan: dict, story: list) -> None:
    story.append(PageBreak())
    story.append(_p("Maßnahmenplan", "h2"))
    currency = plan.get("currency", "EUR")

    for phase in plan["phases"]:
        if not phase.items:
            continue
        story.append(_p(f"{phase.name} – {phase.window}", "h3"))
        story.append(_p(phase.goal, "small"))
        rows = [[Paragraph("<b>Maßnahme</b>", STYLES["cell"]),
                 Paragraph("<b>Aufwand</b>", STYLES["cell"]),
                 Paragraph(f"<b>Kosten ({currency})</b>", STYLES["cell"])]]
        for item in phase.items:
            finding = item.finding
            detail = [f'{_chip(finding.severity)} <b>{escape(finding.title)}</b>'
                      f' <font color="#94a3b8" size="8">{escape(finding.id)}</font>']
            if finding.recommendation:
                detail.append(_inline(finding.recommendation))
            if finding.references:
                links = " · ".join(
                    f'<link href="{escape(url)}" color="#1d4ed8">{escape(url)}</link>'
                    for url in finding.references[:3])
                detail.append(f'<font size="8" color="#475569">Quelle: {links}</font>')
            rows.append([
                Paragraph("<br/>".join(detail), STYLES["cell"]),
                Paragraph(f"{item.hours_min:g}–{item.hours_max:g} h", STYLES["cell"]),
                Paragraph(f"{_money(item.cost_min)}–{_money(item.cost_max)}",
                          STYLES["cell"]),
            ])
        rows.append([Paragraph("<b>Summe Phase</b>", STYLES["cell"]),
                     Paragraph(f"<b>{phase.hours_min:g}–{phase.hours_max:g} h</b>",
                               STYLES["cell"]),
                     Paragraph(f"<b>{_money(phase.cost_min)}–"
                               f"{_money(phase.cost_max)}</b>", STYLES["cell"])])
        story.append(_table(rows, [CONTENT_WIDTH - 58 * mm, 25 * mm, 33 * mm]))
        story.append(Spacer(1, 8))

    cost = plan["cost"]
    story.append(_p("Kostenrahmen", "h3"))
    rows = [
        [Paragraph("<b>Position</b>", STYLES["cell"]),
         Paragraph(f"<b>von ({currency})</b>", STYLES["cell"]),
         Paragraph(f"<b>bis ({currency})</b>", STYLES["cell"])],
        [_p("Umsetzung", "cell"), _p(_money(cost["base_min"]), "cell"),
         _p(_money(cost["base_max"]), "cell")],
        [_p("Projektmanagement und QA", "cell"), _p(_money(cost["pm_min"]), "cell"),
         _p(_money(cost["pm_max"]), "cell")],
        [_p("Risikozuschlag", "cell"), _p(_money(cost["risk_min"]), "cell"),
         _p(_money(cost["risk_max"]), "cell")],
        [Paragraph("<b>Gesamt</b>", STYLES["cell"]),
         Paragraph(f'<b>{_money(cost["total_min"])}</b>', STYLES["cell"]),
         Paragraph(f'<b>{_money(cost["total_max"])}</b>', STYLES["cell"])],
    ]
    story.append(_table(rows, [CONTENT_WIDTH - 60 * mm, 30 * mm, 30 * mm]))
    story.append(_p("Alle Beträge netto, als Indikation auf Basis der hinterlegten "
                    "Stundensätze – kein Angebot.", "small"))


def _appendix(result: ScanResult, story: list) -> None:
    story.append(_p("Prüfumfang", "h2"))
    stack = result.stack
    rows = [[Paragraph("<b>Merkmal</b>", STYLES["cell"]),
             Paragraph("<b>Ergebnis</b>", STYLES["cell"])]]
    facts = [
        ("Ziel", result.target),
        ("Plattform", stack.platform + (f" / {stack.ecommerce}" if stack.ecommerce else "")),
        ("Server", stack.server or "nicht ermittelbar"),
        ("Geprüfte Seiten", str(len(result.pages))),
        ("Dauer", f"{result.duration_s:.0f} Sekunden"),
    ]
    for label, value in facts:
        rows.append([_p(label, "cell"), _p(str(value), "cell")])
    story.append(_table(rows, [45 * mm, CONTENT_WIDTH - 45 * mm]))

    if result.pages:
        story.append(_p("Analysierte Seiten", "h3"))
        for url in result.pages[:25]:
            story.append(_p(f"• {url}", "small"))
    if result.errors:
        story.append(_p("Hinweise aus dem Scan", "h3"))
        for error in result.errors[:10]:
            story.append(_p(f"• {error}", "small"))


def _decorate(canvas, doc) -> None:
    canvas.saveState()
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.4)
    canvas.line(MARGIN, MARGIN - 6, PAGE_WIDTH - MARGIN, MARGIN - 6)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(MARGIN, MARGIN - 15, doc.footer_left)
    canvas.drawRightString(PAGE_WIDTH - MARGIN, MARGIN - 15, f"Seite {doc.page}")
    canvas.restoreState()


def render_pdf(result: ScanResult, summary: dict, plan: dict, claude: dict,
               version: str = "1.0") -> bytes:
    """Setzt den Bericht als PDF und gibt die Datei als Bytes zurück."""
    buffer = BytesIO()
    domain = result.target.split("//")[-1].rstrip("/")
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=MARGIN, bottomMargin=MARGIN + 6,
        title=f"WebSecureAudit – {domain}",
        author="WebSecureAudit", subject="Website-Audit",
    )
    doc.footer_left = f"WebSecureAudit · {domain} · webaudit {version}"

    story: list = []
    _cover(result, summary, story)
    _scores(summary, story)
    _findings(result, story)
    _roadmap(plan, story)
    _appendix(result, story)

    doc.build(story, onFirstPage=_decorate, onLaterPages=_decorate)
    return buffer.getvalue()
