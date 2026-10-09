"""Kosten: ein Stundensatz, Aufwand nach Plattform, drei getrennte Zahlen."""
from __future__ import annotations

from webaudit import archiv, aufwand
from webaudit.config import Config, RateCard
from webaudit.models import Category, Finding, ScanResult, Severity, TechStack
from webaudit.roadmap import build


def _f(fid, sev=Severity.MEDIUM, evidence=(), aufwand_h=(4.0, 16.0), klasse="befund",
       tags=("frontend",)):
    return Finding(id=fid, title=fid, category=Category.SECURITY, severity=sev,
                   evidence=list(evidence), effort_hours=aufwand_h, klasse=klasse,
                   tags=list(tags))


WP = TechStack(platform="wordpress")


def test_ein_stundensatz_fuer_alles():
    rates = RateCard()
    assert rates.stundensatz == 85.0
    assert rates.rate_for(["devops"]) == rates.rate_for(["seo"]) == 85.0
    rates.rollen_saetze = True
    assert rates.rate_for(["devops"]) == rates.devops


def test_stundensatz_aus_der_umgebung(monkeypatch):
    monkeypatch.setenv("WEBAUDIT_STUNDENSATZ", "95")
    assert Config.load().rates.stundensatz == 95.0


def test_altes_archiv_behaelt_rollen_saetze():
    daten = {"format": archiv.FORMAT, "result": ScanResult(target="x").to_dict(),
             "gate": None, "rates": {"dev_backend": 110.0, "devops": 125.0}}
    _, rates = archiv.aus_dict(daten)
    assert rates.rollen_saetze is True and rates.rate_for(["devops"]) == 125.0


def test_matrix_nach_plattform_und_seiten():
    f = _f("seo.description.missing", evidence=["/a", "/b", "/c", "/d"])
    aufwand.anwenden([f], WP)
    assert f.effort_hours == (0.65, 1.3)           # 0,25 + 4 × 0,1 … 0,5 + 4 × 0,2
    g = _f("geo.ai.schema.missing")
    aufwand.anwenden([g], TechStack(platform="unknown"))
    assert g.effort_hours == (3.0, 8.0)            # Individualsoftware: mehr


def test_header_paket_ein_posten():
    befunde = [_f("sec.hsts", aufwand_h=(0.5, 1.5)), _f("sec.xcto"),
               _f("sec.referrer", Severity.LOW), _f("sec.clickjacking")]
    aufwand.anwenden(befunde, WP)
    assert [b.effort_hours for b in befunde] == [(1.0, 2.0), (0, 0), (0, 0), (0, 0)]
    assert befunde[1].werte["paket_traeger"] == "sec.hsts"


def test_drei_getrennte_kostenbloecke():
    result = ScanResult(target="https://x.de/", stack=WP)
    result.findings = [
        _f("sec.csp", aufwand_h=(2.0, 3.0)),
        _f("a11y.statement", aufwand_h=(1.0, 2.0), klasse="bedingt"),
        _f("evid.ropa", Severity.HIGH, klasse="manual_check"),
        _f("evid.loeschkonzept", Severity.HIGH, klasse="manual_check"),
        _f("a11y.bfsg.scope_unknown", Severity.CONDITIONAL, aufwand_h=(0, 0),
           klasse="klaerung"),
    ]
    k = build(result, RateCard())["kosten"]
    u = k["umsetzung"]
    assert (u["basis_min"], u["basis_max"]) == (170, 255)     # nur sec.csp
    assert u["min"] == round(170 * 1.12 * 1.15)
    assert k["dokumentation"]["optional"] and k["dokumentation"]["anzahl"] == 2
    assert (k["dokumentation"]["min"], k["dokumentation"]["max"]) == (170, 510)
    assert k["bedingt"]["summiert"] is False and k["bedingt"]["max"] == 170
    assert k["formel"]["stundensatz"] == 85.0 and k["formel"]["risiko"] == 0.15
