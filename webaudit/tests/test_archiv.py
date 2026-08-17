"""Ein gespeicherter Lauf muss sich unverändert wieder rendern lassen."""
from __future__ import annotations

from webaudit import archiv, claudeplan, golive, scoring
from webaudit.config import Config
from webaudit.models import Category, Finding, ScanResult, Severity
from webaudit.report import render_html
from webaudit.roadmap import build as build_roadmap
from webaudit.scope import Scope


def _lauf() -> ScanResult:
    result = ScanResult(target="https://beispiel.de/",
                        started_at="2026-08-17T09:00:00",
                        finished_at="2026-08-17T09:00:24",
                        duration_s=24.0)
    result.meta.update({"pages_scanned": 3, "requests": 11,
                        "site_name": "Beispiel GmbH"})
    result.stack.platform = "wordpress"
    result.stack.ecommerce = "woocommerce"
    result.pages = ["https://beispiel.de/", "https://beispiel.de/impressum"]
    result.add(Finding(id="sec.csp", title="Content-Security-Policy fehlt",
                       category=Category.SECURITY, severity=Severity.HIGH,
                       summary="Ohne CSP läuft eingeschleustes JavaScript.",
                       evidence=["Header fehlt auf https://beispiel.de/"],
                       recommendation="CSP im Report-Only-Modus ausrollen.",
                       references=["https://example.org/csp"],
                       effort_hours=(4, 16), claude_fixable=True))
    result.add(Finding(id="legal.imprint.missing", title="Kein Impressum verlinkt",
                       category=Category.LEGAL, severity=Severity.HIGH,
                       effort_hours=(1, 3)))
    scope = Scope()
    golive.annotate(result, scope)
    result.gate = golive.evaluate(result, scope)
    return result


def test_archiv_haelt_ergebnis_und_entscheid(tmp_path):
    result = _lauf()
    rates = Config().rates
    pfad = archiv.speichern(result, rates, tmp_path / "lauf.json")

    geladen, geladene_rates = archiv.laden(pfad)

    assert geladen.target == result.target
    assert geladen.meta["site_name"] == "Beispiel GmbH"
    assert geladen.stack.ecommerce == "woocommerce"
    assert [f.id for f in geladen.findings] == [f.id for f in result.findings]
    csp = geladen.find("sec.csp")
    assert csp.severity is Severity.HIGH
    assert csp.category is Category.SECURITY
    assert csp.effort_hours == (4.0, 16.0)
    assert csp.references == ["https://example.org/csp"]
    assert geladen.gate.verdict == result.gate.verdict
    assert [f.id for f in geladen.gate.high] == [f.id for f in result.gate.high]
    assert geladene_rates.dev_backend == rates.dev_backend


def test_bericht_aus_dem_archiv_ist_derselbe(tmp_path):
    """Der eigentliche Zweck: aus der Ablage entsteht derselbe Bericht."""
    result = _lauf()
    rates = Config().rates

    def bericht(r, ra):
        summary = scoring.summarize(r)
        plan = build_roadmap(r, ra)
        info = claudeplan.generate(r, plan, tmp_path)
        return render_html(r, summary, plan, info, "test")

    vorher = bericht(result, rates)
    pfad = archiv.speichern(result, rates, tmp_path / "lauf.json")
    geladen, geladene_rates = archiv.laden(pfad)
    nachher = bericht(geladen, geladene_rates)

    assert nachher == vorher


def test_unbekanntes_format_wird_abgewiesen(tmp_path):
    pfad = tmp_path / "alt.json"
    pfad.write_text('{"format": 99, "result": {}}', encoding="utf-8")
    try:
        archiv.laden(pfad)
    except ValueError as exc:
        assert "Archivformat" in str(exc)
    else:
        raise AssertionError("Ein fremdes Format muss abgewiesen werden")


def test_unbekannte_felder_brechen_das_laden_nicht(tmp_path):
    """Ein Archiv aus einer aelteren Fassung bleibt lesbar."""
    result = _lauf()
    daten = archiv.als_dict(result, Config().rates)
    daten["result"]["findings"][0]["ein_neues_feld"] = "spaeter dazugekommen"
    geladen, _ = archiv.aus_dict(daten)
    assert geladen.find("sec.csp") is not None
