"""Berichte aus dem Archiv holen, vergleichen und darstellen (AP 7).

Der eigentliche Grund, warum jemand wiederkommt, ist nicht die Liste der
Berichte, sondern der **Vergleich**: Was ist neu, was ist behoben, was steht
unverändert da. Genau das leistet dieses Modul.

Weil AP 1 das Ergebnis und nicht die fertige Datei ablegt, entsteht der
Bericht hier jedes Mal neu – aus der aktuellen Vorlage, mit den Stundensätzen
von damals.
"""
from __future__ import annotations

import logging
import tempfile
from pathlib import Path

import datenbank
import speicher

_LOG = logging.getLogger("portal.berichte")


def _laden(domain: str, lauf_id: str):
    return speicher.laden(domain, lauf_id)


def zugriff_pruefen(konto_id: int, lauf_id: str) -> dict:
    """Gibt den Lauf zurück – oder wirft, wenn er nicht zum Konto gehört."""
    with datenbank.sitzung() as sitzung:
        lauf = (sitzung.query(datenbank.Lauf)
                .filter(datenbank.Lauf.lauf_id == lauf_id,
                        datenbank.Lauf.konto_id == konto_id).first())
        if lauf is None:
            raise PermissionError("Dieser Bericht gehört nicht zu deinem Konto.")
        return {"lauf_id": lauf.lauf_id, "domain": lauf.domain_name,
                "zeitpunkt": lauf.zeitpunkt, "punkte": lauf.punkte,
                "note": lauf.note, "urteil": lauf.urteil}


def laeufe(konto_id: int, domain: str | None = None, limit: int = 100) -> list[dict]:
    with datenbank.sitzung() as sitzung:
        abfrage = (sitzung.query(datenbank.Lauf)
                   .filter(datenbank.Lauf.konto_id == konto_id))
        if domain:
            abfrage = abfrage.filter(datenbank.Lauf.domain_name == domain)
        zeilen = (abfrage.order_by(datenbank.Lauf.zeitpunkt.desc())
                  .limit(limit).all())
        return [{"lauf_id": z.lauf_id, "domain": z.domain_name,
                 "zeitpunkt": z.zeitpunkt, "punkte": z.punkte, "note": z.note,
                 "urteil": z.urteil, "befunde": z.befunde,
                 "blocker": z.blocker, "hoch": z.hoch, "mittel": z.mittel,
                 "niedrig": z.niedrig} for z in zeilen]


def befunde(domain: str, lauf_id: str) -> dict:
    """Ein Lauf, aufgeschlüsselt nach Kategorien – die Baumansicht."""
    from webaudit import scoring
    from webaudit.models import Category, Severity

    ergebnis, rates = _laden(domain, lauf_id)
    summary = scoring.summarize(ergebnis)

    def darstellen(f, kategorie=None):
        return {
            "id": f.id, "titel": f.title, "schwere": f.severity.key,
            "schwere_label": f.severity.label_de, "zusammenfassung": f.summary,
            "empfehlung": f.recommendation, "belege": f.evidence[:3],
            "quellen": f.references[:4],
            "aufwand": f"{f.effort_hours[0]}–{f.effort_hours[1]} h",
            "manuell": f.manual_check,
            "bereich": (kategorie or f.category).label_de,
        }

    kategorien = []
    for kategorie in Category:
        treffer = [f for f in ergebnis.findings
                   if f.category is kategorie and f.severity is not Severity.OK]
        if not treffer:
            continue
        treffer.sort(key=lambda f: (-f.severity.weight, f.id))
        kategorien.append({
            "key": kategorie.key,
            "label": kategorie.label_de,
            "anzahl": len(treffer),
            "befunde": [darstellen(f, kategorie) for f in treffer],
        })

    # Quer ueber alle Bereiche, nach Schwere sortiert. Das ist die Sicht, die
    # entsteht, wenn jemand auf einen Schweregrad klickt: Wer wissen will, was
    # zuerst dran ist, denkt in Dringlichkeit und nicht in Bereichen.
    SCHWEREN = [Severity.BLOCKER, Severity.CRITICAL, Severity.HIGH,
                Severity.MEDIUM, Severity.LOW, Severity.CONDITIONAL,
                Severity.INFO]
    nach_schwere = []
    for schwere in SCHWEREN:
        treffer = [f for f in ergebnis.findings if f.severity is schwere]
        if not treffer:
            continue
        treffer.sort(key=lambda f: (f.category.key, f.id))
        nach_schwere.append({
            "key": schwere.key,
            "label": schwere.label_de,
            "anzahl": len(treffer),
            "befunde": [darstellen(f) for f in treffer],
        })
    # Die PageSpeed-Zahlen kommen fertig aufbereitet aus dem Werkzeug –
    # dieselbe Funktion, die den HTML-Report zeichnet. Zwei Implementierungen
    # derselben Torte wuerden frueher oder spaeter auseinanderlaufen.
    from webaudit.report.html import psi_aufbereiten
    psi = psi_aufbereiten(ergebnis.meta.get("psi"))

    return {"ergebnis": ergebnis, "summary": summary, "kategorien": kategorien,
            "nach_schwere": nach_schwere, "psi": psi,
            "urteil": (ergebnis.gate.verdict if ergebnis.gate else None),
            "urteil_label": (ergebnis.gate.label if ergebnis.gate else None),
            "gruende": (ergebnis.gate.reasons if ergebnis.gate else [])}


def vergleich(domain: str, alt_id: str, neu_id: str) -> dict:
    """Stellt zwei Läufe gegenüber: neu, behoben, unverändert.

    Verglichen wird über die Befund-ID, nicht über den Titel: Titel dürfen
    sich ändern, ohne dass aus einem Befund ein anderer wird.
    """
    alt, _ = _laden(domain, alt_id)
    neu, _ = _laden(domain, neu_id)
    from webaudit import scoring
    from webaudit.models import Severity

    def offene(ergebnis):
        return {f.id: f for f in ergebnis.findings
                if f.severity is not Severity.OK}

    alt_offen, neu_offen = offene(alt), offene(neu)

    def darstellen(f):
        return {"id": f.id, "titel": f.title, "schwere": f.severity.key,
                "schwere_label": f.severity.label_de,
                "kategorie": f.category.label_de}

    neu_dazu = [darstellen(f) for i, f in neu_offen.items() if i not in alt_offen]
    behoben = [darstellen(f) for i, f in alt_offen.items() if i not in neu_offen]
    geblieben = [darstellen(f) for i, f in neu_offen.items() if i in alt_offen]
    for liste in (neu_dazu, behoben, geblieben):
        liste.sort(key=lambda e: e["titel"])

    return {
        "alt": {"id": alt_id, "zeit": alt.started_at,
                "punkte": scoring.summarize(alt)["overall"]},
        "neu": {"id": neu_id, "zeit": neu.started_at,
                "punkte": scoring.summarize(neu)["overall"]},
        "neu_dazu": neu_dazu, "behoben": behoben, "geblieben": geblieben,
    }


def _rendern(domain: str, lauf_id: str, als_pdf: bool):
    from webaudit import __version__, claudeplan, scoring
    from webaudit.report import render_html
    from webaudit.roadmap import build as build_roadmap

    ergebnis, rates = _laden(domain, lauf_id)
    summary = scoring.summarize(ergebnis)
    plan = build_roadmap(ergebnis, rates)
    with tempfile.TemporaryDirectory(prefix="bericht-") as tmp:
        claude = claudeplan.generate(ergebnis, plan, Path(tmp))
        if not als_pdf:
            return render_html(ergebnis, summary, plan, claude, __version__)
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from pdf_fallback import render_pdf
        from webaudit.report import PDFNichtVerfuegbar, html_zu_pdf

        html_pfad = Path(tmp) / "bericht.html"
        pdf_pfad = Path(tmp) / "bericht.pdf"
        html_pfad.write_text(render_html(ergebnis, summary, plan, claude,
                                         __version__), encoding="utf-8")
        try:
            return html_zu_pdf(html_pfad, pdf_pfad).read_bytes()
        except (PDFNichtVerfuegbar, FileNotFoundError):
            return render_pdf(ergebnis, summary, plan, claude, __version__)


def als_html(domain: str, lauf_id: str) -> str:
    return _rendern(domain, lauf_id, als_pdf=False)


def als_pdf(domain: str, lauf_id: str) -> bytes:
    return _rendern(domain, lauf_id, als_pdf=True)
