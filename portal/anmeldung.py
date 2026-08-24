"""Registrierung und Anmeldung mit Passwort (AP 4 im Projektplan).

Der Nutzer legt ein Konto mit Benutzername, E-Mail, Domain und Passwort an
und bestaetigt seine Adresse ueber einen Einmal-Link. Danach meldet er sich
mit E-Mail und Passwort an.

Was hier bewusst so gebaut ist:

* **Nur Hashes.** Vom Passwort steht ein PBKDF2-Hash in der Tabelle, von
  jedem Link nur der SHA-256 seines Tokens. Wer die Datenbank liest, kommt
  in kein Konto.
* **Keine Auskunft darueber, wer ein Konto hat.** Registrierung, „Passwort
  vergessen“ und die Falscheingabe beim Anmelden antworten fuer bekannte
  und unbekannte Adressen gleich. Sonst waere das Formular ein Werkzeug,
  um Kundenlisten abzufragen.
* **Grenzen gegen Missbrauch.** Hoechstens drei Mails pro Stunde an
  dieselbe Adresse, und nach fuenf Fehlversuchen ist das Konto eine
  Viertelstunde zu.

Konten aus der Zeit der Einmal-Links haben kein Passwort. Sie setzen sich
eins ueber „Passwort vergessen“ – der Weg dorthin fuehrt ueber ihr
Postfach, also ueber genau den Nachweis, mit dem sie sich frueher
angemeldet haben.
"""
from __future__ import annotations

import hashlib
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone

from werkzeug.security import check_password_hash, generate_password_hash

import datenbank
import meldungen
import domains
import post

_LOG = logging.getLogger("portal.anmeldung")

BESTAETIGUNG_GUELTIG_STUNDEN = 24
PASSWORT_LINK_GUELTIG_MINUTEN = 60
SITZUNG_GUELTIG_TAGE = 30
MAILS_PRO_STUNDE = 3

PASSWORT_MIN = 10
PASSWORT_MAX = 200
FEHLVERSUCHE_MAX = 5
SPERRE_MINUTEN = 15

# scrypt haengt davon ab, ob das OpenSSL unter Python es mitbringt – auf
# einem der Rechner hier tut es das nicht. PBKDF2 kommt aus hashlib selbst
# und laeuft ueberall gleich.
_HASH_VERFAHREN = "pbkdf2:sha256:600000"

# Gegen Zeitmessung: Bei unbekannter Adresse wird trotzdem geprueft, damit
# die Antwort genauso lange braucht wie bei einem echten Konto.
_BLIND_HASH = generate_password_hash("kein-konto-an-dieser-stelle",
                                     method=_HASH_VERFAHREN)

# Die Handvoll, die in jeder Liste geknackter Passwoerter ganz oben steht.
# Keine Passwortpruefung ersetzt Laenge, aber diese hier kosten nichts.
_ZU_HAEUFIG = {
    "passwort123", "password123", "passwort1234", "qwertzuiop", "qwertyuiop",
    "1234567890", "12345678910", "geheim1234", "willkommen1", "administrator",
    "iloveyou123", "sonnenschein", "fussball123", "111111111111",
}


class AnmeldeFehler(meldungen.MitSchluessel):
    """Vom Nutzer behebbar – die Meldung geht direkt auf die Seite.

    Traegt neben dem deutschen Text einen Schluessel, damit die
    Route sie in der Sprache der Seite ausgeben kann.
    """


def _jetzt() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# Pruefungen der Eingaben
# --------------------------------------------------------------------------

def adresse_pruefen(email: str) -> str:
    email = (email or "").strip().lower()
    if email.count("@") != 1 or "." not in email.split("@")[1] or len(email) > 254:
        raise AnmeldeFehler("Bitte gib eine gültige E-Mail-Adresse ein.", "m.email_ungueltig")
    return email


def benutzername_pruefen(name: str) -> str:
    name = " ".join((name or "").split())
    if len(name) < 2:
        raise AnmeldeFehler("Bitte gib einen Benutzernamen mit mindestens "
                            "zwei Zeichen ein.", "m.name_kurz")
    if len(name) > 64:
        raise AnmeldeFehler("Der Benutzername darf höchstens 64 Zeichen lang sein.", "m.name_lang")
    # Steuerzeichen und die Klammern, mit denen sich HTML aufbrechen laesst.
    if re.search(r"[\x00-\x1f<>]", name):
        raise AnmeldeFehler("Der Benutzername enthält unerlaubte Zeichen.", "m.name_zeichen")
    return name


def passwort_pruefen(passwort: str, email: str = "", benutzername: str = "") -> str:
    """Laenge vor Zeichenklassen.

    Ein erzwungenes Sonderzeichen macht aus `Passwort1` ein `Passwort1!`
    und aus einem schlechten Passwort keins. Zwoelf zusammenhaengende
    Zeichen sind mehr wert; das BSI sieht das inzwischen genauso.
    """
    passwort = passwort or ""
    if len(passwort) < PASSWORT_MIN:
        raise AnmeldeFehler(f"Das Passwort muss mindestens {PASSWORT_MIN} Zeichen "
                            f"lang sein. Ein Satz, den nur du kennst, ist "
                            f"sicherer und leichter zu merken als ein kurzes "
                            f"Kunstwort.", "m.pw_kurz", anzahl=PASSWORT_MIN)
    if len(passwort) > PASSWORT_MAX:
        raise AnmeldeFehler(f"Das Passwort darf höchstens {PASSWORT_MAX} Zeichen "
                            f"lang sein.", "m.pw_lang", anzahl=PASSWORT_MAX)
    klein = passwort.lower()
    if klein in _ZU_HAEUFIG:
        raise AnmeldeFehler("Dieses Passwort steht in jeder Liste geknackter "
                            "Passwörter. Bitte wähl ein anderes.", "m.pw_bekannt")
    if len(set(passwort)) < 4:
        raise AnmeldeFehler("Das Passwort besteht aus zu wenigen verschiedenen "
                            "Zeichen.", "m.pw_einfach")
    ort = (email or "").split("@")[0].lower()
    for teil in (ort, (benutzername or "").lower()):
        if teil and len(teil) >= 4 and teil in klein:
            raise AnmeldeFehler("Das Passwort darf nicht deinen Namen oder "
                                "deine E-Mail-Adresse enthalten.", "m.pw_name")
    return passwort


# --------------------------------------------------------------------------
# Registrierung
# --------------------------------------------------------------------------

def _mails_zu_haeufig(sitzung, konto_id: int) -> bool:
    seit = _jetzt() - timedelta(hours=1)
    return (sitzung.query(datenbank.Anmeldelink)
            .filter(datenbank.Anmeldelink.konto_id == konto_id,
                    datenbank.Anmeldelink.angelegt_am >= seit)
            .count()) >= MAILS_PRO_STUNDE


def _link_anlegen(sitzung, konto_id: int, zweck: str, gueltig: timedelta,
                  passwort_hash: str | None = None) -> str:
    token = secrets.token_urlsafe(32)
    sitzung.add(datenbank.Anmeldelink(
        konto_id=konto_id, token_hash=_hash(token), zweck=zweck,
        passwort_hash=passwort_hash, gueltig_bis=_jetzt() + gueltig))
    return token


def registrieren(email: str, benutzername: str, domain: str, passwort: str,
                 portal_url: str) -> None:
    """Legt ein Konto an und schickt die Bestaetigungsmail.

    Die Antwort ist immer dieselbe – auch wenn es die Adresse schon gibt.
    In dem Fall geht statt der Bestaetigung ein Hinweis mit Link zum
    Zuruecksetzen ins Postfach. Wer das Formular als Suchmaschine nach
    bestehenden Konten benutzen will, erfaehrt nichts.
    """
    email = adresse_pruefen(email)
    benutzername = benutzername_pruefen(benutzername)
    passwort_pruefen(passwort, email, benutzername)
    domain_name = domains.namen_pruefen(domain)

    if not post.konfiguriert():
        raise AnmeldeFehler("Der Versand ist derzeit nicht möglich. "
                            "Bitte versuch es später erneut.", "m.kein_versand")

    with datenbank.sitzung() as sitzung:
        konto = (sitzung.query(datenbank.Konto)
                 .filter(datenbank.Konto.email == email).first())

        if konto is not None and konto.bestaetigt_am is not None:
            # Es gibt das Konto schon. Nichts wird ueberschrieben; der
            # Inhaber bekommt einen Hinweis mit dem Weg zum Passwort.
            if not konto.gesperrt and not _mails_zu_haeufig(sitzung, konto.id):
                token = _link_anlegen(sitzung, konto.id, "passwort",
                                      timedelta(minutes=PASSWORT_LINK_GUELTIG_MINUTEN))
                sitzung.commit()
                _mail_konto_besteht(email, f"{portal_url}/passwort-neu/{token}")
            return

        if konto is None:
            konto = datenbank.Konto(email=email)
            sitzung.add(konto)
            sitzung.flush()
        elif konto.gesperrt:
            raise AnmeldeFehler("Dieses Konto ist gesperrt. Bitte wende "
                                "dich an den Kontakt auf der Website.", "m.gesperrt")

        # Noch unbestaetigt: Die Angaben duerfen ueberschrieben werden – das
        # Konto gehoert bislang niemandem, und die Bestaetigung geht an das
        # Postfach, dem es zusteht.
        #
        # Das Passwort steht am Konto nur vorlaeufig, damit die Anmeldung vor
        # der Bestaetigung ueberhaupt etwas zu pruefen hat. Verbindlich wird
        # das Passwort des Links, der eingeloest wird – siehe dort.
        passwort_hash = generate_password_hash(passwort, method=_HASH_VERFAHREN)
        konto.benutzername = benutzername
        konto.passwort_hash = passwort_hash
        konto.fehlversuche = 0
        konto.gesperrt_bis = None

        if _mails_zu_haeufig(sitzung, konto.id):
            raise AnmeldeFehler(
                f"Es wurden bereits {MAILS_PRO_STUNDE} Mails an diese Adresse "
                f"geschickt. Bitte sieh im Postfach nach oder warte "
                f"eine Stunde.", "m.zu_viele_mails", anzahl=MAILS_PRO_STUNDE)

        vorhanden = (sitzung.query(datenbank.Domain)
                     .filter(datenbank.Domain.konto_id == konto.id,
                             datenbank.Domain.name == domain_name).first())
        if vorhanden is None:
            sitzung.add(datenbank.Domain(
                konto_id=konto.id, name=domain_name, nachweis_verfahren="dns",
                nachweis_wert=domains.neuer_nachweiswert()))

        token = _link_anlegen(sitzung, konto.id, "bestaetigung",
                              timedelta(hours=BESTAETIGUNG_GUELTIG_STUNDEN),
                              passwort_hash=passwort_hash)
        sitzung.commit()

    _mail_bestaetigung(email, benutzername, domain_name,
                       f"{portal_url}/bestaetigen/{token}")


def bestaetigen(token: str) -> str:
    """Loest den Bestaetigungslink ein und meldet gleich an."""
    return _link_einloesen(token, "bestaetigung", passwort=None)


def bestaetigung_erneut(email: str, portal_url: str) -> None:
    """Schickt die Bestaetigungsmail noch einmal.

    Antwortet fuer jede Adresse gleich – auch fuer eine, zu der es kein
    unbestaetigtes Konto gibt.
    """
    email = adresse_pruefen(email)
    if not post.konfiguriert():
        raise AnmeldeFehler("Der Versand ist derzeit nicht möglich. "
                            "Bitte versuch es später erneut.", "m.kein_versand")
    with datenbank.sitzung() as sitzung:
        konto = (sitzung.query(datenbank.Konto)
                 .filter(datenbank.Konto.email == email).first())
        if (konto is None or konto.gesperrt or konto.bestaetigt_am is not None
                or _mails_zu_haeufig(sitzung, konto.id)):
            return
        benutzername = konto.benutzername or ""
        erste = (sitzung.query(datenbank.Domain)
                 .filter(datenbank.Domain.konto_id == konto.id).first())
        domain_name = erste.name if erste is not None else ""
        token = _link_anlegen(sitzung, konto.id, "bestaetigung",
                              timedelta(hours=BESTAETIGUNG_GUELTIG_STUNDEN),
                              passwort_hash=konto.passwort_hash)
        sitzung.commit()
    _mail_bestaetigung(email, benutzername, domain_name,
                       f"{portal_url}/bestaetigen/{token}")


# --------------------------------------------------------------------------
# Anmelden
# --------------------------------------------------------------------------

class NichtBestaetigt(AnmeldeFehler):
    """Passwort stimmt, die Adresse ist nur noch nicht bestaetigt.

    Eigener Fehler, damit die Seite den Knopf „Mail noch einmal schicken“
    anbieten kann. Das verraet nichts: Wer bis hierher kommt, kennt das
    Passwort bereits.
    """


def anmelden(email: str, passwort: str) -> str:
    """Prueft E-Mail und Passwort und gibt das Sitzungstoken zurueck."""
    email = (email or "").strip().lower()
    passwort = passwort or ""
    falsch = AnmeldeFehler("E-Mail-Adresse oder Passwort stimmt nicht.")

    sitzungstoken = secrets.token_urlsafe(32)
    with datenbank.sitzung() as sitzung:
        konto = (sitzung.query(datenbank.Konto)
                 .filter(datenbank.Konto.email == email).first())

        if konto is None or not konto.passwort_hash:
            # Trotzdem rechnen, damit die Antwort gleich lange braucht.
            check_password_hash(_BLIND_HASH, passwort)
            raise falsch

        if konto.gesperrt:
            raise AnmeldeFehler("Dieses Konto ist gesperrt. Bitte wende "
                                "dich an den Kontakt auf der Website.", "m.gesperrt")

        if konto.gesperrt_bis is not None and konto.gesperrt_bis > _jetzt():
            rest = int((konto.gesperrt_bis - _jetzt()).total_seconds() // 60) + 1
            raise AnmeldeFehler(
                f"Zu viele Fehlversuche. Bitte warte {rest} Minuten – "
                f"oder setz dein Passwort neu.", "m.zu_viele_versuche", rest=rest)

        if not check_password_hash(konto.passwort_hash, passwort):
            konto.fehlversuche = (konto.fehlversuche or 0) + 1
            if konto.fehlversuche >= FEHLVERSUCHE_MAX:
                konto.gesperrt_bis = _jetzt() + timedelta(minutes=SPERRE_MINUTEN)
                konto.fehlversuche = 0
            sitzung.commit()
            raise falsch

        if konto.bestaetigt_am is None:
            konto.fehlversuche = 0
            sitzung.commit()
            raise NichtBestaetigt(
                "Bitte bestätige zuerst deine E-Mail-Adresse. Den Link "
                "haben wir dir nach der Registrierung geschickt.")

        konto.fehlversuche = 0
        konto.gesperrt_bis = None
        konto.letzte_anmeldung = _jetzt()
        sitzung.add(datenbank.Sitzung(
            konto_id=konto.id, token_hash=_hash(sitzungstoken),
            gueltig_bis=_jetzt() + timedelta(days=SITZUNG_GUELTIG_TAGE),
            # Hier und nicht am Anmeldeweg: Egal ob Passwort,
            # Bestaetigungslink oder Zuruecksetzen – wer Faktoren hinterlegt
            # hat, kommt nur ueber die Bestaetigung weiter. Ein
            # "Passwort vergessen", das den zweiten Faktor ueberspringt,
            # macht ihn wertlos.
            mfa_offen=_hat_faktoren(sitzung, konto.id)))
        sitzung.commit()
    return sitzungstoken


# --------------------------------------------------------------------------
# Passwort vergessen
# --------------------------------------------------------------------------

def passwort_vergessen(email: str, portal_url: str) -> None:
    """Schickt den Link zum Neusetzen – ohne zu verraten, ob es das Konto gibt."""
    email = adresse_pruefen(email)
    if not post.konfiguriert():
        raise AnmeldeFehler("Der Versand ist derzeit nicht möglich. "
                            "Bitte versuch es später erneut.", "m.kein_versand")
    with datenbank.sitzung() as sitzung:
        konto = (sitzung.query(datenbank.Konto)
                 .filter(datenbank.Konto.email == email).first())
        if konto is None or konto.gesperrt or _mails_zu_haeufig(sitzung, konto.id):
            return
        token = _link_anlegen(sitzung, konto.id, "passwort",
                              timedelta(minutes=PASSWORT_LINK_GUELTIG_MINUTEN))
        sitzung.commit()
    _mail_passwort(email, f"{portal_url}/passwort-neu/{token}")


def passwort_setzen(token: str, passwort: str) -> str:
    """Setzt das neue Passwort und meldet an.

    Alle bestehenden Sitzungen und alle uebrigen offenen Links fallen dabei
    weg – siehe `_link_einloesen`.
    """
    return _link_einloesen(token, "passwort", passwort=passwort)


def _link_einloesen(token: str, zweck: str, passwort: str | None) -> str:
    if not token or len(token) > 128:
        raise AnmeldeFehler("Dieser Link ist ungültig.", "m.link_ungueltig")

    sitzungstoken = secrets.token_urlsafe(32)
    with datenbank.sitzung() as sitzung:
        link = (sitzung.query(datenbank.Anmeldelink)
                .filter(datenbank.Anmeldelink.token_hash == _hash(token),
                        datenbank.Anmeldelink.zweck == zweck).first())
        if link is None or link.verbraucht_am is not None:
            raise AnmeldeFehler("Dieser Link wurde bereits benutzt oder ist "
                                "ungültig. Bitte forder einen neuen an.", "m.link_benutzt")
        if link.gueltig_bis < _jetzt():
            raise AnmeldeFehler("Dieser Link ist abgelaufen. Bitte forder "
                                "einen neuen an.", "m.link_abgelaufen")

        konto = sitzung.get(datenbank.Konto, link.konto_id)
        if konto is None or konto.gesperrt:
            raise AnmeldeFehler("Dieses Konto steht nicht zur Verfügung.", "m.konto_weg")

        if passwort is not None:
            # „Passwort vergessen“: Das neue Passwort kommt aus dem Formular.
            passwort_pruefen(passwort, konto.email, konto.benutzername or "")
            konto.passwort_hash = generate_password_hash(passwort,
                                                         method=_HASH_VERFAHREN)
            # Wer sein Passwort neu setzt, hat oft den Verdacht, dass jemand
            # anders drin war – dann muss dessen Sitzung mit weg.
            (sitzung.query(datenbank.Sitzung)
             .filter(datenbank.Sitzung.konto_id == konto.id).delete())
        elif link.passwort_hash:
            # Bestaetigung: verbindlich wird das Passwort, das bei *dieser*
            # Registrierung eingegeben wurde. Hat inzwischen jemand anders auf
            # dieselbe, noch unbestaetigte Adresse registriert, steht dessen
            # Passwort zwar am Konto – eingeloest wird aber dieser Link.
            konto.passwort_hash = link.passwort_hash

        # Jeder eingeloeste Link entwertet die uebrigen offenen desselben
        # Kontos. Sonst bliebe der Link einer fremden Zweitregistrierung
        # liegen und koennte spaeter noch ein Passwort setzen.
        (sitzung.query(datenbank.Anmeldelink)
         .filter(datenbank.Anmeldelink.konto_id == konto.id,
                 datenbank.Anmeldelink.id != link.id,
                 datenbank.Anmeldelink.verbraucht_am.is_(None))
         .update({datenbank.Anmeldelink.verbraucht_am: _jetzt()}))

        link.verbraucht_am = _jetzt()
        if konto.bestaetigt_am is None:
            konto.bestaetigt_am = _jetzt()
        konto.fehlversuche = 0
        konto.gesperrt_bis = None
        konto.letzte_anmeldung = _jetzt()
        sitzung.add(datenbank.Sitzung(
            konto_id=konto.id, token_hash=_hash(sitzungstoken),
            gueltig_bis=_jetzt() + timedelta(days=SITZUNG_GUELTIG_TAGE),
            # Hier und nicht am Anmeldeweg: Egal ob Passwort,
            # Bestaetigungslink oder Zuruecksetzen – wer Faktoren hinterlegt
            # hat, kommt nur ueber die Bestaetigung weiter. Ein
            # "Passwort vergessen", das den zweiten Faktor ueberspringt,
            # macht ihn wertlos.
            mfa_offen=_hat_faktoren(sitzung, konto.id)))
        sitzung.commit()
    return sitzungstoken


def passwort_aendern(konto_id: int, alt: str, neu: str) -> None:
    """Passwortwechsel im angemeldeten Konto – das alte muss stimmen."""
    with datenbank.sitzung() as sitzung:
        konto = sitzung.get(datenbank.Konto, konto_id)
        if konto is None:
            raise AnmeldeFehler("Konto nicht gefunden.", "m.konto_fehlt")
        if not konto.passwort_hash or not check_password_hash(konto.passwort_hash, alt):
            raise AnmeldeFehler("Das bisherige Passwort stimmt nicht.", "m.pw_falsch")
        passwort_pruefen(neu, konto.email, konto.benutzername or "")
        konto.passwort_hash = generate_password_hash(neu, method=_HASH_VERFAHREN)
        sitzung.commit()


# --------------------------------------------------------------------------
# Sitzungen
# --------------------------------------------------------------------------

def _hat_faktoren(sitzung, konto_id: int) -> bool:
    """Hat das Konto einen bestätigten zweiten Faktor?

    Bewusst ohne Umweg über `mfa.py`: Die Abfrage läuft in der schon
    offenen Sitzung, und ein zweiter Verbindungsaufbau mitten in der
    Anmeldung wäre unnötig.
    """
    return bool(sitzung.query(datenbank.MfaFaktor)
                .filter(datenbank.MfaFaktor.konto_id == konto_id,
                        datenbank.MfaFaktor.bestaetigt_am.isnot(None)).first())


def konto_zur_sitzung(token: str | None, auch_offene: bool = False):
    """Gibt das Konto zum Sitzungstoken zurück – oder None.

    Eine Sitzung mit offenem zweitem Faktor gilt **nicht** als angemeldet.
    Nur die Seite, die den Faktor abfragt, ruft mit `auch_offene=True` auf –
    sie muss wissen, wer da gerade auf halbem Weg steht.
    """
    if not token:
        return None
    with datenbank.sitzung() as sitzung:
        eintrag = (sitzung.query(datenbank.Sitzung)
                   .filter(datenbank.Sitzung.token_hash == _hash(token)).first())
        if eintrag is None or eintrag.gueltig_bis < _jetzt():
            return None
        if eintrag.mfa_offen and not auch_offene:
            return None
        eintrag.letzter_zugriff = _jetzt()
        konto = sitzung.get(datenbank.Konto, eintrag.konto_id)
        sitzung.commit()
        if konto is None or konto.gesperrt or konto.bestaetigt_am is None:
            return None
        return konto


def sitzung_offen(token: str | None) -> bool:
    """Steht diese Sitzung noch vor dem zweiten Faktor?"""
    if not token:
        return False
    with datenbank.sitzung() as sitzung:
        eintrag = (sitzung.query(datenbank.Sitzung)
                   .filter(datenbank.Sitzung.token_hash == _hash(token)).first())
        return bool(eintrag and eintrag.mfa_offen
                    and eintrag.gueltig_bis >= _jetzt())


def abmelden(token: str | None, alle: bool = False) -> None:
    if not token:
        return
    with datenbank.sitzung() as sitzung:
        eintrag = (sitzung.query(datenbank.Sitzung)
                   .filter(datenbank.Sitzung.token_hash == _hash(token)).first())
        if eintrag is None:
            return
        if alle:
            (sitzung.query(datenbank.Sitzung)
             .filter(datenbank.Sitzung.konto_id == eintrag.konto_id).delete())
        else:
            sitzung.delete(eintrag)
        sitzung.commit()


def sitzungen(konto_id: int) -> list[dict]:
    with datenbank.sitzung() as sitzung:
        zeilen = (sitzung.query(datenbank.Sitzung)
                  .filter(datenbank.Sitzung.konto_id == konto_id)
                  .order_by(datenbank.Sitzung.letzter_zugriff.desc()).all())
        return [{"angelegt_am": z.angelegt_am.isoformat(timespec="minutes"),
                 "letzter_zugriff": z.letzter_zugriff.isoformat(timespec="minutes"),
                 "gueltig_bis": z.gueltig_bis.isoformat(timespec="minutes")}
                for z in zeilen]


def export(konto_id: int) -> dict:
    """Alle Daten zu einem Konto – Art. 20 DSGVO.

    Der Passworthash gehoert nicht in den Export: Er ist kein Datum ueber
    die Person, sondern ein Zugangsmittel.
    """
    with datenbank.sitzung() as sitzung:
        konto = sitzung.get(datenbank.Konto, konto_id)
        if konto is None:
            raise AnmeldeFehler("Konto nicht gefunden.", "m.konto_fehlt")
        eigene_domains = (sitzung.query(datenbank.Domain)
                          .filter(datenbank.Domain.konto_id == konto_id).all())
        laeufe = (sitzung.query(datenbank.Lauf)
                  .filter(datenbank.Lauf.konto_id == konto_id).all())
        zugaenge_je_domain = (
            sitzung.query(datenbank.Zugang)
            .filter(datenbank.Zugang.domain_id.in_(
                [d.id for d in eigene_domains] or [0])).all())
        return {
            "konto": {"email": konto.email,
                      "benutzername": konto.benutzername,
                      "angelegt_am": konto.angelegt_am.isoformat(timespec="seconds"),
                      "bestaetigt_am": (konto.bestaetigt_am.isoformat(
                          timespec="seconds") if konto.bestaetigt_am else None),
                      "letzte_anmeldung": (konto.letzte_anmeldung.isoformat(
                          timespec="seconds") if konto.letzte_anmeldung else None)},
            # Der hinterlegte Zugang wird genannt, das Geheimnis nicht: Es
            # ist kein Datum ueber die Person, sondern ein Zugangsmittel –
            # und ein Export ist eine Datei, die per Mail weiterwandert.
            "domains": [{"name": d.name, "nachweis": d.nachweis_verfahren,
                         "bestaetigt_am": (d.nachweis_bestaetigt_am.isoformat(
                             timespec="seconds") if d.nachweis_bestaetigt_am else None),
                         "backend_zugang": next(
                             (z.art for z in zugaenge_je_domain
                              if z.domain_id == d.id), None)}
                        for d in eigene_domains],
            "laeufe": [{"id": l.lauf_id, "domain": l.domain_name,
                        "zeitpunkt": l.zeitpunkt.isoformat(timespec="seconds"),
                        "punkte": l.punkte, "note": l.note, "urteil": l.urteil}
                       for l in laeufe],
            "sitzungen": sitzungen(konto_id),
        }


def konto_loeschen(konto_id: int) -> None:
    """Löscht das Konto samt allem, was daran hängt – Art. 17 DSGVO.

    Die Läufe bleiben als anonyme Zeilen erhalten: Sie hängen an einer
    Domain, nicht an einer Person, und der Fremdschlüssel wird auf NULL
    gesetzt. Wer auch die Berichte löschen will, tut das vorher je Domain.
    """
    with datenbank.sitzung() as sitzung:
        konto = sitzung.get(datenbank.Konto, konto_id)
        if konto is None:
            return
        (sitzung.query(datenbank.Lauf)
         .filter(datenbank.Lauf.konto_id == konto_id)
         .update({datenbank.Lauf.konto_id: None,
                  datenbank.Lauf.empfaenger: None}))
        sitzung.delete(konto)     # Sitzungen, Links und Domains haengen dran
        sitzung.commit()


# --------------------------------------------------------------------------
# Die drei Mails
# --------------------------------------------------------------------------

_RAHMEN = ('font-family:Arial,sans-serif;color:#0b0b0b;line-height:1.6;'
           'padding:24px;')
_KNOPF = ('display:inline-block;background:#0369a1;color:#fff;'
          'text-decoration:none;padding:12px 20px;border-radius:10px;'
          'font-weight:bold;')
_KLEIN = 'color:#41464d;font-size:14px;'
_ROH = 'color:#6b7280;font-size:13px;word-break:break-all;'


def _mail_bestaetigung(email: str, benutzername: str, domain: str, ziel: str) -> None:
    anrede = f"Hallo {benutzername}," if benutzername else "Hallo,"
    zur_domain = f" für {domain}" if domain else ""
    post.senden(
        email,
        "Bitte bestätige deine Anmeldung bei websecureaudit",
        f"{anrede}\n\n"
        f"Dein Konto{zur_domain} ist angelegt. Bitte bestätige noch deine "
        f"E-Mail-Adresse:\n\n{ziel}\n\n"
        f"Der Link gilt {BESTAETIGUNG_GUELTIG_STUNDEN} Stunden und genau einmal. "
        f"Danach bist du angemeldet.\n\n"
        f"Falls du dich nicht registriert hast, kannst du diese Nachricht "
        f"ignorieren – ohne den Link entsteht kein nutzbares Konto.",
        html=f"""<html><body style="{_RAHMEN}">
        <p>{anrede}</p>
        <p>Dein Konto{zur_domain} ist angelegt. Bitte bestätige noch deine
        E-Mail-Adresse:</p>
        <p><a href="{ziel}" style="{_KNOPF}">E-Mail-Adresse bestätigen</a></p>
        <p style="{_KLEIN}">Der Link gilt {BESTAETIGUNG_GUELTIG_STUNDEN} Stunden
        und genau einmal. Danach bist du angemeldet. Falls du dich nicht
        registriert hast, kannst du diese Nachricht ignorieren – ohne den
        Link entsteht kein nutzbares Konto.</p>
        <p style="{_ROH}">{ziel}</p>
        </body></html>""")


def _mail_passwort(email: str, ziel: str) -> None:
    post.senden(
        email,
        "Neues Passwort für websecureaudit",
        f"Du hast ein neues Passwort angefordert. Hier ist der Link:\n\n"
        f"{ziel}\n\n"
        f"Er gilt {PASSWORT_LINK_GUELTIG_MINUTEN} Minuten und genau einmal. "
        f"Sobald du das neue Passwort gesetzt hast, werden alle offenen "
        f"Anmeldungen beendet.\n\n"
        f"Falls du das nicht warst, kannst du diese Nachricht ignorieren – "
        f"dein bisheriges Passwort gilt unverändert weiter.",
        html=f"""<html><body style="{_RAHMEN}">
        <p>Du hast ein neues Passwort für <strong>websecureaudit</strong>
        angefordert.</p>
        <p><a href="{ziel}" style="{_KNOPF}">Neues Passwort setzen</a></p>
        <p style="{_KLEIN}">Der Link gilt {PASSWORT_LINK_GUELTIG_MINUTEN} Minuten
        und genau einmal. Sobald du das neue Passwort gesetzt hast, werden
        alle offenen Anmeldungen beendet. Falls du das nicht warst, kannst du
        diese Nachricht ignorieren – dein bisheriges Passwort gilt unverändert
        weiter.</p>
        <p style="{_ROH}">{ziel}</p>
        </body></html>""")


def _mail_konto_besteht(email: str, ziel: str) -> None:
    """Antwort auf eine Registrierung mit bereits vergebener Adresse.

    Statt „Adresse schon vergeben“ auf der Seite – das waere eine Auskunft
    an jeden, der sie eintippt – geht der Hinweis ins Postfach, das dem
    Konto gehoert.
    """
    post.senden(
        email,
        "Du hast bereits ein Konto bei websecureaudit",
        f"Für diese Adresse besteht bereits ein Konto. Deshalb haben wir kein "
        f"zweites angelegt.\n\n"
        f"Falls du dein Passwort nicht mehr weißt, setz hier ein neues:\n\n"
        f"{ziel}\n\n"
        f"Der Link gilt {PASSWORT_LINK_GUELTIG_MINUTEN} Minuten und genau einmal.\n\n"
        f"Falls du das nicht warst, kannst du diese Nachricht ignorieren – an "
        f"deinem Konto hat sich nichts geändert.",
        html=f"""<html><body style="{_RAHMEN}">
        <p>Für diese Adresse besteht bereits ein Konto bei
        <strong>websecureaudit</strong>. Deshalb haben wir kein zweites
        angelegt.</p>
        <p>Falls du dein Passwort nicht mehr weißt:</p>
        <p><a href="{ziel}" style="{_KNOPF}">Neues Passwort setzen</a></p>
        <p style="{_KLEIN}">Der Link gilt {PASSWORT_LINK_GUELTIG_MINUTEN} Minuten
        und genau einmal. Falls du das nicht warst, kannst du diese Nachricht
        ignorieren – an deinem Konto hat sich nichts geändert.</p>
        <p style="{_ROH}">{ziel}</p>
        </body></html>""")
