"""Zustellbarkeit: Kopfzeilen, an denen Spamfilter Vertrauen festmachen."""
from __future__ import annotations

from email.message import EmailMessage

import pytest


@pytest.fixture()
def smtp(monkeypatch):
    """Fängt den SMTP-Versand ab und merkt sich Nachricht und Envelope."""
    import smtplib
    gesendet = []

    class Server:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context=None):
            pass

        def login(self, *a):
            pass

        def send_message(self, nachricht, from_addr=None):
            gesendet.append((nachricht, from_addr))

    monkeypatch.setattr(smtplib, "SMTP", Server)
    monkeypatch.setenv("MAIL_HOST", "mail.example")
    monkeypatch.setenv("MAIL_FROM", "info@websecureaudit.de")
    monkeypatch.setenv("MAIL_SENDER_NAME", "websecureaudit")
    return gesendet


def test_berichtsmail_kopfzeilen(smtp):
    import app
    app._send_report_mail("k@kunde.de", "kunde.de", b"%PDF-1.4",
                          {"overall": 70, "counts": {"blocker": 0, "high": 1}},
                          {"text": "Hallo", "html": "<p>Hallo</p>",
                           "verdict": "REVIEW_REQUIRED"})
    nachricht, envelope = smtp[0]
    assert nachricht["From"] == "websecureaudit <info@websecureaudit.de>"
    assert nachricht["Message-ID"].endswith("@websecureaudit.de>")
    assert nachricht["Date"]
    assert envelope == "info@websecureaudit.de"
    # Einzelbericht: Transaktionsmail, kein Abmeldekopf
    assert nachricht["List-Unsubscribe"] is None
    # Text, HTML und PDF – kein reiner Anhang
    arten = [t.get_content_type() for t in nachricht.walk()]
    assert {"text/plain", "text/html", "application/pdf"} <= set(arten)


def test_wiederkehrende_pruefung_ist_abbestellbar(smtp):
    import app
    app._send_report_mail("k@kunde.de", "kunde.de", b"%PDF-1.4",
                          {"overall": 70, "counts": {"blocker": 0, "high": 1}},
                          {"text": "Hallo", "html": "<p>Hallo</p>",
                           "verdict": "REVIEW_REQUIRED"}, wiederkehrend=True)
    kopf = smtp[0][0]["List-Unsubscribe"]
    assert "/domains>" in kopf and "mailto:info@websecureaudit.de" in kopf


def test_kopfzeilen_ohne_steuerzeichen(smtp):
    import post
    post.senden("a@b.de\r\nBcc: opfer@x.de", "Betreff\nX-Evil: 1", "Text")
    nachricht = smtp[0][0]
    assert "\n" not in nachricht["To"] and nachricht["X-Evil"] is None
    assert nachricht["Bcc"] is None


def test_testmail_befehl(smtp, monkeypatch):
    import auftraege
    assert auftraege._main(["auftraege.py", "testmail", "test@mail-tester.example"]) == 0
    nachricht, _ = smtp[0]
    assert nachricht["To"] == "test@mail-tester.example"
    assert any(t.get_content_type() == "application/pdf" for t in nachricht.walk())
