"""Der Musterreport unter `/website-audit`.

Bis zum 2026-08-25 lag er unter `/beispiel-report`, davor unter
`/preview`. Der Name sagte, was die Seite ist – ein Beispiel-Report –,
nicht wonach jemand sucht. Beim Umbenennen einer oeffentlichen Adresse
sind drei Dinge zu halten, und jedes davon geht leise kaputt:

* die alten Adressen duerfen nicht ins Leere laufen,
* sie muessen *dauerhaft* weiterleiten, sonst behaelt Google die alte
  URL im Index und die eingehenden Verweise zaehlen weiter auf sie,
* und im Haus darf kein Verweis auf den alten Pfad stehenbleiben.
"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as anwendung          # noqa: E402


def _seite(pfad: str) -> str:
    app = anwendung.create_app()
    return app.dispatch("GET", pfad, {
        anwendung.CLIENT_IP_FIELD: "203.0.113.7"}).data.decode("utf-8")


def test_der_neue_pfad_liefert_den_report():
    antwort = anwendung.create_app().dispatch("GET", anwendung.BEISPIEL_REPORT)
    assert antwort.status_code == 200
    assert "websecureaudit" in antwort.text


@pytest.mark.parametrize("alt", sorted(anwendung.ALTE_PFADE))
def test_alter_pfad_leitet_dauerhaft_weiter(alt):
    antwort = anwendung.create_app().dispatch("GET", alt)
    assert antwort.status_code == 301, "302 vererbt die Verweise nicht"
    assert antwort.headers["Location"] == anwendung.BEISPIEL_REPORT


@pytest.mark.parametrize("pfad", ["/", "/hilfe", "/kontakt"])
def test_keine_seite_verweist_noch_auf_den_alten_pfad(pfad):
    """Ein interner Verweis auf eine Weiterleitung ist kein Fehler, aber
    ein vergessener – und er kostet bei jedem Aufruf einen Umweg."""
    seite = _seite(pfad)
    for alt in anwendung.ALTE_PFADE:
        assert f'href="{alt}"' not in seite, f"{pfad} verweist noch auf {alt}"


def test_das_menue_nimmt_die_konstante():
    """Der Pfad stand zweimal in der Datei – Konstante und Menue. Beim
    Umbenennen blieb das Menue zurueck, bis es die Konstante nahm."""
    quelle = (Path(__file__).resolve().parent.parent / "app.py").read_text("utf-8")
    routen = re.findall(r'@app\.route\("(/[a-z-]+)"', quelle)
    assert anwendung.BEISPIEL_REPORT not in routen, (
        "Der Pfad gehoert nur in BEISPIEL_REPORT, nicht noch einmal in die Route")
    assert (anwendung.BEISPIEL_REPORT, "menue.beispiel") in anwendung.MENU


# ---------------------------------------------------------------------------
# Die Ausnahme vom noindex
# ---------------------------------------------------------------------------

def test_der_musterreport_darf_in_den_index():
    seite = _seite(anwendung.BEISPIEL_REPORT)
    assert '<meta name="robots" content="index, nofollow">' in seite
    assert "noindex" not in seite
    assert (f'<link rel="canonical" href="{anwendung.SITE_URL}'
            f'{anwendung.BEISPIEL_REPORT}">') in seite
    assert 'name="description"' in seite


def test_nofollow_bleibt_wegen_der_toten_verweise():
    """Der Bericht verweist achtzehnmal auf den geprueften Shop, und den
    gibt es nicht (NXDOMAIN am 2026-08-25). `follow` schickte den Crawler
    in achtzehn Sackgassen."""
    seite = _seite(anwendung.BEISPIEL_REPORT)
    assert seite.count('href="http://mustersecurereport.de') >= 10
    assert "nofollow" in seite


def test_kundenberichte_bleiben_draussen():
    """Die eigentliche Gefahr an dieser Ausnahme.

    Ein Kundenbericht listet offene Luecken. Wandert die Ausnahme je in
    die Vorlage, stehen sie im Index. Geprueft wird deshalb an der
    Vorlage selbst, nicht an der ausgelieferten Kopie.
    """
    from webaudit.models import Category, Finding, ScanResult, Severity
    from webaudit.report import render_html
    from webaudit import claudeplan, roadmap, scoring
    from webaudit.config import RateCard
    import tempfile

    befund = Finding(id="expo.env", category=Category.SECURITY,
                     severity=Severity.CRITICAL, title="Datei .env erreichbar",
                     summary="Zugangsdaten liegen offen.")
    ergebnis = ScanResult(target="https://kunde.de", findings=[befund])
    plan = roadmap.build(ergebnis, RateCard())
    with tempfile.TemporaryDirectory() as ordner:
        claude = claudeplan.generate(ergebnis, plan, Path(ordner))
    html = render_html(ergebnis, scoring.summarize(ergebnis), plan, claude)
    assert '<meta name="robots" content="noindex, nofollow">' in html


def test_ohne_die_zeile_der_vorlage_wird_nichts_erfunden():
    """Lieber nicht im Index als aus Versehen darin."""
    ohne = "<html><head><title>x</title></head><body>y</body></html>"
    assert anwendung._report_kopf_fuer_den_index(ohne) == ohne


def test_der_musterreport_steht_in_der_sitemap():
    xml = anwendung._sitemap_xml()
    assert (f"<loc>{anwendung.SITE_URL}{anwendung.BEISPIEL_REPORT}</loc>") in xml


def test_keine_sitemap_seite_traegt_noindex():
    """Der Widerspruch, den das eigene Werkzeug seit dem 2026-08-25 meldet:
    eine Seite anmelden und sie zugleich aus dem Index halten.

    Geprueft wird die Auszeichnung, nicht das Wort: Die Startseite nennt
    `noindex` im Fliesstext, weil das Werkzeug darauf prueft.
    """
    app = anwendung.create_app()
    for pfad in anwendung.SITEMAP_PAGES:
        antwort = app.dispatch("GET", pfad, {
            anwendung.CLIENT_IP_FIELD: "203.0.113.7"})
        if antwort.status_code != 200:
            continue
        for meta in re.findall(r'<meta\s+name="robots"[^>]*>',
                               antwort.data.decode("utf-8")):
            assert "noindex" not in meta, f"{pfad}: {meta}"
