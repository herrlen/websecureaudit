"""Filter nach Schwere im Bericht.

Der Filter läuft im Browser, weil der Bericht eine einzelne Datei ist, die
auch offline und aus dem Mailanhang heraus funktionieren muss. Testbar ist
hier das Gerüst: dass jeder Befund seine Schwere trägt, dass die Chips
Knöpfe sind, dass Gruppen eine Hülle haben, die sich ausblenden lässt – und
dass beim Umbau keine Überschrift verlorengegangen ist.
"""
from __future__ import annotations

import re

from webaudit import claudeplan
from webaudit.config import Config
from webaudit.models import Category, Finding, ScanResult, Severity
from webaudit.report import render_html
from webaudit.roadmap import build as build_roadmap
from webaudit.scoring import summarize


def _bericht(tmp_path):
    result = ScanResult(target="https://beispiel.test/",
                        started_at="2026-08-22T10:00:00",
                        finished_at="2026-08-22T10:00:20")
    result.meta.update({"pages_scanned": 2, "requests": 9, "intel_notes": []})
    result.add(Finding(id="sec.hsts", title="HSTS fehlt",
                       category=Category.SECURITY, severity=Severity.HIGH))
    result.add(Finding(id="sec.csp", title="CSP fehlt",
                       category=Category.SECURITY, severity=Severity.MEDIUM))
    result.add(Finding(id="seo.title", title="Title zu lang",
                       category=Category.SEO, severity=Severity.LOW))
    plan = build_roadmap(result, Config().rates)
    info = claudeplan.generate(result, plan, tmp_path)
    return render_html(result, summarize(result), plan, info)


def test_chips_sind_knoepfe_mit_zustand(tmp_path):
    html = _bericht(tmp_path)
    assert 'id="sev-filter"' in html
    assert 'data-sev-filter="high"' in html
    assert 'aria-pressed="false"' in html
    # Ein Knopf, nicht ein Link: Ein Link, der die Seite nicht wechselt, ist
    # fuer Tastatur und Vorleseprogramm irrefuehrend.
    assert '<button type="button" class="chip chip-knopf"' in html


def test_schweregrade_ohne_befund_sind_abgeschaltet(tmp_path):
    """Ein Filter, der nichts findet, soll gar nicht erst anklickbar sein."""
    html = _bericht(tmp_path)
    knopf = re.search(r'<button[^>]*data-sev-filter="blocker"[^>]*>', html)
    assert knopf and "disabled" in knopf.group(0)
    treffer = re.search(r'<button[^>]*data-sev-filter="high"[^>]*>', html)
    assert treffer and "disabled" not in treffer.group(0)


def test_jeder_befund_traegt_seine_schwere(tmp_path):
    html = _bericht(tmp_path)
    assert 'data-sev="high"' in html
    assert 'data-sev="medium"' in html
    assert 'data-sev="low"' in html


def test_gruppen_haben_eine_huelle(tmp_path):
    """Ohne Hülle bliebe beim Filtern die Überschrift ohne Inhalt stehen."""
    html = _bericht(tmp_path)
    assert 'data-befundgruppe' in html
    assert html.count('class="befundgruppe"') >= 10


def test_ueberschriften_haben_den_umbau_ueberlebt(tmp_path):
    """Beim Verschieben ins Makro darf keine verlorengehen."""
    html = _bericht(tmp_path)
    for titel in ("Authentifizierung, Session und Zugriff",
                  "3a · Klassische Suchmaschinenoptimierung",
                  "3b · GEO – Sichtbarkeit in KI-Systemen",
                  "3c · GEO – geografische und mehrsprachige Ausrichtung",
                  "4b · Datenschutz (DSGVO)",
                  "4c · Pflichtangaben und Informationspflichten",
                  "4d · Barrierefreiheit / BFSG",
                  "5a · KI-Governance und AI Act",
                  "5b · KI-Sicherheit"):
        assert f"<h3>{titel}</h3>" in html, titel


def test_bedingte_ueberschriften_erscheinen_mit_ihren_befunden(tmp_path):
    """DSA, NIS2 und Backend stehen nur da, wenn es dort etwas gibt.

    Ohne Befund bleiben sie weg – das war schon vor dem Umbau so und soll
    so bleiben. Mit Befund muss die Überschrift wieder auftauchen.
    """
    ohne = _bericht(tmp_path)
    assert "4f · NIS2 / BSIG" not in ohne
    assert "4e · Digital Services Act" not in ohne
    assert "Backend (authentifizierter Scan)" not in ohne
    assert "<h3>Performance und Core Web Vitals</h3>" not in ohne

    result = ScanResult(target="https://beispiel.test/",
                        started_at="2026-08-22T10:00:00",
                        finished_at="2026-08-22T10:00:20")
    result.meta.update({"pages_scanned": 1, "requests": 3, "intel_notes": []})
    for kennung, kategorie in (("nis2.x", Category.NIS2),
                               ("dsa.x", Category.DSA),
                               ("perf.x", Category.PERFORMANCE),
                               ("backend.x", Category.BACKEND)):
        result.add(Finding(id=kennung, title=f"Befund {kennung}",
                           category=kategorie, severity=Severity.MEDIUM))
    plan = build_roadmap(result, Config().rates)
    info = claudeplan.generate(result, plan, tmp_path)
    mit = render_html(result, summarize(result), plan, info)
    assert "<h3>4f · NIS2 / BSIG</h3>" in mit
    assert "<h3>4e · Digital Services Act</h3>" in mit
    assert "<h3>Backend (authentifizierter Scan)</h3>" in mit
    assert "<h3>Performance und Core Web Vitals</h3>" in mit


def test_keine_ueberschrift_doppelt(tmp_path):
    """Beim Umbau darf keine sowohl davor als auch im Makro landen."""
    html = _bericht(tmp_path)
    for titel in ("Authentifizierung, Session und Zugriff",
                  "4b · Datenschutz (DSGVO)",
                  "5b · KI-Sicherheit"):
        assert html.count(f"<h3>{titel}</h3>") == 1, titel


def test_zuruecksetzen_ist_zunaechst_verborgen(tmp_path):
    html = _bericht(tmp_path)
    assert re.search(r'id="sev-alle"[^>]*hidden', html)
    assert re.search(r'id="sev-hinweis"[^>]*hidden', html)


def test_druck_zeigt_den_ganzen_bericht(tmp_path):
    """Gedruckt gilt der ganze Bericht, nicht die eingestellte Sicht."""
    html = _bericht(tmp_path)
    assert "details.finding[hidden] { display: block !important; }" in html
