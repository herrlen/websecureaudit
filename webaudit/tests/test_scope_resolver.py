"""Scope-Auflösung: ein Zustand je Rechtsgebiet, keine Widersprüche."""
from __future__ import annotations

import pytest

from webaudit import scope_resolver as sr
from webaudit.models import Category, Finding, Page, Severity, TechStack
from webaudit.scope import Scope


class _Ctx:
    def __init__(self, html="", ecommerce=None, ai=None):
        self.html_all = html
        self.pages = [Page(url="https://x.de/", status=200, headers={},
                           html=html, elapsed_ms=1, bytes=len(html))]
        self.stack = TechStack(platform="wordpress", ecommerce=ecommerce)
        self.extra = {"ai_detected": ai or {}}

    def nur_text(self, page, ohne=None):
        return page.html


def _scope(**angaben) -> Scope:
    return Scope(**angaben)


def _abgeleitet(scope: Scope, key: str, wert: str) -> Scope:
    setattr(scope, key, wert)
    scope.inferred[key] = {"wert": wert, "confidence": 0.7, "belege": ["Signal"]}
    return scope


def _f(fid, sev=Severity.MEDIUM):
    return Finding(id=fid, title=fid, category=Category.ACCESSIBILITY,
                   severity=sev, effort_hours=(1, 2))


# --------------------------------------------------------------- BFSG
@pytest.mark.parametrize("angaben,erwartet", [
    ({"zielgruppe": "b2b"}, "no"),
    ({"zielgruppe": "b2c", "mitarbeiterzahl": "4", "jahresumsatz": "1,5"}, "no"),
    ({"zielgruppe": "b2c", "mitarbeiterzahl": "25"}, "yes"),
    ({"zielgruppe": "beides"}, "unknown"),
    ({}, "unknown"),
])
def test_bfsg_aus_angaben(angaben, erwartet):
    status = sr.aufloesen(_scope(**angaben), _Ctx(ecommerce="woocommerce"))
    assert status.wert("bfsg") == erwartet


def test_bfsg_abgeleitet_nur_wahrscheinlich():
    scope = _abgeleitet(_scope(), "zielgruppe", "b2b")
    assert sr.aufloesen(scope, _Ctx()).wert("bfsg") == "likely_no"
    scope = _abgeleitet(_scope(), "zielgruppe", "beides")
    assert sr.aufloesen(scope, _Ctx(ecommerce="woocommerce")).wert("bfsg") == "likely_yes"


# --------------------------------------------------------------- DSA
def test_eigener_shop_ist_kein_dsa_dienst():
    """„Drittanbieter“ in der Datenschutzerklärung macht keinen Marktplatz."""
    ctx = _Ctx(html="<p>Wir setzen Drittanbieter ein. Bewertungen: 5 Sterne</p>",
               ecommerce="woocommerce")
    status = sr.aufloesen(_scope(), ctx)
    assert status.rolle.wert == "likely_eigener_shop"
    assert status.wert("dsa") == "likely_no"


def test_marktplatz_software_macht_dsa_wahrscheinlich():
    ctx = _Ctx(html='<script src="/wp-content/plugins/dokan/x.js"></script>',
               ecommerce="woocommerce")
    status = sr.aufloesen(_scope(), ctx)
    assert status.wert("dsa") == "likely_yes"
    assert "dokan" in status.rolle.begruendung


def test_rolle_als_angabe_entscheidet():
    assert sr.aufloesen(_scope(rolle="marktplatz"), _Ctx()).wert("dsa") == "yes"
    assert sr.aufloesen(_scope(rolle="eigener_shop"), _Ctx()).wert("dsa") == "no"


# --------------------------------------------------------------- DPIA
def test_dpia_nie_aus_fliesstext():
    """proximaham: „Omega-3 für die Gesundheit“ ist keine Erhebung."""
    ctx = _Ctx(html="<p>Lachs ist gut für die Gesundheit und das Herz.</p>")
    assert sr.aufloesen(_scope(), ctx).wert("dpia") == "likely_no"


def test_dpia_aus_formularfeld():
    ctx = _Ctx(html='<input name="allergien"><textarea name="diagnose">')
    assert sr.aufloesen(_scope(), ctx).wert("dpia") == "likely_yes"


# --------------------------------------------------------------- Einordnen
def _status(**gebiete):
    status = sr.aufloesen(_scope(), _Ctx())
    for g, w in gebiete.items():
        status.gebiete[g] = sr.Stand(w, "Testgrund")
    return status


def test_offen_macht_bedingt_und_genau_eine_klaerung():
    status = _status(bfsg="unknown")
    raus = sr.einordnen([_f("a11y.statement"),
                         _f("a11y.bfsg.scope_unknown", Severity.CONDITIONAL)], status)
    statement = next(f for f in raus if f.id == "a11y.statement")
    assert statement.klasse == "bedingt" and statement.haengt_ab == "bfsg"
    klaerungen = [f for f in raus if f.klasse == "klaerung"]
    assert [f.id for f in klaerungen if f.haengt_ab == "bfsg"] == ["a11y.bfsg.scope_unknown"]


def test_nein_laesst_abhaengige_befunde_entfallen():
    status = _status(dsa="likely_no")
    raus = sr.einordnen([_f("dsa.contact_point.missing"),
                         _f("dsa.scope.unknown", Severity.CONDITIONAL)], status)
    assert not [f for f in raus if f.id.startswith("dsa.")]


def test_ja_laesst_befund_stehen():
    status = _status(nis2="yes")
    raus = sr.einordnen([_f("nis2.measures.missing", Severity.HIGH)], status)
    assert raus[0].klasse == "befund"


def test_fehlende_klaerung_wird_erzeugt():
    status = _status(dpia="likely_yes")
    raus = sr.einordnen([], status)
    assert "privacy.dpia.scope_unknown" in {f.id for f in raus}


@pytest.mark.parametrize("wert,erwartet", [
    ("unknown", "evid.dpia.bedingt"),
    ("likely_yes", "evid.dpia.bedingt"),
    ("likely_no", "evid.dpia.na"),
    ("yes", "evid.dpia"),
])
def test_nachweis_nie_mangel_und_nicht_erforderlich(wert, erwartet):
    status = _status(dpia=wert)
    na = Finding(id="evid.dpia.na", title="Nachweis derzeit nicht erforderlich: DPIA",
                 category=Category.EVIDENCE, severity=Severity.INFO)
    mangel = Finding(id="evid.dpia", title="Nachweis fehlt: DPIA",
                     category=Category.EVIDENCE, severity=Severity.HIGH)
    ein = mangel if wert == "yes" else na
    raus = [f for f in sr.einordnen([ein], status) if f.id.startswith("evid.")]
    assert [f.id for f in raus] == [erwartet]


def test_bfsg_eher_nein_behaelt_klaerung_und_nachweis_bleibt_offen():
    """B2B-Ausnahme gilt nur, wenn Verbraucher wirklich ausgeschlossen sind."""
    status = _status(bfsg="likely_no")
    na = Finding(id="evid.bfsg_erklaerung.na", title="Nachweis derzeit nicht "
                 "erforderlich: Erklärung", category=Category.EVIDENCE,
                 severity=Severity.INFO)
    ids = {f.id for f in sr.einordnen([na], status)}
    assert "a11y.bfsg.scope_unknown" in ids
    assert "evid.bfsg_erklaerung.bedingt" in ids


# --------------------------------------------------------------- Zielgruppe
def test_zielgruppe_menue_zaehlt_nicht():
    from webaudit import infer

    class Ctx(_Ctx):
        def nur_text(self, page, ohne=None):
            from bs4 import BeautifulSoup
            baum = BeautifulSoup(page.html, "html.parser")
            for t in baum(list(ohne or ("script", "style"))):
                t.decompose()
            return baum.get_text(" ")

    menue = "<nav><a href='/b2b'>B2B</a></nav>"
    ctx = Ctx(ecommerce="woocommerce")
    ctx.pages = [Page(url=f"https://x.de/{i}", status=200, headers={},
                      html=menue + "<p>Preis 9,99 € inkl. MwSt.</p>",
                      elapsed_ms=1, bytes=1) for i in range(5)]
    assert infer._zielgruppe(ctx).wert == "b2c"
    ctx.pages.append(Page(url="https://x.de/b2b", status=200, headers={},
                          html=menue + "<p>Angebote für Geschäftskunden</p>",
                          elapsed_ms=1, bytes=1))
    assert infer._zielgruppe(ctx).wert == "beides"


def test_grosshandel_ist_b2b():
    from webaudit import infer
    ctx = _Ctx(html="<p>Ihr Partner für Großhandel mit Wildlachs</p>")
    assert infer._zielgruppe(ctx).wert == "b2b"
