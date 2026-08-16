"""PDF-Ausgabe über den Druckpfad des Browsers.

Bewusst kein eigenes PDF-Layout: der HTML-Report hat bereits eine
Druckformatierung (`@media print`). Chromium rendert genau die – damit sind
HTML und PDF immer identisch, ohne zweite Vorlage zu pflegen.

Reihenfolge der Versuche:
  1. Playwright mit Chromium (falls installiert)
  2. lokal vorhandenes Chrome/Chromium über --print-to-pdf
  3. weasyprint

Ist nichts davon da, wird eine verständliche Anleitung zurückgegeben statt
eines Stacktraces.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

KOPFZEILE = ""
FUSSZEILE = (
    '<div style="font-size:8px;color:#888;width:100%;padding:0 12mm;'
    'font-family:sans-serif;display:flex;justify-content:space-between;">'
    '<span class="title"></span>'
    '<span>Seite <span class="pageNumber"></span> von '
    '<span class="totalPages"></span></span></div>')

CHROME_KANDIDATEN = [
    "chromium", "chromium-browser", "google-chrome", "google-chrome-stable",
    "/opt/pw-browsers/chromium", "/usr/bin/chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


class PDFNichtVerfuegbar(RuntimeError):
    """Kein Renderer gefunden – mit Hinweis, was zu installieren ist."""


def _via_playwright(html_pfad: Path, ziel: Path) -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        # Nicht nur ImportError: eine halb installierte Playwright-Ablage
        # wirft beim Import auch OSError.
        return False
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            seite = browser.new_page()
            seite.goto(html_pfad.resolve().as_uri(), wait_until="load")
            seite.emulate_media(media="print")
            seite.pdf(path=str(ziel), format="A4", print_background=True,
                      margin={"top": "16mm", "bottom": "16mm",
                              "left": "14mm", "right": "14mm"},
                      display_header_footer=True,
                      header_template=KOPFZEILE or "<div></div>",
                      footer_template=FUSSZEILE)
            browser.close()
        return ziel.exists()
    except Exception:
        return False


def _via_chrome(html_pfad: Path, ziel: Path) -> bool:
    binaer = next((b for b in CHROME_KANDIDATEN
                   if shutil.which(b) or Path(b).exists()), None)
    if not binaer:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        try:
            subprocess.run(
                [shutil.which(binaer) or binaer, "--headless", "--disable-gpu",
                 "--no-sandbox", f"--user-data-dir={tmp}",
                 "--no-pdf-header-footer", "--print-to-pdf-no-header",
                 f"--print-to-pdf={ziel}", html_pfad.resolve().as_uri()],
                check=True, capture_output=True, timeout=120)
        except Exception:
            return False
    return ziel.exists()


def _via_weasyprint(html_pfad: Path, ziel: Path) -> bool:
    try:
        from weasyprint import HTML  # type: ignore
    except Exception:
        # WeasyPrint bricht beim Import mit OSError ab, wenn Cairo/Pango
        # fehlen – das darf den Ausweichweg nicht mitreißen.
        return False
    try:
        HTML(filename=str(html_pfad)).write_pdf(str(ziel))
        return ziel.exists()
    except Exception:
        return False


def html_zu_pdf(html_pfad: str | Path, ziel: str | Path) -> Path:
    """Rendert den HTML-Report als PDF. Wirft PDFNichtVerfuegbar, wenn kein
    Renderer gefunden wurde."""
    html_pfad, ziel = Path(html_pfad), Path(ziel)
    if not html_pfad.exists():
        raise FileNotFoundError(html_pfad)
    for versuch in (_via_playwright, _via_chrome, _via_weasyprint):
        if versuch(html_pfad, ziel):
            return ziel
    raise PDFNichtVerfuegbar(
        "Für die PDF-Ausgabe wird ein Renderer benötigt. Eine dieser Optionen "
        "genügt:\n"
        "  pip install playwright && playwright install chromium\n"
        "  oder ein installiertes Chrome/Chromium im PATH\n"
        "  oder pip install weasyprint\n"
        "Alternativ: den HTML-Report im Browser öffnen und über "
        "„Drucken → Als PDF sichern“ ausgeben – die Druckformatierung ist "
        "im Report bereits hinterlegt.")
