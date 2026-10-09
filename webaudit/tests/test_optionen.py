"""Berichtsmodus, Modulauswahl und Scope-Antworten aus dem Formular."""
from __future__ import annotations

from webaudit.models import Category
from webaudit.optionen import MODULE, Optionen

from .golden import lauf

PROX, CHAR = "proximaham", "charcoal24"


# ------------------------------------------------------------------ Formular
def test_ohne_aufgeklappte_optionen_gilt_der_standard(monkeypatch):
    monkeypatch.delenv("WEBAUDIT_MODUS", raising=False)
    monkeypatch.delenv("WEBAUDIT_MODULE", raising=False)
    o = Optionen.aus_formular({"domain": "x.de"})
    assert o.modus == "profi" and o.module == tuple(MODULE) and not o.antworten


def test_formular_mit_auswahl():
    o = Optionen.aus_formular({
        "optionen_gesendet": "ja", "modus": "einsteiger",
        "modul_sicherheit": "ja", "modul_seo": "ja",
        "scope_zielgruppe": "b2b", "scope_mitarbeiterzahl": "unter_10",
        "scope_rolle": "eigener_shop", "scope_dpo": "no",
        "scope_ki_einsatz": "unsinn"})
    assert o.modus == "einsteiger" and o.module == ("sicherheit", "seo")
    assert "ki_einsatz" not in o.antworten           # ungültig verworfen
    s = o.scope()
    assert (s.zielgruppe, s.mitarbeiterzahl, s.rolle, s.dsa_rolle, s.dpo) == \
        ("b2b", "5", "eigener_shop", "no", "no")


def test_standard_aus_der_umgebung(monkeypatch):
    monkeypatch.setenv("WEBAUDIT_MODUS", "einsteiger")
    monkeypatch.setenv("WEBAUDIT_MODULE", "recht,seo,unsinn")
    o = Optionen.standard()
    assert o.modus == "einsteiger" and o.module == ("recht", "seo")


def test_rundreise_als_json():
    o = Optionen(modus="einsteiger", module=("geo",), antworten={"dpo": "yes"})
    assert Optionen.aus_dict(o.to_dict()) == o


# ------------------------------------------------------------------ im Mitschnitt
def test_einsteiger_bericht():
    l = lauf(PROX, modus="einsteiger")
    for text in ("Was heißt das?", "Warum ist das wichtig?", "So gehst du vor",
                 "Prompt für ChatGPT oder Claude", "Glossar"):
        assert text in l.pdf_text, text
        assert text in l.html_text, text
    # WordPress-spezifisch: Schriften lokal per Plugin
    assert "OMGF" in l.pdf_text
    assert "Ich betreibe die Website https://proximaham.com/ (WordPress)" in l.pdf_text


def test_profi_bericht_ohne_einsteigerteile():
    l = lauf(PROX)
    assert "Was heißt das?" not in l.pdf_text and "Glossar" not in l.pdf_text


def test_modulauswahl():
    l = lauf(CHAR, "ok", module=("sicherheit",))
    kategorien = {f.category for f in l.result.findings}
    assert Category.SEO not in kategorien and Category.PERFORMANCE not in kategorien
    assert Category.SECURITY in kategorien
    assert not l.result.meta["psi"]["abgerufen"]       # Performance abgewählt
    assert l.result.meta["module"] == ["sicherheit"]


def test_scope_antworten_loesen_klaerungen_auf():
    """B2B angegeben: BFSG greift nicht – keine Klärung, nichts Bedingtes."""
    l = lauf(CHAR, antworten=(("zielgruppe", "b2b"), ("rolle", "eigener_shop")))
    status = l.result.meta["scope_status"]
    assert status["bfsg"] == "no" and status["dsa"] == "no"
    assert l.befund("a11y.bfsg.scope_unknown") is None
    assert l.befund("a11y.statement") is None
