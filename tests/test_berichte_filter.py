"""Die Sicht nach Schwere im Portal.

Der Explorer zeigt Befunde nach Bereich. Wer wissen will, was zuerst dran
ist, denkt aber in Dringlichkeit – deshalb die zweite Sicht quer über alle
Bereiche. Getestet wird die Aufbereitung, nicht die Route: Die Route reicht
nur durch, was hier entsteht.
"""
from __future__ import annotations

import pytest

from webaudit.config import Config
from webaudit.models import Category, Finding, ScanResult, Severity


@pytest.fixture()
def daten(monkeypatch):
    import berichte

    ergebnis = ScanResult(target="https://beispiel.de/",
                          started_at="2026-08-22T09:00:00",
                          finished_at="2026-08-22T09:00:30")
    ergebnis.meta.update({"pages_scanned": 3, "requests": 12})
    for kennung, kategorie, schwere in (
            ("sec.hsts", Category.SECURITY, Severity.HIGH),
            ("sec.csp", Category.SECURITY, Severity.HIGH),
            ("seo.title", Category.SEO, Severity.HIGH),
            ("seo.desc", Category.SEO, Severity.MEDIUM),
            ("legal.impressum", Category.LEGAL, Severity.BLOCKER),
            ("perf.ttfb", Category.PERFORMANCE, Severity.OK),
    ):
        ergebnis.add(Finding(id=kennung, title=f"Befund {kennung}",
                             category=kategorie, severity=schwere))

    monkeypatch.setattr(berichte, "_laden",
                        lambda domain, lauf_id: (ergebnis, Config().rates))
    return berichte.befunde("beispiel.de", "lauf-1")


def test_nach_schwere_gruppiert_quer_ueber_bereiche(daten):
    gruppen = {g["key"]: g for g in daten["nach_schwere"]}
    assert gruppen["high"]["anzahl"] == 3
    bereiche = {b["bereich"] for b in gruppen["high"]["befunde"]}
    assert len(bereiche) == 2, "Sicherheit und SEO gehoeren beide hierher"
    assert gruppen["blocker"]["anzahl"] == 1
    assert gruppen["medium"]["anzahl"] == 1


def test_reihenfolge_ist_dringlichkeit(daten):
    """Blocker zuerst – die Liste soll die Arbeitsreihenfolge vorgeben."""
    assert [g["key"] for g in daten["nach_schwere"]][:3] == ["blocker", "high", "medium"]


def test_bestandene_pruefungen_zaehlen_nicht_als_befund(daten):
    """Severity.OK gehoert in die Kategoriesicht nicht als Mangel.

    In der Schweresicht taucht sie ebenfalls nicht auf: Es gibt keine
    Arbeitsliste "bestanden".
    """
    assert "ok" not in {g["key"] for g in daten["nach_schwere"]}
    for kategorie in daten["kategorien"]:
        assert all(b["schwere"] != "ok" for b in kategorie["befunde"])


def test_jeder_befund_kennt_seinen_bereich(daten):
    """In der Schweresicht steht der Bereich am Befund – sonst weiss man
    nicht, wo er herkommt."""
    for gruppe in daten["nach_schwere"]:
        for befund in gruppe["befunde"]:
            assert befund["bereich"], befund["id"]


def test_beide_sichten_zeigen_dieselben_befunde(daten):
    """Zwei Wege auf dieselbe Menge – gingen sie auseinander, waere eine
    von beiden gelogen."""
    aus_kategorien = {b["id"] for k in daten["kategorien"] for b in k["befunde"]}
    aus_schwere = {b["id"] for g in daten["nach_schwere"] for b in g["befunde"]}
    assert aus_kategorien == aus_schwere


def test_leere_schweregrade_erscheinen_nicht(daten):
    """Ein Filter, der auf nichts zeigt, gehoert nicht in die Leiste."""
    assert all(g["anzahl"] > 0 for g in daten["nach_schwere"])
    assert "critical" not in {g["key"] for g in daten["nach_schwere"]}
