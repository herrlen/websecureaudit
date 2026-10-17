"""Kleinere Härtungen aus der Sicherheitsprüfung vom 17.10.2026."""
from __future__ import annotations


def test_www_weiterleitung_folgt_der_konfiguration():
    """Nie aus dem Host-Header: "Host: www.boese.example" bliebe sonst eine
    Weiterleitung nach boese.example."""
    import app
    assert app._kanonisches_ziel("/hilfe?x=1") == "https://websecureaudit.de/hilfe?x=1"
    assert app._kanonisches_ziel("//boese.example/") == "https://websecureaudit.de//boese.example/"
    assert app._kanonisches_ziel("") == "https://websecureaudit.de/"


def test_sicherheitskopfzeilen_der_verkaufsseite():
    import app
    kopf = app._security_headers("<html></html>")
    assert kopf["X-Frame-Options"] == "DENY"
    assert kopf["Cross-Origin-Resource-Policy"] == "same-origin"
    assert "frame-ancestors 'none'" in kopf["Content-Security-Policy"]
