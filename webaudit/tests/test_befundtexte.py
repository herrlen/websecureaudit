"""Die englischen Befundtexte.

Der deutsche Text bleibt im Prüfmodul, die Übersetzung steht in
`befundtexte.py`. Geprüft wird dreierlei: dass der Rückfall auf Deutsch
greift, wo noch nichts übersetzt ist; dass ein Platzhalter nie roh im
Bericht landet; und dass die schon übersetzten Module wirklich
vollständig sind.
"""
from __future__ import annotations

import pytest

from webaudit import befundtexte as bt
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
FERTIGE_MODULE = {"mail": "mail.", "tls": "sec.tls.", "exposure": "expo."}


def _alle_befunde_des_moduls(name: str) -> list[Finding]:
    """Sammelt alle Finding-Aufrufe eines Moduls aus dem Quelltext.

    Ausgeführt werden die Prüfungen dafür nicht – sie bräuchten DNS und
    eine echte Domain. Gesucht wird nach den IDs, und die stehen als feste
    Zeichenkette im Aufruf.
    """
    import ast
    import pathlib

    quelle = pathlib.Path(__file__).resolve().parents[1] / "webaudit" / "checks"
    baum = ast.parse((quelle / f"{name}.py").read_text(encoding="utf-8"))
    befunde = []
    for k in ast.walk(baum):
        if not (isinstance(k, ast.Call) and getattr(k.func, "id", "") == "Finding"):
            continue
        felder = {kw.arg: kw.value for kw in k.keywords}
        if not isinstance(felder.get("id"), ast.Constant):
            continue
        gesetzt = {f for f in bt.FELDER if f in felder}
        befunde.append((felder["id"].value, gesetzt, felder.get("werte")))
    return befunde


@pytest.mark.parametrize("modul", sorted(FERTIGE_MODULE))
def test_fertiges_modul_ist_vollstaendig_uebersetzt(modul):
    offen = []
    for bid, gesetzt, _ in _alle_befunde_des_moduls(modul):
        eintrag = bt.TEXTE.get(bid)
        if eintrag is None:
            offen.append(f"{bid} (ganz)")
            continue
        for feld in gesetzt:
            if not eintrag.get(feld, {}).get("en"):
                offen.append(f"{bid}.{feld}")
    assert offen == [], f"noch ohne englische Fassung: {offen}"


@pytest.mark.parametrize("modul", sorted(FERTIGE_MODULE))
def test_kein_eintrag_ohne_zugehoerigen_befund(modul):
    """Ein Katalogeintrag ohne Befund ist toter Text."""
    praefix = FERTIGE_MODULE[modul]
    vorhanden = ({bid for bid, _, _ in _alle_befunde_des_moduls(modul)}
                 | set(_ids_aus_tabellen(modul)))
    verwaist = [k for k in bt.TEXTE
                if k.startswith(praefix) and k not in vorhanden]
    assert verwaist == [], f"ohne zugehörigen Befund: {verwaist}"


def _ids_aus_tabellen(name: str) -> list[str]:
    """Befund-IDs, die nicht im Finding-Aufruf stehen, sondern in einer Tabelle.

    exposure.py geht eine Liste von Pfaden durch und baut daraus die
    Befunde; die ID ist dort eine Schleifenvariable. Der Sammler oben sieht
    sie deshalb nicht – hier werden die Tabellen selbst gelesen.
    """
    import ast
    import pathlib

    quelle = pathlib.Path(__file__).resolve().parents[1] / "webaudit" / "checks"
    baum = ast.parse((quelle / f"{name}.py").read_text(encoding="utf-8"))
    ids = []
    for k in ast.walk(baum):
        if not isinstance(k, ast.Assign):
            continue
        ziel = getattr(k.targets[0], "id", "")
        if not ziel.isupper() or not isinstance(k.value, ast.List):
            continue
        for eintrag in k.value.elts:
            if isinstance(eintrag, ast.Tuple) and len(eintrag.elts) >= 2:
                zweites = eintrag.elts[1]
                if isinstance(zweites, ast.Constant) and isinstance(zweites.value, str):
                    ids.append(zweites.value)
    return ids


def test_die_tabellengetriebenen_pfade_sind_uebersetzt():
    """exposure.py: jede ID aus COMMON und WORDPRESS braucht einen Eintrag."""
    offen = [i for i in _ids_aus_tabellen("exposure") if i not in bt.TEXTE]
    assert offen == [], f"ohne englische Fassung: {offen}"
    # Und jede davon muss die Variante "offen" oder "ok" bedienen.
    ohne_variante = []
    for i in _ids_aus_tabellen("exposure"):
        titel = bt.TEXTE[i].get("title", {}).get("en")
        if not isinstance(titel, dict) or not titel:
            ohne_variante.append(i)
    assert ohne_variante == [], f"ohne Variante: {ohne_variante}"


def test_der_katalog_nennt_keine_unbekannten_felder():
    erlaubt = set(bt.FELDER)
    for bid, eintrag in bt.TEXTE.items():
        unbekannt = set(eintrag) - erlaubt
        assert unbekannt == set(), f"{bid}: {unbekannt}"
