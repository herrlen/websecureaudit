"""Die Rechtstexte beschreiben das Formular so, wie es arbeitet.

Bis zum 18.10.2026 stand in Abschnitt 3, die Domain werde „nicht dauerhaft
gespeichert“ – dabei legt jeder Formularlauf einen `Lauf` mit Domain,
Ergebnis und Empfängeradresse ab (`speicher.ablegen`), 24 Monate lang.
"""
from __future__ import annotations

import pytest


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_datenschutz_nennt_ablage_und_double_opt_in(sprache):
    import app as anwendung
    seite = anwendung._datenschutz_html(sprache)
    assert "nicht dauerhaft gespeichert" not in seite
    assert "not stored permanently" not in seite
    assert "nothing is\n           stored permanently" not in seite
    if sprache == "de":
        for teil in ("Double-Opt-in", "48 Stunden", "Prüflauf und Ergebnisdatei",
                     "<code>gmail.com</code>", "höchstens fünf Anfragen",
                     "15 Minuten gesperrt", "älter als 30 Tage",
                     "Nur an Ihre eigene Seite", "18. Oktober 2026"):
            assert teil in seite, teil
    else:
        for teil in ("double opt-in", "48 hours", "Scan run and result file",
                     "<code>gmail.com</code>", "most five requests",
                     "locked for 15 minutes", "30 days",
                     "Only to your own site", "18 October 2026"):
            assert teil in seite, teil


@pytest.mark.parametrize("sprache, teile", [
    ("de", ("Double-Opt-in", "Freemail-Diensten", "18. Oktober 2026")),
    ("en", ("double opt-in", "freemail services", "18 October 2026")),
])
def test_nutzungsbedingungen_nennen_double_opt_in(sprache, teile):
    import app as anwendung
    seite = anwendung._nutzungsbedingungen_html(sprache)
    for teil in teile:
        assert teil in seite, teil
