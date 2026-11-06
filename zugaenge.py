"""Hinterlegte Backend-Zugänge verwalten.

Die CMS-Prüfung sieht, was von außen prinzipiell unsichtbar ist: genaue
Plugin-Versionen, ausstehende Updates, Benutzerrollen, installierte Apps.
Dafür braucht sie einen Zugang – und der ist das Heikelste, was wir
speichern.

Drei Regeln, die das eingrenzen:

1. **Nur für nachgewiesene Domains des eigenen Kontos.** Ohne DNS- oder
   Dateinachweis kein Zugang, und nur für Läufe des Kontos, das ihn
   hinterlegt hat; ein alter Nachweis wird vor dem Einsatz neu belegt. Sonst wäre das Formular ein Weg, fremde Zugangsdaten unter der
   eigenen Kennung zu parken.
2. **Nur verschlüsselt.** In der Tabelle steht Chiffretext, der Schlüssel
   liegt in der Umgebung. Siehe `geheimnis.py`.
3. **Das Geheimnis kommt nie zurück.** Wer es vergisst, trägt ein neues
   ein. Ein Formular, das ein gespeichertes Passwort wieder ausgibt, ist
   ein Auslesekanal für jeden, der eine Sitzung übernimmt.

Empfohlen wird durchweg das **Anwendungspasswort** von WordPress: Es lässt
sich einzeln widerrufen, öffnet nur die REST-Schnittstelle und nicht das
wp-admin, und es funktioniert neben Zwei-Faktor-Anmeldung. Das echte
Admin-Passwort bleibt möglich, weil ältere Installationen nichts anderes
können – aber es ist der schlechtere Weg, und das steht auch so auf der
Seite.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

import datenbank
import geheimnis
import meldungen

_LOG = logging.getLogger("portal.zugaenge")


class ZugangFehler(meldungen.MitSchluessel):
    """Vom Nutzer behebbar – die Meldung geht direkt auf die Seite.

    Traegt neben dem deutschen Text einen Schluessel, damit die Route sie
    in der Sprache der Seite ausgeben kann.
    """


# art -> (Anzeige, Bezeichnung des Benutzerfelds, Bezeichnung des Geheimnisses)
ARTEN = {
    "wordpress_app": ("WordPress – Anwendungspasswort",
                      "Benutzername", "Anwendungspasswort"),
    "wordpress_passwort": ("WordPress – Admin-Passwort",
                           "Benutzername", "Passwort"),
    "shopify": ("Shopify – Admin-API-Token",
                "Shop-Domain (beispiel.myshopify.com)", "Admin-API-Token"),
}

# WordPress zeigt Anwendungspasswoerter als sechs Vierergruppen. Die
# Leerzeichen sind Anzeige, nicht Inhalt – sie werden entfernt.
APP_PASSWORT = re.compile(r"^[A-Za-z0-9]{24}$")
SHOP_DOMAIN = re.compile(r"^[a-z0-9][a-z0-9-]*\.myshopify\.com$")


def kontext(domain_id: int) -> str:
    """Associated Data: Ein Chiffretext gilt nur für die Zeile seiner Domain."""
    return f"zugang.geheim_chiffre:domain={int(domain_id)}"


def _jetzt() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def verfuegbar() -> bool:
    """Ohne Schlüssel keine Zugangsverwaltung – die Seite sagt dann warum."""
    return geheimnis.konfiguriert()


def _domain_pruefen(sitzung, konto_id: int, domain_id: int):
    domain = sitzung.get(datenbank.Domain, domain_id)
    if domain is None or domain.konto_id != konto_id:
        raise ZugangFehler("Diese Domain gehört nicht zu deinem Konto.", "m.domain_fremd")
    if domain.nachweis_bestaetigt_am is None:
        raise ZugangFehler(
            "Für diese Domain ist der Nachweis noch nicht bestätigt. Ein "
            "Backend-Zugang lässt sich erst danach hinterlegen.", "m.zugang_ohne_nachweis")
    return domain


def _eingaben_pruefen(art: str, benutzer: str, geheim: str) -> tuple[str, str]:
    if art not in ARTEN:
        raise ZugangFehler("Unbekannte Zugangsart.", "m.art_unbekannt")
    benutzer = (benutzer or "").strip()
    geheim = (geheim or "").strip()
    if not benutzer:
        raise ZugangFehler(f"Bitte {ARTEN[art][1]} angeben.", "m.feld_fehlt",
                           feld=ARTEN[art][1])
    if not geheim:
        raise ZugangFehler(f"Bitte {ARTEN[art][2]} angeben.", "m.feld_fehlt",
                           feld=ARTEN[art][2])
    if len(benutzer) > 255:
        raise ZugangFehler("Die Angabe ist zu lang.", "m.angabe_lang")

    if art == "wordpress_app":
        ohne_leer = geheim.replace(" ", "").replace(" ", "")
        if not APP_PASSWORT.match(ohne_leer):
            raise ZugangFehler(
                "Ein Anwendungspasswort besteht aus 24 Zeichen, die WordPress "
                "in sechs Vierergruppen anzeigt. Bitte die Zeichenfolge so "
                "übernehmen, wie WordPress sie nach dem Anlegen zeigt.", "m.wp_app_form")
        geheim = ohne_leer

    if art == "shopify":
        benutzer = benutzer.lower().removeprefix("https://").rstrip("/")
        if not SHOP_DOMAIN.match(benutzer):
            raise ZugangFehler(
                "Erwartet wird die Shop-Domain in der Form "
                "beispiel.myshopify.com – nicht die Wunschdomain des Shops.", "m.shop_domain")
        if not geheim.startswith("shpat_"):
            raise ZugangFehler(
                "Ein Admin-API-Token beginnt mit shpat_. Der API-Schlüssel und "
                "das Geheimnis der App sind etwas anderes – gebraucht wird das "
                "Token, das beim Installieren der eigenen App angezeigt wird.", "m.shop_token")

    if len(geheim) > 500:
        raise ZugangFehler("Das Geheimnis ist zu lang.", "m.geheim_lang")
    return benutzer, geheim


def speichern(konto_id: int, domain_id: int, art: str, benutzer: str,
              geheim: str) -> None:
    """Legt den Zugang an oder ersetzt den vorhandenen."""
    if not verfuegbar():
        raise ZugangFehler(
            "Die Zugangsverwaltung ist derzeit nicht verfügbar. Bitte wenden "
            "dich an den Kontakt auf der Website.", "m.zugang_aus")
    benutzer, geheim = _eingaben_pruefen(art, benutzer, geheim)
    chiffre = geheimnis.verschluesseln(geheim, kontext(domain_id))

    with datenbank.sitzung() as sitzung:
        _domain_pruefen(sitzung, konto_id, domain_id)
        eintrag = (sitzung.query(datenbank.Zugang)
                   .filter(datenbank.Zugang.domain_id == domain_id).first())
        if eintrag is None:
            eintrag = datenbank.Zugang(domain_id=domain_id)
            sitzung.add(eintrag)
        eintrag.art = art
        eintrag.benutzer = benutzer
        eintrag.geheim_chiffre = chiffre
        eintrag.geaendert_am = _jetzt()
        # Der alte Prüfstand gilt nicht mehr für neue Daten.
        eintrag.zuletzt_geprueft_am = None
        eintrag.letzter_status = None
        eintrag.letzte_meldung = None
        sitzung.commit()
    _LOG.info("Zugang gespeichert: Domain %s, Art %s", domain_id, art)


def holen(konto_id: int, domain_id: int) -> dict | None:
    """Was auf der Seite gezeigt werden darf – ohne das Geheimnis."""
    with datenbank.sitzung() as sitzung:
        domain = sitzung.get(datenbank.Domain, domain_id)
        if domain is None or domain.konto_id != konto_id:
            return None
        eintrag = (sitzung.query(datenbank.Zugang)
                   .filter(datenbank.Zugang.domain_id == domain_id).first())
        if eintrag is None:
            return None
        return {
            "art": eintrag.art,
            "art_anzeige": ARTEN.get(eintrag.art, (eintrag.art,))[0],
            "benutzer": eintrag.benutzer,
            "geaendert_am": eintrag.geaendert_am,
            "zuletzt_geprueft_am": eintrag.zuletzt_geprueft_am,
            "status": eintrag.letzter_status,
            "meldung": eintrag.letzte_meldung,
        }


def entfernen(konto_id: int, domain_id: int) -> None:
    with datenbank.sitzung() as sitzung:
        domain = sitzung.get(datenbank.Domain, domain_id)
        if domain is None or domain.konto_id != konto_id:
            raise ZugangFehler("Diese Domain gehört nicht zu deinem Konto.", "m.domain_fremd")
        (sitzung.query(datenbank.Zugang)
         .filter(datenbank.Zugang.domain_id == domain_id).delete())
        sitzung.commit()
    _LOG.info("Zugang entfernt: Domain %s", domain_id)


def fuer_scan(domain_name: str, konto_id: int | None) -> dict | None:
    """Entschlüsselt den Zugang für einen Lauf.

    Nur für einen Lauf des Kontos, dem der Zugang gehört: Die Domainzeile
    mit dem Zugang muss genau diesem Konto gehören und nachgewiesen sein.
    Läufe ohne Konto (Formular der Startseite) bekommen nie einen Zugang –
    sonst scannte jeder, der die Domain ins Formular tippt, mit den
    Zugangsdaten des Kunden.

    Wird ausschliesslich vom Auftragslauf aufgerufen. Der Rueckgabewert
    enthaelt das Klartextgeheimnis und darf nirgends protokolliert oder in
    ein Ergebnis geschrieben werden.
    """
    if konto_id is None or not verfuegbar():
        return None
    import nachweis

    with datenbank.sitzung() as sitzung:
        eintrag = (sitzung.query(datenbank.Zugang)
                   .join(datenbank.Domain,
                         datenbank.Domain.id == datenbank.Zugang.domain_id)
                   .filter(datenbank.Domain.name == domain_name,
                           datenbank.Domain.konto_id == konto_id,
                           datenbank.Domain.nachweis_bestaetigt_am.isnot(None))
                   .first())
        if eintrag is None:
            return None
        # Ein alter Nachweis wird vor dem Einsatz des Zugangs neu belegt.
        domain = sitzung.get(datenbank.Domain, eintrag.domain_id)
        frisch = nachweis.erneuern_wenn_alt(domain)
        sitzung.commit()
        if not frisch:
            return None
        try:
            geheim = geheimnis.entschluesseln(eintrag.geheim_chiffre,
                                             kontext(eintrag.domain_id))
        except geheimnis.GeheimnisFehler:
            _LOG.exception("Zugang für %s nicht entschlüsselbar", domain_name)
            return None
        return {"domain_id": eintrag.domain_id, "art": eintrag.art,
                "benutzer": eintrag.benutzer, "geheim": geheim}


def status_merken(domain_id: int, ok: bool, meldung: str) -> None:
    """Hält fest, wie der letzte Anmeldeversuch ausging.

    Damit sieht der Kunde auf der Domainseite, dass sein Zugang nicht mehr
    funktioniert – statt sich zu wundern, warum der Bericht keine
    Backend-Befunde mehr enthält.
    """
    with datenbank.sitzung() as sitzung:
        eintrag = (sitzung.query(datenbank.Zugang)
                   .filter(datenbank.Zugang.domain_id == domain_id).first())
        if eintrag is None:
            return
        eintrag.zuletzt_geprueft_am = _jetzt()
        eintrag.letzter_status = "ok" if ok else "fehler"
        eintrag.letzte_meldung = (meldung or "")[:255]
        sitzung.commit()
