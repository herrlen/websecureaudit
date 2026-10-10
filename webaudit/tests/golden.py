"""Der Produktivweg eines Prüflaufs, abgespielt aus einem Mitschnitt.

Wie app._run_audit: scan → summarize → roadmap → Claude-Plan → HTML-Bericht,
ReportLab-PDF (das, was Kunden tatsächlich bekommen) und Mailtext. Die Tests
prüfen Befunde, Kennzahlen und die Texte, die ein Kunde liest.

PSI-Szenarien:
- "abgelaufen": Google lehnt den Schlüssel mit HTTP 400 ab – der Zustand
  der Kundenberichte vom 09.10.2026.
- "ok": die echte PSI-Antwort (mobil, Lighthouse 13.5), am 2026-10-10 vom
  Server abgerufen: proximaham 74 / LCP 5,9 s (Textabsatz, gebremst durch
  render-blockierende Dateien), charcoal24 61 / LCP 9,5 s (2560-px-Bild).
  Die frühere Nachbildung (`psi_antwort`) bleibt als Rückfall.
"""
from __future__ import annotations

import functools
import gzip
import io
import json
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

HIER = Path(__file__).resolve().parent
REPO = HIER.parent.parent
sys.path.insert(0, str(HIER))
sys.path.insert(0, str(HIER.parent))
sys.path.insert(0, str(REPO))

from aufnahme import Band, abspielen, produktiv_config  # noqa: E402

PSI_SCHLUESSEL = "TESTSCHLUESSEL-golden"

DOMAINS = ("proximaham", "charcoal24")

# Werte aus Lens manuellen PSI-Läufen (mobil), 09.10.2026
PSI_WERTE = {
    "proximaham": {
        "score": 0.69, "lcp_ms": 5900, "fcp_ms": 2100, "tbt_ms": 180,
        "cls": 0.02, "si_ms": 4300,
        "lcp_snippet": '<div class="stage" style="background-image: '
                       'url(https://proximaham.com/wp-content/uploads/'
                       '2021/09/stage.jpg)">',
        "lcp_selector": "div.stage",
        "lcp_label": "Titelbild (Hintergrundbild stage.jpg)",
        "lcp_bild": "https://proximaham.com/wp-content/uploads/2021/09/stage.jpg",
        "lazy": False, "priorisiert": False,
    },
    "charcoal24": {
        "score": 0.72, "lcp_ms": 9100, "fcp_ms": 2400, "tbt_ms": 120,
        "cls": 0.01, "si_ms": 4900,
        "lcp_snippet": '<img fetchpriority="high" decoding="async" '
                       'width="2560" height="1429" src="https://charcoal24.com/'
                       'wp-content/uploads/2026/03/Charcoal24-BBQ-Tisch-'
                       'scaled.webp" class="bg attachment-original '
                       'size-original">',
        "lcp_selector": "img.bg.attachment-original",
        "lcp_label": "Titelbild Charcoal24-BBQ-Tisch-scaled.webp (2560 × 1429)",
        "lcp_bild": "https://charcoal24.com/wp-content/uploads/2026/03/"
                    "Charcoal24-BBQ-Tisch-scaled.webp",
        "lazy": False, "priorisiert": True,
    },
}


def _psi_url(base: str) -> str:
    return ("https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
            f"?url={base}&strategy=mobile&category=performance"
            f"&locale=de&key={PSI_SCHLUESSEL}")


def _sek(ms: float) -> str:
    return f"{ms / 1000:.1f} s".replace(".", ",")


def psi_antwort(domain: str) -> dict:
    """Eine Lighthouse-Antwort (v5, Lighthouse 12) mit Lens Messwerten."""
    w = PSI_WERTE[domain]
    audits = {
        "largest-contentful-paint": {
            "id": "largest-contentful-paint", "title": "Largest Contentful Paint",
            "numericValue": w["lcp_ms"], "displayValue": _sek(w["lcp_ms"]),
            "score": 0.1},
        "first-contentful-paint": {
            "id": "first-contentful-paint", "title": "First Contentful Paint",
            "numericValue": w["fcp_ms"], "displayValue": _sek(w["fcp_ms"]),
            "score": 0.8},
        "total-blocking-time": {
            "id": "total-blocking-time", "title": "Total Blocking Time",
            "numericValue": w["tbt_ms"], "displayValue": f"{w['tbt_ms']} ms",
            "score": 0.9},
        "cumulative-layout-shift": {
            "id": "cumulative-layout-shift", "title": "Cumulative Layout Shift",
            "numericValue": w["cls"],
            "displayValue": f"{w['cls']:.2f}".replace(".", ","), "score": 1},
        "speed-index": {
            "id": "speed-index", "title": "Speed Index",
            "numericValue": w["si_ms"], "displayValue": _sek(w["si_ms"]),
            "score": 0.6},
        "largest-contentful-paint-element": {
            "id": "largest-contentful-paint-element",
            "title": "Largest Contentful Paint-Element",
            "score": 0, "displayValue": _sek(w["lcp_ms"]),
            "details": {"type": "list", "items": [
                {"type": "table",
                 "headings": [{"key": "node", "valueType": "node",
                               "label": "Element"}],
                 "items": [{"node": {
                     "type": "node", "snippet": w["lcp_snippet"],
                     "selector": w["lcp_selector"],
                     "nodeLabel": w["lcp_label"]}}]},
                {"type": "table",
                 "headings": [{"key": "phase", "label": "Phase"},
                              {"key": "timing", "label": "Zeit"}],
                 "items": [
                     {"phase": "TTFB", "timing": 600},
                     {"phase": "Load Delay", "timing": 900},
                     {"phase": "Load Time", "timing": w["lcp_ms"] - 1900},
                     {"phase": "Render Delay", "timing": 400}]}]}},
        "lcp-lazy-loaded": {
            "id": "lcp-lazy-loaded",
            "title": "Largest Contentful Paint-Bild wurde nicht verzögert geladen",
            "score": 0 if w["lazy"] else 1},
        "prioritize-lcp-image": {
            "id": "prioritize-lcp-image",
            "title": "Largest Contentful Paint-Bild vorab laden",
            "score": 1 if w["priorisiert"] else 0,
            "details": {"type": "opportunity", "overallSavingsMs":
                        0 if w["priorisiert"] else 900, "items": []}},
        "modern-image-formats": {
            "id": "modern-image-formats",
            "title": "Bilder in modernen Formaten bereitstellen",
            "details": {"type": "opportunity", "overallSavingsMs": 1200,
                        "overallSavingsBytes": 380_000, "items": [
                            {"url": w["lcp_bild"], "wastedBytes": 380_000}]}},
        "uses-responsive-images": {
            "id": "uses-responsive-images",
            "title": "Bilder in passender Größe bereitstellen",
            "details": {"type": "opportunity", "overallSavingsMs": 1800,
                        "overallSavingsBytes": 610_000, "items": [
                            {"url": w["lcp_bild"], "wastedBytes": 610_000}]}},
    }
    return {
        "id": f"https://{domain}.com/",
        "loadingExperience": {},
        "originLoadingExperience": {},
        "lighthouseResult": {
            "requestedUrl": f"https://{domain}.com/",
            "finalUrl": f"https://{domain}.com/",
            "lighthouseVersion": "12.8.2",
            "configSettings": {"formFactor": "mobile", "locale": "de"},
            "categories": {"performance": {"id": "performance",
                                           "score": w["score"]}},
            "audits": audits,
        },
        "nachgebaut": "Werte aus manuellen PSI-Läufen vom 09.10.2026",
    }


def _seite(url: str, status: int, body: dict) -> dict:
    return {"url": url, "status": status,
            "headers": {"content-type": "application/json; charset=UTF-8"},
            "html": json.dumps(body), "elapsed_ms": 0.0,
            "bytes": len(json.dumps(body)), "redirects": [], "final_url": url,
            "error": None}


def _psi_einspielen(band: Band, domain: str, szenario: str) -> None:
    for base in (f"https://{domain}.com/", f"https://{domain}.com"):
        url = _psi_url(base)
        if szenario == "abgelaufen":
            seite = _seite(url, 400, {"error": {
                "code": 400,
                "message": "API key expired. Please renew the API key.",
                "status": "INVALID_ARGUMENT",
                "details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo",
                             "reason": "API_KEY_INVALID",
                             "domain": "googleapis.com"}]}})
        else:
            # Echte Antwort, am 2026-10-10 vom Server abgerufen (Lighthouse
            # 13.5); die nachgebaute `psi_antwort` nur, falls sie fehlt.
            echt = HIER / "fixtures" / "golden" / f"psi_{domain}.json.gz"
            antwort = (json.loads(gzip.open(echt, "rt", encoding="utf-8").read())
                       if echt.exists() else psi_antwort(domain))
            seite = _seite(url, 200, antwort)
        band.http[f"GET {url} redirects=True"] = seite


def _pdf_text(pdf: bytes) -> str:
    from pypdf import PdfReader
    roh = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages)
    # Zeilenumbrüche des Satzspiegels sind kein Inhalt
    return re.sub(r"\s+", " ", roh)


def _html_text(html: str) -> str:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style"]):
        t.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" "))


@dataclass
class Lauf:
    domain: str
    szenario: str
    result: object
    summary: dict
    plan: dict
    html: str
    html_text: str
    pdf_text: str
    mail_text: str
    mail_html: str
    fehlend: list

    # --- Bequemlichkeit für die Tests
    def ids(self) -> set[str]:
        return {f.id for f in self.result.findings}

    def befund(self, fid: str):
        return next((f for f in self.result.findings if f.id == fid), None)

    def befunde(self, praefix: str) -> list:
        return [f for f in self.result.findings if f.id.startswith(praefix)]

    @property
    def issues(self) -> list:
        return list(self.result.issues)

    @property
    def kundentext(self) -> str:
        """Alles, was der Kunde liest: PDF, HTML-Bericht und Mail."""
        return "\n".join((self.pdf_text, self.html_text, self.mail_text))


@functools.lru_cache(maxsize=None)
def lauf(domain: str, szenario: str = "abgelaufen", modus: str = "profi",
         module: tuple[str, ...] | None = None,
         antworten: tuple[tuple[str, str], ...] = ()) -> Lauf:
    from webaudit import __version__, claudeplan, scoring
    from webaudit.report import render_email_html, render_email_text, render_html
    from webaudit.roadmap import build as build_roadmap
    from webaudit.scanner import scan

    from pdf_fallback import render_pdf

    band = Band.laden(HIER / "fixtures" / "golden" / f"{domain}.json.gz")
    _psi_einspielen(band, domain, szenario)
    config = produktiv_config(psi_api_key=PSI_SCHLUESSEL)
    from webaudit.optionen import MODULE, Optionen
    optionen = Optionen(modus=modus, module=module or tuple(MODULE),
                        antworten=dict(antworten))
    with abspielen(band):
        result = scan(f"https://{domain}.com", config, optionen=optionen)
    summary = scoring.summarize(result)
    plan = build_roadmap(result, config.rates)
    with tempfile.TemporaryDirectory() as tmp:
        claude = claudeplan.generate(result, plan, Path(tmp))
        html = render_html(result, summary, plan, claude, __version__)
        pdf = render_pdf(result, summary, plan, claude, __version__)
        mail_text = render_email_text(result, summary, plan, claude)
        mail_html = render_email_html(result, summary, plan, claude,
                                      absender="websecureaudit")
    return Lauf(domain, szenario, result, summary, plan, html, _html_text(html),
                _pdf_text(pdf), mail_text, mail_html, list(band.fehlend))


def kennzahlen(l: Lauf) -> dict:
    """Die Zahlen für den Vorher/Nachher-Vergleich."""
    cost = l.plan["cost"]
    return {
        "note": l.summary["overall"], "stufe": l.summary["grade"],
        "befunde": {k: v for k, v in l.summary["counts"].items() if v},
        "kosten_min": round(cost["total_min"]),
        "kosten_max": round(cost["total_max"]),
    }


if __name__ == "__main__":
    for d in DOMAINS:
        for s in ("abgelaufen", "ok"):
            print(d, s, json.dumps(kennzahlen(lauf(d, s)), ensure_ascii=False))
