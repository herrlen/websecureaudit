"""Erzeugt beispielreport.html neu.

Der Beispiel-Report ist der Beleg für jede Zahl auf der Landingpage. Er ist
zweimal auseinandergelaufen, weil er von Hand entstand – deshalb dieses
Skript: ein Aufruf, ein reproduzierbares Ergebnis.

    python beispielreport_erzeugen.py

Geprüft wird der Mock-Server aus `webaudit/tests/mocksite.py`: eine
erfundene WooCommerce-Installation namens „Mustershop" mit absichtlich
eingebauten Mängeln. Nichts daran ist eine echte Website.

**Zu den PageSpeed-Werten.** Der Mock-Server läuft auf localhost. Google
kann ihn nicht abrufen, ein echter PageSpeed-Lauf ist hier also unmöglich.
Damit der Beispiel-Report trotzdem zeigt, wie der Abschnitt aussieht,
stehen unten Beispielwerte – gewählt so, wie ein durchschnittlicher, nicht
optimierter WooCommerce-Shop misst. Sie sind Teil derselben Fiktion wie der
Rest des Dokuments und keine Messung an irgendeiner realen Domain.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "webaudit"))

PORT = 8099
ZIEL = Path(__file__).resolve().parent / "beispielreport.html"

# Geprueft wird ein Mock-Server auf localhost. In den Belegen stuende damit
# ueberall "http://127.0.0.1:8099" - eine Adresse, die im Beispiel-Report
# niemandem etwas sagt und wie ein Versehen aussieht. Vor dem Schreiben
# wird der Host deshalb durch eine erfundene Beispieldomain ersetzt. Das
# aendert nur die Anzeige: Gescannt wurde der Mock, jeder Befund und jede
# Zahl stammt von dort.
ANZEIGE_HOST = "mustersecurereport.de"


def _beispiel_antwort() -> dict:
    """Eine nachgebaute PageSpeed-Antwort für den Mustershop.

    Bewusst die Rohform der Google-Antwort und nicht das fertige Ergebnis:
    Daraus leitet das Werkzeug **sowohl** die Befunde **als auch** die
    Diagrammdaten mit seinen echten Funktionen ab. Ein von Hand gesetztes
    Ergebnis würde früher oder später den Befunden widersprechen – der
    Bericht zeigte dann Werte und daneben den Satz, es sei nichts gemessen
    worden.

    Die Zahlen entsprechen einem durchschnittlichen, nicht optimierten
    WooCommerce-Shop. Siehe Modulkommentar: Fiktion, keine Messung.
    """
    def audit(anzeige, wert, score, einheit="millisecond"):
        return {"displayValue": anzeige, "numericValue": wert,
                "numericUnit": einheit, "score": score}

    def chance(titel, beschreibung, ms, bytes_):
        return {"title": titel, "description": beschreibung,
                "details": {"type": "opportunity", "overallSavingsMs": ms,
                            "overallSavingsBytes": bytes_}}

    def vital(perzentil, gut, mittel, schlecht):
        return {"percentile": perzentil,
                "distributions": [{"proportion": gut / 100},
                                  {"proportion": mittel / 100},
                                  {"proportion": schlecht / 100}]}

    return {
        "id": "https://mustershop.example/",
        "lighthouseResult": {
            "lighthouseVersion": "13.4.1",
            "categories": {"performance": {"score": 0.41}},
            "audits": {
                "largest-contentful-paint": audit("4,8 s", 4800, 0.12),
                "first-contentful-paint": audit("2,1 s", 2100, 0.62),
                "speed-index": audit("5,4 s", 5400, 0.24),
                "total-blocking-time": audit("890 ms", 890, 0.18),
                "cumulative-layout-shift": audit("0,18", 0.18, 0.71, "unitless"),
                "unused-javascript": chance(
                    "Ungenutztes JavaScript entfernen",
                    "Reduziert die Übertragung und die Zeit, die der "
                    "Hauptthread mit Auswerten verbringt. "
                    "[Mehr dazu](https://web.dev/unused-javascript/)",
                    2400, 626688),
                "modern-image-formats": chance(
                    "Bilder in modernen Formaten ausliefern",
                    "WebP und AVIF sind deutlich kleiner als JPEG und PNG bei "
                    "gleicher Qualität.", 1900, 868352),
                "render-blocking-resources": chance(
                    "Rendering-blockierende Ressourcen beseitigen",
                    "Stylesheets und Skripte im Kopf verzögern den ersten "
                    "Bildaufbau.", 1300, 98304),
                "unused-css-rules": chance(
                    "Ungenutztes CSS entfernen",
                    "Ungenutzte Regeln müssen trotzdem übertragen und "
                    "ausgewertet werden.", 700, 178176),
                "server-response-time": chance(
                    "Antwortzeit des Servers verkürzen",
                    "Die Zeit bis zum ersten Byte geht direkt in jede weitere "
                    "Messung ein.", 600, 0),
            },
        },
        "loadingExperience": {
            "overall_category": "SLOW",
            "metrics": {
                "LARGEST_CONTENTFUL_PAINT_MS": vital(4100, 38, 27, 35),
                "INTERACTION_TO_NEXT_PAINT": vital(312, 54, 33, 13),
                "CUMULATIVE_LAYOUT_SHIFT_SCORE": vital(21, 61, 26, 13),
                "EXPERIMENTAL_TIME_TO_FIRST_BYTE": vital(1450, 42, 34, 24),
            },
        },
    }


def main() -> int:
    from webaudit import claudeplan, scoring
    from webaudit.config import Config
    from webaudit.report import render_html
    from webaudit.roadmap import build as build_roadmap
    from webaudit.scanner import scan

    server = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve().parent
                             / "webaudit" / "tests" / "mocksite.py"), str(PORT)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(1.5)
        # nur_oeffentliche_ziele aus: Der Mock laeuft auf localhost, und der
        # SSRF-Schutz weist genau solche Ziele sonst zu Recht ab.
        config = Config(max_pages=4, nur_oeffentliche_ziele=False,
                        check_external_intel=False)
        result = scan(f"http://127.0.0.1:{PORT}", config)
        result.meta["site_name"] = "Mustershop"

        # Befunde und Diagrammdaten aus derselben nachgebauten Antwort: Der
        # Befund "kein Schluessel" faellt weg, an seine Stelle treten die
        # drei echten PageSpeed-Befunde.
        from webaudit.checks import performance as perf
        antwort = _beispiel_antwort()
        result.findings[:] = [f for f in result.findings
                              if not f.id.startswith("perf.psi.")]
        for finding in (perf._feld(antwort) + perf._lab(antwort)
                        + perf._massnahmen(antwort)):
            result.add(finding)
        result.meta["psi"] = perf.psi_daten(antwort, "", schluessel_da=True)

        summary = scoring.summarize(result)
        plan = build_roadmap(result, config.rates)
        info = claudeplan.generate(result, plan, Path(tempfile.mkdtemp()))
        html = render_html(result, summary, plan, info, "1.12.0")
        html = (html.replace(f"127.0.0.1:{PORT}", ANZEIGE_HOST)
                    .replace("127.0.0.1", ANZEIGE_HOST))
        ZIEL.write_text(html, encoding="utf-8")
        print(f"{ZIEL.name}: {len(html)} Zeichen, {len(result.findings)} Befunde, "
              f"Note {summary['grade']} ({summary['overall']}/100)")
        return 0
    finally:
        server.terminate()
        server.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
