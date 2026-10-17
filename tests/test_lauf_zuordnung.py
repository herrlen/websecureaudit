"""Wem ein Lauf gehoert, wenn mehrere Konten dieselbe Domain nachgewiesen haben.

Bis 2026-10-17 hing jeder Lauf am Konto mit dem aeltesten Nachweis. Startete
ein zweites Konto die Pruefung im Portal, landete der Bericht beim ersten
und war fuer das startende unsichtbar.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

DOMAIN = "beispiel.de"
_MAIL = {"admin_alarme": [], "verdict": "PASS", "text": "", "html": ""}


@pytest.fixture()
def umgebung(db, tmp_path, monkeypatch):
    """Zwei Konten, beide mit nachgewiesener Domain; A hat zuerst bestaetigt.

    Die Ablage laeuft echt bis in die Tabelle `lauf`; nur das Schreiben der
    Ergebnisdatei und der Scan selbst sind ersetzt.
    """
    import app
    import auftraege
    import speicher
    from webaudit import archiv

    monkeypatch.setattr(speicher, "DATEN_VERZEICHNIS", tmp_path)
    monkeypatch.setattr(archiv, "speichern", lambda *a, **k: None)
    monkeypatch.setattr(auftraege, "MAX_LAEUFE_PRO_TAG", 10)
    monkeypatch.setattr(app, "_psi_gesundheit", lambda **k: True)
    monkeypatch.setattr(app, "_send_report_mail", lambda *a, **k: None)

    def lauf(domain, empfaenger, optionen=None, konto_id=None):
        summary = {"grade": "B", "overall": 80, "issue_count": 1, "counts": {}}
        speicher.ablegen(None, None, domain, summary, empfaenger=empfaenger,
                         konto_id=konto_id)
        return b"%PDF", {"overall": 80}, dict(_MAIL)
    monkeypatch.setattr(app, "_run_audit", lauf)

    frueher = datetime(2026, 9, 1)
    with db.sitzung() as s:
        a = db.Konto(email="a@beispiel.de")
        b = db.Konto(email="b@beispiel.de")
        fremd = db.Konto(email="c@anders.de")
        s.add_all([a, b, fremd])
        s.flush()
        s.add_all([
            db.Domain(konto_id=a.id, name=DOMAIN, nachweis_bestaetigt_am=frueher),
            db.Domain(konto_id=b.id, name=DOMAIN,
                      nachweis_bestaetigt_am=frueher + timedelta(days=10)),
            # c hat die Domain angelegt, aber nie nachgewiesen
            db.Domain(konto_id=fremd.id, name=DOMAIN),
        ])
        s.commit()
        ids = {"a": a.id, "b": b.id, "c": fremd.id}
    return ids


def _laeufe(db):
    with db.sitzung() as s:
        return [(z.konto_id, z.empfaenger) for z in s.query(db.Lauf).all()]


def test_portalstart_von_b_gehoert_b(db, umgebung):
    import auftraege
    import berichte

    auftraege.einreihen(DOMAIN, "b@beispiel.de", art="portal",
                        konto_id=umgebung["b"])
    assert auftraege.abarbeiten() == 1
    assert _laeufe(db) == [(umgebung["b"], "b@beispiel.de")]
    assert len(berichte.laeufe(umgebung["b"])) == 1
    # A hat die Domain zuerst nachgewiesen und sieht den Bericht trotzdem nicht
    assert berichte.laeufe(umgebung["a"]) == []
    lauf_id = berichte.laeufe(umgebung["b"])[0]["lauf_id"]
    with pytest.raises(PermissionError):
        berichte.zugriff_pruefen(umgebung["a"], lauf_id)


def test_wartender_auftrag_von_a_schluckt_den_von_b_nicht(db, umgebung):
    """Die Zusammenlegung gleicher Auftraege gilt nur je Auftraggeber."""
    import auftraege

    erster = auftraege.einreihen(DOMAIN, "a@beispiel.de", art="portal",
                                 konto_id=umgebung["a"])
    zweiter = auftraege.einreihen(DOMAIN, "b@beispiel.de", art="portal",
                                  konto_id=umgebung["b"])
    assert erster != zweiter
    # Derselbe Auftraggeber bekommt weiter seinen wartenden Auftrag zurueck
    assert auftraege.einreihen(DOMAIN, "b@beispiel.de", art="portal",
                               konto_id=umgebung["b"]) == zweiter
    assert auftraege.abarbeiten() == 2
    assert sorted(_laeufe(db)) == sorted([(umgebung["a"], "a@beispiel.de"),
                                          (umgebung["b"], "b@beispiel.de")])


def test_konto_ohne_nachweis_bekommt_keinen_lauf(db, umgebung):
    """Der Nachweis bleibt Pflicht – auch fuer das startende Konto."""
    import auftraege

    auftraege.einreihen(DOMAIN, "c@anders.de", art="portal",
                        konto_id=umgebung["c"])
    assert auftraege.abarbeiten() == 1
    assert _laeufe(db) == [(None, "c@anders.de")]


def test_wiederkehrende_pruefung_gehoert_dem_konto_mit_dem_intervall(db, umgebung):
    import auftraege

    with db.sitzung() as s:
        domain_b = (s.query(db.Domain)
                    .filter(db.Domain.konto_id == umgebung["b"]).one())
        domain_b.intervall = "woechentlich"
        s.commit()
    assert auftraege.planen() == 1
    assert auftraege.abarbeiten() == 1
    assert _laeufe(db) == [(umgebung["b"], "b@beispiel.de")]


def test_formular_fremder_empfaenger_bleibt_ohne_konto(db, umgebung):
    """Eine fremde Anfrage ueber die Startseite landet in keinem Konto."""
    import auftraege

    auftraege.einreihen(DOMAIN, "jemand@anders.de", art="formular")
    assert auftraege.abarbeiten() == 1
    assert _laeufe(db) == [(None, "jemand@anders.de")]


def test_formular_mit_eigener_adresse_gehoert_dem_konto(db, umgebung):
    """Wer selbst ueber die Startseite prueft, findet den Lauf im Konto."""
    import auftraege

    auftraege.einreihen(DOMAIN, "B@beispiel.de ", art="formular")
    assert auftraege.abarbeiten() == 1
    assert _laeufe(db) == [(umgebung["b"], "B@beispiel.de ")]


def test_formular_konto_ohne_nachweis_bleibt_ohne_konto(db, umgebung):
    import auftraege

    auftraege.einreihen(DOMAIN, "c@anders.de", art="formular")
    assert auftraege.abarbeiten() == 1
    assert _laeufe(db) == [(None, "c@anders.de")]


def test_formularlauf_wird_beim_nachweis_zugeordnet(db, umgebung, monkeypatch):
    """Ein Lauf ohne Konto wird beim naechsten bestaetigten Nachweis uebernommen."""
    import auftraege
    import domains

    auftraege.einreihen(DOMAIN, "jemand@anders.de", art="formular")
    assert auftraege.abarbeiten() == 1
    with db.sitzung() as s:
        domain_c = (s.query(db.Domain)
                    .filter(db.Domain.konto_id == umgebung["c"]).one())
        domain_c.nachweis_verfahren = "datei"
        domain_c.nachweis_wert = "wert"
        s.commit()
        domain_id = domain_c.id
    monkeypatch.setattr(domains, "_datei_inhalt", lambda name: "wert")
    ergebnis = domains.pruefen(umgebung["c"], domain_id)
    assert ergebnis["bestaetigt"] and ergebnis["zugeordnete_laeufe"] == 1
    assert _laeufe(db) == [(umgebung["c"], "jemand@anders.de")]
