"""PageSpeed Insights: Felddaten, Laborwert und Einzelmaßnahmen."""
from __future__ import annotations

import pytest

from webaudit.checks import performance as perf
from webaudit.config import Config
from webaudit.models import Severity


class _Ctx:
    def __init__(self, antwort=None, key="schluessel"):
        self.base = "https://beispiel.de/"
        self.config = Config(psi_api_key=key)
        self.antwort = antwort
        self.gefragt: list[str] = []
        self.client = self

    def json(self, url, **kw):
        self.gefragt.append(url)
        return self.antwort


def ids(befunde):
    return {b.id for b in befunde}


def nach_id(befunde, kennung):
    treffer = [b for b in befunde if b.id == kennung]
    assert treffer, f"{kennung} nicht unter {sorted(ids(befunde))}"
    return treffer[0]


def antwort(feld=None, herkunft=None, score=0.5, audits=None):
    return {
        "loadingExperience": feld or {},
        "originLoadingExperience": herkunft or {},
        "lighthouseResult": {
            "categories": {"performance": {"score": score}},
            "audits": audits or {
                "largest-contentful-paint": {"displayValue": "3,2 s"},
                "cumulative-layout-shift": {"displayValue": "0,05"},
                "total-blocking-time": {"displayValue": "410 ms"},
                "speed-index": {"displayValue": "4,1 s"},
            },
        },
    }


def messwerte(lcp=2000, inp=150, cls=5, ttfb=600, gesamt="FAST"):
    return {"metrics": {
        "LARGEST_CONTENTFUL_PAINT_MS": {"percentile": lcp},
        "INTERACTION_TO_NEXT_PAINT": {"percentile": inp},
        "CUMULATIVE_LAYOUT_SHIFT_SCORE": {"percentile": cls},
        "EXPERIMENTAL_TIME_TO_FIRST_BYTE": {"percentile": ttfb},
    }, "overall_category": gesamt}


# ------------------------------------------------------------------ Schlüssel
def test_ohne_schluessel_wird_das_gesagt():
    """Schweigen sähe aus wie „gemessen und nichts gefunden“."""
    befunde = perf._psi(_Ctx(key=None))
    assert ids(befunde) == {"perf.psi.kein_schluessel"}
    assert befunde[0].automated is False


def test_mobil_wird_abgefragt():
    ctx = _Ctx(antwort(feld=messwerte()))
    perf._psi(ctx)
    assert "strategy=mobile" in ctx.gefragt[0]


def test_keine_antwort():
    assert ids(perf._psi(_Ctx(None))) == {"perf.psi.fehler"}


# ------------------------------------------------------------------ Felddaten
def test_gute_felddaten():
    befund = nach_id(perf._feld(antwort(feld=messwerte())), "perf.crux")
    assert befund.severity is Severity.OK
    assert "besteht" in befund.title


def test_schlechtes_lcp_schlaegt_durch():
    befund = nach_id(perf._feld(antwort(feld=messwerte(lcp=5000, gesamt="SLOW"))),
                     "perf.crux")
    assert befund.severity is Severity.HIGH
    assert any("schlecht" in z for z in befund.evidence)


def test_mittleres_inp():
    befund = nach_id(perf._feld(antwort(feld=messwerte(inp=300))), "perf.crux")
    assert befund.severity is Severity.MEDIUM


def test_cls_wird_durch_hundert_geteilt():
    befund = nach_id(perf._feld(antwort(feld=messwerte(cls=8))), "perf.crux")
    assert any("0.08" in z for z in befund.evidence)


def test_schlechtes_ttfb_bleibt_mittel():
    """TTFB ist kein Core Web Vital, sondern eine Diagnose dazu."""
    befund = nach_id(perf._feld(antwort(feld=messwerte(ttfb=3000))), "perf.crux")
    assert befund.severity is Severity.MEDIUM


def test_ohne_seitendaten_wird_die_domain_genommen():
    daten = antwort(feld={}, herkunft=messwerte())
    befund = nach_id(perf._feld(daten), "perf.crux")
    assert "gesamten Domain" in befund.summary


def test_gar_keine_felddaten():
    befund = nach_id(perf._feld(antwort()), "perf.crux.keine_daten")
    assert befund.severity is Severity.INFO
    assert befund.automated is False


# ------------------------------------------------------------------ Laborwert
@pytest.mark.parametrize("score,erwartet", [
    (0.95, Severity.OK), (0.80, Severity.LOW),
    (0.60, Severity.MEDIUM), (0.30, Severity.HIGH),
])
def test_laborwert(score, erwartet):
    befund = nach_id(perf._lab(antwort(score=score)), "perf.lighthouse")
    assert befund.severity is erwartet
    assert f"{score * 100:.0f}/100" in befund.title


# ------------------------------------------------------------------ Maßnahmen
def _chance(titel, ms, bytes_=0):
    details = {"type": "opportunity", "overallSavingsMs": ms}
    if bytes_:
        details["overallSavingsBytes"] = bytes_
    return {"title": titel, "details": details}


def test_massnahmen_nach_zeitgewinn_sortiert():
    audits = {"a": _chance("Bilder verkleinern", 800),
              "b": _chance("JavaScript aufteilen", 3200, 240_000),
              "c": _chance("CSS entschlacken", 400)}
    befund = nach_id(perf._massnahmen(antwort(audits=audits)), "perf.massnahmen")
    assert befund.evidence[0].startswith("JavaScript aufteilen")
    assert "234 KB" in befund.evidence[0]   # 240 000 Bytes sind 234 KiB
    assert "3 Einzelmaßnahmen" in befund.title


def test_kleine_gewinne_bleiben_draussen():
    audits = {"a": _chance("Winzigkeit", 80)}
    assert perf._massnahmen(antwort(audits=audits)) == []


def test_schwere_richtet_sich_nach_der_summe():
    viel = {"a": _chance("gross", 5000)}
    wenig = {"a": _chance("klein", 400), "b": _chance("auch klein", 300)}
    assert nach_id(perf._massnahmen(antwort(audits=viel)),
                   "perf.massnahmen").severity is Severity.HIGH
    assert nach_id(perf._massnahmen(antwort(audits=wenig)),
                   "perf.massnahmen").severity is Severity.LOW


def test_nicht_opportunity_audits_zaehlen_nicht():
    audits = {"a": {"title": "Hinweis", "details": {"type": "table"}}}
    assert perf._massnahmen(antwort(audits=audits)) == []


def test_ganzer_psi_lauf_liefert_alle_drei():
    audits = {**antwort()["lighthouseResult"]["audits"],
              "x": _chance("Bilder", 2000)}
    ctx = _Ctx(antwort(feld=messwerte(), audits=audits))
    assert ids(perf._psi(ctx)) == {"perf.crux", "perf.lighthouse", "perf.massnahmen"}
