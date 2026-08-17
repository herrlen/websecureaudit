"""Anmeldung ohne Passwort (AP 4 im Projektplan).

Der Nutzer gibt seine Adresse ein und bekommt einen Einmal-Link. Kein
Passwort heisst: nichts zu speichern, nichts zurueckzusetzen, nichts zu
verlieren. Gespeichert wird nur der **Hash** des Tokens – wer die Tabelle
liest, kann sich damit nicht anmelden.

Zwei Grenzen schuetzen vor Missbrauch: Ein Link gilt 30 Minuten und genau
einmal, und pro Stunde gehen hoechstens drei Links an dieselbe Adresse.
Sonst waere das Formular ein Werkzeug, um fremde Postfaecher zuzumuellen.
"""
from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

import datenbank
import post

_LOG = logging.getLogger("portal.anmeldung")

LINK_GUELTIG_MINUTEN = 30
SITZUNG_GUELTIG_TAGE = 30
LINKS_PRO_STUNDE = 3


class AnmeldeFehler(ValueError):
    """Vom Nutzer behebbar – die Meldung geht direkt auf die Seite."""


def _jetzt() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def adresse_pruefen(email: str) -> str:
    email = (email or "").strip().lower()
    if email.count("@") != 1 or "." not in email.split("@")[1] or len(email) > 254:
        raise AnmeldeFehler("Bitte geben Sie eine gültige E-Mail-Adresse ein.")
    return email


def link_anfordern(email: str, portal_url: str) -> None:
    """Legt bei Bedarf ein Konto an und verschickt den Einmal-Link."""
    email = adresse_pruefen(email)
    if not post.konfiguriert():
        raise AnmeldeFehler("Der Versand ist derzeit nicht möglich. "
                            "Bitte versuchen Sie es später erneut.")

    token = secrets.token_urlsafe(32)
    with datenbank.sitzung() as sitzung:
        konto = (sitzung.query(datenbank.Konto)
                 .filter(datenbank.Konto.email == email).first())
        if konto is None:
            konto = datenbank.Konto(email=email)
            sitzung.add(konto)
            sitzung.flush()
        if konto.gesperrt:
            raise AnmeldeFehler("Dieses Konto ist gesperrt. Bitte wenden Sie "
                                "sich an den Kontakt auf der Website.")

        seit = _jetzt() - timedelta(hours=1)
        offen = (sitzung.query(datenbank.Anmeldelink)
                 .filter(datenbank.Anmeldelink.konto_id == konto.id,
                         datenbank.Anmeldelink.angelegt_am >= seit).count())
        if offen >= LINKS_PRO_STUNDE:
            raise AnmeldeFehler(
                f"Es wurden bereits {LINKS_PRO_STUNDE} Links an diese Adresse "
                f"geschickt. Bitte sehen Sie im Postfach nach oder warten Sie "
                f"eine Stunde.")

        sitzung.add(datenbank.Anmeldelink(
            konto_id=konto.id, token_hash=_hash(token),
            gueltig_bis=_jetzt() + timedelta(minutes=LINK_GUELTIG_MINUTEN)))
        sitzung.commit()

    ziel = f"{portal_url}/anmelden/{token}"
    post.senden(
        email,
        "Ihr Anmeldelink für websecureaudit",
        f"Hier ist Ihr Anmeldelink:\n\n{ziel}\n\n"
        f"Er gilt {LINK_GUELTIG_MINUTEN} Minuten und genau einmal.\n\n"
        f"Falls Sie sich nicht anmelden wollten, können Sie diese Nachricht "
        f"ignorieren – ohne den Link passiert nichts.",
        html=f"""<html><body style="font-family:Arial,sans-serif;color:#0b0b0b;
        line-height:1.6;padding:24px;">
        <p>Hier ist Ihr Anmeldelink für <strong>websecureaudit</strong>:</p>
        <p><a href="{ziel}" style="display:inline-block;background:#0369a1;
        color:#fff;text-decoration:none;padding:12px 20px;border-radius:10px;
        font-weight:bold;">Anmelden</a></p>
        <p style="color:#41464d;font-size:14px;">Der Link gilt
        {LINK_GUELTIG_MINUTEN} Minuten und genau einmal. Falls Sie sich nicht
        anmelden wollten, können Sie diese Nachricht ignorieren – ohne den
        Link passiert nichts.</p>
        <p style="color:#6b7280;font-size:13px;word-break:break-all;">{ziel}</p>
        </body></html>""")


def anmelden(token: str) -> str:
    """Löst den Einmal-Link ein und gibt das Sitzungstoken zurück."""
    if not token or len(token) > 128:
        raise AnmeldeFehler("Dieser Link ist ungültig.")

    sitzungstoken = secrets.token_urlsafe(32)
    with datenbank.sitzung() as sitzung:
        link = (sitzung.query(datenbank.Anmeldelink)
                .filter(datenbank.Anmeldelink.token_hash == _hash(token)).first())
        if link is None or link.verbraucht_am is not None:
            raise AnmeldeFehler("Dieser Link wurde bereits benutzt oder ist "
                                "ungültig. Bitte fordern Sie einen neuen an.")
        if link.gueltig_bis < _jetzt():
            raise AnmeldeFehler("Dieser Link ist abgelaufen. Bitte fordern Sie "
                                "einen neuen an.")

        link.verbraucht_am = _jetzt()
        konto = sitzung.get(datenbank.Konto, link.konto_id)
        if konto is None or konto.gesperrt:
            raise AnmeldeFehler("Dieses Konto steht nicht zur Verfügung.")
        konto.letzte_anmeldung = _jetzt()
        sitzung.add(datenbank.Sitzung(
            konto_id=konto.id, token_hash=_hash(sitzungstoken),
            gueltig_bis=_jetzt() + timedelta(days=SITZUNG_GUELTIG_TAGE)))
        sitzung.commit()
    return sitzungstoken


def konto_zur_sitzung(token: str | None):
    """Gibt das Konto zum Sitzungstoken zurück – oder None."""
    if not token:
        return None
    with datenbank.sitzung() as sitzung:
        eintrag = (sitzung.query(datenbank.Sitzung)
                   .filter(datenbank.Sitzung.token_hash == _hash(token)).first())
        if eintrag is None or eintrag.gueltig_bis < _jetzt():
            return None
        eintrag.letzter_zugriff = _jetzt()
        konto = sitzung.get(datenbank.Konto, eintrag.konto_id)
        sitzung.commit()
        return None if (konto is None or konto.gesperrt) else konto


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
    """Alle Daten zu einem Konto – Art. 20 DSGVO."""
    with datenbank.sitzung() as sitzung:
        konto = sitzung.get(datenbank.Konto, konto_id)
        if konto is None:
            raise AnmeldeFehler("Konto nicht gefunden.")
        domains = (sitzung.query(datenbank.Domain)
                   .filter(datenbank.Domain.konto_id == konto_id).all())
        laeufe = (sitzung.query(datenbank.Lauf)
                  .filter(datenbank.Lauf.konto_id == konto_id).all())
        return {
            "konto": {"email": konto.email,
                      "angelegt_am": konto.angelegt_am.isoformat(timespec="seconds"),
                      "letzte_anmeldung": (konto.letzte_anmeldung.isoformat(
                          timespec="seconds") if konto.letzte_anmeldung else None)},
            "domains": [{"name": d.name, "nachweis": d.nachweis_verfahren,
                         "bestaetigt_am": (d.nachweis_bestaetigt_am.isoformat(
                             timespec="seconds") if d.nachweis_bestaetigt_am else None)}
                        for d in domains],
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
