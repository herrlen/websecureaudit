"""Admin-Alarme: PSI-Konfigurationsfehler gehen an den Betreiber, nicht an
den Kunden – und halten den Bericht auf Wunsch zurück."""
from __future__ import annotations

import pytest


@pytest.fixture()
def daten(tmp_path, monkeypatch):
    monkeypatch.setenv("DATEN_DIR", str(tmp_path))
    monkeypatch.setenv("ADMIN_MAIL", "betreiber@example.org")
    monkeypatch.delenv("ADMIN_WEBHOOK", raising=False)
    monkeypatch.delenv("PSI_BEI_KONFIGFEHLER", raising=False)
    return tmp_path


def test_alarm_geht_an_den_betreiber(daten, postfach):
    import alarm
    assert alarm.melden("psi_config_error", "Betreff", "Text")
    assert postfach[0]["an"] == "betreiber@example.org"
    assert postfach[0]["betreff"] == "[websecureaudit] Betreff"


def test_gleicher_alarm_wird_gedrosselt(daten, postfach):
    """Bei abgelaufenem Schluessel waere es sonst eine Mail je Auftrag."""
    import alarm
    alarm.melden("psi_config_error", "a", "x")
    assert not alarm.melden("psi_config_error", "b", "y")
    assert alarm.melden("andere_art", "c", "z")
    assert [m["betreff"] for m in postfach] == ["[websecureaudit] a",
                                                "[websecureaudit] c"]


def test_alarm_wirft_nie(daten, monkeypatch):
    import alarm
    import post

    def kaputt(*a, **k):
        raise OSError("SMTP weg")

    monkeypatch.setattr(post, "senden", kaputt)
    assert alarm.melden("x", "y", "z") is False


def test_psi_text_nennt_auftrag_und_weg(daten):
    import alarm
    betreff, text = alarm.psi_text("HTTP 400: API key expired", "kunde.de",
                                   "k@kunde.de")
    assert "PageSpeed" in betreff
    assert "API key expired" in text and "kunde.de" in text
    assert "Cloud Console" in text and "nachgereicht" in text


_MAIL = {"admin_alarme": [{"art": "psi_config_error",
                           "grund": "HTTP 400: API key expired"}]}


def test_nachreichen_ist_standard(daten, postfach):
    import app
    assert app._alarme_behandeln("kunde.de", "k@kunde.de", _MAIL) is False
    assert "kunde.de" in postfach[0]["text"]


def test_zurueckhalten_konfigurierbar(daten, postfach, monkeypatch):
    import app
    monkeypatch.setenv("PSI_BEI_KONFIGFEHLER", "zurueckhalten")
    assert app._alarme_behandeln("kunde.de", "k@kunde.de", _MAIL) is True
    assert "zurückgehalten" in postfach[0]["text"]


def test_ohne_alarm_nichts(daten, postfach):
    import app
    assert app._alarme_behandeln("kunde.de", "", {"admin_alarme": []}) is False
    assert postfach == []


def test_auftrag_wird_zurueckgehalten_nicht_versendet(db, daten, postfach,
                                                      monkeypatch):
    import app
    import auftraege

    monkeypatch.setenv("PSI_BEI_KONFIGFEHLER", "zurueckhalten")
    monkeypatch.setattr(app, "_psi_gesundheit", lambda **k: True)
    monkeypatch.setattr(app, "_run_audit",
                        lambda d, e: (b"%PDF", {"overall": 50}, dict(_MAIL)))
    versendet = []
    monkeypatch.setattr(app, "_send_report_mail",
                        lambda *a, **k: versendet.append(a))
    auftraege.einreihen("kunde.de", "k@kunde.de", art="formular")
    assert auftraege.abarbeiten() == 1
    assert versendet == []
    with db.sitzung() as s:
        auftrag = s.query(db.Auftrag).one()
        assert auftrag.status == "zurueckgehalten"
        assert auftrag.empfaenger == "k@kunde.de"


def test_gesundheit_vor_dem_stapel(db, daten, postfach, monkeypatch):
    import app
    import auftraege

    aufrufe = []
    monkeypatch.setattr(app, "_psi_gesundheit",
                        lambda **k: aufrufe.append(1) or True)
    monkeypatch.setattr(app, "_run_audit",
                        lambda d, e: (b"%PDF", {"overall": 50},
                                      {"admin_alarme": [], "verdict": "PASS",
                                       "text": "", "html": ""}))
    monkeypatch.setattr(app, "_send_report_mail", lambda *a, **k: None)
    assert auftraege.abarbeiten() == 0
    assert aufrufe == []               # nichts zu tun, keine Abfrage bei Google
    auftraege.einreihen("a.de", "x@a.de", art="formular")
    auftraege.einreihen("b.de", "x@b.de", art="formular")
    assert auftraege.abarbeiten() == 2
    assert aufrufe == [1]              # einmal je Stapel


def test_gesundheit_meldet_kaputten_schluessel(daten, postfach, monkeypatch):
    import app
    from webaudit.checks import performance

    monkeypatch.setattr(performance, "psi_schluessel_pruefen",
                        lambda key, client: (False, "HTTP 400: API key expired"))
    assert app._psi_gesundheit(erzwingen=True) is False
    assert "API key expired" in postfach[0]["text"]
    # Innerhalb einer Stunde kein zweiter Abruf
    monkeypatch.setattr(performance, "psi_schluessel_pruefen",
                        lambda key, client: pytest.fail("erneut abgefragt"))
    assert app._psi_gesundheit() is False


def test_optionen_reisen_mit_dem_auftrag(db, daten, postfach, monkeypatch):
    """Formular → Auftragstabelle → Prüflauf."""
    import app
    import auftraege

    monkeypatch.setattr(app, "_psi_gesundheit", lambda **k: True)
    gesehen = {}

    def lauf(domain, empfaenger, optionen=None):
        gesehen["optionen"] = optionen
        return b"%PDF", {"overall": 50}, {"admin_alarme": [], "verdict": "PASS",
                                          "text": "", "html": ""}
    monkeypatch.setattr(app, "_run_audit", lauf)
    monkeypatch.setattr(app, "_send_report_mail", lambda *a, **k: None)
    wahl = {"modus": "einsteiger", "module": ["seo"], "antworten": {"dpo": "no"}}
    auftraege.einreihen("kunde.de", "k@kunde.de", art="formular", optionen=wahl)
    assert auftraege.abarbeiten() == 1
    assert gesehen["optionen"] == wahl


def test_startseite_zeigt_den_optionsbereich():
    import app
    html = app._landing_page_html(sprache="de")
    assert 'name="optionen_gesendet"' in html
    assert 'name="modul_seo"' in html and 'name="scope_zielgruppe"' in html
    assert "Einsteiger" in html
    assert "Beginner" in app._landing_page_html(sprache="en")
