"""Formular der Startseite: keine Fremdscans (Sicherheitsprüfung 17.10.2026).

Befund 8: Public Suffixes und Freemail-Domains als Ziel, IP aus dem ersten
X-Forwarded-For-Wert, Grenzen nur im Speicher. Seitdem: Suffix- und
Freemail-Sperre, Double-Opt-in per Mail, Grenzen in der Datenbank, IP vom
eigenen Proxy.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pytest

import formularschutz as fs


def jetzt():
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ------------------------------------------------------------ Domainregeln
@pytest.mark.parametrize("domain", ["de", "co.uk", "com.au", "github.io",
                                    "www.co.uk", "myshopify.com", "com.de"])
def test_suffixe_sind_keine_ziele(domain):
    import app
    with pytest.raises(app.EingabeFehler) as fehler:
        app._validate_domain(domain)
    assert fehler.value.schluessel == "fehler.domain_suffix"


@pytest.mark.parametrize("domain", ["gmail.com", "www.gmx.de", "web.de",
                                    "t-online.de", "outlook.com", "icloud.com"])
def test_freemail_ist_kein_ziel(domain):
    import app
    with pytest.raises(app.EingabeFehler) as fehler:
        app._validate_domain(domain)
    assert fehler.value.schluessel == "fehler.domain_freemail"


@pytest.mark.parametrize("domain", ["beispiel.de", "beispiel.co.uk",
                                    "lena.github.io", "org.de", "shop.myshopify.com"])
def test_eigene_domains_gehen(domain):
    import app
    assert app._validate_domain(domain) == domain


def test_formular_lehnt_gmail_ab():
    import app
    seite = app.create_app().dispatch("POST", "/", {
        app.CSRF_FIELD: app._csrf_token(), "domain": "gmail.com",
        "email": "irgendwer@gmail.com", "consent": "ja"}).data.decode()
    assert "E-Mail-Anbietern" in seite


# ---------------------------------------------------------------- Client-IP
@pytest.mark.parametrize("xff, erwartet", [
    ("6.6.6.6, 203.0.113.9", "203.0.113.9"),   # erster Wert gefälscht
    ("203.0.113.9", "203.0.113.9"),
    ("", "10.0.0.2"),                           # ohne Proxy-Kopf
    ("Unsinn", "10.0.0.2"),
])
def test_ip_vom_eigenen_proxy(xff, erwartet):
    assert fs.client_ip(xff, "10.0.0.2", stufen=1) == erwartet


def test_ip_ohne_proxy_ignoriert_die_kopfzeile():
    assert fs.client_ip("6.6.6.6", "198.51.100.1", stufen=0) == "198.51.100.1"


# ------------------------------------------------------------- Double-Opt-in
@pytest.fixture()
def formular(db, monkeypatch):
    import app
    gesendet: list[tuple] = []
    monkeypatch.setattr(app, "_send_mail",
                        lambda an, betreff, text, html, **k:
                        gesendet.append((an, betreff, text, html)))
    monkeypatch.setattr(app, "_smtp_configured", lambda: True)
    monkeypatch.setattr(app, "_assert_scannable", lambda d: None)
    monkeypatch.setattr(app, "_rate_limited", lambda key: False)
    return app, gesendet


def _token(gesendet):
    return re.search(r"\?t=([A-Za-z0-9_-]+)", gesendet[-1][2]).group(1)


def _status(db):
    with db.sitzung() as s:
        return [a.status for a in s.query(db.Auftrag).order_by(db.Auftrag.id)]


def test_formular_prueft_erst_nach_bestaetigung(db, formular):
    import auftraege
    app, gesendet = formular
    meldung = app._queue_audit("beispiel.de", "wer@beispiel.de")
    assert "Link" in meldung
    assert gesendet[-1][0] == "wer@beispiel.de"
    assert "bestätigen" in gesendet[-1][1]
    assert _status(db) == ["unbestaetigt"]
    assert auftraege._beanspruchen("test") is None      # nichts zu tun
    with db.sitzung() as s:
        assert _token(gesendet) not in (s.query(db.Auftrag).one().bestaetigung_hash or "")


def test_get_auf_den_link_loest_nichts_aus(db, formular):
    app, gesendet = formular
    app._queue_audit("beispiel.de", "wer@beispiel.de")
    seite = app.create_app().dispatch(
        "GET", "/pruefung-bestaetigen", {"t": _token(gesendet)})
    assert "jetzt prüfen" in seite.data.decode()
    assert _status(db) == ["unbestaetigt"]


def test_bestaetigen_gibt_frei_und_gilt_einmal(db, formular):
    app, gesendet = formular
    app._queue_audit("beispiel.de", "wer@beispiel.de")
    token = _token(gesendet)
    anwendung = app.create_app()
    daten = {"t": token, app.CSRF_FIELD: app._csrf_token()}
    seite = anwendung.dispatch("POST", "/pruefung-bestaetigen", dict(daten))
    assert "wird jetzt erstellt" in seite.data.decode()
    assert _status(db) == ["wartend"]
    nochmal = anwendung.dispatch("POST", "/pruefung-bestaetigen", dict(daten))
    assert "ungültig" in nochmal.data.decode()
    assert _status(db) == ["wartend"]


def test_bestaetigen_braucht_das_csrf_token(db, formular):
    app, gesendet = formular
    app._queue_audit("beispiel.de", "wer@beispiel.de")
    app.create_app().dispatch("POST", "/pruefung-bestaetigen",
                              {"t": _token(gesendet)})
    assert _status(db) == ["unbestaetigt"]


def test_abgelaufener_link(db, formular):
    app, gesendet = formular
    app._queue_audit("beispiel.de", "wer@beispiel.de")
    with db.sitzung() as s:
        s.query(db.Auftrag).one().angelegt_am = jetzt() - timedelta(hours=25)
        s.commit()
    seite = app.create_app().dispatch("POST", "/pruefung-bestaetigen", {
        "t": _token(gesendet), app.CSRF_FIELD: app._csrf_token()})
    assert "abgelaufen" in seite.data.decode()
    assert _status(db) == ["unbestaetigt"]


def test_kontingent_greift_beim_bestaetigen(db, formular, monkeypatch):
    import auftraege
    app, gesendet = formular
    monkeypatch.setattr(auftraege, "MAX_LAEUFE_PRO_TAG", 1)
    app._queue_audit("beispiel.de", "wer@beispiel.de")
    erster = _token(gesendet)
    app._queue_audit("beispiel.de", "wer@beispiel.de")
    zweiter = _token(gesendet)
    anwendung = app.create_app()
    anwendung.dispatch("POST", "/pruefung-bestaetigen",
                       {"t": erster, app.CSRF_FIELD: app._csrf_token()})
    with db.sitzung() as s:   # der erste ist fertig, ein Lauf zählt
        s.query(db.Auftrag).filter(db.Auftrag.status == "wartend").one().status = "fertig"
        s.add(db.Lauf(lauf_id="x1", domain_name="beispiel.de",
                      ergebnis_pfad="x", zeitpunkt=jetzt()))
        s.commit()
    seite = anwendung.dispatch("POST", "/pruefung-bestaetigen",
                               {"t": zweiter, app.CSRF_FIELD: app._csrf_token()})
    assert "aufgebraucht" in seite.data.decode()
    assert "unbestaetigt" in _status(db)


def test_grenze_je_empfaenger_steht_in_der_datenbank(db, formular, monkeypatch):
    app, _ = formular
    monkeypatch.setenv("FORMULAR_JE_EMPFAENGER", "2")
    app._queue_audit("beispiel.de", "wer@beispiel.de")
    app._queue_audit("beispiel.de", "wer@beispiel.de")
    with pytest.raises(app.EingabeFehler) as fehler:
        app._queue_audit("beispiel.de", "wer@beispiel.de")
    assert fehler.value.schluessel == "fehler.zu_viele_adresse"


def test_globale_tagesgrenze(db, formular, monkeypatch):
    app, _ = formular
    monkeypatch.setenv("FORMULAR_PRO_TAG", "2")
    app._queue_audit("a.de", "x@a.de")
    app._queue_audit("b.de", "x@b.de")
    with pytest.raises(app.EingabeFehler) as fehler:
        app._queue_audit("c.de", "x@c.de")
    assert fehler.value.schluessel == "fehler.tagesgrenze"


def test_nie_bestaetigte_werden_geloescht(db, formular):
    import auftraege
    app, _ = formular
    app._queue_audit("beispiel.de", "wer@beispiel.de")
    with db.sitzung() as s:
        s.query(db.Auftrag).one().angelegt_am = jetzt() - timedelta(hours=49)
        s.commit()
    assert auftraege.unbestaetigte_entfernen() == 1
    assert _status(db) == []


def test_englischer_link_fuehrt_auf_die_englische_seite(db, formular):
    app, gesendet = formular
    app._queue_audit("beispiel.de", "wer@beispiel.de", "", "en")
    assert "/en/pruefung-bestaetigen?t=" in gesendet[-1][2]
    assert gesendet[-1][1] == "Confirm the scan of beispiel.de"
    seite = app.create_app().dispatch("GET", "/en/pruefung-bestaetigen",
                                      {"t": _token(gesendet)})
    assert "Yes, scan now" in seite.data.decode()


# ------------------------------------------------- Kontingent ohne Wettlauf
def test_sperre_legt_die_guthabenzeile_einmal_an(db):
    import auftraege
    auftraege.einreihen("beispiel.de", "a@beispiel.de")
    with db.sitzung() as s:
        s.query(db.Auftrag).one().status = "fertig"
        s.add(db.Lauf(lauf_id="x1", domain_name="beispiel.de",
                      ergebnis_pfad="x", zeitpunkt=jetzt()))
        s.commit()
    with pytest.raises(auftraege.KontingentErschoepft):
        auftraege.einreihen("beispiel.de", "a@beispiel.de")
    with db.sitzung() as s:
        zeilen = s.query(db.Guthaben).filter_by(domain_name="beispiel.de").all()
        assert len(zeilen) == 1 and zeilen[0].verbleibend == 0
