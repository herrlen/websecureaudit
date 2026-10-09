"""Belegzeilen: nie stillschweigend gekürzt.

Bis 1.19 zeigte das Kunden-PDF drei Zeilen je Befund. Bei charcoal24 hieß
das „4 veraltete Plugins“ mit drei Namen und ein Zitierbarkeitsbefund, der
nur „Erfüllt“-Zeilen zeigte.
"""
from __future__ import annotations

import re
from pathlib import Path

from webaudit.models import Category, Finding, Severity
from webaudit.report import belege

CHECKS = Path(__file__).resolve().parent.parent / "webaudit" / "checks"


def _befund(kategorie, n):
    return Finding(id="x", title="t", category=kategorie, severity=Severity.MEDIUM,
                   evidence=[f"zeile {i}" for i in range(n)])


def test_sicherheitslisten_nie_gekuerzt():
    for kategorie in (Category.SECURITY, Category.AUTH, Category.CURRENCY,
                      Category.BACKEND):
        f = _befund(kategorie, 40)
        assert belege.sichtbar(f) == f.evidence
        assert belege.anhang([f]) == []


def test_sonst_beispiele_und_hinweis_auf_den_anhang():
    f = _befund(Category.SEO, 12)
    zeilen = belege.sichtbar(f)
    assert zeilen[:5] == f.evidence[:5]
    assert zeilen[5] == "und 7 weitere – vollständige Liste im Anhang"
    assert belege.anhang([f]) == [f]


def test_kurze_listen_bleiben_ganz():
    f = _befund(Category.SEO, 5)
    assert belege.sichtbar(f) == f.evidence


def test_keine_pruefung_kuerzt_ihre_belege():
    """Gekürzt wird nur beim Rendern. Eine Prüfung, die selbst kürzt, macht
    gezählte und gelistete Anzahl ungleich – und der Anhang bliebe leer."""
    verstoesse = []
    for datei in CHECKS.glob("*.py"):
        for nr, zeile in enumerate(datei.read_text().splitlines(), 1):
            # Listen kürzen ([:N] direkt hinter einem Namen oder einer
            # Klammer), nicht einzelne lange Zeichenketten ([:120] usw.)
            if re.search(r"evidence=.*[\w\])]\[:\d{1,2}\]", zeile) and \
                    "created_at" not in zeile:
                verstoesse.append(f"{datei.name}:{nr}: {zeile.strip()}")
    assert not verstoesse, "\n".join(verstoesse)


def test_zaehltitel_nutzen_den_pluralhelfer():
    """„1 Pflichtangaben fehlen“, „1 tote Links“ – bis 1.19 in Kundenberichten.
    Ein Titel, der eine Anzahl vor ein Wort setzt, geht über plural()."""
    # SPF-Einträge erscheinen erst ab zwei; Crawler, Benutzer und „x von y“
    # lauten in Einzahl und Mehrzahl gleich
    erlaubt = ("SPF-Einträge", "Crawler gesperrt", "Benutzer mit", "} von {len(")
    verstoesse = []
    for datei in CHECKS.glob("*.py"):
        for nr, zeile in enumerate(datei.read_text().splitlines(), 1):
            if re.search(r'title=f"[^"]*\{len\(\w+\)\} [A-Za-zÄÖÜäöü]', zeile) and \
                    not any(w in zeile for w in erlaubt):
                verstoesse.append(f"{datei.name}:{nr}: {zeile.strip()}")
    assert not verstoesse, "\n".join(verstoesse)
