"""Der PageSpeed-Abschnitt im Bericht: Torte, Tabellen, Fehlerfälle.

Der Abschnitt hat drei Zustände, und alle drei kommen in der Praxis vor:
gemessen mit Felddaten, gemessen ohne Felddaten (zu wenig Verkehr) und gar
nicht gemessen (kein Schlüssel oder Fehlschlag). Jeder davon muss etwas
Sinnvolles zeigen – ein leerer Abschnitt sähe aus wie ein Fehler.
"""
from __future__ import annotations

from webaudit import claudeplan
from webaudit.config import Config
from webaudit.models import Category, Finding, ScanResult, Severity
from webaudit.report import render_html
from webaudit.report.html import psi_aufbereiten, torten_stuecke
from webaudit.roadmap import build as build_roadmap
from webaudit.scoring import summarize


def _psi(feld=True, massnahmen=True):
    verteilung = [{"stufe": "gut", "label": "gut", "anteil": 72},
                  {"stufe": "mittel", "label": "verbesserungswürdig", "anteil": 20},
                  {"stufe": "schlecht", "label": "schlecht", "anteil": 8}]
    return {
        "abgerufen": True, "schluessel_da": True, "grund": "",
        "strategie": "mobile", "lighthouse_version": "13.4.1",
        "punkte": 64, "stufe": "mittel", "note": "verbesserungswürdig",
        "labor": [{"kennung": "largest-contentful-paint", "kuerzel": "LCP",
                   "label": "Größter Inhalt sichtbar", "erklaerung": "Wann der größte Block steht.",
                   "anzeige": "3,2 s", "wert": 3200, "einheit": "millisecond",
                   "stufe": "mittel", "note": "verbesserungswürdig"}],
        "feld": {"vorhanden": feld, "herkunft": "dieser Seite",
                 "urteil": "besteht nicht", "gesamt": "AVERAGE",
                 "metriken": ([{"schluessel": "LARGEST_CONTENTFUL_PAINT_MS",
                                "label": "LCP – größter Inhalt sichtbar",
                                "kuerzel": "LCP", "anzeige": "2,90 s",
                                "perzentil": 2900, "stufe": "mittel",
                                "note": "verbesserungswürdig", "schwelle_gut": 2500,
                                "verteilung": verteilung, "ist_vital": True}]
                              if feld else [])},
        "massnahmen": {"posten": ([{"kennung": "unused-css", "titel": "Ungenutztes CSS entfernen",
                                    "beschreibung": "Reduziert die Übertragung.",
                                    "sekunden": 1.2, "kb": 340}] if massnahmen else []),
                       "summe_s": 1.2 if massnahmen else 0.0},
    }


def _bericht(psi, tmp_path):
    result = ScanResult(target="https://beispiel.test/",
                        started_at="2026-08-21T10:00:00",
                        finished_at="2026-08-21T10:00:20")
    result.meta.update({"pages_scanned": 2, "requests": 9, "intel_notes": [],
                        "psi": psi})
    result.add(Finding(id="sec.hsts", title="HSTS fehlt", category=Category.SECURITY,
                       severity=Severity.HIGH))
    plan = build_roadmap(result, Config().rates)
    info = claudeplan.generate(result, plan, tmp_path)
    return render_html(result, summarize(result), plan, info)


# ------------------------------------------------------------------ Geometrie
def test_torte_ergibt_geschlossene_pfade():
    st = torten_stuecke([{"stufe": "gut", "anteil": 72},
                         {"stufe": "mittel", "anteil": 20},
                         {"stufe": "schlecht", "anteil": 8}])
    assert len(st) == 3
    for s in st:
        assert s["d"].startswith("M ") and s["d"].endswith("Z")
        assert "nan" not in s["d"].lower()


def test_ein_einziges_stueck_wird_ein_voller_kreis():
    """Ein 100-Prozent-Stück als Bogen haette Anfang gleich Ende – und waere
    damit unsichtbar. Das ist der Fall bei jeder schnellen Seite."""
    st = torten_stuecke([{"stufe": "gut", "anteil": 100}])
    assert len(st) == 1
    # Zwei Halbboegen statt einem: erkennbar an zwei A-Befehlen.
    assert st[0]["d"].count("A ") == 2


def test_leere_verteilung_ergibt_nichts():
    assert torten_stuecke([]) == []
    assert torten_stuecke([{"stufe": "gut", "anteil": 0}]) == []


def test_aufbereiten_laesst_die_messdaten_unberuehrt():
    """Farbwerte duerfen nicht in der abgelegten Ergebnisdatei landen."""
    import copy
    roh = _psi()
    vorher = copy.deepcopy(roh)
    psi_aufbereiten(roh)
    assert roh == vorher


# -------------------------------------------------------------------- Bericht
def test_abschnitt_zeigt_torte_und_werte(tmp_path):
    html = _bericht(_psi(), tmp_path)
    assert 'id="ladezeit"' in html
    assert "PageSpeed Insights" in html
    assert "64" in html                       # Lighthouse-Punkte
    assert "2,90 s" in html                   # Feldwert
    assert "72 %" in html and "20 %" in html  # Verteilung in der Tabelle
    assert "<path d=" in html                 # die Torte selbst
    assert "Ungenutztes CSS entfernen" in html


def test_ohne_felddaten_wird_das_erklaert_statt_verschwiegen(tmp_path):
    html = _bericht(_psi(feld=False), tmp_path)
    assert 'id="ladezeit"' in html
    assert "Keine Felddaten verfügbar" in html
    assert "keine schlechte Note" in html
    assert "3,2 s" in html                    # Laborwert bleibt


def test_ohne_schluessel_nennt_den_grund(tmp_path):
    html = _bericht({"abgerufen": False, "schluessel_da": False, "grund": "",
                     "strategie": "mobile"}, tmp_path)
    assert 'id="ladezeit"' in html
    assert "Nicht gemessen" in html
    assert "Zugang zur PageSpeed-Insights-Schnittstelle" in html


def test_fehlschlag_nennt_googles_grund(tmp_path):
    html = _bericht({"abgerufen": False, "schluessel_da": True,
                     "grund": "Google hat den Schlüssel abgelehnt (HTTP 403).",
                     "strategie": "mobile"}, tmp_path)
    assert "HTTP 403" in html


def test_ohne_psi_daten_faellt_der_abschnitt_weg(tmp_path):
    """Alte Ergebnisdateien haben kein psi-Feld. Sie muessen weiter rendern."""
    html = _bericht(None, tmp_path)
    assert 'id="ladezeit"' not in html
    assert "<h1>" in html                     # der Rest steht trotzdem


def test_navigation_verweist_auf_den_abschnitt(tmp_path):
    assert 'href="#ladezeit"' in _bericht(_psi(), tmp_path)


def test_feindlicher_inhalt_wird_auch_hier_escaped(tmp_path):
    """Googles Maßnahmentitel sind Fremdinhalt wie jeder andere."""
    psi = _psi()
    psi["massnahmen"]["posten"][0]["titel"] = "<script>alert(1)</script>"
    html = _bericht(psi, tmp_path)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


# ----------------------------------------------------------------------- Mail
def _mail(psi, tmp_path):
    from webaudit.report import render_email_html, render_email_text
    result = ScanResult(target="https://beispiel.test/",
                        started_at="2026-08-21T10:00:00",
                        finished_at="2026-08-21T10:00:20")
    result.meta.update({"pages_scanned": 2, "requests": 9, "intel_notes": [],
                        "psi": psi})
    result.add(Finding(id="sec.hsts", title="HSTS fehlt", category=Category.SECURITY,
                       severity=Severity.HIGH))
    plan = build_roadmap(result, Config().rates)
    info = claudeplan.generate(result, plan, tmp_path)
    summary = summarize(result)
    return (render_email_html(result, summary, plan, info),
            render_email_text(result, summary, plan, info))


def test_mail_zeigt_punkte_und_balken(tmp_path):
    html, text = _mail(_psi(), tmp_path)
    assert "64 / 100" in html
    assert "PageSpeed Insights" in html
    assert "background:#0ca30c" in html        # gruener Balkenanteil
    assert "width=\"72%\"" in html             # Anteil als Zellenbreite
    assert "64/100" in text
    assert "72/20/8 %" in text


def test_mail_ohne_felddaten_erklaert_es(tmp_path):
    html, text = _mail(_psi(feld=False), tmp_path)
    assert "zu wenig Aufrufe" in html
    assert "zu wenig Verkehr" in text


def test_mail_ohne_psi_bleibt_unveraendert(tmp_path):
    html, text = _mail(None, tmp_path)
    assert "PageSpeed" not in html
    assert "LADEZEIT" not in text
    assert "Die fünf dringendsten Punkte" in html


def test_mail_escaped_fremdtext(tmp_path):
    psi = _psi()
    psi["feld"]["metriken"][0]["label"] = "<script>x</script>"
    html, _ = _mail(psi, tmp_path)
    assert "<script>x</script>" not in html
