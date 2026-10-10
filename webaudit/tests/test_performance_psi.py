"""PageSpeed Insights: Felddaten, Laborwert und Einzelmaßnahmen."""
from __future__ import annotations

import json

import pytest

from webaudit.checks import performance as perf
from webaudit.config import Config
from webaudit.models import Page, Severity


class _Ctx:
    """Doppelgaenger fuer Kontext und HTTP-Client.

    Spricht `get` und liefert eine echte `Page`: Der Abruf wertet seit der
    Unterscheidung der Fehlergruende den Statuscode aus, nicht nur den Rumpf.
    """

    def __init__(self, antwort=None, key="schluessel", status=200, fehler=None,
                 rumpf=None):
        self.base = "https://beispiel.de/"
        self.config = Config(psi_api_key=key)
        self.antwort = antwort
        self.status = status
        self.fehler = fehler
        self.rumpf = rumpf
        self.gefragt: list[str] = []
        self.extra: dict = {}
        self.client = self

    def get(self, url, **kw):
        self.gefragt.append(url)
        if self.rumpf is not None:
            text = self.rumpf
        else:
            text = json.dumps(self.antwort) if self.antwort is not None else ""
        return Page(url=url, status=self.status, headers={}, html=text,
                    elapsed_ms=1.0, bytes=len(text), error=self.fehler)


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
ADMIN = ("Cloud Console", "IP-Beschränkung", "PSI_API_KEY", "Kontingent",
         "Schlüssel", "HTTP")


def _nur_nachreichen(ctx):
    """Fehler auf unserer Seite: Der Kunde liest nur den neutralen Hinweis."""
    befunde = perf._psi(ctx)
    assert ids(befunde) == {"perf.psi.nachgereicht"}
    befund = befunde[0]
    for wort in ADMIN:
        assert wort not in befund.title + befund.summary + befund.manual_check
    assert ctx.extra["psi"]["grund"] == perf.NACHREICHEN
    return befund


def _alarm(ctx):
    alarme = ctx.extra.get("admin_alarme") or []
    assert [a["art"] for a in alarme] == ["psi_config_error"]
    return alarme[0]["grund"]


def test_ohne_schluessel_kein_admintext_aber_alarm():
    """Bis 1.19 stand „PSI_API_KEY hinterlegen" im Kundenbericht."""
    ctx = _Ctx(key=None)
    befund = _nur_nachreichen(ctx)
    assert befund.automated is False
    assert "PSI_API_KEY" in _alarm(ctx)


def test_deutsche_schreibweise_und_locale():
    """Ein deutscher Bericht mit „4.10 s" mitten drin liest sich falsch."""
    ctx = _Ctx(antwort(feld=messwerte(lcp=4100)))
    befunde = perf._psi(ctx)
    assert "locale=de" in ctx.gefragt[0]
    crux = nach_id(befunde, "perf.crux")
    assert any("4,10 s" in z for z in crux.evidence), crux.evidence
    assert not any("4.10" in z for z in crux.evidence)
    feld = ctx.extra["psi"]["feld"]["metriken"]
    assert feld[0]["anzeige"] == "4,10 s"


def test_mobil_wird_abgefragt():
    ctx = _Ctx(antwort(feld=messwerte()))
    perf._psi(ctx)
    assert "strategy=mobile" in ctx.gefragt[0]


def test_leere_antwort_ist_voruebergehend():
    ctx = _Ctx(None)
    _nur_nachreichen(ctx)
    assert not ctx.extra.get("admin_alarme")


def _fehlerrumpf(meldung, code=403, grund=""):
    fehler = {"code": code, "message": meldung}
    if grund:
        fehler["details"] = [{"reason": grund}]
    return json.dumps({"error": fehler})


def test_abgelaufener_schluessel_ist_kein_erreichbarkeitsproblem():
    """Der Fall vom 09.10.2026: HTTP 400 „API key expired" stand als
    „Adresse muss öffentlich erreichbar sein" in jedem Kundenbericht."""
    ctx = _Ctx(status=400, rumpf=_fehlerrumpf(
        "API key expired. Please renew the API key.", 400, "API_KEY_INVALID"))
    _nur_nachreichen(ctx)
    grund = _alarm(ctx)
    assert "expired" in grund
    assert "öffentlich erreichbar" not in grund


def test_abgelehnter_schluessel_nennt_dem_betreiber_die_ip_beschraenkung():
    """Ein 403 ist fast immer die IP-Beschraenkung – das gehoert in den
    Alarm, nicht in den Bericht."""
    ctx = _Ctx(status=403, rumpf=_fehlerrumpf(
        "The provided API key has an IP address restriction."))
    _nur_nachreichen(ctx)
    grund = _alarm(ctx)
    assert "403" in grund and "IP-Beschränkung" in grund and "IPv6" in grund


def test_der_schluessel_steht_nicht_im_alarm():
    """Googles Meldung wiederholt gern die Anfrage – samt Schluessel."""
    ctx = _Ctx(status=403, key="geheim123",
               rumpf=_fehlerrumpf("Key geheim123 is not authorized."))
    _nur_nachreichen(ctx)
    grund = _alarm(ctx)
    assert "geheim123" not in grund
    assert "<Schlüssel>" in grund


def test_erschoepftes_kontingent():
    ctx = _Ctx(status=429, rumpf=_fehlerrumpf("Quota exceeded.", 429))
    _nur_nachreichen(ctx)
    assert "Kontingent" in _alarm(ctx)


def test_zeitueberschreitung_ohne_alarm():
    ctx = _Ctx(status=0, fehler="Read timed out. (read timeout=30)")
    _nur_nachreichen(ctx)
    assert not ctx.extra.get("admin_alarme")


def test_unerreichbare_zielseite_steht_im_bericht():
    """Das betrifft die Seite des Kunden – das soll er lesen."""
    ctx = _Ctx(status=400, rumpf=_fehlerrumpf(
        "Lighthouse returned error: FAILED_DOCUMENT_REQUEST.", 400))
    befund = nach_id(perf._psi(ctx), "perf.psi.fehler")
    assert "öffentlich erreichbar" in befund.summary
    assert "Cloud Console" not in befund.manual_check
    assert not ctx.extra.get("admin_alarme")


@pytest.mark.parametrize("status,meldung,fehler,art", [
    (400, "API key expired. Please renew the API key.", None, perf.KONFIG),
    (400, "API key not valid. Please pass a valid API key.", None, perf.KONFIG),
    (403, "Requests from this IP are blocked.", None, perf.KONFIG),
    (429, "Quota exceeded", None, perf.KONFIG),
    (400, "Lighthouse returned error: NO_FCP", None, perf.ZIEL),
    (500, "Lighthouse returned error: FAILED_DOCUMENT_REQUEST", None, perf.ZIEL),
    (500, "Internal error", None, perf.ZEIT),
    (0, "", "Read timed out", perf.ZEIT),
    (0, "", "Name or service not known", perf.KONFIG),
])
def test_fehlerart(status, meldung, fehler, art):
    assert perf.psi_fehlerart(status, meldung, fehler) == art


class _Client:
    def __init__(self, status, rumpf="", fehler=None):
        self.antwort = Page(url="x", status=status, headers={}, html=rumpf,
                            elapsed_ms=1.0, bytes=len(rumpf), error=fehler)
        self.gefragt = []

    def get(self, url, **kw):
        self.gefragt.append(url)
        return self.antwort


def test_gesundheit_gueltiger_schluessel():
    """Ein gueltiger Schluessel scheitert erst an der absichtlich falschen
    Adresse – ohne Lighthouse-Lauf."""
    client = _Client(400, _fehlerrumpf("Invalid value at 'url'", 400))
    assert perf.psi_schluessel_pruefen("k", client) == (True, "")
    assert "url=gesundheitspruefung" in client.gefragt[0]


def test_gesundheit_abgelaufener_schluessel():
    client = _Client(400, _fehlerrumpf("API key expired.", 400, "API_KEY_INVALID"))
    ok, grund = perf.psi_schluessel_pruefen("geheim", client)
    assert not ok and "expired" in grund and "geheim" not in grund
    assert "{" not in grund          # Googles Meldung, nicht das rohe JSON


def test_gesundheit_ohne_schluessel():
    assert perf.psi_schluessel_pruefen(None, _Client(200))[0] is False


# ------------------------------------------------------------------ LCP
def _lcp_antwort(ms, snippet, label="Titelbild", lazy_score=1, extra=None):
    audits = {
        "largest-contentful-paint": {"numericValue": ms, "displayValue": "5,9 s"},
        "largest-contentful-paint-element": {"details": {"type": "list", "items": [
            {"type": "table", "items": [{"node": {
                "snippet": snippet, "nodeLabel": label}}]}]}},
        "lcp-lazy-loaded": {"score": lazy_score},
    }
    audits.update(extra or {})
    return antwort(audits=audits)


def test_lcp_gut_kein_befund():
    assert perf._lcp(_lcp_antwort(2100, '<img src="/a.webp">')) == []


def test_lcp_nennt_element_und_nur_fehlende_massnahmen():
    befund = perf._lcp(_lcp_antwort(
        5900, '<img src="https://x.de/hero.jpg" width="2400" loading="lazy">',
        lazy_score=0))[0]
    assert befund.severity is Severity.HIGH
    assert "Titelbild" in befund.summary
    assert "https://x.de/hero.jpg" in " ".join(befund.evidence)
    r = befund.recommendation
    assert 'loading="lazy"' in r and 'fetchpriority="high"' in r
    assert "srcset" in r and "2400 px" in r and "WebP" in r


def test_lcp_umgesetztes_wird_nicht_empfohlen():
    befund = perf._lcp(_lcp_antwort(
        3100, '<img fetchpriority="high" src="/hero.avif" width="800">'))[0]
    assert befund.severity is Severity.MEDIUM
    assert "fetchpriority" not in befund.recommendation
    assert "WebP" not in befund.recommendation
    assert "srcset" not in befund.recommendation


def test_lcp_hintergrundbild():
    befund = perf._lcp(_lcp_antwort(
        5000, '<div class="stage" style="background-image: url(/s/stage.jpg)">'))[0]
    assert "/s/stage.jpg" in " ".join(befund.evidence)
    assert "CSS-Hintergrund" in befund.recommendation
    assert "preload" in befund.recommendation


def test_lcp_altes_elementformat():
    """Vor Lighthouse 10 war das Element eine einfache Tabelle."""
    data = antwort(audits={
        "largest-contentful-paint": {"numericValue": 4200},
        "largest-contentful-paint-element": {"details": {"type": "table", "items": [
            {"node": {"snippet": '<img src="/a.png">', "nodeLabel": "Hero"}}]}}})
    assert "Hero" in perf._lcp(data)[0].summary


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
    assert any("0,08" in z for z in befund.evidence)   # deutsche Schreibweise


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


# ------------------------------------------------------------------ Lighthouse 13
def _lh13(ms, knoten, pruef=None, phasen=None, blockiert=None, bilder=None):
    audits = {
        "largest-contentful-paint": {"numericValue": ms, "displayValue": "6,0 s"},
        "lcp-breakdown-insight": {"details": {"type": "list", "items": [
            {"type": "table", "items": [{"subpart": k, "duration": v}
                                        for k, v in (phasen or {}).items()]},
            knoten]}},
    }
    if pruef is not None:
        audits["lcp-discovery-insight"] = {"details": {"type": "list", "items": [
            {"type": "checklist", "items": {k: {"value": v} for k, v in pruef.items()}},
            knoten]}}
    if blockiert:
        audits["render-blocking-insight"] = {"score": 0, "metricSavings": {"LCP": 1600},
                                             "details": {"items": [
            {"url": u, "wastedMs": w} for u, w in blockiert]}}
    if bilder:
        audits["image-delivery-insight"] = {"score": 0, "metricSavings": {"LCP": 1500},
                                            "details": {"items": bilder}}
    return antwort(audits=audits)


def test_lh13_textelement_mit_blockierenden_dateien():
    """proximaham am 2026-10-10: Textabsatz, 1,4 s Render-Verzögerung."""
    data = _lh13(5900, {"nodeLabel": "Proxima ist Ihr Partner", "snippet": "<p>"},
                 phasen={"timeToFirstByte": 2, "elementRenderDelay": 1394},
                 blockiert=[("https://x.de/wp-includes/js/jquery/jquery.min.js", 1142),
                            ("https://fonts.googleapis.com/css2?family=Ubuntu", 751)])
    f = perf._lcp(data)[0]
    assert "(Text)" in " ".join(f.evidence)
    assert "jquery.min.js (~1,1 s)" in f.recommendation
    assert "fonts.googleapis.com" in f.recommendation and "Google Fonts lokal" in f.recommendation
    assert "srcset" not in f.recommendation and "fetchpriority" not in f.recommendation
    assert "Render-Verzögerung 1,4 s" in " ".join(f.evidence)


def test_lh13_bild_mit_pruefliste():
    """charcoal24: fetchpriority und eager schon richtig – nicht empfehlen."""
    snippet = ('<img fetchpriority="high" width="2560" '
               'src="https://x.de/wp-content/uploads/hero-sca…">')
    data = _lh13(9500, {"nodeLabel": "Grill", "snippet": snippet, "selector": "img.bg"},
                 pruef={"priorityHinted": True, "eagerlyLoaded": True,
                        "requestDiscoverable": True},
                 phasen={"resourceLoadDuration": 2000, "elementRenderDelay": 300},
                 bilder=[{"node": {"selector": "img.bg"}, "url": "https://x.de/a.webp",
                          "wastedBytes": 450_000}])
    f = perf._lcp(data)[0]
    assert "srcset" in f.recommendation and "439 KiB" in f.recommendation
    assert "fetchpriority" not in f.recommendation and "lazy" not in f.recommendation


def test_lh13_insights_als_einzelmassnahmen():
    data = _lh13(3000, {"nodeLabel": "x", "snippet": "<p>"},
                 blockiert=[("https://x.de/a.css", 900)])
    befund = nach_id(perf._massnahmen(data), "perf.massnahmen")
    assert "1.6" in befund.title or "1,6" in befund.title
