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
from webaudit import einsteiger, vermarktung
from webaudit.report import belege, einordnung
from webaudit.sprachhilfen import plattform_name, plural
from webaudit.report import kosten as kosten_mod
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


def _chip(was) -> str:
    """Etikett eines Befunds (Klasse oder Schweregrad) oder eines Schweregrads."""
    if isinstance(was, Severity):
        key, label = was.key, was.label_de
    else:
        key, label = einordnung.etikett(was)
    hintergrund, schrift = SEVERITY_STIL.get(
        key, einordnung.STIL.get(key, ("#f2f1ed", "#52514e")))
    return (f'<font backColor="{hintergrund}" color="{schrift}" size="7.5"> '
            f'{escape(label.upper())} </font>')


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
    seiten = len(result.pages) or result.meta.get("pages_scanned", 0)
    story.append(Paragraph(
        f"<b>{escape(result.target)}</b> &nbsp;·&nbsp; "
        f"{escape((result.started_at or '')[:10])} um "
        f"{escape((result.started_at or '')[11:16])} Uhr &nbsp;·&nbsp; "
        f"{plural(seiten, 'Seite', 'Seiten')}", STYLES["meta"]))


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
        ("Offene Klärungen", len(getattr(gate, "conditionals", []))),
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


# Ampelfarben der PageSpeed-Stufen, gespiegelt aus report/html.py.
STUFEN_FARBE = {"gut": "#0ca30c", "mittel": "#fab219", "schlecht": "#d03b3b",
                "unbekannt": "#898781"}
STUFEN_STIL = {"gut": ("#e7f6e7", "#006300"), "mittel": ("#fdf3dd", "#7a5300"),
               "schlecht": ("#fbeceb", "#a02020"),
               "unbekannt": ("#f2f1ed", "#52514e")}


class Punktering(Flowable):
    """Der Lighthouse-Punktestand als Ringabschnitt.

    Nicht `Ring` wiederverwendet: Der zeigt die Verteilung von sieben
    Schweregraden. Hier ist es ein einzelner Anteil an hundert, und der
    Bogen soll die Ampelfarbe des Ergebnisses tragen.
    """

    def __init__(self, punkte: int, note: str, stufe: str, groesse: float = 34 * mm):
        super().__init__()
        self.punkte = max(0, min(100, int(punkte or 0)))
        self.note = note
        self.stufe = stufe
        self.width = self.height = groesse

    def draw(self):
        canv = self.canv
        mitte = self.width / 2
        staerke = self.width * 0.15
        radius = mitte - staerke / 2

        canv.saveState()
        canv.setLineWidth(staerke)
        canv.setLineCap(1)
        canv.setStrokeColor(SURFACE_2)
        canv.circle(mitte, mitte, radius, stroke=1, fill=0)
        if self.punkte:
            canv.setStrokeColor(
                colors.HexColor(STUFEN_FARBE.get(self.stufe, "#898781")))
            pfad = canv.beginPath()
            pfad.arc(mitte - radius, mitte - radius, mitte + radius,
                     mitte + radius, 90.0, -self.punkte / 100 * 360.0)
            canv.drawPath(pfad, stroke=1, fill=0)
        canv.restoreState()

        canv.setFillColor(INK)
        canv.setFont("Helvetica-Bold", self.width * 0.30)
        canv.drawCentredString(mitte, mitte + self.width * 0.02, str(self.punkte))
        canv.setFillColor(INK_3)
        canv.setFont("Helvetica", self.width * 0.09)
        canv.drawCentredString(mitte, mitte - self.width * 0.14, "von 100")
        canv.setFillColor(INK)
        canv.setFont("Helvetica-Bold", self.width * 0.095)
        canv.drawCentredString(mitte, mitte - self.width * 0.29, self.note or "")


class Torte(Flowable):
    """Ein Tortendiagramm für die Verteilung einer Core-Web-Vital-Metrik.

    Gefüllte Stücke statt eines Rings: Der Ring im Überblick zeigt die
    Befundverteilung, und zwei Ringe nebeneinander läsen sich als dasselbe.

    ReportLab bringt `wedge` mit – ein Zusatzpaket für Diagramme wäre für
    drei Kreisausschnitte nicht zu rechtfertigen.
    """

    def __init__(self, verteilung: list, kuerzel: str, wert: str,
                 groesse: float = 24 * mm):
        super().__init__()
        self.verteilung = [v for v in (verteilung or []) if v.get("anteil")]
        self.kuerzel = kuerzel
        self.wert = wert
        self.width = groesse
        self.height = groesse + 9 * mm      # Platz für Kürzel und Wert darunter

    def draw(self):
        canv = self.canv
        radius = self.width / 2
        mitte_x = radius
        mitte_y = self.height - radius
        gesamt = sum(v["anteil"] for v in self.verteilung)

        canv.saveState()
        if not gesamt:
            canv.setFillColor(SURFACE_2)
            canv.circle(mitte_x, mitte_y, radius, stroke=0, fill=1)
        else:
            start = 90.0                    # oben beginnen
            for v in self.verteilung:
                bogen = v["anteil"] / gesamt * 360.0
                if bogen >= 359.5:
                    # Ein Stueck deckt den ganzen Kreis. Als wedge bliebe die
                    # Radiuslinie von Anfang zu Ende sichtbar – ein Strich,
                    # der eine Trennung vortaeuscht, wo keine ist.
                    canv.setFillColor(
                        colors.HexColor(STUFEN_FARBE.get(v["stufe"], "#898781")))
                    canv.circle(mitte_x, mitte_y, radius, stroke=0, fill=1)
                    break
                canv.setFillColor(
                    colors.HexColor(STUFEN_FARBE.get(v["stufe"], "#898781")))
                canv.setStrokeColor(PLANE)
                canv.setLineWidth(0.7)
                # Negatives Ausmass: im Uhrzeigersinn, wie im HTML-Report.
                canv.wedge(mitte_x - radius, mitte_y - radius,
                           mitte_x + radius, mitte_y + radius,
                           start, -bogen, stroke=1, fill=1)
                start -= bogen
        canv.restoreState()

        canv.setFillColor(INK)
        canv.setFont("Helvetica-Bold", 8.5)
        canv.drawCentredString(mitte_x, mitte_y - radius - 5.0 * mm, self.kuerzel)
        canv.setFillColor(INK_2)
        canv.setFont("Helvetica", 8)
        canv.drawCentredString(mitte_x, mitte_y - radius - 8.2 * mm, self.wert)


def _stufe_chip(stufe: str, text: str) -> str:
    """Farbige Plakette wie `_chip`, nur für die drei PageSpeed-Stufen."""
    hintergrund, schrift = STUFEN_STIL.get(stufe, STUFEN_STIL["unbekannt"])
    return (f'<font backColor="{hintergrund}" color="{schrift}" size="7.5"> '
            f'{escape((text or "").upper())} </font>')


def _ladezeit(result: ScanResult, story: list) -> None:
    """Der PageSpeed-Abschnitt. Faellt weg, wenn nie gemessen wurde –
    alte Ergebnisdateien haben kein psi-Feld und muessen weiter rendern."""
    psi = result.meta.get("psi")
    if not psi:
        return

    story.append(PageBreak())
    story.append(_p("Ladezeit: Google PageSpeed Insights", "h2"))

    if not psi.get("abgerufen"):
        if not psi.get("schluessel_da"):
            grund = ("Für diese Auswertung wird ein Zugang zur "
                     "PageSpeed-Insights-Schnittstelle von Google benötigt. Er "
                     "war für diesen Lauf nicht hinterlegt – die "
                     "Performance-Angaben in diesem Bericht beruhen deshalb "
                     "allein auf dem, was sich am Server und am Markup ablesen "
                     "lässt: Antwortzeit, Kompression, Dokumentgröße, "
                     "Bildformate.")
        else:
            grund = psi.get("grund") or "Die Abfrage lieferte kein Ergebnis."
        story.append(_karte([_p("Nicht gemessen", "cell_bold"),
                             _p(grund, "sub")]))
        return

    story.append(_p(
        f"Gemessen am mobilen Abbild der Startseite mit Lighthouse "
        f"{psi.get('lighthouse_version') or '–'}. Google bewertet seit dem "
        f"Mobile-First-Index nach der mobilen Fassung – deshalb wird nur diese "
        f"abgefragt.", "sub"))

    erklaerung = (
        "<b>Zwei Messungen, die nicht dasselbe sind.</b> Der Punktestand links "
        "ist der Laborwert: eine einzelne Messung unter genormten Bedingungen – "
        "gedrosseltes Mobilfunknetz, Mittelklassegerät, leerer Cache. Er ist "
        "reproduzierbar und eignet sich, um Änderungen zu vergleichen.<br/><br/>"
        "Wonach Google tatsächlich rankt, sind die Felddaten: was echte "
        "Besucher in den letzten 28 Tagen erlebt haben. Weichen beide "
        "auseinander, gilt das Feld.")
    kopf = Table([[Punktering(psi.get("punkte") or 0, psi.get("note") or "",
                              psi.get("stufe") or "unbekannt"),
                   Paragraph(erklaerung, STYLES["body"])]],
                 colWidths=[40 * mm, CONTENT_WIDTH - 40 * mm])
    kopf.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (0, 0), 8),
        ("RIGHTPADDING", (1, 0), (1, 0), 0),
    ]))
    story.append(kopf)

    feld = psi.get("feld") or {}
    if feld.get("vorhanden") and feld.get("metriken"):
        story.append(_p("Core Web Vitals aus echtem Nutzerverkehr", "h3"))
        story.append(_p(
            f"Erhoben im Chrome UX Report über die letzten 28 Tage, gemessen an "
            f"{feld.get('herkunft') or 'der Domain'}. Jede Torte zeigt, wie sich "
            f"die Besucher auf die drei Bewertungsklassen verteilen – grün gut, "
            f"gelb verbesserungswürdig, rot schlecht. Das ist die Information, "
            f"die eine einzelne Zahl unterschlägt: Ein mittelmäßiger "
            f"Durchschnitt kann heißen, dass alle mittelmäßig laden, oder dass "
            f"die meisten sehr schnell laden und eine Minderheit sehr langsam. "
            f"Nur der zweite Fall hat eine klare Ursache."))

        torten = [Torte(m.get("verteilung"), m.get("kuerzel") or "",
                        m.get("anzeige") or "–") for m in feld["metriken"]]
        spalte = CONTENT_WIDTH / max(len(torten), 1)
        reihe = Table([torten], colWidths=[spalte] * len(torten))
        reihe.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ALIGN", (0, 0), (-1, -1), "CENTRE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(KeepTogether(reihe))

        zeilen = [["Metrik", "75. Perzentil", "Bewertung", "gut", "mittel", "schlecht"]]
        for m in feld["metriken"]:
            anteile = {v["stufe"]: v["anteil"] for v in (m.get("verteilung") or [])}
            zeilen.append([
                _p(m.get("label") or "", "cell"),
                _p(m.get("anzeige") or "–", "cell"),
                Paragraph(_stufe_chip(m.get("stufe", "unbekannt"), m.get("note")),
                          STYLES["cell"]),
                _p(f"{anteile.get('gut', 0)} %", "cell"),
                _p(f"{anteile.get('mittel', 0)} %", "cell"),
                _p(f"{anteile.get('schlecht', 0)} %", "cell"),
            ])
        story.append(_tabelle(
            zeilen, [CONTENT_WIDTH * a for a in (0.32, 0.15, 0.23, 0.10, 0.10, 0.10)]))
        story.append(_p(
            "Der ausgewiesene Wert ist das 75. Perzentil: drei von vier Aufrufen "
            "waren mindestens so schnell. Google nimmt bewusst nicht den "
            "Durchschnitt – der verdeckt genau die langsamen Aufrufe, um die es "
            "geht.", "sub"))
    else:
        story.append(_p("Core Web Vitals aus echtem Nutzerverkehr", "h3"))
        story.append(_karte([_p(
            "**Keine Felddaten verfügbar.** Google veröffentlicht die Core "
            "Web Vitals aus echtem Verkehr erst ab einer Mindestzahl von "
            "Aufrufen, damit sich daraus keine einzelnen Personen ableiten "
            "lassen. Für diese Domain reicht der Verkehr nicht. Das ist keine "
            "schlechte Note, sondern eine Auskunft über die Datenlage – es "
            "bleibt der Laborwert unten.")]))

    if psi.get("labor"):
        story.append(_p("Laborwerte im Einzelnen", "h3"))
        zeilen = [["Metrik", "Wert", "Bewertung", "Was sie misst"]]
        for m in psi["labor"]:
            zeilen.append([
                Paragraph(f'<b>{escape(m.get("kuerzel") or "")}</b> – '
                          f'{escape(m.get("label") or "")}', STYLES["cell"]),
                _p(m.get("anzeige") or "–", "cell"),
                Paragraph(_stufe_chip(m.get("stufe", "unbekannt"), m.get("note")),
                          STYLES["cell"]),
                _p(m.get("erklaerung") or "", "cell"),
            ])
        story.append(_tabelle(
            zeilen, [CONTENT_WIDTH * a for a in (0.27, 0.11, 0.20, 0.42)]))

    massnahmen = psi.get("massnahmen") or {}
    if massnahmen.get("posten"):
        story.append(_p("Einzelmaßnahmen mit beziffertem Zeitgewinn", "h3"))
        story.append(_p(
            f"Lighthouse beziffert, was jede Maßnahme einspart. Die Summe von "
            f"rund {massnahmen.get('summe_s', 0)} s ist eine Obergrenze – die "
            f"Posten überschneiden sich teilweise, weil dieselbe Datei in "
            f"mehreren Zeilen auftauchen kann. Von oben nach unten abarbeiten; "
            f"die ersten zwei bis drei machen erfahrungsgemäß den Großteil aus."))
        zeilen = [["Maßnahme", "Zeitgewinn", "Volumen", "Worum es geht"]]
        for posten in massnahmen["posten"]:
            zeilen.append([
                _p(posten.get("titel") or "", "cell"),
                _p(f"{posten.get('sekunden', 0)} s", "cell"),
                _p(f"{posten['kb']} KB" if posten.get("kb") else "–", "cell"),
                _p(posten.get("beschreibung") or "", "cell"),
            ])
        story.append(_tabelle(
            zeilen, [CONTENT_WIDTH * a for a in (0.29, 0.13, 0.12, 0.46)]))
    else:
        story.append(_p("Einzelmaßnahmen", "h3"))
        story.append(_p(
            "Lighthouse hat keine Einzelmaßnahme gefunden, die mehr als eine "
            "Sechstelsekunde einspart. Unterhalb dieser Schwelle lohnt der "
            "Aufwand in aller Regel nicht."))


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
                         if f.category is kategorie and f.severity is not Severity.OK
                         and f.klasse != "manual_check"],
                        key=sortierung)
        if not posten:
            continue
        story.append(_p(kategorie.label_de, "h3"))
        for finding in posten:
            story.append(KeepTogether(_befund(finding, result)))

    liste = [f for f in einordnung.checkliste(result.findings)
             if f.severity is not Severity.OK]
    if liste:
        story.append(_p("Checkliste & Nachweise", "h3"))
        story.append(_p(
            "Was sich von außen nicht prüfen lässt: Dokumente, Session-Handling, "
            "ein zweiter Faktor hinter dem Login. Diese Punkte haben keinen "
            "Schweregrad und fließen weder in die Note noch in den "
            "Umsetzungs-Kostenrahmen.", "sub"))
        for finding in liste:
            story.append(KeepTogether(_befund(finding, result)))


def _befund(finding, result: ScanResult | None = None) -> list:
    block: list = [
        Paragraph(f'{_chip(finding)} &nbsp;<b>{escape(finding.title)}</b>'
                  f' <font color="#898781" size="7.5">{escape(finding.id)}</font>',
                  STYLES["body"]),
    ]
    if finding.summary:
        block.append(_p(finding.summary, "body"))
    for beleg in belege.sichtbar(finding):
        block.append(Paragraph(
            f'<font face="Courier" size="8">{escape(beleg)}</font>', STYLES["sub"]))
    if finding.recommendation:
        block.append(Paragraph(f'<b>Maßnahme:</b> {_inline(finding.recommendation)}',
                               STYLES["body"]))
    if finding.manual_check:
        block.append(_p(f"Manuell zu prüfen: {finding.manual_check}", "sub"))
    if result is not None and result.meta.get("modus") == "einsteiger":
        block += _einsteiger(finding, result)
    hinweise = [einordnung.aufwand_text(finding)]
    if finding.references:
        hinweise.append("Quelle: " + " · ".join(
            f'<link href="{escape(u)}" color="#2a78d6">{escape(u)}</link>'
            for u in finding.references[:3]))
    block.append(Paragraph(" &nbsp;·&nbsp; ".join(hinweise), STYLES["sub"]))
    block.append(Spacer(1, 7))
    return block


def _einsteiger(finding, result: ScanResult) -> list:
    """Einsteiger-Modus: in einfachen Worten, Schritt für Schritt, mit Prompt."""
    e = einsteiger.erklaerung(finding, result.stack)
    teile = [
        Paragraph(f"<b>Was heißt das?</b> {escape(e.was)}", STYLES["body"]),
        Paragraph(f"<b>Warum ist das wichtig?</b> {escape(e.warum)}", STYLES["body"]),
    ]
    schritte = einsteiger.schritte(finding, result.stack)
    if schritte:
        teile.append(Paragraph("<b>So gehst du vor</b>", STYLES["body"]))
        for nr, schritt in enumerate(schritte, 1):
            teile.append(Paragraph(f"{nr}. {escape(schritt)}", STYLES["sub"]))
    prompt = einsteiger.prompt(finding, result.stack, result.target)
    teile.append(Paragraph("<b>Prompt für ChatGPT oder Claude</b> (kopieren und "
                           "einfügen)", STYLES["body"]))
    teile.append(Paragraph(
        f'<font face="Courier" size="7.5">'
        f'{escape(prompt).replace(chr(10), "<br/>")}</font>', STYLES["sub"]))
    return teile


def _angebot(story: list, kurz: bool = False) -> None:
    """CTA aus der Konfiguration – nach dem Kostenrahmen ausführlich, am Ende kurz."""
    v = vermarktung.laden()
    if not v.aktiv:
        return
    inhalt: list = []
    if not kurz:
        inhalt.append(_p(v.titel, "cell_bold"))
        inhalt.append(_p(v.text, "sub"))
        if v.pakete:
            zeilen = [[Paragraph(f"<b>{escape(p.name)}</b>", STYLES["cell"]),
                       Paragraph(escape(p.inhalt), STYLES["cell"]),
                       Paragraph(f"<b>{escape(p.preis)}</b>", STYLES["cell"])]
                      for p in v.pakete]
            inhalt.append(_tabelle(zeilen, [35 * mm, CONTENT_WIDTH - 85 * mm, 26 * mm]))
    else:
        inhalt.append(_p(v.retest, "sub"))
    links = [f'<link href="{escape(v.kontakt_url)}" color="#2a78d6">'
             f'{escape(v.kontakt_text)}</link>']
    if v.termin_url:
        links.append(f'<link href="{escape(v.termin_url)}" color="#2a78d6">'
                     f'{escape(v.termin_text)}</link>')
    links.append(f'<link href="{escape(v.marke_url)}" color="#2a78d6">'
                 f'{escape(v.marke_kurz)}</link>')
    inhalt.append(Paragraph(" &nbsp;·&nbsp; ".join(links), STYLES["body"]))
    story.append(Spacer(1, 8))
    story.append(KeepTogether(_karte(inhalt, links="#2a78d6")))


def _glossar(result: ScanResult, story: list) -> None:
    if result.meta.get("modus") != "einsteiger":
        return
    begriffe = einsteiger.glossar(result.findings)
    if not begriffe:
        return
    story.append(PageBreak())
    story.append(_p("Glossar", "h2"))
    for begriff, erklaerung in begriffe:
        story.append(Paragraph(f"<b>{escape(begriff)}</b> – {escape(erklaerung)}",
                               STYLES["body"]))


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
            text = [f'{_chip(finding.severity)} <b>{escape(kosten_mod.posten_titel(finding))}</b>'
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

    kopf = _p("Kostenrahmen", "h3")
    zeilen = [
        [Paragraph("<b>Position</b>", STYLES["cell"]),
         Paragraph(f"<b>von ({waehrung})</b>", STYLES["cell"]),
         Paragraph(f"<b>bis ({waehrung})</b>", STYLES["cell"])],
    ]
    for z in kosten_mod.zeilen(plan):
        stil = "cell_bold" if z["art"] == "summe" else "cell"
        fett = (lambda t: f"<b>{t}</b>") if z["art"] == "summe" else (lambda t: t)
        grau = z["art"] in ("optional", "info")
        label = escape(z["label"])
        zeilen.append([
            Paragraph(f'<font color="#52514e">{label}</font>' if grau else fett(label),
                      STYLES[stil]),
            Paragraph(fett(_money(z["von"])), STYLES[stil]),
            Paragraph(fett(_money(z["bis"])), STYLES[stil])])
    story.append(KeepTogether([
        kopf, _tabelle(zeilen, [CONTENT_WIDTH - 60 * mm, 30 * mm, 30 * mm]),
        _p(kosten_mod.formel(plan), "sub")]))
    _angebot(story)


def _anhang(result: ScanResult, story: list) -> None:
    story.append(_p("Prüfumfang", "h2"))
    stack = result.stack
    plattform = plattform_name(stack)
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
    lang = belege.anhang(result.findings)
    if lang:
        story.append(_p("Vollständige Belege", "h3"))
        for finding in lang:
            story.append(Paragraph(
                f'<b>{escape(finding.title)}</b> <font color="#898781" '
                f'size="7.5">{escape(finding.id)}</font>', STYLES["body"]))
            for beleg in finding.evidence:
                story.append(Paragraph(
                    f'<font face="Courier" size="8">{escape(beleg)}</font>',
                    STYLES["sub"]))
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
    v = vermarktung.laden()
    doc.footer_left = f"{v.marke} · {v.marke_kurz} · {domain} · webaudit {version}"

    story: list = []
    _kopf(result, story)
    _ueberblick(result, summary, story)
    _freigabe(result, story)
    _ladezeit(result, story)
    _befunde(result, story)
    _plan(plan, story)
    _glossar(result, story)
    _anhang(result, story)
    _angebot(story, kurz=True)

    doc.build(story, onFirstPage=_seitenrahmen, onLaterPages=_seitenrahmen)
    return puffer.getvalue()
