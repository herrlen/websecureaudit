"""Werte in Texten mit Auszeichnung werden maskiert (Sicherheitsprüfung
17.10.2026: `|safe` über `str.format` setzte Adressen roh ins HTML)."""
from __future__ import annotations


def test_t_html_maskiert_die_werte():
    import portaltexte
    boese = '"><img src=x onerror=alert(1)>'
    ergebnis = str(portaltexte.t_html("registrieren.postfach_p", email=boese))
    assert "<img" not in ergebnis
    assert "&lt;img" in ergebnis
    ziel = str(portaltexte.t_html("domain.kauf_hinweis",
                                  ziel="https://x.de/?a=1&b=2"))
    assert '<a href="https://x.de/?a=1&amp;b=2">' in ziel   # Auszeichnung bleibt


def test_mfa_seite_maskiert_die_adresse(db, monkeypatch):
    import portal
    from flask import render_template
    with portal.app.test_request_context("/mfa"):
        portal.g.sprache = "de"
        seite = render_template("mfa.html", konto_mail='<script>x</script>@a.de',
                                hat_passkey=False, hat_totp=True)
    assert "<script>x</script>" not in seite
    assert "&lt;script&gt;" in seite
