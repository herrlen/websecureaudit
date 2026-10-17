"""Prüfaufträge annehmen und abarbeiten (AP 6 im Projektplan).

Bisher lag die Warteschlange im Arbeitsspeicher der Anwendung. Auf diesem
Hosting startet nichts von selbst neu – ein Neustart hat also alles verworfen,
was gerade wartete. Jetzt steht jeder Auftrag in der Datenbank und wird von
einem Lauf dieses Moduls abgeholt, der per Cronjob gestartet wird.

Ein Auftrag wird mit einer Kennung *beansprucht*, bevor er läuft. Zwei
gleichzeitige Cron-Läufe – der eine hängt, der nächste startet – dürfen
denselben Auftrag nicht zweimal ausführen.

Aufruf als Programm:

    python auftraege.py            # wartende Auftraege abarbeiten
    python auftraege.py planen     # faellige Wiederholungen einreihen
    python auftraege.py bereinigen # abgelaufene Laeufe loeschen
"""
from __future__ import annotations

import json
import logging
import os
import secrets
import socket
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import umgebung

umgebung.laden()

import datenbank  # noqa: E402
import nachweis  # noqa: E402
import speicher  # noqa: E402

_LOG = logging.getLogger("auftraege")

# Wie lange ein beanspruchter Auftrag als "laeuft" gelten darf, bevor ihn ein
# anderer Lauf wieder aufnimmt. Ein Scan dauert unter einer Minute; 20 Minuten
# sind grosszuegig und fangen einen abgestuerzten Prozess trotzdem auf.
FRIST_MINUTEN = 20
MAX_VERSUCHE = 3
# Entscheidung vom 2026-08-22: **eine** kostenlose Pruefung je 24 Stunden.
# Gezaehlt wird je Konto; ohne Konto - also ueber das oeffentliche Formular -
# je Domain. Wer mehr braucht, kauft fuenf weitere fuer 4,90 EUR; das
# Guthaben haengt ebenfalls an der Domain.
MAX_LAEUFE_PRO_TAG = int(os.getenv("AUDIT_FREI_PRO_TAG", "1"))
PRUEFUNGEN_JE_KAUF = 5

# Adressen ohne Tagesgrenze. Gedacht fuer die eigene Seite: Der Betreiber
# muss sie beliebig oft pruefen koennen, ohne sich selbst auszusperren.
#
# Die Ausnahme gilt **nur** fuer die Haeufigkeit. Die Regel "die Adresse
# muss zur gepruefen Domain gehoeren" bleibt bestehen - info@ihre-domain.de
# kann also ihre-domain.de beliebig oft pruefen und sonst nichts. Wer die
# Regel auch noch aushebelte, koennte Berichte ueber fremde Seiten an sich
# schicken lassen, und dafuer gibt es hier keinen Anlass.
#
# Als Umgebungsvariable und nicht fest im Code: So laesst sich die Adresse
# aendern, ohne den Quelltext anzufassen.
def _unbegrenzte_adressen() -> set[str]:
    roh = os.getenv("UNBEGRENZTE_MAILS", "info@websecureaudit.de")
    return {a.strip().lower() for a in roh.split(",") if a.strip()}


def ohne_grenze(empfaenger: str) -> bool:
    return (empfaenger or "").strip().lower() in _unbegrenzte_adressen()


# Domains ohne Tagesgrenze. Die eigene Seite soll sich beliebig oft pruefen
# lassen, und das ist eine Aussage ueber die **Domain**, nicht ueber eine
# Adresse: Ueber das Formular kommt die Anfrage von info@..., aus dem Portal
# unter der Konto-Adresse. Eine Ausnahme an der Adresse festzumachen deckt
# deshalb immer nur einen der beiden Wege ab - genau daran ist es am
# 2026-08-22 aufgefallen.
def _unbegrenzte_domains() -> set[str]:
    roh = os.getenv("UNBEGRENZTE_DOMAINS", "websecureaudit.de")
    return {d.strip().lower().removeprefix("www.") for d in roh.split(",")
            if d.strip()}


def domain_ohne_grenze(domain: str) -> bool:
    name = (domain or "").strip().lower().rstrip(".").removeprefix("www.")
    return bool(name) and name in _unbegrenzte_domains()
INTERVALLE = {"aus": None, "woechentlich": 7, "monatlich": 30}


def _jetzt() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _kennung() -> str:
    return f"{socket.gethostname()}-{os.getpid()}-{secrets.token_hex(4)}"


# --------------------------------------------------------------------------
# Annehmen
# --------------------------------------------------------------------------

class KontingentErschoepft(ValueError):
    """Die Grenze für heute ist erreicht – die Meldung geht auf die Seite."""


def _laeufe_heute(sitzung, konto_id: int | None, domain: str) -> int:
    """Zählt, was heute schon angestoßen wurde – erledigte wie wartende.

    Beides zählt: Sonst könnte man zehn Aufträge einreihen, bevor der erste
    fertig ist, und die Grenze wäre wirkungslos.
    """
    seit = _jetzt() - timedelta(hours=24)
    if konto_id is not None:
        laeufe = (sitzung.query(datenbank.Lauf)
                  .filter(datenbank.Lauf.konto_id == konto_id,
                          datenbank.Lauf.zeitpunkt >= seit).count())
        offen = (sitzung.query(datenbank.Auftrag)
                 .filter(datenbank.Auftrag.konto_id == konto_id,
                         datenbank.Auftrag.status.in_(("wartend", "laeuft")),
                         datenbank.Auftrag.angelegt_am >= seit).count())
    else:
        laeufe = (sitzung.query(datenbank.Lauf)
                  .filter(datenbank.Lauf.domain_name == domain,
                          datenbank.Lauf.zeitpunkt >= seit).count())
        offen = (sitzung.query(datenbank.Auftrag)
                 .filter(datenbank.Auftrag.domain_name == domain,
                         datenbank.Auftrag.status.in_(("wartend", "laeuft")),
                         datenbank.Auftrag.angelegt_am >= seit).count())
    return laeufe + offen


# --------------------------------------------------------------------------
# Guthaben
# --------------------------------------------------------------------------

def guthaben_stand(domain: str) -> int:
    """Wie viele bezahlte Prüfungen für diese Domain noch offen sind."""
    if not datenbank.ist_konfiguriert():
        return 0
    with datenbank.sitzung() as sitzung:
        eintrag = (sitzung.query(datenbank.Guthaben)
                   .filter(datenbank.Guthaben.domain_name == domain).first())
        return eintrag.verbleibend if eintrag else 0


def guthaben_aufladen(domain: str, anzahl: int = PRUEFUNGEN_JE_KAUF) -> int:
    """Schreibt bezahlte Prüfungen gut und gibt den neuen Stand zurück."""
    with datenbank.sitzung() as sitzung:
        eintrag = (sitzung.query(datenbank.Guthaben)
                   .filter(datenbank.Guthaben.domain_name == domain)
                   .with_for_update().first())
        if eintrag is None:
            eintrag = datenbank.Guthaben(domain_name=domain, verbleibend=0,
                                         gekauft_gesamt=0)
            sitzung.add(eintrag)
        eintrag.verbleibend += anzahl
        eintrag.gekauft_gesamt += anzahl
        eintrag.geaendert_am = _jetzt()
        sitzung.commit()
        return eintrag.verbleibend


def _guthaben_verbrauchen(sitzung, domain: str) -> bool:
    """Nimmt eine bezahlte Prüfung ab. False, wenn keine mehr da ist.

    `with_for_update`: Zwei gleichzeitige Absendungen duerfen nicht beide
    dieselbe letzte Pruefung verbrauchen.
    """
    eintrag = (sitzung.query(datenbank.Guthaben)
               .filter(datenbank.Guthaben.domain_name == domain)
               .with_for_update().first())
    if eintrag is None or eintrag.verbleibend <= 0:
        return False
    eintrag.verbleibend -= 1
    eintrag.geaendert_am = _jetzt()
    return True


def guthaben_zurueckgeben(domain: str) -> None:
    """Gibt eine verbrauchte Prüfung zurück, wenn der Lauf gescheitert ist.

    Wer bezahlt hat, soll nicht dafuer zahlen, dass unsere Seite einen
    Fehler hatte. Die kostenlose Pruefung wird nicht erstattet – sie kostet
    nichts, und der naechste Tag kommt bestimmt.
    """
    if not datenbank.ist_konfiguriert():
        return
    with datenbank.sitzung() as sitzung:
        eintrag = (sitzung.query(datenbank.Guthaben)
                   .filter(datenbank.Guthaben.domain_name == domain)
                   .with_for_update().first())
        if eintrag is None:
            return
        eintrag.verbleibend += 1
        eintrag.geaendert_am = _jetzt()
        sitzung.commit()


def _sperren(sitzung, domain: str, konto_id: int | None) -> None:
    """Serialisiert die Kontingentprüfung je Konto bzw. je Domain.

    Ohne Sperre zählten zwei gleichzeitige Absendungen beide „0 heute“ und
    kämen beide durch (Sicherheitsprüfung 17.10.2026). Gesperrt wird die
    Kontozeile – ohne Konto die Guthabenzeile der Domain, die dafür bei
    Bedarf mit Stand 0 angelegt wird (domain_name ist eindeutig).
    """
    from sqlalchemy.exc import IntegrityError

    if konto_id is not None:
        (sitzung.query(datenbank.Konto)
         .filter(datenbank.Konto.id == konto_id).with_for_update().first())
        return
    zeile = (sitzung.query(datenbank.Guthaben)
             .filter(datenbank.Guthaben.domain_name == domain)
             .with_for_update().first())
    if zeile is not None:
        return
    try:
        with sitzung.begin_nested():
            sitzung.add(datenbank.Guthaben(domain_name=domain, verbleibend=0,
                                           gekauft_gesamt=0))
    except IntegrityError:
        pass                     # gleichzeitig angelegt – dann jetzt sperren
    (sitzung.query(datenbank.Guthaben)
     .filter(datenbank.Guthaben.domain_name == domain)
     .with_for_update().first())


def einreihen(domain: str, empfaenger: str, art: str = "formular",
              konto_id: int | None = None,
              optionen: dict | None = None) -> int | None:
    """Nimmt einen Auftrag an. Gibt die ID zurück – oder None ohne Datenbank."""
    if not datenbank.ist_konfiguriert():
        return None
    with datenbank.sitzung() as sitzung:
        _sperren(sitzung, domain, konto_id)
        # Doppelte Auftraege derselben Domain haben keinen Wert: Der wartende
        # Auftrag liefert dasselbe Ergebnis. Aber nur fuer denselben
        # Auftraggeber - der Lauf gehoert dem Konto des Auftrags, und ein
        # zweites Konto mit derselben Domain bekaeme sonst nie einen Bericht.
        offen = (sitzung.query(datenbank.Auftrag)
                 .filter(datenbank.Auftrag.domain_name == domain,
                         (datenbank.Auftrag.konto_id.is_(None)
                          if konto_id is None
                          else datenbank.Auftrag.konto_id == konto_id),
                         datenbank.Auftrag.status.in_(("wartend", "laeuft")))
                 .first())
        if offen is not None:
            return offen.id
        # Reihenfolge: erst die freie Pruefung, dann bezahltes Guthaben.
        # Andersherum wuerde bezahltes Guthaben verbraucht, obwohl die freie
        # noch offen war - und das faellt niemandem auf, ausser dem Kunden.
        bezahlt = False
        if not (ohne_grenze(empfaenger) or domain_ohne_grenze(domain)):
            if _laeufe_heute(sitzung, konto_id, domain) >= MAX_LAEUFE_PRO_TAG:
                if not _guthaben_verbrauchen(sitzung, domain):
                    raise KontingentErschoepft(
                        f"Für {domain} ist die kostenlose Prüfung der letzten "
                        f"24 Stunden aufgebraucht.")
                bezahlt = True
        auftrag = datenbank.Auftrag(domain_name=domain, empfaenger=empfaenger,
                                    art=art, konto_id=konto_id,
                                    optionen=json.dumps(optionen) if optionen else None)
        auftrag.bezahlt = bezahlt
        sitzung.add(auftrag)
        sitzung.commit()
        return auftrag.id


# --------------------------------------------------------------------------
# Formular der Startseite: erst bestätigen, dann prüfen (Double-Opt-in)
# --------------------------------------------------------------------------

BESTAETIGUNG_GUELTIG_STUNDEN = 24


def _grenze(name: str, standard: int) -> int:
    try:
        return max(0, int(os.getenv(name, str(standard))))
    except ValueError:
        return standard


class FormularGrenze(ValueError):
    """Zu viele Formularanfragen – je Empfänger oder insgesamt am Tag."""

    def __init__(self, text: str, schluessel: str = "", **werte):
        super().__init__(text)
        self.schluessel = schluessel
        self.werte = werte


class BestaetigungUngueltig(ValueError):
    """Link unbekannt, schon benutzt oder abgelaufen."""


def _token_hash(token: str) -> str:
    import hashlib
    return hashlib.sha256((token or "").encode("utf-8")).hexdigest()


def formular_vormerken(domain: str, empfaenger: str,
                       optionen: dict | None = None) -> str:
    """Legt einen unbestätigten Formularauftrag an. Gibt das Token zurück.

    Geprüft wird erst, wenn der Empfänger den Link in der Mail anklickt:
    Wer eine fremde Domain eintippt, bekommt nichts, solange niemand mit
    Zugriff auf deren Postfach zustimmt. Die Grenzen stehen in der
    Datenbank (nicht im Speicher eines Prozesses): höchstens
    FORMULAR_JE_EMPFAENGER Anfragen je Adresse und FORMULAR_PRO_TAG
    insgesamt in 24 Stunden.
    """
    seit = _jetzt() - timedelta(hours=24)
    token = secrets.token_urlsafe(32)
    with datenbank.sitzung() as sitzung:
        formular = (sitzung.query(datenbank.Auftrag)
                    .filter(datenbank.Auftrag.art == "formular",
                            datenbank.Auftrag.angelegt_am >= seit))
        if not (ohne_grenze(empfaenger) or domain_ohne_grenze(domain)):
            if formular.count() >= _grenze("FORMULAR_PRO_TAG", 200):
                _LOG.warning("Tagesgrenze des Formulars erreicht")
                raise FormularGrenze(
                    "Heute sind keine weiteren Prüfungen über das Formular "
                    "möglich. Bitte versuch es morgen erneut.",
                    "fehler.tagesgrenze")
            je_adresse = (formular.filter(
                datenbank.Auftrag.empfaenger == empfaenger.strip().lower())
                .count())
            if je_adresse >= _grenze("FORMULAR_JE_EMPFAENGER", 5):
                raise FormularGrenze(
                    "An diese Adresse sind heute schon genug Anfragen "
                    "gegangen. Bitte sieh im Postfach nach.",
                    "fehler.zu_viele_adresse")
        sitzung.add(datenbank.Auftrag(
            domain_name=domain, empfaenger=empfaenger.strip().lower(),
            art="formular", status="unbestaetigt",
            bestaetigung_hash=_token_hash(token),
            optionen=json.dumps(optionen) if optionen else None))
        sitzung.commit()
    return token


def formular_vorschau(token: str) -> dict | None:
    """Domain und Empfänger zum Token – für die Bestätigungsseite."""
    if not token or len(token) > 128:
        return None
    grenze = _jetzt() - timedelta(hours=BESTAETIGUNG_GUELTIG_STUNDEN)
    with datenbank.sitzung() as sitzung:
        auftrag = (sitzung.query(datenbank.Auftrag)
                   .filter(datenbank.Auftrag.bestaetigung_hash == _token_hash(token),
                           datenbank.Auftrag.status == "unbestaetigt",
                           datenbank.Auftrag.angelegt_am >= grenze).first())
        if auftrag is None:
            return None
        return {"domain": auftrag.domain_name, "empfaenger": auftrag.empfaenger}


def formular_bestaetigen(token: str) -> dict:
    """Gibt den Auftrag zum Prüfen frei – mit derselben Kontingentprüfung
    wie `einreihen`. Wirft BestaetigungUngueltig oder KontingentErschoepft.
    """
    if not token or len(token) > 128:
        raise BestaetigungUngueltig("Link ungültig")
    grenze = _jetzt() - timedelta(hours=BESTAETIGUNG_GUELTIG_STUNDEN)
    with datenbank.sitzung() as sitzung:
        auftrag = (sitzung.query(datenbank.Auftrag)
                   .filter(datenbank.Auftrag.bestaetigung_hash == _token_hash(token),
                           datenbank.Auftrag.status == "unbestaetigt",
                           datenbank.Auftrag.angelegt_am >= grenze)
                   .with_for_update().first())
        if auftrag is None:
            raise BestaetigungUngueltig("Link ungültig, benutzt oder abgelaufen")
        domain, empfaenger = auftrag.domain_name, auftrag.empfaenger
        _sperren(sitzung, domain, None)
        ergebnis = {"domain": domain, "empfaenger": empfaenger}
        offen = (sitzung.query(datenbank.Auftrag)
                 .filter(datenbank.Auftrag.domain_name == domain,
                         datenbank.Auftrag.konto_id.is_(None),
                         datenbank.Auftrag.status.in_(("wartend", "laeuft")))
                 .first())
        if offen is not None:
            # Schon unterwegs – derselbe Bericht, kein zweiter Lauf.
            auftrag.status = "verworfen"
            auftrag.bestaetigung_hash = None
            sitzung.commit()
            return ergebnis
        bezahlt = False
        if not (ohne_grenze(empfaenger) or domain_ohne_grenze(domain)):
            if _laeufe_heute(sitzung, None, domain) >= MAX_LAEUFE_PRO_TAG:
                if not _guthaben_verbrauchen(sitzung, domain):
                    sitzung.rollback()
                    raise KontingentErschoepft(
                        f"Für {domain} ist die kostenlose Prüfung der letzten "
                        f"24 Stunden aufgebraucht.")
                bezahlt = True
        auftrag.status = "wartend"
        auftrag.bestaetigung_hash = None
        auftrag.bezahlt = bezahlt
        auftrag.angelegt_am = _jetzt()
        sitzung.commit()
        return ergebnis


def unbestaetigte_entfernen() -> int:
    """Löscht Formularanfragen, die nie bestätigt wurden (nach 48 Stunden)."""
    if not datenbank.ist_konfiguriert():
        return 0
    grenze = _jetzt() - timedelta(hours=2 * BESTAETIGUNG_GUELTIG_STUNDEN)
    with datenbank.sitzung() as sitzung:
        anzahl = (sitzung.query(datenbank.Auftrag)
                  .filter(datenbank.Auftrag.status.in_(("unbestaetigt", "verworfen")),
                          datenbank.Auftrag.angelegt_am < grenze)
                  .delete(synchronize_session=False))
        sitzung.commit()
        return anzahl


def offene(konto_id: int) -> list[dict]:
    with datenbank.sitzung() as sitzung:
        zeilen = (sitzung.query(datenbank.Auftrag)
                  .filter(datenbank.Auftrag.konto_id == konto_id,
                          datenbank.Auftrag.status.in_(("wartend", "laeuft")))
                  .all())
        return [{"domain": z.domain_name, "status": z.status,
                 "angelegt_am": z.angelegt_am} for z in zeilen]


# --------------------------------------------------------------------------
# Abarbeiten
# --------------------------------------------------------------------------

def _beanspruchen(kennung: str) -> dict | None:
    """Holt genau einen Auftrag und markiert ihn als laufend.

    Das UPDATE mit Bedingung ist der Zugriffsschutz: Nur ein Lauf kann eine
    Zeile von 'wartend' auf 'laeuft' setzen, alle anderen sehen null
    geaenderte Zeilen und gehen leer aus.
    """
    grenze = _jetzt() - timedelta(minutes=FRIST_MINUTEN)
    with datenbank.sitzung() as sitzung:
        kandidat = (sitzung.query(datenbank.Auftrag)
                    .filter(datenbank.Auftrag.versuche < MAX_VERSUCHE)
                    .filter((datenbank.Auftrag.status == "wartend")
                            | ((datenbank.Auftrag.status == "laeuft")
                               & (datenbank.Auftrag.gestartet_am < grenze)))
                    .order_by(datenbank.Auftrag.angelegt_am)
                    .first())
        if kandidat is None:
            return None
        geaendert = (sitzung.query(datenbank.Auftrag)
                     .filter(datenbank.Auftrag.id == kandidat.id,
                             datenbank.Auftrag.bearbeiter.is_(kandidat.bearbeiter))
                     .update({datenbank.Auftrag.status: "laeuft",
                              datenbank.Auftrag.bearbeiter: kennung,
                              datenbank.Auftrag.gestartet_am: _jetzt(),
                              datenbank.Auftrag.versuche:
                                  datenbank.Auftrag.versuche + 1},
                             synchronize_session=False))
        sitzung.commit()
        if not geaendert:
            return None
        return {"id": kandidat.id, "domain": kandidat.domain_name,
                "empfaenger": kandidat.empfaenger, "art": kandidat.art,
                "konto_id": kandidat.konto_id,
                "optionen": json.loads(kandidat.optionen) if kandidat.optionen else None}


def _abschliessen(auftrag_id: int, fehler: str = "") -> None:
    erstatten = None
    with datenbank.sitzung() as sitzung:
        auftrag = sitzung.get(datenbank.Auftrag, auftrag_id)
        if auftrag is None:
            return
        auftrag.status = "fehlgeschlagen" if fehler else "fertig"
        auftrag.fehler = fehler[:2000] or None
        auftrag.beendet_am = _jetzt()
        # Ein Fehlschlag ist hier endgueltig: `_beanspruchen` nimmt nur
        # 'wartend' und haengengebliebene 'laeuft' wieder auf, nie
        # 'fehlgeschlagen'. Also sofort erstatten.
        #
        # `bezahlt` wird dabei zurueckgesetzt. Das macht die Erstattung
        # idempotent – ein zweiter Aufruf findet nichts mehr vor und
        # schreibt nicht noch einmal gut.
        if fehler and auftrag.bezahlt:
            erstatten = auftrag.domain_name
            auftrag.bezahlt = False
        sitzung.commit()
    if erstatten:
        # Ausserhalb der Sitzung: guthaben_zurueckgeben oeffnet eine eigene
        # und wuerde sonst auf die noch gehaltene Sperre warten.
        guthaben_zurueckgeben(erstatten)
        _LOG.info("Bezahlte Pruefung fuer %s zurueckgegeben", erstatten)


def _zurueckhalten(auftrag_id: int) -> None:
    """Haelt einen fertigen Bericht an, ohne zu erstatten.

    'zurueckgehalten' nimmt `_beanspruchen` nicht wieder auf. Der Lauf ist
    abgelegt; der Betreiber reiht die Pruefung nach der Reparatur neu ein.
    """
    with datenbank.sitzung() as sitzung:
        auftrag = sitzung.get(datenbank.Auftrag, auftrag_id)
        if auftrag is None:
            return
        auftrag.status = "zurueckgehalten"
        auftrag.fehler = "Ladezeitmessung: Konfigurationsfehler (Admin-Alarm)"
        auftrag.beendet_am = _jetzt()
        sitzung.commit()


def _hat_sich_geaendert(domain: str, punkte: int | None) -> bool:
    """Vergleicht mit dem vorletzten Lauf – für geplante Prüfungen.

    Ohne Vergleich schickt eine wöchentliche Prüfung jede Woche dieselbe
    Mail, und nach dem dritten Mal liest sie niemand mehr.
    """
    with datenbank.sitzung() as sitzung:
        letzte = (sitzung.query(datenbank.Lauf)
                  .filter(datenbank.Lauf.domain_name == domain)
                  .order_by(datenbank.Lauf.zeitpunkt.desc()).limit(2).all())
    if len(letzte) < 2:
        return True
    vorher, jetzt = letzte[1], letzte[0]
    return (vorher.punkte != jetzt.punkte or vorher.blocker != jetzt.blocker
            or vorher.hoch != jetzt.hoch or vorher.mittel != jetzt.mittel
            or vorher.niedrig != jetzt.niedrig)


def abarbeiten(hoechstens: int = 3) -> int:
    """Arbeitet wartende Auftraege ab. Gibt die Zahl der erledigten zurück."""
    if not datenbank.ist_konfiguriert():
        return 0
    # Erst hier importieren: Der Import zieht webaudit samt Abhaengigkeiten,
    # und das soll nicht bei jedem Aufruf von einreihen() passieren.
    import app

    kennung = _kennung()
    erledigt = 0
    geprueft = False
    for _ in range(hoechstens):
        auftrag = _beanspruchen(kennung)
        if auftrag is None:
            break
        if not geprueft:
            # Vor dem Stapel, aber nur wenn es etwas zu tun gibt: Der Cron
            # laeuft jede Minute, die Pruefung haelt eine Stunde vor.
            geprueft = True
            try:
                app._psi_gesundheit()
            except Exception:  # noqa: BLE001 - die Pruefung darf nichts aufhalten
                _LOG.exception("PSI-Gesundheitspruefung fehlgeschlagen")
        _LOG.info("Auftrag %s: %s wird geprueft", auftrag["id"], auftrag["domain"])
        try:
            # Optionen nur, wenn welche gewählt wurden: Ältere Aufträge und
            # wiederkehrende Prüfungen laufen mit dem Standard.
            extra = {"optionen": auftrag["optionen"]} if auftrag["optionen"] else {}
            # Das startende Konto reist mit: Der Lauf gehoert ihm, nicht dem
            # Konto, das die Domain zuerst nachgewiesen hat.
            if auftrag["konto_id"] is not None:
                extra["konto_id"] = auftrag["konto_id"]
            pdf, summary, mail = app._run_audit(auftrag["domain"],
                                                auftrag["empfaenger"], **extra)
            if app._alarme_behandeln(auftrag["domain"], auftrag["empfaenger"],
                                     mail):
                _LOG.warning("Auftrag %s: Bericht zurueckgehalten", auftrag["id"])
                _zurueckhalten(auftrag["id"])
                erledigt += 1
                continue
            versenden = True
            if auftrag["art"] == "plan":
                versenden = _hat_sich_geaendert(auftrag["domain"],
                                                summary.get("overall"))
            if versenden and auftrag["empfaenger"]:
                extra = {"wiederkehrend": True} if auftrag["art"] == "plan" else {}
                app._send_report_mail(auftrag["empfaenger"], auftrag["domain"],
                                      pdf, summary, mail, **extra)
            else:
                _LOG.info("Auftrag %s: unveraendert, keine Mail", auftrag["id"])
            _abschliessen(auftrag["id"])
            erledigt += 1
        except Exception as fehler:  # noqa: BLE001 - ein Auftrag darf nicht alle stoppen
            _LOG.exception("Auftrag %s fehlgeschlagen", auftrag["id"])
            _abschliessen(auftrag["id"], f"{fehler.__class__.__name__}: {fehler}")
    return erledigt


# --------------------------------------------------------------------------
# Wiederkehrende Prüfungen
# --------------------------------------------------------------------------

def planen() -> int:
    """Reiht fällige Wiederholungen ein. Gibt die Zahl der Aufträge zurück."""
    if not datenbank.ist_konfiguriert():
        return 0
    eingereiht = 0
    with datenbank.sitzung() as sitzung:
        faellig = (sitzung.query(datenbank.Domain)
                   .filter(datenbank.Domain.intervall != "aus",
                           datenbank.Domain.nachweis_bestaetigt_am.isnot(None),
                           (datenbank.Domain.naechste_pruefung.is_(None))
                           | (datenbank.Domain.naechste_pruefung <= _jetzt()))
                   .all())
        for domain in faellig:
            konto = sitzung.get(datenbank.Konto, domain.konto_id)
            if konto is None or konto.gesperrt:
                continue
            # Nachweis nicht für immer glauben: Ist er älter als
            # NACHWEIS_GUELTIG_TAGE, wird er neu belegt. Schlägt das fehl,
            # verliert die Domain den Nachweis, die Wiederholung pausiert.
            if not nachweis.erneuern_wenn_alt(domain):
                sitzung.commit()
                continue
            tage = INTERVALLE.get(domain.intervall)
            if tage is None:
                continue
            einreihen(domain.name, konto.email, art="plan", konto_id=konto.id)
            domain.naechste_pruefung = _jetzt() + timedelta(days=tage)
            eingereiht += 1
        sitzung.commit()
    return eingereiht


def _main(argv: list[str]) -> int:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    befehl = argv[1] if len(argv) > 1 else "abarbeiten"
    if befehl == "planen":
        print(f"{planen()} Wiederholung(en) eingereiht")
    elif befehl == "testmail":
        # Zustellbarkeit prüfen (z. B. mit mail-tester.com): derselbe Weg wie
        # ein echter Bericht – Text, HTML, PDF-Anhang, gleiche Kopfzeilen.
        if len(argv) < 3:
            print("Aufruf: python auftraege.py testmail <adresse>")
            return 2
        import app
        pdf = (Path(__file__).resolve().parent / "beispielreport.pdf").read_bytes()
        app._send_report_mail(argv[2], "beispiel.de", pdf,
                              {"overall": 72, "counts": {"blocker": 0, "high": 2}},
                              {"text": "Testmail: So sieht der Versand eines "
                                       "Prüfberichts aus. Der Bericht hängt als "
                                       "PDF an.",
                               "html": "<p>Testmail: So sieht der Versand eines "
                                       "Prüfberichts aus. Der Bericht hängt als "
                                       "PDF an.</p>",
                               "verdict": "REVIEW_REQUIRED"})
        print(f"Testmail an {argv[2]} verschickt")
    elif befehl == "bereinigen":
        geloescht = speicher.bereinigen()
        print(f"{len(geloescht)} abgelaufene Lauf/Laeufe geloescht")
        print(f"{unbestaetigte_entfernen()} nie bestaetigte Formularanfrage(n) geloescht")
    else:
        print(f"{abarbeiten()} Auftrag/Auftraege abgearbeitet")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv))
