"""Domain-Nachweis gilt nicht für immer (Sicherheitsprüfung 17.10.2026).

Vor geplanten Läufen und vor dem Einsatz eines hinterlegten Zugangs wird
ein Nachweis, der älter als NACHWEIS_GUELTIG_TAGE ist, neu belegt. Schlägt
das fehl, verliert die Domain den Nachweis und die Wiederholung pausiert.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest


def jetzt():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@pytest.fixture()
def alt(db, monkeypatch):
    """Konto mit wöchentlicher Prüfung und einem 40 Tage alten Nachweis."""
    import auftraege
    monkeypatch.setattr(auftraege, "MAX_LAEUFE_PRO_TAG", 10)
    monkeypatch.setenv("NACHWEIS_GUELTIG_TAGE", "30")
    with db.sitzung() as s:
        konto = db.Konto(email="k@beispiel.de", bestaetigt_am=jetzt())
        s.add(konto)
        s.flush()
        domain = db.Domain(konto_id=konto.id, name="beispiel.de",
                           nachweis_verfahren="dns",
                           nachweis_wert="websecureaudit-nachweis=abc",
                           nachweis_bestaetigt_am=jetzt() - timedelta(days=40),
                           intervall="woechentlich")
        s.add(domain)
        s.commit()
        return {"konto": konto.id, "domain": domain.id}


def _domain(db, domain_id):
    with db.sitzung() as s:
        d = s.get(db.Domain, domain_id)
        return d.nachweis_bestaetigt_am, d.intervall


def _auftraege(db):
    with db.sitzung() as s:
        return s.query(db.Auftrag).count()


def test_alter_nachweis_wird_neu_belegt(db, alt, monkeypatch):
    import auftraege
    import nachweis
    monkeypatch.setattr(nachweis, "txt_eintraege",
                        lambda name: ["websecureaudit-nachweis=abc"])
    assert auftraege.planen() == 1
    bestaetigt, intervall = _domain(db, alt["domain"])
    assert bestaetigt > jetzt() - timedelta(minutes=5)
    assert intervall == "woechentlich"


def test_verlorener_nachweis_pausiert_die_wiederholung(db, alt, monkeypatch):
    import auftraege
    import nachweis
    monkeypatch.setattr(nachweis, "txt_eintraege", lambda name: [])
    assert auftraege.planen() == 0
    assert _auftraege(db) == 0
    assert _domain(db, alt["domain"]) == (None, "aus")


def test_frischer_nachweis_ohne_dns_abfrage(db, alt, monkeypatch):
    import auftraege
    import nachweis
    with db.sitzung() as s:
        s.get(db.Domain, alt["domain"]).nachweis_bestaetigt_am = jetzt()
        s.commit()

    def nie(name):
        raise AssertionError("frischer Nachweis wird nicht neu belegt")
    monkeypatch.setattr(nachweis, "txt_eintraege", nie)
    monkeypatch.setattr(nachweis, "datei_inhalt", nie)
    assert auftraege.planen() == 1


def test_zugang_nur_mit_frischem_nachweis(db, alt, monkeypatch):
    import geheimnis
    import nachweis
    import zugaenge
    monkeypatch.setenv("ZUGANG_SCHLUESSEL", geheimnis.schluessel_erzeugen())
    with db.sitzung() as s:
        s.get(db.Domain, alt["domain"]).nachweis_bestaetigt_am = jetzt()
        s.commit()
    zugaenge.speichern(alt["konto"], alt["domain"], "wordpress_app", "lena",
                       "abcd efgh ijkl mnop qrst uvwx")
    with db.sitzung() as s:
        s.get(db.Domain, alt["domain"]).nachweis_bestaetigt_am = \
            jetzt() - timedelta(days=40)
        s.commit()
    monkeypatch.setattr(nachweis, "txt_eintraege", lambda name: [])
    assert zugaenge.fuer_scan("beispiel.de", alt["konto"]) is None
    assert _domain(db, alt["domain"]) == (None, "aus")
