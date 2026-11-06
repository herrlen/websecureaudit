"""SMTP nur mit geprüftem Zertifikat (Krypto-Audit 2026-11, F-01)."""
from __future__ import annotations

import ssl
from email.message import EmailMessage

import pytest

import post


class _Server:
    """Attrappe für smtplib.SMTP / SMTP_SSL – merkt sich, was passiert."""

    protokoll: list = []

    def __init__(self, host, port, timeout=None, context=None):
        _Server.protokoll.append(("verbinden", type(self).__name__, port, context))

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def starttls(self, context=None):
        _Server.protokoll.append(("starttls", context))

    def login(self, user, passwort):
        _Server.protokoll.append(("login", user))

    def send_message(self, nachricht, from_addr=None):
        _Server.protokoll.append(("senden",))


class _Klar(_Server):
    pass


class _Tls(_Server):
    pass


@pytest.fixture()
def smtp(monkeypatch):
    _Server.protokoll = []
    monkeypatch.setattr(post.smtplib, "SMTP", _Klar)
    monkeypatch.setattr(post.smtplib, "SMTP_SSL", _Tls)
    monkeypatch.setenv("MAIL_HOST", "smtp.beispiel.de")
    monkeypatch.setenv("MAIL_USER", "info@beispiel.de")
    monkeypatch.setenv("MAIL_PASSWORD", "x")
    monkeypatch.delenv("MAIL_USE_SSL", raising=False)
    return _Server.protokoll


def _nachricht():
    n = EmailMessage()
    n.set_content("Hallo")
    return n


def _geprueft(kontext) -> bool:
    return (isinstance(kontext, ssl.SSLContext)
            and kontext.verify_mode == ssl.CERT_REQUIRED
            and kontext.check_hostname)


def test_starttls_prueft_das_zertifikat(smtp, monkeypatch):
    monkeypatch.setenv("MAIL_PORT", "587")
    monkeypatch.setenv("MAIL_USE_TLS", "true")
    post.versenden(_nachricht())
    starttls = [e for e in smtp if e[0] == "starttls"]
    assert starttls and _geprueft(starttls[0][1])
    # Erst verschlüsseln, dann anmelden.
    assert [e[0] for e in smtp] == ["verbinden", "starttls", "login", "senden"]


def test_port_465_spricht_tls_von_anfang_an(smtp, monkeypatch):
    monkeypatch.setenv("MAIL_PORT", "465")
    post.versenden(_nachricht())
    art, klasse, _, kontext = smtp[0]
    assert klasse == "_Tls" and _geprueft(kontext)
    assert not [e for e in smtp if e[0] == "starttls"]


def test_kein_passwort_ohne_tls(smtp, monkeypatch):
    monkeypatch.setenv("MAIL_PORT", "25")
    monkeypatch.setenv("MAIL_USE_TLS", "false")
    with pytest.raises(RuntimeError):
        post.versenden(_nachricht())
    assert not [e for e in smtp if e[0] == "login"]


def test_lokaler_testserver_ohne_tls_bleibt_moeglich(smtp, monkeypatch):
    monkeypatch.setenv("MAIL_HOST", "localhost")
    monkeypatch.setenv("MAIL_PORT", "1025")
    monkeypatch.setenv("MAIL_USE_TLS", "false")
    post.versenden(_nachricht())
    assert ("login", "info@beispiel.de") in smtp
