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

import logging
import os
import secrets
import socket
import sys
from datetime import datetime, timedelta, timezone

import umgebung

umgebung.laden()

import datenbank  # noqa: E402
import speicher  # noqa: E402

_LOG = logging.getLogger("auftraege")

# Wie lange ein beanspruchter Auftrag als "laeuft" gelten darf, bevor ihn ein
# anderer Lauf wieder aufnimmt. Ein Scan dauert unter einer Minute; 20 Minuten
# sind grosszuegig und fangen einen abgestuerzten Prozess trotzdem auf.
FRIST_MINUTEN = 20
MAX_VERSUCHE = 3
# Entscheidung vom 2026-08-18: hoechstens drei Laeufe pro Tag. Gezaehlt wird
# je Konto; ohne Konto - also ueber das oeffentliche Formular - je Domain.
MAX_LAEUFE_PRO_TAG = 3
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


def einreihen(domain: str, empfaenger: str, art: str = "formular",
              konto_id: int | None = None) -> int | None:
    """Nimmt einen Auftrag an. Gibt die ID zurück – oder None ohne Datenbank."""
    if not datenbank.ist_konfiguriert():
        return None
    with datenbank.sitzung() as sitzung:
        # Doppelte Auftraege derselben Domain haben keinen Wert: Der wartende
        # Auftrag liefert dasselbe Ergebnis.
        offen = (sitzung.query(datenbank.Auftrag)
                 .filter(datenbank.Auftrag.domain_name == domain,
                         datenbank.Auftrag.status.in_(("wartend", "laeuft")))
                 .first())
        if offen is not None:
            return offen.id
        if _laeufe_heute(sitzung, konto_id, domain) >= MAX_LAEUFE_PRO_TAG:
            raise KontingentErschoepft(
                f"Mehr als {MAX_LAEUFE_PRO_TAG} Prüfungen in 24 Stunden sind "
                f"nicht vorgesehen. Bitte versuchen Sie es morgen erneut.")
        auftrag = datenbank.Auftrag(domain_name=domain, empfaenger=empfaenger,
                                    art=art, konto_id=konto_id)
        sitzung.add(auftrag)
        sitzung.commit()
        return auftrag.id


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
                "konto_id": kandidat.konto_id}


def _abschliessen(auftrag_id: int, fehler: str = "") -> None:
    with datenbank.sitzung() as sitzung:
        auftrag = sitzung.get(datenbank.Auftrag, auftrag_id)
        if auftrag is None:
            return
        auftrag.status = "fehlgeschlagen" if fehler else "fertig"
        auftrag.fehler = fehler[:2000] or None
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
    for _ in range(hoechstens):
        auftrag = _beanspruchen(kennung)
        if auftrag is None:
            break
        _LOG.info("Auftrag %s: %s wird geprueft", auftrag["id"], auftrag["domain"])
        try:
            pdf, summary, mail = app._run_audit(auftrag["domain"],
                                                auftrag["empfaenger"])
            versenden = True
            if auftrag["art"] == "plan":
                versenden = _hat_sich_geaendert(auftrag["domain"],
                                                summary.get("overall"))
            if versenden and auftrag["empfaenger"]:
                app._send_report_mail(auftrag["empfaenger"], auftrag["domain"],
                                      pdf, summary, mail)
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
    elif befehl == "bereinigen":
        geloescht = speicher.bereinigen()
        print(f"{len(geloescht)} abgelaufene Lauf/Laeufe geloescht")
    else:
        print(f"{abarbeiten()} Auftrag/Auftraege abgearbeitet")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv))
