"""PDF-Ausweichweg für dieses Hosting – bewusst außerhalb von webaudit.

webaudit erzeugt PDF über den Druckpfad des Browsers (`report.html_zu_pdf`),
damit HTML und PDF dieselbe Vorlage teilen. Das ist die richtige Bauweise und
bleibt unangetastet.

Nur: Im Container von websecureaudit.de gibt es keinen Browser. Chromium fehlt
samt Systembibliotheken (libnss3, libgbm, libxkbcommon, libatk, libcups),
Cairo/Pango für WeasyPrint ebenso, und auf geteiltem Hosting lässt sich das
nicht nachinstallieren – geprüft, nicht vermutet. Ohne diesen Ausweg könnte
der Dienst überhaupt kein PDF verschicken.

Deshalb steht dieses zweite Layout hier bei der Landingpage und nicht im
Werkzeug: Es ist eine Eigenheit dieses Hostings, keine Eigenschaft von
webaudit. **Farben, Abstände und Aufbau folgen dem HTML-Report** – dieselben
Tokens aus `_tokens.css`, derselbe Ring aus sieben Schweregraden, dieselbe
Reihenfolge der Abschnitte. Wer beide nebeneinanderlegt, soll dasselbe
Dokument erkennen.
"""
from __future__ import annotations

import re
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (Flowable, KeepTogether, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

from webaudit.models import Category, ScanResult, Severity
from webaudit.report.html import _verdict_text

# --------------------------------------------------------------------------
# Farben aus _tokens.css. Werte gespiegelt, nicht neu erfunden.
# --------------------------------------------------------------------------
PLANE = colors.HexColor("#f9f9f7")
SURFACE = colors.HexColor("#fcfcfb")
SURFACE_2 = colors.HexColor("#f2f1ed")
INK = colors.HexColor("#0b0b0b")
INK_2 = colors.HexColor("#52514e")
INK_3 = colors.HexColor("#898781")
BORDER = colors.HexColor("#e0dfdb")
BORDER_SOFT = colors.HexColor("#efeeea")
ACCENT = colors.HexColor("#2a78d6")

SEVERITY_COLOR = {
    "blocker": "#d03b3b", "critical": "#d03b3b", "high": "#ec835a",
    "medium": "#fab219", "low": "#2a78d6", "conditional": "#4a3aa7",
    "info": "#898781", "ok": "#0ca30c",
}
# Hintergrund und Schrift der Kürzel – wie die .sev-* Klassen im Stylesheet.
SEVERITY_STIL = {
    "blocker": ("#fbeceb", "#a02020"), "critical": ("#fbeceb", "#a02020"),
    "high": ("#fdefe8", "#9a3f14"), "medium": ("#fdf3dd", "#7a5300"),
    "low": ("#e8f0fc", "#1a4f92"), "conditional": ("#eeecf9", "#4a3aa7"),
    "info": ("#f2f1ed", "#52514e"), "ok": ("#e7f6e7", "#006300"),
}
# Der HTML-Report setzt zusätzlich ein Symbol vor die Schwere. Im PDF steht
# nur das Wort: Helvetica hat für ⛔ und • keine Zeichen, und ein leerer
# Kasten als Warnzeichen ist schlechter als gar keiner. Die Regel bleibt
# gewahrt – die Schwere steht ausgeschrieben da, Farbe trägt sie nie allein.
LEGENDE = ["blocker", "critical", "high", "medium", "low", "conditional", "ok"]

PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 18 * mm
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN


def _style(name: str, size: float, leading: float, **kwargs) -> ParagraphStyle:
    return ParagraphStyle(name, fontName=kwargs.pop("font", "Helvetica"),
                          fontSize=size, leading=leading,
                          textColor=kwargs.pop("color", INK_2), **kwargs)


STYLES = {
    "eyebrow": _style("eyebrow", 8, 11, color=INK_3, spaceAfter=3),
    "title": _style("title", 23, 27, font="Helvetica-Bold", color=INK, spaceAfter=4),
    "meta": _style("meta", 8.5, 12, color=INK_3, spaceAfter=14),
    "h2": _style("h2", 15, 19, font="Helvetica-Bold", color=INK,
                 spaceBefore=18, spaceAfter=7),
    "h3": _style("h3", 11, 14, font="Helvetica-Bold", color=INK,
                 spaceBefore=12, spaceAfter=3),
    "body": _style("body", 9.5, 13.5, spaceAfter=4),
    "sub": _style("sub", 8.5, 12, color=INK_3, spaceAfter=4),
    "cell": _style("cell", 9, 12),
    "cell_bold": _style("cell_bold", 9, 12, font="Helvetica-Bold", color=INK),
    "score": _style("score", 40, 44, font="Helvetica-Bold", color=INK, alignment=1),
    "score_of": _style("score_of", 8.5, 11, alignment=1, color=INK_3),
    "grade": _style("grade", 10, 13, alignment=1, font="Helvetica-Bold", color=INK),
    "tile_k": _style("tile_k", 8, 10, color=INK_2),
    "tile_v": _style("tile_v", 17, 20, font="Helvetica-Bold", color=INK),
}


def _inline(text: str) -> str:
    """Escapt Fremdtext und übersetzt die kleine Markdown-Teilmenge."""
    out = escape(text or "")
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"`([^`]+)`", r'<font face="Courier">\1</font>', out)
    out = re.sub(r"(?<!\w)(https?://[A-Za-z0-9._~:/?#\[\]@!$&amp;'()*+,;=%-]+)",
                 r'<link href="\1" color="#2a78d6">\1</link>', out)
    return out


def _p(text: str, style: str = "body") -> Paragraph:
    return Paragraph(_inline(text), STYLES[style])


def _chip(severity: Severity) -> str:
    hintergrund, schrift = SEVERITY_STIL.get(severity.key, ("#f2f1ed", "#52514e"))
    return (f'<font backColor="{hintergrund}" color="{schrift}" size="7.5"> '
            f'{escape(severity.label_de.upper())} </font>')


def _money(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


class Ring(Flowable):
    """Der Ring aus dem Überblick: sieben Schweregrade, Note in der Mitte.

    Gezeichnet statt gerechnet: ReportLab kennt keine Kreisdiagramme, die
    ohne Zusatzpaket auskommen. Die Aufteilung folgt derselben Logik wie im
    HTML-Report – Anteil an allen Befunden, kleine Lücke dazwischen.
    """

    def __init__(self, counts: dict, punkte: int, note: str, groesse: float = 46 * mm):
        super().__init__()
        self.counts = counts
        self.punkte = punkte
        self.note = note
        self.width = self.height = groesse

    def draw(self):
        canv = self.canv
        mitte = self.width / 2
        aussen = self.width / 2
        staerke = self.width * 0.16
        radius = aussen - staerke / 2

        gesamt = sum(self.counts.get(k, 0) for k in LEGENDE)
        canv.saveState()
        canv.setLineWidth(staerke)
        canv.setLineCap(0)
        # Grundring
        canv.setStrokeColor(SURFACE_2)
        canv.circle(mitte, mitte, radius, stroke=1, fill=0)

        if gesamt:
            start = 90.0            # oben beginnen
            for key in LEGENDE:
                anzahl = self.counts.get(key, 0)
                if not anzahl:
                    continue
                bogen = anzahl / gesamt * 360.0
                canv.setStrokeColor(colors.HexColor(SEVERITY_COLOR[key]))
                pfad = canv.beginPath()
                # Negativer Bogen: im Uhrzeigersinn, wie im HTML-Ring.
                pfad.arc(mitte - radius, mitte - radius, mitte + radius,
                         mitte + radius, start, -max(bogen - 1.5, 0.6))
                canv.drawPath(pfad, stroke=1, fill=0)
                start -= bogen
        canv.restoreState()

        canv.setFillColor(INK)
        canv.setFont("Helvetica-Bold", self.width * 0.30)
        canv.drawCentredString(mitte, mitte + self.width * 0.02, str(self.punkte))
        canv.setFillColor(INK_3)
        canv.setFont("Helvetica", self.width * 0.09)
        canv.drawCentredString(mitte, mitte - self.width * 0.14, "von 100")
        canv.setFillColor(INK)
        canv.setFont("Helvetica-Bold", self.width * 0.10)
        canv.drawCentredString(mitte, mitte - self.width * 0.28, f"Note {self.note}")


class Balken(Flowable):
    """Der Fortschrittsbalken der Bereichswertung."""

    def __init__(self, wert: int, breite: float, farbe: str):
        super().__init__()
        self.wert = max(0, min(100, wert))
        self.width = breite
        self.height = 4
        self.farbe = farbe

    def draw(self):
        canv = self.canv
        canv.setFillColor(SURFACE_2)
        canv.roundRect(0, 0, self.width, self.height, 2, stroke=0, fill=1)
        if self.wert:
            canv.setFillColor(colors.HexColor(self.farbe))
            canv.roundRect(0, 0, self.width * self.wert / 100, self.height, 2,
                           stroke=0, fill=1)


def _score_farbe(wert: int) -> str:
    if wert >= 85:
        return "#0ca30c"
    if wert >= 70:
        return "#7cb342"
    if wert >= 50:
        return "#fab219"
    if wert >= 30:
        return "#ec835a"
    return "#d03b3b"


def _karte(inhalt: list, farbe=BORDER, fuellung=SURFACE, links: str = "") -> Table:
    """Ein Kasten wie die `.karte`/`.verdict`-Flächen im HTML-Report."""
    tabelle = Table([[inhalt]], colWidths=[CONTENT_WIDTH])
    stil = [
        ("BOX", (0, 0), (-1, -1), 0.6, farbe),
        ("BACKGROUND", (0, 0), (-1, -1), fuellung),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]
    if links:
        stil.append(("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(links)))
    tabelle.setStyle(TableStyle(stil))
    return tabelle


def _tabelle(daten: list[list], breiten: list[float], kopf: bool = True) -> Table:
    tabelle = Table(daten, colWidths=breiten, hAlign="LEFT", repeatRows=1 if kopf else 0)
    stil = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, BORDER_SOFT),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]
    if kopf:
        stil += [("LINEBELOW", (0, 0), (-1, 0), 0.8, INK)]
    tabelle.setStyle(TableStyle(stil))
    return tabelle


# --------------------------------------------------------------------------
# Abschnitte – Reihenfolge wie im HTML-Report
# --------------------------------------------------------------------------

def _kopf(result: ScanResult, story: list) -> None:
    domain = result.target.split("//")[-1].rstrip("/")
    name = result.meta.get("site_name") or domain
    story.append(_p("Website-Audit · Prüfbericht", "eyebrow"))
    story.append(_p(name, "title"))
    seiten = result.meta.get("pages_scanned", len(result.pages))
    story.append(Paragraph(
        f"<b>{escape(result.target)}</b> &nbsp;·&nbsp; "
        f"{escape((result.started_at or '')[:10])} um "
        f"{escape((result.started_at or '')[11:16])} Uhr &nbsp;·&nbsp; "
        f"{seiten} Seiten", STYLES["meta"]))


def _ueberblick(result: ScanResult, summary: dict, story: list) -> None:
    story.append(_p("Überblick", "h2"))

    counts = summary["counts"]
    rechts = [_p(_verdict_text(result, summary), "body"), Spacer(1, 6)]
    balkenbreite = CONTENT_WIDTH - 62 * mm - 30 * mm
    for gruppe in summary.get("groups", {}).values():
        farbe = _score_farbe(gruppe["score"])
        zeile = Table(
            [[Paragraph(escape(gruppe["label"]), STYLES["cell"]),
              Paragraph(f'<b>{gruppe["score"]}</b>', STYLES["cell"])],
             [Balken(gruppe["score"], balkenbreite, farbe), ""]],
            colWidths=[balkenbreite - 18, 18])
        zeile.setStyle(TableStyle([
            ("SPAN", (0, 1), (1, 1)),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 7),
            ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ]))
        rechts.append(zeile)

    ring = Ring(counts, summary["overall"], str(summary["grade"]))
    oben = Table([[ring, rechts]], colWidths=[62 * mm, CONTENT_WIDTH - 62 * mm])
    oben.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (0, 0), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(_karte([oben]))

    # Legende: jede Schwere mit Zahl, Wort und Farbe.
    felder = []
    for key in LEGENDE:
        sev = Severity.from_key(key)
        felder.append(Paragraph(
            f'{_chip(sev)} <b>{counts.get(key, 0)}</b>', STYLES["cell"]))
    legende = Table([felder], colWidths=[CONTENT_WIDTH / len(felder)] * len(felder))
    legende.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(legende)


def _freigabe(result: ScanResult, story: list) -> None:
    gate = result.gate
    if gate is None:
        return
    farbe = getattr(gate, "color", "#898781")
    inhalt = [
        _p("Freigabeentscheidung", "eyebrow"),
        Paragraph(f'<b>{escape(gate.label)}</b>', STYLES["h3"]),
    ]
    for grund in getattr(gate, "reasons", [])[:8]:
        inhalt.append(Paragraph(f"• {_inline(grund)}", STYLES["sub"]))

    kacheln = [
        ("Blocker", len(getattr(gate, "blockers", []))),
        ("Hoch, offen", len(getattr(gate, "high", []))),
        ("Offene Fragen", len(getattr(gate, "open_scope", []))),
        ("Nachweise offen", len(getattr(gate, "missing_evidence", []))),
    ]
    zeile = Table([[Paragraph(k, STYLES["tile_k"]) for k, _ in kacheln],
                   [Paragraph(str(v), STYLES["tile_v"]) for _, v in kacheln]],
                  colWidths=[(CONTENT_WIDTH - 30) / 4] * 4)
    zeile.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("TOPPADDING", (0, 1), (-1, 1), 0),
    ]))
    inhalt.append(zeile)
    story.append(Spacer(1, 10))
    story.append(_karte(inhalt, links=farbe))


def _befunde(result: ScanResult, story: list) -> None:
    story.append(PageBreak())
    story.append(_p("Befunde im Einzelnen", "h2"))
    story.append(_p("Jeder Befund nennt die Beobachtung, den Beleg aus dem Scan "
                    "und die empfohlene Maßnahme. Die Quellenangaben verweisen "
                    "auf die zugrunde liegende Norm oder Dokumentation.", "sub"))

    def sortierung(f):
        return (-f.severity.weight, f.id)

    for kategorie in Category:
        posten = sorted([f for f in result.findings
                         if f.category is kategorie and f.severity is not Severity.OK],
                        key=sortierung)
        if not posten:
            continue
        story.append(_p(kategorie.label_de, "h3"))
        for finding in posten:
            story.append(KeepTogether(_befund(finding)))


def _befund(finding) -> list:
    block: list = [
        Paragraph(f'{_chip(finding.severity)} &nbsp;<b>{escape(finding.title)}</b>'
                  f' <font color="#898781" size="7.5">{escape(finding.id)}</font>',
                  STYLES["body"]),
    ]
    if finding.summary:
        block.append(_p(finding.summary, "body"))
    for beleg in finding.evidence[:3]:
        block.append(Paragraph(
            f'<font face="Courier" size="8">{escape(beleg)}</font>', STYLES["sub"]))
    if finding.recommendation:
        block.append(Paragraph(f'<b>Maßnahme:</b> {_inline(finding.recommendation)}',
                               STYLES["body"]))
    if finding.manual_check:
        block.append(_p(f"Manuell zu prüfen: {finding.manual_check}", "sub"))
    hinweise = [f"Aufwand {finding.effort_hours[0]}–{finding.effort_hours[1]} h"]
    if finding.references:
        hinweise.append("Quelle: " + " · ".join(
            f'<link href="{escape(u)}" color="#2a78d6">{escape(u)}</link>'
            for u in finding.references[:3]))
    block.append(Paragraph(" &nbsp;·&nbsp; ".join(hinweise), STYLES["sub"]))
    block.append(Spacer(1, 7))
    return block


def _plan(plan: dict, story: list) -> None:
    story.append(PageBreak())
    story.append(_p("Phasenplan mit Kostenindikation", "h2"))
    waehrung = plan.get("currency", "EUR")

    for phase in plan["phases"]:
        if not phase.items:
            continue
        story.append(_p(f"{phase.name} – {phase.window}", "h3"))
        story.append(_p(phase.goal, "sub"))

        kacheln = [("Maßnahmen", str(len(phase.items))),
                   ("Aufwand", f"{phase.hours_min:g}–{phase.hours_max:g} h"),
                   ("Kosten", f"{_money(phase.cost_min)}–{_money(phase.cost_max)}")]
        kpi = Table([[Paragraph(k, STYLES["tile_k"]) for k, _ in kacheln],
                     [Paragraph(v, STYLES["tile_v"]) for _, v in kacheln]],
                    colWidths=[CONTENT_WIDTH / 3] * 3)
        kpi.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0),
                                 ("TOPPADDING", (0, 1), (-1, 1), 0)]))
        story.append(kpi)
        story.append(Spacer(1, 6))

        zeilen = [[Paragraph("<b>Maßnahme</b>", STYLES["cell"]),
                   Paragraph("<b>Stunden</b>", STYLES["cell"]),
                   Paragraph(f"<b>Kosten ({waehrung})</b>", STYLES["cell"])]]
        for posten in phase.items:
            finding = posten.finding
            text = [f'{_chip(finding.severity)} <b>{escape(finding.title)}</b>'
                    f' <font color="#898781" size="7.5">{escape(finding.id)}</font>']
            if finding.recommendation:
                text.append(_inline(finding.recommendation))
            if finding.references:
                text.append('<font size="7.5" color="#52514e">Quelle: ' + " · ".join(
                    f'<link href="{escape(u)}" color="#2a78d6">{escape(u)}</link>'
                    for u in finding.references[:2]) + "</font>")
            zeilen.append([
                Paragraph("<br/>".join(text), STYLES["cell"]),
                Paragraph(f"{posten.hours_min:g}–{posten.hours_max:g}", STYLES["cell"]),
                Paragraph(f"{_money(posten.cost_min)}–{_money(posten.cost_max)}",
                          STYLES["cell"]),
            ])
        zeilen.append([Paragraph("<b>Summe Phase</b>", STYLES["cell"]),
                       Paragraph(f"<b>{phase.hours_min:g}–{phase.hours_max:g}</b>",
                                 STYLES["cell"]),
                       Paragraph(f"<b>{_money(phase.cost_min)}–"
                                 f"{_money(phase.cost_max)}</b>", STYLES["cell"])])
        story.append(_tabelle(zeilen, [CONTENT_WIDTH - 55 * mm, 22 * mm, 33 * mm]))
        story.append(Spacer(1, 10))

    kosten = plan["cost"]
    story.append(_p("Kostenrahmen", "h3"))
    zeilen = [
        [Paragraph("<b>Position</b>", STYLES["cell"]),
         Paragraph(f"<b>von ({waehrung})</b>", STYLES["cell"]),
         Paragraph(f"<b>bis ({waehrung})</b>", STYLES["cell"])],
        [_p("Umsetzung", "cell"), _p(_money(kosten["base_min"]), "cell"),
         _p(_money(kosten["base_max"]), "cell")],
        [_p("Projektmanagement und QA", "cell"), _p(_money(kosten["pm_min"]), "cell"),
         _p(_money(kosten["pm_max"]), "cell")],
        [_p("Risikozuschlag", "cell"), _p(_money(kosten["risk_min"]), "cell"),
         _p(_money(kosten["risk_max"]), "cell")],
        [Paragraph("<b>Gesamt</b>", STYLES["cell_bold"]),
         Paragraph(f'<b>{_money(kosten["total_min"])}</b>', STYLES["cell_bold"]),
         Paragraph(f'<b>{_money(kosten["total_max"])}</b>', STYLES["cell_bold"])],
    ]
    story.append(_tabelle(zeilen, [CONTENT_WIDTH - 60 * mm, 30 * mm, 30 * mm]))
    story.append(_p("Alle Beträge netto, als Indikation auf Basis der hinterlegten "
                    "Stundensätze – kein Angebot.", "sub"))


def _anhang(result: ScanResult, story: list) -> None:
    story.append(_p("Prüfumfang", "h2"))
    stack = result.stack
    plattform = stack.platform + (f" / {stack.ecommerce}" if stack.ecommerce else "")
    zeilen = [[Paragraph("<b>Merkmal</b>", STYLES["cell"]),
               Paragraph("<b>Ergebnis</b>", STYLES["cell"])]]
    for label, wert in (("Ziel", result.target),
                        ("Plattform", plattform),
                        ("Server", stack.server or "nicht ermittelbar"),
                        ("Geprüfte Seiten", str(len(result.pages))),
                        ("Dauer", f"{result.duration_s:.0f} Sekunden")):
        zeilen.append([_p(label, "cell"), _p(str(wert), "cell")])
    story.append(_tabelle(zeilen, [45 * mm, CONTENT_WIDTH - 45 * mm]))

    if result.pages:
        story.append(_p("Analysierte Seiten", "h3"))
        for url in result.pages[:25]:
            story.append(_p(f"• {url}", "sub"))
    if result.errors:
        story.append(_p("Hinweise aus dem Scan", "h3"))
        for fehler in result.errors[:10]:
            story.append(_p(f"• {fehler}", "sub"))


def _seitenrahmen(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFillColor(PLANE)
    canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
    canvas.setStrokeColor(BORDER_SOFT)
    canvas.setLineWidth(0.4)
    canvas.line(MARGIN, MARGIN - 6, PAGE_WIDTH - MARGIN, MARGIN - 6)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(INK_3)
    canvas.drawString(MARGIN, MARGIN - 15, doc.footer_left)
    canvas.drawRightString(PAGE_WIDTH - MARGIN, MARGIN - 15, f"Seite {doc.page}")
    canvas.restoreState()


def render_pdf(result: ScanResult, summary: dict, plan: dict, claude: dict,
               version: str = "1.0") -> bytes:
    """Setzt den Bericht als PDF und gibt die Datei als Bytes zurück."""
    puffer = BytesIO()
    domain = result.target.split("//")[-1].rstrip("/")
    doc = SimpleDocTemplate(
        puffer, pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=MARGIN, bottomMargin=MARGIN + 6,
        title=f"Website-Audit – {result.meta.get('site_name') or domain}",
        author="websecureaudit", subject="Website-Audit",
    )
    doc.footer_left = f"websecureaudit · {domain} · webaudit {version}"

    story: list = []
    _kopf(result, story)
    _ueberblick(result, summary, story)
    _freigabe(result, story)
    _befunde(result, story)
    _plan(plan, story)
    _anhang(result, story)

    doc.build(story, onFirstPage=_seitenrahmen, onLaterPages=_seitenrahmen)
    return puffer.getvalue()
