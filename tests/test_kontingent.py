"""Kontingent, Guthaben und die Ausnahme für den Betreiber.

Ab 2026-08-22 ist eine Prüfung je Domain und 24 Stunden kostenlos. Wer mehr
braucht, kauft fünf weitere. Getestet wird die Buchhaltung – dass niemand
mehr bekommt als bezahlt, und niemand weniger.
"""
from __future__ import annotations

import pytest

import auftraege
import datenbank

DOMAIN = "beispiel.de"
MAIL = "kunde@beispiel.de"


@pytest.fixture()
def frisch(db, monkeypatch):
    monkeypatch.setattr(auftraege, "MAX_LAEUFE_PRO_TAG", 1)
    monkeypatch.setenv("UNBEGRENZTE_MAILS", "info@beispiel.de")
    return db


def _erledigt(auftrag_id, domain=DOMAIN):
    """Simuliert einen durchgelaufenen Scan.

    `_abschliessen` allein reicht nicht: Gezaehlt wird ueber die Tabelle
    `lauf`, und die fuellt im Betrieb erst die Ablage nach dem Scan. Ohne
    diesen Schritt waere die freie Pruefung nie aufgebraucht – der Test
    haette dann geprueft, dass nichts passiert.
    """
    auftraege._abschliessen(auftrag_id)
    with datenbank.sitzung() as sitzung:
        sitzung.add(datenbank.Lauf(
            lauf_id=f"test-{auftrag_id}-{domain}", domain_name=domain,
            ergebnis_pfad=f"{domain}/test-{auftrag_id}.json"))
        sitzung.commit()


def _abschliessen_als_fehler(auftrag_id, meldung="Zielsystem nicht erreichbar"):
    auftraege._abschliessen(auftrag_id, meldung)


# ------------------------------------------------------------------ Kostenlos
def test_erste_pruefung_ist_frei(frisch):
    assert auftraege.einreihen(DOMAIN, MAIL) is not None


def test_zweite_pruefung_ohne_guthaben_wird_abgewiesen(frisch):
    _erledigt(auftraege.einreihen(DOMAIN, MAIL))
    with pytest.raises(auftraege.KontingentErschoepft) as fehler:
        auftraege.einreihen(DOMAIN, MAIL)
    # Die Meldung nennt die Domain – die Seite baut daraus das Angebot.
    assert DOMAIN in str(fehler.value)


def test_andere_domain_hat_ihr_eigenes_kontingent(frisch):
    _erledigt(auftraege.einreihen(DOMAIN, MAIL))
    assert auftraege.einreihen("andere.de", "kunde@andere.de") is not None


# ------------------------------------------------------------------- Guthaben
def test_gekaufte_pruefungen_werden_verbraucht(frisch):
    _erledigt(auftraege.einreihen(DOMAIN, MAIL))
    assert auftraege.guthaben_aufladen(DOMAIN, 5) == 5

    for erwartet in (4, 3, 2, 1, 0):
        auftrag = auftraege.einreihen(DOMAIN, MAIL)
        assert auftrag is not None
        _erledigt(auftrag)
        assert auftraege.guthaben_stand(DOMAIN) == erwartet

    with pytest.raises(auftraege.KontingentErschoepft):
        auftraege.einreihen(DOMAIN, MAIL)


def test_freie_pruefung_geht_vor_bezahlter(frisch):
    """Sonst wird Guthaben verbraucht, obwohl die freie noch offen war –
    und das merkt niemand ausser dem Kunden."""
    auftraege.guthaben_aufladen(DOMAIN, 5)
    _erledigt(auftraege.einreihen(DOMAIN, MAIL))
    assert auftraege.guthaben_stand(DOMAIN) == 5


def test_nachkaufen_summiert_sich(frisch):
    auftraege.guthaben_aufladen(DOMAIN, 5)
    assert auftraege.guthaben_aufladen(DOMAIN, 5) == 10


def test_guthaben_gilt_nur_fuer_seine_domain(frisch):
    auftraege.guthaben_aufladen(DOMAIN, 5)
    assert auftraege.guthaben_stand("andere.de") == 0


# ---------------------------------------------------------------- Erstattung
def test_gescheiterte_bezahlte_pruefung_wird_zurueckgebucht(frisch):
    """Wer bezahlt hat, soll nicht dafür zahlen, dass es bei uns hakte."""
    _erledigt(auftraege.einreihen(DOMAIN, MAIL))                 # die freie
    auftraege.guthaben_aufladen(DOMAIN, 1)
    auftrag = auftraege.einreihen(DOMAIN, MAIL)
    assert auftraege.guthaben_stand(DOMAIN) == 0
    _abschliessen_als_fehler(auftrag)
    assert auftraege.guthaben_stand(DOMAIN) == 1


def test_gescheiterte_freie_pruefung_laedt_kein_guthaben_auf(frisch):
    """Sonst waere ein Fehlschlag ein Weg, sich Guthaben zu erzeugen."""
    auftrag = auftraege.einreihen(DOMAIN, MAIL)
    _abschliessen_als_fehler(auftrag)
    assert auftraege.guthaben_stand(DOMAIN) == 0


def test_erstattung_passiert_nur_einmal(frisch):
    _erledigt(auftraege.einreihen(DOMAIN, MAIL))
    auftraege.guthaben_aufladen(DOMAIN, 1)
    auftrag = auftraege.einreihen(DOMAIN, MAIL)
    _abschliessen_als_fehler(auftrag)
    _abschliessen_als_fehler(auftrag)
    assert auftraege.guthaben_stand(DOMAIN) == 1


def test_erfolgreiche_pruefung_wird_nicht_erstattet(frisch):
    _erledigt(auftraege.einreihen(DOMAIN, MAIL))
    auftraege.guthaben_aufladen(DOMAIN, 1)
    auftrag = auftraege.einreihen(DOMAIN, MAIL)
    _erledigt(auftrag)                        # ohne Fehler
    assert auftraege.guthaben_stand(DOMAIN) == 0


# ------------------------------------------------------------------ Betreiber
def test_eigene_adresse_hat_keine_tagesgrenze(frisch):
    """Die eigene Seite soll sich beliebig oft prüfen lassen."""
    eigene = "info@beispiel.de"
    for _ in range(6):
        auftrag = auftraege.einreihen(DOMAIN, eigene)
        assert auftrag is not None
        _erledigt(auftrag)
    assert auftraege.guthaben_stand(DOMAIN) == 0, "kein Guthaben angetastet"


def test_die_ausnahme_ist_unabhaengig_von_gross_und_kleinschreibung(frisch):
    assert auftraege.ohne_grenze("Info@Beispiel.DE") is True
    assert auftraege.ohne_grenze(" info@beispiel.de ") is True
    assert auftraege.ohne_grenze("jemand@beispiel.de") is False
    assert auftraege.ohne_grenze("") is False


def test_eigene_domain_ist_auf_beiden_wegen_frei(frisch, monkeypatch):
    """Die Ausnahme muss an der Domain haengen, nicht an der Adresse.

    Ueber das Formular kommt die Anfrage von info@eigene.de, aus dem Portal
    unter der Konto-Adresse – die kann eine ganz andere sein. Eine Ausnahme
    an der Adresse deckt deshalb immer nur einen der beiden Wege ab. Genau
    daran ist es am 2026-08-22 aufgefallen: Das Portalkonto lief auf eine
    Gmail-Adresse, und die Pruefung der eigenen Seite wurde abgewiesen.
    """
    monkeypatch.setenv("UNBEGRENZTE_DOMAINS", "eigene.de")
    for empfaenger in ("info@eigene.de", "ganz@andere-adresse.example"):
        for _ in range(3):
            auftrag = auftraege.einreihen("eigene.de", empfaenger)
            assert auftrag is not None, empfaenger
            _erledigt(auftrag, "eigene.de")
    assert auftraege.guthaben_stand("eigene.de") == 0, "kein Guthaben angetastet"


def test_die_domain_ausnahme_gilt_nur_der_genannten_domain(frisch, monkeypatch):
    monkeypatch.setenv("UNBEGRENZTE_DOMAINS", "eigene.de")
    assert auftraege.domain_ohne_grenze("eigene.de") is True
    assert auftraege.domain_ohne_grenze("WWW.Eigene.DE") is True
    assert auftraege.domain_ohne_grenze("eigene.de.") is True
    assert auftraege.domain_ohne_grenze("nicht-eigene.de") is False
    assert auftraege.domain_ohne_grenze("eigene.de.beispiel.com") is False
    assert auftraege.domain_ohne_grenze("") is False


def test_die_ausnahme_kennt_nur_die_haeufigkeit(frisch):
    """`ohne_grenze` entscheidet über das Kontingent und über nichts sonst.

    Zwischenzeitlich hob die Ausnahme auch die Domainbindung auf – dann
    hätte die Adresse Berichte über beliebige fremde Seiten anfordern
    können. Für die eigene Seite braucht es das nicht: info@beispiel.de
    gehört ohnehin zu beispiel.de.

    Geprüft wird hier die Zuständigkeit: Die Funktion sieht nur die
    Adresse, nie eine Domain – sie *kann* über die Zugehörigkeit gar nicht
    entscheiden. Die Regel selbst sitzt in `app._validate_email_for_domain`
    und wird dort ohne Ausnahme angewandt.
    """
    import inspect
    unterschrift = inspect.signature(auftraege.ohne_grenze)
    assert list(unterschrift.parameters) == ["empfaenger"], unterschrift
