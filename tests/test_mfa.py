"""Der zweite Faktor.

Der wichtigste Test steht ganz unten: Ein „Passwort vergessen", das danach
ohne zweiten Faktor anmeldet, macht die ganze Sache wertlos. Genau daran
scheitern MFA-Einführungen in der Praxis.

WebAuthn lässt sich ohne Browser nicht durchspielen – ein Authenticator
signiert mit einem privaten Schlüssel, den es hier nicht gibt. Getestet
werden deshalb TOTP, die Wiederherstellungscodes und vor allem der
Zustandsautomat der Sitzung: Wer ohne bestätigten Faktor weiterkommt, ist
der Fehler, den es zu verhindern gilt.
"""
from __future__ import annotations

import pytest

import anmeldung
import datenbank
import mfa

MAIL = "kunde@beispiel.de"
GUT = "Sieben Kraniche im Hafen"


PORTAL = "https://portal.test"


def _link_aus(postfach, teil):
    """Holt den Einmal-Link aus der zuletzt verschickten Mail."""
    for stueck in postfach[-1]["text"].split():
        if teil in stueck:
            return stueck.rsplit("/", 1)[-1]
    raise AssertionError(f"kein Link mit {teil!r} in {postfach[-1]['text']!r}")


def _anlegen(postfach, email=MAIL, name="Lena"):
    """Registriert und bestätigt ein Konto. Gibt die Konto-ID zurück."""
    anmeldung.registrieren(email, name, "beispiel.de", GUT, PORTAL)
    anmeldung.bestaetigen(_link_aus(postfach, "/bestaetigen/"), GUT)
    with datenbank.sitzung() as s:
        return s.query(datenbank.Konto).filter_by(email=email).first().id


@pytest.fixture()
def konto(db, postfach, offene_domain, monkeypatch):
    # Das TOTP-Geheimnis wird verschlüsselt abgelegt – ohne Schlüssel geht
    # die Einrichtung gar nicht erst los.
    monkeypatch.setenv("ZUGANG_SCHLUESSEL",
                       "S1YkTBIqK1RE_ZRVxLQeYRIQ0lLGuFYHtjZDGpGCBjs=")
    return _anlegen(postfach)


def _totp_einrichten(konto_id):
    import pyotp
    _, geheim, _ = mfa.totp_vorbereiten(konto_id, MAIL)
    mfa.totp_bestaetigen(konto_id, pyotp.TOTP(geheim).now())
    return geheim


# ------------------------------------------------------------------ Grundlage
def test_ohne_faktor_ist_die_sitzung_sofort_offen(konto):
    token = anmeldung.anmelden(MAIL, GUT)
    assert anmeldung.konto_zur_sitzung(token) is not None
    assert anmeldung.sitzung_offen(token) is False


def test_mit_faktor_gibt_das_passwort_allein_keinen_zugriff(konto):
    _totp_einrichten(konto)
    token = anmeldung.anmelden(MAIL, GUT)
    assert anmeldung.konto_zur_sitzung(token) is None, "Passwort allein reichte"
    assert anmeldung.sitzung_offen(token) is True
    # Die Abfrageseite muss das Konto trotzdem sehen.
    assert anmeldung.konto_zur_sitzung(token, auch_offene=True) is not None


def _naechster_code(geheim):
    """Der Code der nächsten Zeitscheibe – der aktuelle ist bei der
    Einrichtung schon verbraucht (jeder Code gilt genau einmal)."""
    import time

    import pyotp
    return pyotp.TOTP(geheim).at(time.time() + 30)


# ----------------------------------------------------------------------- TOTP
def test_richtiger_code_gibt_die_sitzung_frei(konto):
    geheim = _totp_einrichten(konto)
    token = anmeldung.anmelden(MAIL, GUT)
    mfa.bestaetigen(konto, anmeldung._hash(token), totp=_naechster_code(geheim))
    assert anmeldung.konto_zur_sitzung(token) is not None
    assert anmeldung.sitzung_offen(token) is False


def test_falscher_code_gibt_nichts_frei(konto):
    _totp_einrichten(konto)
    token = anmeldung.anmelden(MAIL, GUT)
    with pytest.raises(mfa.MfaFehler):
        mfa.bestaetigen(konto, anmeldung._hash(token), totp="000000")
    assert anmeldung.konto_zur_sitzung(token) is None


def test_totp_wird_erst_nach_probecode_aktiv(konto):
    """Sonst sperrt sich aus, wer den QR-Code falsch übertragen hat."""
    mfa.totp_vorbereiten(konto, MAIL)
    assert mfa.aktiv(konto) is False
    assert anmeldung.konto_zur_sitzung(anmeldung.anmelden(MAIL, GUT)) is not None


# ------------------------------------------------- Wiederherstellungscodes
def test_code_gilt_genau_einmal(konto):
    _totp_einrichten(konto)
    codes = mfa.codes_erzeugen(konto)
    token = anmeldung.anmelden(MAIL, GUT)
    mfa.bestaetigen(konto, anmeldung._hash(token), code=codes[0])
    assert anmeldung.konto_zur_sitzung(token) is not None

    zweiter = anmeldung.anmelden(MAIL, GUT)
    with pytest.raises(mfa.MfaFehler):
        mfa.bestaetigen(konto, anmeldung._hash(zweiter), code=codes[0])
    assert anmeldung.konto_zur_sitzung(zweiter) is None


def test_neue_codes_entwerten_die_alten(konto):
    _totp_einrichten(konto)
    alte = mfa.codes_erzeugen(konto)
    mfa.codes_erzeugen(konto)
    token = anmeldung.anmelden(MAIL, GUT)
    with pytest.raises(mfa.MfaFehler):
        mfa.bestaetigen(konto, anmeldung._hash(token), code=alte[0])


def test_code_eines_fremden_kontos_gilt_nicht(konto, postfach):
    _totp_einrichten(konto)
    codes = mfa.codes_erzeugen(konto)
    fremd_id = _anlegen(postfach, "zweit@beispiel.de", "Max")
    _totp_einrichten(fremd_id)
    token = anmeldung.anmelden("zweit@beispiel.de", GUT)
    with pytest.raises(mfa.MfaFehler):
        mfa.bestaetigen(fremd_id, anmeldung._hash(token), code=codes[0])


# ------------------------------------------------------- Der wunde Punkt
def test_passwort_zuruecksetzen_umgeht_den_faktor_nicht(konto, postfach):
    """Der Test, um den es hier eigentlich geht.

    Ein Zurücksetzen, das danach ohne zweiten Faktor anmeldet, wäre ein Weg
    an ihm vorbei – und damit wäre er wertlos. Wer das Postfach übernimmt,
    käme sonst ins Konto.
    """
    _totp_einrichten(konto)
    anmeldung.passwort_vergessen(MAIL, PORTAL)
    marke = _link_aus(postfach, "/passwort-neu/")
    token = anmeldung.passwort_setzen(marke, "Acht Fasane ueber dem Deich")
    assert anmeldung.konto_zur_sitzung(token) is None, \
        "Zuruecksetzen hat den zweiten Faktor uebersprungen"
    assert anmeldung.sitzung_offen(token) is True


def test_faktor_entfernen_gibt_das_konto_wieder_frei(konto):
    _totp_einrichten(konto)
    faktoren = mfa.faktoren(konto)
    assert len(faktoren) == 1
    mfa.faktor_entfernen(konto, faktoren[0]["id"])
    assert mfa.aktiv(konto) is False
    assert anmeldung.konto_zur_sitzung(anmeldung.anmelden(MAIL, GUT)) is not None


def test_fremder_faktor_laesst_sich_nicht_entfernen(konto, postfach):
    _totp_einrichten(konto)
    eigener = mfa.faktoren(konto)[0]["id"]
    fremd_id = _anlegen(postfach, "dritt@beispiel.de", "Mia")
    with pytest.raises(mfa.MfaFehler):
        mfa.faktor_entfernen(fremd_id, eigener)
    assert mfa.aktiv(konto) is True


# ------------------------------------------- Fehlversuche und Replay (17.10.)
def test_derselbe_code_gilt_nur_einmal(konto):
    """Ein mitgelesener Code lässt sich nicht ein zweites Mal einsetzen."""
    geheim = _totp_einrichten(konto)
    code = _naechster_code(geheim)
    erste = anmeldung.anmelden(MAIL, GUT)
    mfa.bestaetigen(konto, anmeldung._hash(erste), totp=code)
    zweite = anmeldung.anmelden(MAIL, GUT)
    with pytest.raises(mfa.MfaFehler):
        mfa.bestaetigen(konto, anmeldung._hash(zweite), totp=code)
    assert anmeldung.konto_zur_sitzung(zweite) is None


def test_fuenf_fehlversuche_beenden_die_sitzung(konto):
    _totp_einrichten(konto)
    token = anmeldung.anmelden(MAIL, GUT)
    for _ in range(mfa.FEHLVERSUCHE_JE_SITZUNG - 1):
        with pytest.raises(mfa.MfaFehler) as fehler:
            mfa.bestaetigen(konto, anmeldung._hash(token), totp="000000")
        assert not isinstance(fehler.value, mfa.SitzungBeendet)
    with pytest.raises(mfa.SitzungBeendet):
        mfa.bestaetigen(konto, anmeldung._hash(token), totp="000000")
    assert anmeldung.sitzung_offen(token) is False
    assert anmeldung.konto_zur_sitzung(token, auch_offene=True) is None


def test_neue_sitzungen_umgehen_die_grenze_nicht(konto, postfach):
    """Fünf Fehlversuche über mehrere Sitzungen sperren das Konto; auch
    der richtige Code hilft dann eine Viertelstunde lang nicht – und der
    Inhaber bekommt eine Mail."""
    geheim = _totp_einrichten(konto)
    vorher = len(postfach)
    for _ in range(mfa.FEHLVERSUCHE_JE_KONTO):
        token = anmeldung.anmelden(MAIL, GUT)
        with pytest.raises(mfa.MfaFehler):
            mfa.bestaetigen(konto, anmeldung._hash(token), totp="000000")
    assert len(postfach) == vorher + 1
    assert "gesperrt" in postfach[-1]["betreff"].lower()
    token = anmeldung.anmelden(MAIL, GUT)
    with pytest.raises(mfa.MfaFehler) as fehler:
        mfa.bestaetigen(konto, anmeldung._hash(token),
                        totp=_naechster_code(geheim))
    assert fehler.value.schluessel == "m.mfa_gesperrt"
    assert anmeldung.konto_zur_sitzung(token) is None


def test_sperre_laeuft_ab(konto):
    from datetime import datetime, timedelta, timezone
    geheim = _totp_einrichten(konto)
    with datenbank.sitzung() as s:
        s.get(datenbank.Konto, konto).mfa_gesperrt_bis = (
            datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1))
        s.commit()
    token = anmeldung.anmelden(MAIL, GUT)
    mfa.bestaetigen(konto, anmeldung._hash(token), totp=_naechster_code(geheim))
    assert anmeldung.konto_zur_sitzung(token) is not None


def test_erfolg_setzt_den_zaehler_zurueck(konto):
    geheim = _totp_einrichten(konto)
    token = anmeldung.anmelden(MAIL, GUT)
    for _ in range(mfa.FEHLVERSUCHE_JE_KONTO - 1):
        with pytest.raises(mfa.MfaFehler):
            mfa.bestaetigen(konto, anmeldung._hash(token), totp="000000")
    mfa.bestaetigen(konto, anmeldung._hash(token), totp=_naechster_code(geheim))
    with datenbank.sitzung() as s:
        assert s.get(datenbank.Konto, konto).mfa_fehlversuche == 0


def test_route_loescht_das_cookie_nach_fuenf_fehlversuchen(konto):
    import portal
    _totp_einrichten(konto)
    token = anmeldung.anmelden(MAIL, GUT)
    client = portal.app.test_client()
    client.set_cookie(portal.SITZUNGS_COOKIE, token)
    import re
    seite = client.get("/mfa").get_data(as_text=True)
    feld = re.search(r'name="_token" value="([^"]+)"', seite).group(1)
    for _ in range(mfa.FEHLVERSUCHE_JE_SITZUNG):
        antwort = client.post("/mfa", data={"totp": "000000",
                                            portal.CSRF_FELD: feld})
    assert antwort.status_code == 400
    assert any(z.startswith("wsa_sitzung=;")
               for z in antwort.headers.getlist("Set-Cookie"))


# ----------------------------------- Erneute Anmeldung vor heiklen Änderungen
def _konto_klient(konto):
    import re

    import portal
    geheim = _totp_einrichten(konto)
    token = anmeldung.anmelden(MAIL, GUT)
    mfa.bestaetigen(konto, anmeldung._hash(token), totp=_naechster_code(geheim))
    client = portal.app.test_client()
    client.set_cookie(portal.SITZUNGS_COOKIE, token)
    seite = client.get("/konto").get_data(as_text=True)
    feld = re.search(r'name="_token" value="([^"]+)"', seite).group(1)
    return client, feld


def test_faktor_entfernen_verlangt_das_passwort(konto):
    client, feld = _konto_klient(konto)
    faktor = mfa.faktoren(konto)[0]["id"]
    antwort = client.post("/konto/mfa/entfernen", data={
        "_token": feld, "faktor": faktor, "passwort": "falsch falsch falsch"})
    assert antwort.status_code == 400
    assert mfa.aktiv(konto)
    antwort = client.post("/konto/mfa/entfernen", data={
        "_token": feld, "faktor": faktor})
    assert antwort.status_code == 400 and mfa.aktiv(konto)
    antwort = client.post("/konto/mfa/entfernen", data={
        "_token": feld, "faktor": faktor, "passwort": GUT})
    assert antwort.status_code == 200
    assert not mfa.aktiv(konto)


def test_neue_codes_verlangen_das_passwort(konto):
    client, feld = _konto_klient(konto)
    mfa.codes_erzeugen(konto)
    with datenbank.sitzung() as s:
        alt = {c.code_hash for c in s.query(datenbank.Wiederherstellungscode).all()}
    antwort = client.post("/konto/mfa/codes", data={"_token": feld})
    assert antwort.status_code == 400
    with datenbank.sitzung() as s:
        assert {c.code_hash for c in s.query(datenbank.Wiederherstellungscode).all()} == alt
    antwort = client.post("/konto/mfa/codes", data={"_token": feld, "passwort": GUT})
    assert antwort.status_code == 200
    with datenbank.sitzung() as s:
        assert {c.code_hash for c in s.query(datenbank.Wiederherstellungscode).all()} != alt


def test_codes_haben_128_bit(konto):
    import re
    codes = mfa.codes_erzeugen(konto)
    assert len(set(codes)) == len(codes)
    for code in codes:
        assert re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{8}){3}", code)
