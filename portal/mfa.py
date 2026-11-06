"""Der zweite Faktor: Passkeys, Authenticator-App, Wiederherstellungscodes.

**Warum überhaupt.** Im Portal liegen Prüfberichte – und ein Bericht ist
eine Landkarte der Schwachstellen einer Website, teils fremder. Ein
Passwort, das anderswo geleakt wurde oder über eine gefälschte Anmeldeseite
abgegriffen wird, darf dafür nicht genügen. Gegen bloßes Durchprobieren
schützt bereits die Sperre nach fünf Fehlversuchen; sie hilft aber nicht,
wenn das Passwort schlicht bekannt ist.

**Passkeys zuerst, TOTP als Rückfall.** Ein Passkey ist an die Domain
gebunden und funktioniert auf einer nachgebauten Anmeldeseite nicht – das
ist der Unterschied, der zählt. TOTP schützt gegen geleakte Passwörter,
nicht gegen gutes Phishing: Wer das Passwort abfischt, fischt den Code
gleich mit. Trotzdem angeboten, weil nicht jedes Gerät Passkeys kann.

**Nichts selbst gebaut.** Die WebAuthn-Prüfung kommt aus `webauthn`, TOTP
aus `pyotp`. Signaturprüfung, CBOR und COSE von Hand nachzubauen ist genau
die Sorte Eigenbau, vor der `geheimnis.py` warnt.

**Der Weg zurück ist der wunde Punkt.** Ein „Passwort vergessen", das
danach ohne zweiten Faktor anmeldet, macht die ganze Sache wirkungslos.
Deshalb hängt der Faktor an der Sitzung und nicht am Anmeldeweg: Egal ob
über Passwort, Bestätigungslink oder Zurücksetzen – wer Faktoren hinterlegt
hat, kommt nur über `bestaetigen()` weiter.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone

import datenbank
import meldungen

_LOG = logging.getLogger("portal.mfa")

# Die Kennung, an die ein Passkey gebunden ist. Sie muss zur Domain passen,
# unter der das Portal läuft – daran hängt der Phishingschutz.
def rp_id() -> str:
    aus_umgebung = os.getenv("MFA_RP_ID")
    if aus_umgebung:
        return aus_umgebung
    portal = os.getenv("PORTAL_URL", "https://app.websecureaudit.de")
    return portal.split("://", 1)[-1].split("/")[0].split(":")[0]


def rp_origin() -> str:
    return os.getenv("PORTAL_URL", "https://app.websecureaudit.de").rstrip("/")


RP_NAME = "websecureaudit"
WIEDERHERSTELLUNG_ANZAHL = 10

# Gegen Durchprobieren: Sechs Ziffern sind eine Million Möglichkeiten, und
# mit einer Zeitscheibe Toleranz treffen drei davon. Ohne Grenze war der
# zweite Faktor mit bekanntem Passwort in rund zwei Stunden erraten.
FEHLVERSUCHE_JE_SITZUNG = 5    # danach endet die halbe Sitzung
FEHLVERSUCHE_JE_KONTO = 5      # über alle Sitzungen, dann Sperre
SPERRE_MINUTEN = 15


class MfaFehler(meldungen.MitSchluessel):
    """Vom Nutzer behebbar – die Meldung geht auf die Seite.

    Traegt neben dem deutschen Text einen Schluessel, damit die
    Route sie in der Sprache der Seite ausgeben kann.
    """


class SitzungBeendet(MfaFehler):
    """Zu viele Fehlversuche – die halbe Sitzung ist geloescht.

    Eigener Typ, damit die Route das Cookie loescht und zur Anmeldung
    fuehrt, statt die MFA-Seite noch einmal zu zeigen.
    """


def _jetzt() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def kontext(konto_id: int) -> str:
    """Associated Data: Das TOTP-Geheimnis gilt nur für sein Konto."""
    return f"mfa_faktor.geheim_chiffre:konto={int(konto_id)}"


def _hash(wert: str) -> str:
    return hashlib.sha256(wert.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# Zustand
# --------------------------------------------------------------------------

def faktoren(konto_id: int) -> list[dict]:
    """Die aktiven Faktoren eines Kontos, für die Kontoseite."""
    with datenbank.sitzung() as sitzung:
        eintraege = (sitzung.query(datenbank.MfaFaktor)
                     .filter(datenbank.MfaFaktor.konto_id == konto_id,
                             datenbank.MfaFaktor.bestaetigt_am.isnot(None))
                     .order_by(datenbank.MfaFaktor.angelegt_am).all())
        return [{"id": f.id, "art": f.art, "name": f.name,
                 "angelegt_am": f.angelegt_am,
                 "zuletzt_benutzt": f.zuletzt_benutzt} for f in eintraege]


def aktiv(konto_id: int) -> bool:
    """Hat das Konto mindestens einen bestätigten Faktor?"""
    with datenbank.sitzung() as sitzung:
        return bool(sitzung.query(datenbank.MfaFaktor)
                    .filter(datenbank.MfaFaktor.konto_id == konto_id,
                            datenbank.MfaFaktor.bestaetigt_am.isnot(None))
                    .first())


def offene_codes(konto_id: int) -> int:
    with datenbank.sitzung() as sitzung:
        return (sitzung.query(datenbank.Wiederherstellungscode)
                .filter(datenbank.Wiederherstellungscode.konto_id == konto_id,
                        datenbank.Wiederherstellungscode.verbraucht_am.is_(None))
                .count())


def faktor_entfernen(konto_id: int, faktor_id: int) -> None:
    """Entfernt einen Faktor. Der letzte darf nur mit Absicht fallen.

    Kein Schutz davor, den letzten zu entfernen – das wäre Bevormundung;
    wer den zweiten Faktor loswerden will, soll das können. Die Oberfläche
    fragt vorher nach.
    """
    with datenbank.sitzung() as sitzung:
        faktor = (sitzung.query(datenbank.MfaFaktor)
                  .filter(datenbank.MfaFaktor.id == faktor_id,
                          datenbank.MfaFaktor.konto_id == konto_id).first())
        if faktor is None:
            raise MfaFehler("Dieser Faktor gehört nicht zu deinem Konto.", "m.faktor_fremd")
        sitzung.delete(faktor)
        sitzung.commit()


# --------------------------------------------------------------------------
# Wiederherstellungscodes
# --------------------------------------------------------------------------

def codes_erzeugen(konto_id: int) -> list[str]:
    """Erzeugt einen frischen Satz und verwirft den alten.

    Die Klartexte gibt es genau **einmal** – hier, im Rückgabewert. Danach
    stehen nur noch Prüfwerte in der Datenbank.
    """
    codes = []
    with datenbank.sitzung() as sitzung:
        (sitzung.query(datenbank.Wiederherstellungscode)
         .filter(datenbank.Wiederherstellungscode.konto_id == konto_id).delete())
        for _ in range(WIEDERHERSTELLUNG_ANZAHL):
            # 128 Bit (vier Gruppen à acht Hex-Zeichen). Mit 48 Bit liess
            # sich der ungesalzene SHA-256 aus einem DB-Dump in Stunden
            # durchprobieren (Krypto-Audit 2026-11, F-05).
            roh = "-".join(secrets.token_hex(4) for _ in range(4))
            codes.append(roh)
            sitzung.add(datenbank.Wiederherstellungscode(
                konto_id=konto_id, code_hash=_hash(roh)))
        sitzung.commit()
    return codes


def _code_einloesen(sitzung, konto_id: int, eingabe: str) -> bool:
    code = (eingabe or "").strip().lower().replace(" ", "")
    if not code:
        return False
    eintrag = (sitzung.query(datenbank.Wiederherstellungscode)
               .filter(datenbank.Wiederherstellungscode.konto_id == konto_id,
                       datenbank.Wiederherstellungscode.code_hash == _hash(code),
                       datenbank.Wiederherstellungscode.verbraucht_am.is_(None))
               .with_for_update().first())
    if eintrag is None:
        return False
    eintrag.verbraucht_am = _jetzt()
    return True


# --------------------------------------------------------------------------
# TOTP
# --------------------------------------------------------------------------

def totp_vorbereiten(konto_id: int, email: str, name: str = "Authenticator-App"):
    """Legt einen unbestätigten TOTP-Faktor an. Gibt (id, Geheimnis, URI).

    Unbestätigt, weil sich sonst aussperrt, wer den Code falsch überträgt.
    Erst ein gültiger Probecode schaltet ihn scharf.
    """
    import geheimnis
    import pyotp

    if not geheimnis.konfiguriert():
        raise MfaFehler("Die Verschlüsselung ist nicht eingerichtet – ohne sie "
                        "speichern wir kein TOTP-Geheimnis.", "m.keine_verschluesselung")
    roh = pyotp.random_base32()
    uri = pyotp.TOTP(roh).provisioning_uri(name=email, issuer_name=RP_NAME)
    with datenbank.sitzung() as sitzung:
        # Einen frueheren, nie bestaetigten Versuch wegraeumen, damit sich
        # keine Karteileichen sammeln.
        (sitzung.query(datenbank.MfaFaktor)
         .filter(datenbank.MfaFaktor.konto_id == konto_id,
                 datenbank.MfaFaktor.art == "totp",
                 datenbank.MfaFaktor.bestaetigt_am.is_(None)).delete())
        faktor = datenbank.MfaFaktor(
            konto_id=konto_id, art="totp", name=name[:64],
            geheim_chiffre=geheimnis.verschluesseln(roh, kontext(konto_id)))
        sitzung.add(faktor)
        sitzung.commit()
        return faktor.id, roh, uri


def _totp_schritt(roh: str, code: str, letzter: int | None) -> int | None:
    """Die Zeitscheibe, zu der der Code passt – oder None.

    Eine Scheibe Toleranz nach beiden Seiten, sonst scheitert jede leicht
    falsch gehende Uhr. Angenommen wird nur eine Scheibe *nach* der zuletzt
    benutzten: derselbe Code gilt genau einmal.
    """
    import pyotp

    code = (code or "").strip().replace(" ", "")
    if not (code.isdigit() and len(code) == 6):
        return None
    totp = pyotp.TOTP(roh)
    jetzt = totp.timecode(datetime.now(timezone.utc))
    for schritt in (jetzt - 1, jetzt, jetzt + 1):
        if letzter is not None and schritt <= letzter:
            continue
        if hmac.compare_digest(totp.generate_otp(schritt), code):
            return schritt
    return None


def totp_bestaetigen(konto_id: int, code: str) -> None:
    """Schaltet den vorbereiteten TOTP-Faktor scharf."""
    import geheimnis

    with datenbank.sitzung() as sitzung:
        faktor = (sitzung.query(datenbank.MfaFaktor)
                  .filter(datenbank.MfaFaktor.konto_id == konto_id,
                          datenbank.MfaFaktor.art == "totp",
                          datenbank.MfaFaktor.bestaetigt_am.is_(None)).first())
        if faktor is None:
            raise MfaFehler("Es liegt keine Einrichtung vor. Bitte erneut beginnen.", "m.keine_einrichtung")
        roh = geheimnis.entschluesseln(faktor.geheim_chiffre,
                                         kontext(faktor.konto_id))
        schritt = _totp_schritt(roh, code, faktor.totp_letzter_schritt)
        if schritt is None:
            raise MfaFehler("Der Code stimmt nicht. Bitte den aktuellen "
                            "sechsstelligen Code aus der App eingeben.", "m.code_falsch")
        faktor.totp_letzter_schritt = schritt
        faktor.bestaetigt_am = _jetzt()
        sitzung.commit()


def _totp_pruefen(sitzung, konto_id: int, code: str) -> bool:
    import geheimnis

    for faktor in (sitzung.query(datenbank.MfaFaktor)
                   .filter(datenbank.MfaFaktor.konto_id == konto_id,
                           datenbank.MfaFaktor.art == "totp",
                           datenbank.MfaFaktor.bestaetigt_am.isnot(None))
                   .with_for_update().all()):
        try:
            roh = geheimnis.entschluesseln(faktor.geheim_chiffre,
                                         kontext(faktor.konto_id))
        except Exception:  # noqa: BLE001
            _LOG.exception("TOTP-Geheimnis nicht lesbar (Faktor %s)", faktor.id)
            continue
        schritt = _totp_schritt(roh, code, faktor.totp_letzter_schritt)
        if schritt is not None:
            faktor.totp_letzter_schritt = schritt
            faktor.zuletzt_benutzt = _jetzt()
            return True
    return False


def qr_svg(uri: str) -> str:
    """Der QR-Code als SVG – ohne Pillow und ohne fremde Bilddienste."""
    import io

    import qrcode
    import qrcode.image.svg

    bild = qrcode.make(uri, image_factory=qrcode.image.svg.SvgPathImage,
                       box_size=10, border=2)
    puffer = io.BytesIO()
    bild.save(puffer)
    return puffer.getvalue().decode("utf-8")


# --------------------------------------------------------------------------
# Passkeys (WebAuthn)
# --------------------------------------------------------------------------

def _b64(rohdaten: bytes) -> str:
    return base64.urlsafe_b64encode(rohdaten).decode("ascii").rstrip("=")


def _entb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _challenge_merken(sitzungstoken_hash: str, challenge: bytes) -> None:
    """Die Challenge gehört an die Sitzung, nicht in ein globales Fach.

    Ohne diese Bindung liesse sich eine anderswo erzeugte Antwort hier
    einspielen.
    """
    with datenbank.sitzung() as sitzung:
        eintrag = (sitzung.query(datenbank.Sitzung)
                   .filter(datenbank.Sitzung.token_hash == sitzungstoken_hash)
                   .first())
        if eintrag is None:
            raise MfaFehler("Die Sitzung ist abgelaufen. Bitte neu anmelden.", "m.sitzung_abgelaufen")
        eintrag.mfa_challenge = _b64(challenge)
        sitzung.commit()


def _challenge_holen(sitzung, sitzungstoken_hash: str) -> bytes:
    eintrag = (sitzung.query(datenbank.Sitzung)
               .filter(datenbank.Sitzung.token_hash == sitzungstoken_hash).first())
    if eintrag is None or not eintrag.mfa_challenge:
        raise MfaFehler("Der Vorgang ist abgelaufen. Bitte erneut beginnen.", "m.vorgang_abgelaufen")
    roh = _entb64(eintrag.mfa_challenge)
    # Einmalig: Eine zweite Antwort auf dieselbe Challenge waere ein
    # Wiedereinspielen.
    eintrag.mfa_challenge = None
    return roh


def passkey_anmeldung_vorbereiten(konto_id: int, email: str,
                                  sitzungstoken_hash: str) -> str:
    """Optionen für das Anlegen eines Passkeys, als JSON für den Browser."""
    import webauthn
    from webauthn.helpers.structs import (AuthenticatorSelectionCriteria,
                                          PublicKeyCredentialDescriptor,
                                          ResidentKeyRequirement,
                                          UserVerificationRequirement)

    with datenbank.sitzung() as sitzung:
        vorhandene = [PublicKeyCredentialDescriptor(id=_entb64(f.credential_id))
                      for f in sitzung.query(datenbank.MfaFaktor)
                      .filter(datenbank.MfaFaktor.konto_id == konto_id,
                              datenbank.MfaFaktor.art == "passkey").all()
                      if f.credential_id]
    optionen = webauthn.generate_registration_options(
        rp_id=rp_id(), rp_name=RP_NAME,
        # Die Kontonummer als Kennung, nicht die Adresse: Sie wandert in den
        # Authenticator und soll dort nicht die Mailadresse offenlegen.
        user_id=str(konto_id).encode("utf-8"),
        user_name=email, user_display_name=email,
        exclude_credentials=vorhandene,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.PREFERRED),
    )
    _challenge_merken(sitzungstoken_hash, optionen.challenge)
    return webauthn.options_to_json(optionen)


def passkey_speichern(konto_id: int, sitzungstoken_hash: str, antwort: str,
                      name: str) -> None:
    import webauthn

    with datenbank.sitzung() as sitzung:
        challenge = _challenge_holen(sitzung, sitzungstoken_hash)
        try:
            geprueft = webauthn.verify_registration_response(
                credential=antwort, expected_challenge=challenge,
                expected_origin=rp_origin(), expected_rp_id=rp_id())
        except Exception as fehler:  # noqa: BLE001
            _LOG.warning("Passkey nicht angenommen: %s", fehler)
            sitzung.commit()          # verbrauchte Challenge festschreiben
            raise MfaFehler("Der Passkey ließ sich nicht bestätigen. Bitte "
                            "erneut versuchen.", "m.passkey_fehl")
        sitzung.add(datenbank.MfaFaktor(
            konto_id=konto_id, art="passkey", name=(name or "Passkey")[:64],
            credential_id=_b64(geprueft.credential_id),
            public_key=_b64(geprueft.credential_public_key),
            sign_count=geprueft.sign_count or 0,
            bestaetigt_am=_jetzt()))
        sitzung.commit()


def passkey_pruefung_vorbereiten(konto_id: int, sitzungstoken_hash: str) -> str:
    import webauthn
    from webauthn.helpers.structs import (PublicKeyCredentialDescriptor,
                                          UserVerificationRequirement)

    with datenbank.sitzung() as sitzung:
        erlaubt = [PublicKeyCredentialDescriptor(id=_entb64(f.credential_id))
                   for f in sitzung.query(datenbank.MfaFaktor)
                   .filter(datenbank.MfaFaktor.konto_id == konto_id,
                           datenbank.MfaFaktor.art == "passkey",
                           datenbank.MfaFaktor.bestaetigt_am.isnot(None)).all()
                   if f.credential_id]
    if not erlaubt:
        raise MfaFehler("Für dieses Konto ist kein Passkey hinterlegt.", "m.kein_passkey")
    optionen = webauthn.generate_authentication_options(
        rp_id=rp_id(), allow_credentials=erlaubt,
        user_verification=UserVerificationRequirement.PREFERRED)
    _challenge_merken(sitzungstoken_hash, optionen.challenge)
    return webauthn.options_to_json(optionen)


def _passkey_pruefen(sitzung, konto_id: int, sitzungstoken_hash: str,
                     antwort: str) -> bool:
    import webauthn

    challenge = _challenge_holen(sitzung, sitzungstoken_hash)
    kennung = None
    try:
        import json as _json
        kennung = _json.loads(antwort).get("id")
    except Exception:  # noqa: BLE001
        return False
    faktor = (sitzung.query(datenbank.MfaFaktor)
              .filter(datenbank.MfaFaktor.konto_id == konto_id,
                      datenbank.MfaFaktor.art == "passkey",
                      datenbank.MfaFaktor.credential_id == kennung,
                      datenbank.MfaFaktor.bestaetigt_am.isnot(None)).first())
    if faktor is None:
        return False
    try:
        geprueft = webauthn.verify_authentication_response(
            credential=antwort, expected_challenge=challenge,
            expected_origin=rp_origin(), expected_rp_id=rp_id(),
            credential_public_key=_entb64(faktor.public_key),
            credential_current_sign_count=faktor.sign_count)
    except Exception as fehler:  # noqa: BLE001
        _LOG.warning("Passkey-Anmeldung abgelehnt: %s", fehler)
        return False
    # Ein Zaehler, der nicht weiterlaeuft, deutet auf einen geklonten
    # Schluessel hin. Viele Authenticator zaehlen gar nicht (0) – dann sagt
    # der Wert nichts, und wir verlangen auch nichts.
    if geprueft.new_sign_count and geprueft.new_sign_count <= faktor.sign_count:
        _LOG.warning("Passkey %s: Zaehler laeuft nicht weiter", faktor.id)
        return False
    faktor.sign_count = geprueft.new_sign_count or faktor.sign_count
    faktor.zuletzt_benutzt = _jetzt()
    return True


# --------------------------------------------------------------------------
# Die gemeinsame Prüfung
# --------------------------------------------------------------------------

def bestaetigen(konto_id: int, sitzungstoken_hash: str, *, totp: str = "",
                passkey: str = "", code: str = "") -> None:
    """Prüft den zweiten Faktor und gibt die Sitzung frei.

    Ein Weg genügt. Schlägt er fehl, bleibt die Sitzung offen – es gibt
    keinen Teilzugriff. Fehlversuche zählen je Sitzung und je Konto: Nach
    fünf in einer Sitzung ist sie weg (`SitzungBeendet`), nach fünf am
    Konto – egal über wie viele Sitzungen – ist der zweite Faktor eine
    Viertelstunde gesperrt, und der Inhaber bekommt eine Mail.
    """
    sperre_melden = None
    with datenbank.sitzung() as sitzung:
        eintrag = (sitzung.query(datenbank.Sitzung)
                   .filter(datenbank.Sitzung.token_hash == sitzungstoken_hash,
                           datenbank.Sitzung.konto_id == konto_id).first())
        if eintrag is None:
            raise MfaFehler("Die Sitzung ist abgelaufen. Bitte neu anmelden.", "m.sitzung_abgelaufen")
        konto = (sitzung.query(datenbank.Konto)
                 .filter(datenbank.Konto.id == konto_id)
                 .with_for_update().first())
        if konto is None:
            raise MfaFehler("Die Sitzung ist abgelaufen. Bitte neu anmelden.", "m.sitzung_abgelaufen")
        if konto.mfa_gesperrt_bis is not None and konto.mfa_gesperrt_bis > _jetzt():
            rest = int((konto.mfa_gesperrt_bis - _jetzt()).total_seconds() // 60) + 1
            # Waehrend der Sperre wird gar nicht erst geprueft – sonst liefe
            # das Raten einfach weiter, nur ohne Rueckmeldung.
            sitzung.commit()
            raise MfaFehler(f"Zu viele Fehlversuche beim zweiten Faktor. Bitte "
                            f"warte {rest} Minuten.", "m.mfa_gesperrt", rest=rest)

        if passkey:
            erfolg = _passkey_pruefen(sitzung, konto_id, sitzungstoken_hash, passkey)
        elif totp:
            erfolg = _totp_pruefen(sitzung, konto_id, totp)
        elif code:
            erfolg = _code_einloesen(sitzung, konto_id, code)
        else:
            erfolg = False

        if not erfolg:
            eintrag.mfa_fehlversuche = (eintrag.mfa_fehlversuche or 0) + 1
            konto.mfa_fehlversuche = (konto.mfa_fehlversuche or 0) + 1
            gesperrt = konto.mfa_fehlversuche >= FEHLVERSUCHE_JE_KONTO
            if gesperrt:
                konto.mfa_gesperrt_bis = _jetzt() + timedelta(minutes=SPERRE_MINUTEN)
                konto.mfa_fehlversuche = 0
                sperre_melden = (konto.email, konto.sprache)
                _LOG.warning("Zweiter Faktor fuer Konto %s gesperrt", konto_id)
            beenden = gesperrt or eintrag.mfa_fehlversuche >= FEHLVERSUCHE_JE_SITZUNG
            if beenden:
                sitzung.delete(eintrag)
            sitzung.commit()          # verbrauchte Challenge festschreiben
            if sperre_melden:
                _sperre_mailen(*sperre_melden)
            if beenden:
                raise SitzungBeendet("Zu viele Fehlversuche beim zweiten Faktor. "
                                     "Bitte melde dich neu an.", "m.mfa_neu_anmelden")
            raise MfaFehler("Der zweite Faktor ließ sich nicht bestätigen.", "m.faktor_fehl")
        konto.mfa_fehlversuche = 0
        eintrag.mfa_fehlversuche = 0
        eintrag.mfa_offen = False
        eintrag.mfa_challenge = None
        sitzung.commit()


def _sperre_mailen(email: str, sprache: str | None) -> None:
    """Sagt dem Inhaber, dass jemand mit seinem Passwort am zweiten Faktor
    gescheitert ist – das Passwort ist dann wahrscheinlich bekannt."""
    try:
        import mailtexte
        import post

        if not post.konfiguriert():
            return
        T = lambda k, **w: mailtexte.t(k, sprache or "de", **w)  # noqa: E731
        text = T("mfa_gesperrt.text", minuten=SPERRE_MINUTEN)
        rat = T("mfa_gesperrt.rat")
        post.senden(email, T("mfa_gesperrt.betreff"), f"{text}\n\n{rat}",
                    html=f"""<html><body style="{mailtexte.RAHMEN}">
        <p>{text}</p>
        <p>{rat}</p>
        </body></html>""")
    except Exception:  # noqa: BLE001 - die Sperre gilt auch ohne Mail
        _LOG.exception("Mail zur MFA-Sperre nicht zustellbar")
