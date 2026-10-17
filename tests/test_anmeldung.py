"""Registrierung, Anmeldung und Passwort (AP 4).

Geprueft wird nicht nur, dass der gute Fall geht, sondern vor allem, dass
die Grenzen halten: keine Auskunft ueber bestehende Konten, Links nur
einmal und nur fuer ihren Zweck, Sperre nach Fehlversuchen.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

GUT = "Sieben Kraniche im Hafen"


def jetzt():
    """Wie in anmeldung.py: UTC ohne Zeitzonenkennung, wie es in der Spalte steht."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


@pytest.fixture()
def a(db, postfach, offene_domain):
    import anmeldung
    return anmeldung


def registriere(a, email="kunde@beispiel.de", name="Lena",
                domain="beispiel.de", passwort=GUT):
    a.registrieren(email, name, domain, passwort, "https://portal.test")


def link_aus(postfach, teil):
    """Zieht die URL mit dem Token aus der zuletzt verschickten Mail."""
    for stueck in postfach[-1]["text"].split():
        if teil in stueck:
            return stueck.rsplit("/", 1)[1]
    raise AssertionError(f"kein Link mit {teil!r} in {postfach[-1]['text']!r}")


# --------------------------------------------------------------------------
# Eingaben
# --------------------------------------------------------------------------

@pytest.mark.parametrize("passwort", [
    "kurz", "Passwort123", "aaaaaaaaaaaa", "",
])
def test_schwache_passwoerter_werden_abgewiesen(a, passwort):
    with pytest.raises(a.AnmeldeFehler):
        a.passwort_pruefen(passwort)


def test_passwort_darf_den_namen_nicht_enthalten(a):
    with pytest.raises(a.AnmeldeFehler):
        a.passwort_pruefen("kunde-und-noch-mehr", email="kunde@beispiel.de")
    with pytest.raises(a.AnmeldeFehler):
        a.passwort_pruefen("Lenas grosser Tag", benutzername="Lena")


def test_langes_passwort_geht_durch(a):
    assert a.passwort_pruefen(GUT, "kunde@beispiel.de", "Lena") == GUT


@pytest.mark.parametrize("name", ["", "a", "x" * 65, "Le<b>na", "Le\x00na"])
def test_schlechte_benutzernamen(a, name):
    with pytest.raises(a.AnmeldeFehler):
        a.benutzername_pruefen(name)


def test_benutzername_wird_entrumpelt(a):
    assert a.benutzername_pruefen("  Lena   Maria  ") == "Lena Maria"


@pytest.mark.parametrize("email", ["", "ohne-at", "zwei@@at.de", "a@b"])
def test_schlechte_adressen(a, email):
    with pytest.raises(a.AnmeldeFehler):
        a.adresse_pruefen(email)


# --------------------------------------------------------------------------
# Registrierung
# --------------------------------------------------------------------------

def test_registrierung_legt_konto_und_domain_an(a, db, postfach):
    registriere(a)
    with db.sitzung() as s:
        konto = s.query(db.Konto).one()
        assert konto.email == "kunde@beispiel.de"
        assert konto.benutzername == "Lena"
        # Das Passwort haengt bis zur Bestaetigung nur am Link
        assert konto.passwort_hash is None
        link = s.query(db.Anmeldelink).one()
        assert link.passwort_hash and GUT not in link.passwort_hash
        assert konto.bestaetigt_am is None       # erst nach dem Link
        domain = s.query(db.Domain).one()
        assert domain.name == "beispiel.de"
        assert domain.nachweis_bestaetigt_am is None
    assert len(postfach) == 1
    # Wortstamm statt konjugierter Form: Das Portal duzt, der Betreff
    # heisst "Bitte bestätige ..." - die Beugung ist nicht der Punkt.
    assert "bestätig" in postfach[0]["betreff"].lower()


def test_domain_wird_normalisiert(a, db):
    registriere(a, domain="https://WWW.Beispiel.de/pfad")
    with db.sitzung() as s:
        assert s.query(db.Domain).one().name == "beispiel.de"


def test_registrierung_verraet_kein_bestehendes_konto(a, db, postfach):
    registriere(a)
    token = link_aus(postfach, "/bestaetigen/")
    a.bestaetigen(token, GUT)
    with db.sitzung() as s:
        alt = s.query(db.Konto).one().passwort_hash

    postfach.clear()
    # Zweite Registrierung auf dieselbe Adresse: keine Ausnahme, kein zweites
    # Konto, kein neues Passwort – nur ein Hinweis ins Postfach.
    registriere(a, name="Fremder", passwort="Ganz anderes Kennwort hier")
    with db.sitzung() as s:
        konto = s.query(db.Konto).one()
        assert konto.benutzername == "Lena"
        assert konto.passwort_hash == alt
    assert len(postfach) == 1
    assert "bereits ein Konto" in postfach[0]["betreff"]


def test_unbestaetigtes_konto_darf_ueberschrieben_werden(a, db, postfach):
    registriere(a, name="Tippfehler")
    registriere(a, name="Lena")
    with db.sitzung() as s:
        assert s.query(db.Konto).count() == 1
        assert s.query(db.Konto).one().benutzername == "Lena"


def test_mailgrenze_je_stunde(a):
    for _ in range(a.MAILS_PRO_STUNDE):
        registriere(a)
    with pytest.raises(a.AnmeldeFehler, match="bereits"):
        registriere(a)


# --------------------------------------------------------------------------
# Bestaetigen und anmelden
# --------------------------------------------------------------------------

def test_bestaetigen_meldet_an_und_gilt_nur_einmal(a, db, postfach):
    registriere(a)
    token = link_aus(postfach, "/bestaetigen/")
    sitzungstoken = a.bestaetigen(token, GUT)
    assert a.konto_zur_sitzung(sitzungstoken).email == "kunde@beispiel.de"
    with db.sitzung() as s:
        assert s.query(db.Konto).one().bestaetigt_am is not None
    with pytest.raises(a.AnmeldeFehler, match="bereits benutzt"):
        a.bestaetigen(token, GUT)


def test_abgelaufener_link_wird_abgewiesen(a, db, postfach):
    registriere(a)
    token = link_aus(postfach, "/bestaetigen/")
    with db.sitzung() as s:
        link = s.query(db.Anmeldelink).one()
        link.gueltig_bis = jetzt() - timedelta(minutes=1)
        s.commit()
    with pytest.raises(a.AnmeldeFehler, match="abgelaufen"):
        a.bestaetigen(token, GUT)


def test_anmelden_vor_bestaetigung(a, postfach):
    registriere(a)
    with pytest.raises(a.NichtBestaetigt):
        a.anmelden("kunde@beispiel.de", GUT)


def test_unbestaetigte_sitzung_traegt_nicht(a, db, postfach):
    """Ein Konto, das nachtraeglich unbestaetigt wird, verliert den Zugang."""
    registriere(a)
    token = a.bestaetigen(link_aus(postfach, "/bestaetigen/"), GUT)
    with db.sitzung() as s:
        s.query(db.Konto).one().bestaetigt_am = None
        s.commit()
    assert a.konto_zur_sitzung(token) is None


def test_anmelden_mit_passwort(a, postfach):
    registriere(a)
    a.bestaetigen(link_aus(postfach, "/bestaetigen/"), GUT)
    sitzungstoken = a.anmelden("KUNDE@Beispiel.de", GUT)   # Adresse ohne Rücksicht
    assert a.konto_zur_sitzung(sitzungstoken) is not None


def test_falsches_passwort(a, postfach):
    registriere(a)
    a.bestaetigen(link_aus(postfach, "/bestaetigen/"), GUT)
    with pytest.raises(a.AnmeldeFehler, match="stimmt nicht"):
        a.anmelden("kunde@beispiel.de", "Falsches Kennwort hier")


def test_unbekannte_adresse_klingt_wie_falsches_passwort(a):
    """Dieselbe Meldung – sonst waere die Anmeldemaske eine Kontoliste."""
    with pytest.raises(a.AnmeldeFehler, match="stimmt nicht"):
        a.anmelden("niemand@beispiel.de", GUT)


def test_sperre_nach_fehlversuchen(a, db, postfach):
    registriere(a)
    a.bestaetigen(link_aus(postfach, "/bestaetigen/"), GUT)
    for _ in range(a.FEHLVERSUCHE_MAX):
        with pytest.raises(a.AnmeldeFehler):
            a.anmelden("kunde@beispiel.de", "Immer wieder daneben")
    # Jetzt hilft auch das richtige Passwort nicht mehr.
    with pytest.raises(a.AnmeldeFehler, match="Fehlversuche"):
        a.anmelden("kunde@beispiel.de", GUT)
    with db.sitzung() as s:
        s.query(db.Konto).one().gesperrt_bis = jetzt() - timedelta(minutes=1)
        s.commit()
    assert a.anmelden("kunde@beispiel.de", GUT)


def test_gesperrtes_konto(a, db, postfach):
    registriere(a)
    a.bestaetigen(link_aus(postfach, "/bestaetigen/"), GUT)
    with db.sitzung() as s:
        s.query(db.Konto).one().gesperrt = True
        s.commit()
    with pytest.raises(a.AnmeldeFehler, match="gesperrt"):
        a.anmelden("kunde@beispiel.de", GUT)


# --------------------------------------------------------------------------
# Passwort vergessen
# --------------------------------------------------------------------------

def test_passwort_neu_setzen_beendet_alte_sitzungen(a, postfach):
    registriere(a)
    alte_sitzung = a.bestaetigen(link_aus(postfach, "/bestaetigen/"), GUT)
    postfach.clear()

    a.passwort_vergessen("kunde@beispiel.de", "https://portal.test")
    neu = "Elf Fahrraeder am Deich"
    neue_sitzung = a.passwort_setzen(link_aus(postfach, "/passwort-neu/"), neu)

    assert a.konto_zur_sitzung(alte_sitzung) is None
    assert a.konto_zur_sitzung(neue_sitzung) is not None
    assert a.anmelden("kunde@beispiel.de", neu)
    with pytest.raises(a.AnmeldeFehler):
        a.anmelden("kunde@beispiel.de", GUT)


def test_vergessen_verraet_nichts_ueber_unbekannte_adressen(a, postfach):
    a.passwort_vergessen("niemand@beispiel.de", "https://portal.test")
    assert postfach == []


def test_bestaetigungslink_setzt_kein_passwort(a, postfach):
    """Die Zwecke sind getrennt – sonst haette ein Link zwei Rechte."""
    registriere(a)
    token = link_aus(postfach, "/bestaetigen/")
    with pytest.raises(a.AnmeldeFehler):
        a.passwort_setzen(token, "Elf Fahrraeder am Deich")


def test_passwortlink_entwertet_die_uebrigen(a, db, postfach):
    registriere(a)
    a.bestaetigen(link_aus(postfach, "/bestaetigen/"), GUT)
    postfach.clear()
    a.passwort_vergessen("kunde@beispiel.de", "https://portal.test")
    erster = link_aus(postfach, "/passwort-neu/")
    a.passwort_vergessen("kunde@beispiel.de", "https://portal.test")
    zweiter = link_aus(postfach, "/passwort-neu/")

    a.passwort_setzen(zweiter, "Elf Fahrraeder am Deich")
    with pytest.raises(a.AnmeldeFehler, match="bereits benutzt"):
        a.passwort_setzen(erster, "Noch ein anderes Kennwort")


def test_schwaches_passwort_am_link_abgewiesen(a, postfach):
    registriere(a)
    a.bestaetigen(link_aus(postfach, "/bestaetigen/"), GUT)
    postfach.clear()
    a.passwort_vergessen("kunde@beispiel.de", "https://portal.test")
    token = link_aus(postfach, "/passwort-neu/")
    with pytest.raises(a.AnmeldeFehler):
        a.passwort_setzen(token, "kurz")
    # Der Link ist dabei nicht verbraucht worden.
    assert a.passwort_setzen(token, "Elf Fahrraeder am Deich")


def test_bestandskonto_ohne_passwort(a, db, postfach):
    """Konten aus der Zeit der Einmal-Links kommen ueber „vergessen“ hinein."""
    with db.sitzung() as s:
        s.add(db.Konto(email="alt@beispiel.de", bestaetigt_am=jetzt()))
        s.commit()
    with pytest.raises(a.AnmeldeFehler, match="stimmt nicht"):
        a.anmelden("alt@beispiel.de", GUT)

    a.passwort_vergessen("alt@beispiel.de", "https://portal.test")
    a.passwort_setzen(link_aus(postfach, "/passwort-neu/"), GUT)
    assert a.anmelden("alt@beispiel.de", GUT)


# --------------------------------------------------------------------------
# Im angemeldeten Konto
# --------------------------------------------------------------------------

def test_passwort_aendern(a, db, postfach):
    registriere(a)
    a.bestaetigen(link_aus(postfach, "/bestaetigen/"), GUT)
    with db.sitzung() as s:
        konto_id = s.query(db.Konto).one().id

    with pytest.raises(a.AnmeldeFehler, match="bisherige"):
        a.passwort_aendern(konto_id, "falsch", "Elf Fahrraeder am Deich")
    with pytest.raises(a.AnmeldeFehler):
        a.passwort_aendern(konto_id, GUT, "kurz")

    a.passwort_aendern(konto_id, GUT, "Elf Fahrraeder am Deich")
    assert a.anmelden("kunde@beispiel.de", "Elf Fahrraeder am Deich")


def test_export_enthaelt_kein_passwort(a, db, postfach):
    registriere(a)
    a.bestaetigen(link_aus(postfach, "/bestaetigen/"), GUT)
    with db.sitzung() as s:
        konto_id = s.query(db.Konto).one().id
    daten = a.export(konto_id)
    assert daten["konto"]["benutzername"] == "Lena"
    assert "passwort_hash" not in daten["konto"]
    assert [d["name"] for d in daten["domains"]] == ["beispiel.de"]


def test_bestaetigung_erneut(a, db, postfach):
    registriere(a)
    postfach.clear()
    a.bestaetigung_erneut("kunde@beispiel.de", "https://portal.test")
    assert len(postfach) == 1
    a.bestaetigen(link_aus(postfach, "/bestaetigen/"), GUT)
    # Fuer ein bestaetigtes Konto geht keine weitere Mail raus.
    postfach.clear()
    a.bestaetigung_erneut("kunde@beispiel.de", "https://portal.test")
    a.bestaetigung_erneut("niemand@beispiel.de", "https://portal.test")
    assert postfach == []


# --------------------------------------------------------------------------
# Uebernahme eines noch unbestaetigten Kontos
# --------------------------------------------------------------------------

def test_fremde_zweitregistrierung_uebernimmt_das_konto_nicht(a, postfach):
    """Eine zweite Registrierung auf eine noch unbestaetigte Adresse
    entwertet den aelteren Link und setzt kein Passwort am Konto. Der Link
    des Fremden (er landet im Postfach des Inhabers) wird nur mit dem
    Passwort des Fremden wirksam – das der Inhaber nicht kennt.
    """
    registriere(a, passwort=GUT)
    link_des_inhabers = link_aus(postfach, "/bestaetigen/")

    fremd = "Untergeschobenes Kennwort"
    registriere(a, name="Fremder", passwort=fremd)
    link_im_postfach = link_aus(postfach, "/bestaetigen/")

    with pytest.raises(a.AnmeldeFehler, match="bereits benutzt"):
        a.bestaetigen(link_des_inhabers, GUT)
    with pytest.raises(a.AnmeldeFehler, match="passt nicht"):
        a.bestaetigen(link_im_postfach, GUT)
    with pytest.raises(a.AnmeldeFehler):
        a.anmelden("kunde@beispiel.de", fremd)


def test_vorab_registrierung_durch_angreifer(a, db, postfach):
    """Sicherheitsprüfung 17.10.2026: Der Angreifer registriert die Adresse
    des Opfers zuerst. Ein Klick des Opfers auf den Link darf das Passwort
    des Angreifers nicht festschreiben – und es steht nie am Konto."""
    fremd = "Untergeschobenes Kennwort 7"
    registriere(a, name="Angreifer", passwort=fremd)
    with db.sitzung() as s:
        assert s.query(db.Konto).one().passwort_hash is None
    link = link_aus(postfach, "/bestaetigen/")
    # Das Opfer klickt, kennt das Passwort aber nicht
    with pytest.raises(a.AnmeldeFehler, match="passt nicht"):
        a.bestaetigen(link, "irgendwas Ratendes")
    with db.sitzung() as s:
        konto = s.query(db.Konto).one()
        assert konto.bestaetigt_am is None and konto.passwort_hash is None
    # Der Weg des Opfers: Passwort vergessen -> eigenes Passwort
    postfach.clear()
    a.passwort_vergessen("kunde@beispiel.de", "https://portal.test")
    a.passwort_setzen(link_aus(postfach, "/passwort-neu/"), GUT)
    assert a.anmelden("kunde@beispiel.de", GUT)
    with pytest.raises(a.AnmeldeFehler):
        a.anmelden("kunde@beispiel.de", fremd)
    # Der Link des Angreifers ist danach wertlos – auch mit seinem Passwort
    with pytest.raises(a.AnmeldeFehler, match="bereits benutzt"):
        a.bestaetigen(link, fremd)


def test_liegengebliebener_link_verfaellt_mit_der_bestaetigung(a, postfach):
    """Ein Link des Fremden darf nach der Bestaetigung nichts mehr ausrichten."""
    fremd = "Untergeschobenes Kennwort"
    registriere(a, name="Fremder", passwort=fremd)
    link_des_fremden = link_aus(postfach, "/bestaetigen/")
    postfach.clear()
    a.passwort_vergessen("kunde@beispiel.de", "https://portal.test")
    a.passwort_setzen(link_aus(postfach, "/passwort-neu/"), GUT)
    with pytest.raises(a.AnmeldeFehler, match="bereits benutzt"):
        a.bestaetigen(link_des_fremden, fremd)
    assert a.anmelden("kunde@beispiel.de", GUT)


def test_bestaetigung_ohne_passwort_wirkt_nicht(a, db, postfach):
    registriere(a)
    link = link_aus(postfach, "/bestaetigen/")
    with pytest.raises(a.AnmeldeFehler):
        a.bestaetigen(link, "")
    with db.sitzung() as s:
        assert s.query(db.Konto).one().bestaetigt_am is None


def test_bestaetigen_setzt_das_passwort_der_registrierung(a, db, postfach):
    """Auch ohne Zweitregistrierung: Es zaehlt, was am Link haengt."""
    registriere(a)
    with db.sitzung() as s:
        link = s.query(db.Anmeldelink).one()
        assert link.zweck == "bestaetigung"
        assert link.passwort_hash and GUT not in link.passwort_hash
    a.bestaetigen(link_aus(postfach, "/bestaetigen/"), GUT)
    assert a.anmelden("kunde@beispiel.de", GUT)
