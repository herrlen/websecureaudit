"""Die englischen Befundtexte.

Der deutsche Text bleibt im Prüfmodul, die Übersetzung steht in
`befundtexte.py`. Geprüft wird dreierlei: dass der Rückfall auf Deutsch
greift, wo noch nichts übersetzt ist; dass ein Platzhalter nie roh im
Bericht landet; und dass die schon übersetzten Module wirklich
vollständig sind.
"""
from __future__ import annotations

import pytest

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import befundsammler                    # noqa: E402
from webaudit import befundtexte as bt  # noqa: E402
from webaudit.models import Category, Finding, Severity


def _befund(**kw):
    grund = dict(id="x.y", title="Deutscher Titel", category=Category.SECURITY,
                 severity=Severity.LOW)
    grund.update(kw)
    return Finding(**grund)


# ---------------------------------------------------------------------------
# Der Rückfall
# ---------------------------------------------------------------------------

def test_ohne_eintrag_kommt_der_deutsche_text():
    """Lieber ein deutscher Satz im Bericht als eine Lücke."""
    b = _befund(id="gibt.es.nicht")
    assert bt.text(b, "title", "en") == "Deutscher Titel"


def test_auf_deutsch_wird_der_katalog_gar_nicht_gefragt(monkeypatch):
    """Der deutsche Bericht darf sich durch diese Datei nicht ändern."""
    monkeypatch.setitem(bt.TEXTE, "x.y", {"title": {"en": "English"}})
    assert bt.text(_befund(), "title", "de") == "Deutscher Titel"


def test_ein_platzhalter_ohne_wert_landet_nicht_roh_im_bericht(monkeypatch):
    """Sonst stünde `{anzahl}` im Bericht – schlimmer als Deutsch."""
    monkeypatch.setitem(bt.TEXTE, "x.y", {"title": {"en": "{anzahl} fields"}})
    b = _befund()                      # ohne werte
    assert bt.text(b, "title", "en") == "Deutscher Titel"


def test_platzhalter_mit_wert_wird_gesetzt(monkeypatch):
    monkeypatch.setitem(bt.TEXTE, "x.y", {"title": {"en": "{anzahl} fields"}})
    b = _befund(werte={"anzahl": 3})
    assert bt.text(b, "title", "en") == "3 fields"


def test_unbekannte_variante_faellt_auf_deutsch_zurueck(monkeypatch):
    monkeypatch.setitem(bt.TEXTE, "x.y",
                        {"title": {"en": {"a": "Variant A"}}})
    assert bt.text(_befund(werte={"variante": "b"}), "title", "en") == "Deutscher Titel"
    assert bt.text(_befund(werte={"variante": "a"}), "title", "en") == "Variant A"


# ---------------------------------------------------------------------------
# Die Beschriftungen der Aufzählungen
# ---------------------------------------------------------------------------

def test_jede_schwere_hat_beide_beschriftungen():
    for s in Severity:
        assert s.label("de") and s.label("en")
        assert s.label("en") == s.label_en


def test_jede_kategorie_hat_beide_beschriftungen():
    for c in Category:
        assert c.label("de") and c.label("en")


def test_label_de_bleibt_erhalten():
    """Ergebnisdateien älterer Läufe greifen darauf zu."""
    assert Severity.HIGH.label_de == "Hoch"
    assert Category.SECURITY.label_de == "Sicherheit"


# ---------------------------------------------------------------------------
# Die schon übersetzten Module müssen vollständig sein
# ---------------------------------------------------------------------------

# Wächst mit jedem übersetzten Prüfmodul. Der Wert ist das ID-Präfix:
# tls.py vergibt IDs unter `sec.tls.`, nicht unter `tls.`.
FERTIGE_MODULE = {"mail": "mail.", "tls": "sec.tls.", "exposure": "expo.",
                  "accessibility": "a11y.", "privacy": "privacy.",
                  "consent": "consent.", "legal": "legal.",
                  "mobile": "mobile.", "ai_systems": "ai.",
                  "authn": "auth.",
                  "scope_gates": "dsa.", "currency": "cur.",
                  "security_headers": "sec.", "geo": "geo.",
                  "seo": "seo.", "performance": "perf.",
                  "backend": "backend."}


@pytest.mark.parametrize("modul", sorted(FERTIGE_MODULE))
def test_fertiges_modul_ist_vollstaendig_uebersetzt(modul):
    offen = []
    for b in befundsammler.befunde(modul):
        eintrag = bt.TEXTE.get(b["id"])
        if eintrag is None:
            offen.append(f'{b["id"]} (ganz, Zeile {b["zeile"]})')
            continue
        for feld in b["felder"]:
            if not eintrag.get(feld, {}).get("en"):
                offen.append(f'{b["id"]}.{feld}')
    assert offen == [], f"noch ohne englische Fassung: {offen}"


@pytest.mark.parametrize("modul", sorted(FERTIGE_MODULE))
def test_auch_die_tabellen_ids_sind_uebersetzt(modul):
    """exposure baut Befunde aus Tabellen – dort steht die ID nicht im Aufruf."""
    offen = [i for i in befundsammler.tabellen_ids(modul) if i not in bt.TEXTE]
    assert offen == [], f"ohne englische Fassung: {offen}"


def test_kein_eintrag_ohne_zugehoerigen_befund():
    """Ein Katalogeintrag ohne Befund ist toter Text.

    Geprüft wird gegen **alle** Module, nicht je Modul gegen sein
    Präfix: `privacy.dsar_contact` steht in legal.py, nicht in
    privacy.py. Die ID gehört zum Projekt, nicht zur Datei.
    """
    import pathlib

    vorhanden = befundsammler.nachweis_ids()
    for p in sorted(befundsammler.WURZEL.glob("*.py")):
        if p.name != "__init__.py":
            vorhanden |= befundsammler.alle_ids(p.stem)
    verwaist = sorted(k for k in bt.TEXTE if k not in vorhanden)
    assert verwaist == [], f"ohne zugehörigen Befund: {verwaist}"


def test_der_katalog_nennt_keine_unbekannten_felder():
    erlaubt = set(bt.FELDER)
    for bid, eintrag in bt.TEXTE.items():
        unbekannt = set(eintrag) - erlaubt
        assert unbekannt == set(), f"{bid}: {unbekannt}"


def test_der_sammler_findet_alle_drei_bauarten():
    """Jede Bauart hat schon einmal eine leere Prüfung verursacht.

    `Finding(...)` direkt in mail, ein Helfer mit Schlüsselwörtern in
    security_headers, ein Helfer mit Positionsargumenten in seo, und eine
    Tabelle in exposure. Findet der Sammler eine Bauart nicht, läuft die
    Vollständigkeitsprüfung leer durch und meldet trotzdem Erfolg.
    """
    assert len(befundsammler.befunde("mail")) >= 12
    assert len(befundsammler.befunde("security_headers")) >= 16
    seo = {b["id"] for b in befundsammler.befunde("seo")}
    assert "seo.title.missing" in seo, "Positionsargumente werden übersehen"
    assert len(seo) >= 20
    assert len(befundsammler.tabellen_ids("exposure")) >= 17


def test_platzhalter_im_katalog_hat_werte_am_befund():
    """Ein Eintrag mit `{...}` braucht einen Befund, der die Werte mitgibt.

    Sonst faellt `text()` still auf Deutsch zurück, und die
    Vollständigkeitsprüfung merkt nichts: Sie sieht den Eintrag im
    Katalog, nicht den fehlenden Wert. Genau so wäre `_agg` in seo.py
    durchgerutscht, das den Parameter `werte` gar nicht kannte.
    """
    import re

    mit_werten = set()
    for modul in sorted(FERTIGE_MODULE):
        for b in befundsammler.befunde(modul):
            if b["hat_werte"]:
                mit_werten.add(b["id"])
        # Setzt ein Helfer die Werte selbst, gilt das fuer alle Befunde des
        # Moduls – exposure macht das in `_check_path`.
        if befundsammler.helfer_setzt_werte(modul):
            mit_werten |= befundsammler.alle_ids(modul)

    fehlt = []
    for bid, eintrag in bt.TEXTE.items():
        for feld, sprachen in eintrag.items():
            englisch = sprachen.get("en")
            fassungen = (list(englisch.values()) if isinstance(englisch, dict)
                         else [englisch])
            for fassung in fassungen:
                if fassung and re.search(r"\{[a-z_]+\}", fassung):
                    if bid not in mit_werten:
                        fehlt.append(f"{bid}.{feld}")
                    break
    # Nur die Module prüfen, die als fertig gelten – der Rest hat noch
    # gar keine Einträge.
    praefixe = tuple(FERTIGE_MODULE.values())
    fehlt = sorted({f for f in fehlt if f.startswith(praefixe)})
    assert fehlt == [], f"Platzhalter ohne Werte am Befund: {fehlt}"


def test_jeder_nachweis_hat_drei_uebersetzte_befunde():
    """checks/evidence.py baut drei Befunde je Eintrag in EVIDENCE_ITEMS.

    Im Quelltext des Moduls steht keine feste ID – die Vollständigkeits-
    prüfung der übrigen Module greift hier also nicht.
    """
    offen = sorted(i for i in befundsammler.nachweis_ids() if i not in bt.TEXTE)
    assert offen == [], f"ohne englische Fassung: {offen}"


def test_jeder_nachweis_hat_titel_und_wann_auf_englisch():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from webaudit.scope import EVIDENCE_ITEMS

    fehlt = [k for k, v in EVIDENCE_ITEMS.items()
             if not v.get("titel_en") or not v.get("wann_en")]
    assert fehlt == [], f"ohne englische Fassung: {fehlt}"


def test_die_ausgabe_reicht_die_sprache_durch():
    """render_html, render_markdown und die Mails nehmen `sprache` entgegen."""
    import inspect

    from webaudit.report import (render_email_html, render_email_text,
                                 render_html, render_markdown)
    for fn in (render_html, render_markdown, render_email_html,
               render_email_text):
        assert "sprache" in inspect.signature(fn).parameters, fn.__name__


def test_markdown_nimmt_den_englischen_befundtext():
    from webaudit.models import Category, Finding, ScanResult, Severity
    from webaudit.report import render_markdown

    befund = Finding(id="mail.spf.missing", category=Category.SECURITY,
                     severity=Severity.MEDIUM, title="Kein SPF-Eintrag",
                     summary="Ohne SPF gibt es keine Angabe darüber.")
    ergebnis = ScanResult(target="https://beispiel.de", findings=[befund])
    # Die echten Bauteile statt einer nachgebauten Zusammenfassung – so
    # prüft der Test denselben Weg, den die Anwendung geht.
    import tempfile
    from pathlib import Path

    from webaudit import claudeplan, roadmap, scoring
    from webaudit.config import RateCard

    zusammen = scoring.summarize(ergebnis)
    plan = roadmap.build(ergebnis, RateCard())
    with tempfile.TemporaryDirectory() as ordner:
        claude = claudeplan.generate(ergebnis, plan, Path(ordner))

    deutsch = render_markdown(ergebnis, zusammen, plan, claude)
    englisch = render_markdown(ergebnis, zusammen, plan, claude, sprache="en")
    assert "Kein SPF-Eintrag" in deutsch
    assert "No SPF record" in englisch
    assert "Kein SPF-Eintrag" not in englisch
