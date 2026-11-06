"""TLS zur Datenbank nur mit geprüftem Zertifikat (Krypto-Audit 2026-11, F-07)."""
from __future__ import annotations

import ssl

import datenbank


def test_ohne_schalter_kein_tls(monkeypatch):
    monkeypatch.delenv("DB_TLS", raising=False)
    assert datenbank._tls_argumente() == {}


def test_mit_schalter_geprueftes_tls(monkeypatch):
    monkeypatch.setenv("DB_TLS", "true")
    monkeypatch.delenv("DB_TLS_CA", raising=False)
    kontext = datenbank._tls_argumente()["ssl"]
    assert kontext.verify_mode == ssl.CERT_REQUIRED and kontext.check_hostname
