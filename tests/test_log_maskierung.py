"""Keine vollständigen E-Mail-Adressen im Protokoll (Krypto-Audit 2026-11, F-06)."""
from __future__ import annotations

import app


def test_adresse_wird_maskiert():
    assert app._adresse_maskiert("lena@beispiel.de") == "l***@beispiel.de"
    assert "lena" not in app._adresse_maskiert("lena@beispiel.de")
    assert app._adresse_maskiert("") == "***"
    assert app._adresse_maskiert("kaputt") == "***"
