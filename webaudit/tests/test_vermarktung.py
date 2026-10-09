"""Angebot im Bericht: aus der Konfiguration, nicht aus dem Code."""
from __future__ import annotations

import json

from webaudit import vermarktung

from .golden import lauf


def test_standard_ohne_pakete(monkeypatch):
    monkeypatch.delenv("WEBAUDIT_VERMARKTUNG", raising=False)
    v = vermarktung.laden()
    assert v.aktiv and v.pakete == [] and v.kontakt_url.startswith("mailto:")


def test_konfiguration_aus_datei_und_umgebung(tmp_path, monkeypatch):
    datei = tmp_path / "v.json"
    datei.write_text(json.dumps({
        "titel": "Wir machen das", "pakete": [
            {"name": "Basis", "preis": "690 €", "inhalt": "Header, Updates"}],
        "termin_url": "https://termin.example"}), encoding="utf-8")
    monkeypatch.setenv("WEBAUDIT_VERMARKTUNG", str(datei))
    monkeypatch.setenv("WEBAUDIT_CTA_KONTAKT", "https://kontakt.example")
    v = vermarktung.laden()
    assert v.titel == "Wir machen das" and v.pakete[0].preis == "690 €"
    assert v.kontakt_url == "https://kontakt.example"


def test_bericht_zeigt_angebot_und_fusszeile():
    l = lauf("charcoal24")
    for text in ("Umsetzung aus einer Hand", "Angebot anfragen", "websecureaudit.de",
                 "erneut prüfen"):
        assert text in l.pdf_text, text
        assert text in l.html, text
