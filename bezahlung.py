"""Bezahlung über PayPal – Bestellung anlegen, Zahlung bestätigen.

**Warum serverseitig und nicht über einen Zahlungslink.** Ein Spendenlink
liefert keinerlei Rückmeldung. Wer danach einen „Ich habe bezahlt"-Knopf
drückt, bekommt seine Prüfungen – ob er gezahlt hat oder nicht. Deshalb
legen wir die Bestellung über die REST-Schnittstelle an, und PayPal sagt
uns anschliessend, ob sie beglichen wurde.

**Zwei Wege zur Gutschrift, einer davon reicht.** Der Käufer kehrt nach der
Zahlung auf unsere Seite zurück und wir bestätigen sofort. Bricht er den
Rücksprung ab – Tab geschlossen, Netz weg –, meldet der Webhook dieselbe
Zahlung nach. Beide Wege enden in `gutschreiben()`, und das schreibt genau
einmal gut: Der Übergang `angelegt → bezahlt` ist der Riegel.

**Der Betrag wird gegengeprüft.** Was PayPal bestätigt, muss zu dem passen,
was wir bestellt haben. Sonst liesse sich mit einer manipulierten Bestellung
für einen Cent freischalten.

Ohne `PAYPAL_CLIENT_ID` und `PAYPAL_SECRET` ist alles hier still: kein
Kaufknopf, keine Route, kein Fehler. Genau wie bei der Reichweitenmessung.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

# datenbank erst in den Funktionen: Der Modulimport zieht sonst SQLAlchemy,
# und `aktiv()` sowie `preis_text()` sollen auch ohne Datenbank antworten -
# die Seite muss entscheiden koennen, ob sie einen Kaufknopf zeigt.

_LOG = logging.getLogger("websecureaudit.bezahlung")

PREIS_CENT = int(os.getenv("PREIS_CENT", "490"))
WAEHRUNG = "EUR"
PRUEFUNGEN_JE_KAUF = 5
ZEITLIMIT = 15.0

_token: str | None = None
_token_bis: float = 0.0
_token_sperre = threading.Lock()


def _basis() -> str:
    """Livebetrieb oder Sandkasten. Die Sandkasten-Adresse ist eine andere,
    und ein Schlüsselpaar gilt immer nur für eine von beiden."""
    if (os.getenv("PAYPAL_MODUS") or "live").lower() == "sandbox":
        return "https://api-m.sandbox.paypal.com"
    return "https://api-m.paypal.com"


def aktiv() -> bool:
    return bool(os.getenv("PAYPAL_CLIENT_ID") and os.getenv("PAYPAL_SECRET"))


def preis_text() -> str:
    return f"{PREIS_CENT // 100},{PREIS_CENT % 100:02d} €"


class ZahlungFehler(RuntimeError):
    """Vom Nutzer nicht behebbar – die Seite zeigt eine ruhige Meldung."""


def _abrufen(pfad: str, daten: dict | None = None, methode: str = "POST",
             kopf: dict | None = None) -> dict:
    kopfzeilen = {"Content-Type": "application/json"}
    kopfzeilen.update(kopf or {})
    rumpf = json.dumps(daten).encode("utf-8") if daten is not None else None
    anfrage = urllib.request.Request(_basis() + pfad, data=rumpf,
                                     headers=kopfzeilen, method=methode)
    try:
        with urllib.request.urlopen(anfrage, timeout=ZEITLIMIT) as antwort:
            roh = antwort.read().decode("utf-8")
    except urllib.error.HTTPError as fehler:
        text = fehler.read().decode("utf-8", "replace")[:500]
        raise ZahlungFehler(f"PayPal antwortete mit HTTP {fehler.code}: {text}")
    except Exception as fehler:  # noqa: BLE001
        raise ZahlungFehler(f"PayPal nicht erreichbar: {fehler}")
    return json.loads(roh) if roh else {}


def _zugangstoken() -> str:
    """Kurzlebiges Token, zwischengespeichert bis kurz vor Ablauf."""
    global _token, _token_bis
    with _token_sperre:
        if _token and time.time() < _token_bis:
            return _token
        kennung = os.getenv("PAYPAL_CLIENT_ID", "")
        geheim = os.getenv("PAYPAL_SECRET", "")
        ausweis = base64.b64encode(
            f"{kennung}:{geheim}".encode("utf-8")).decode("ascii")
        anfrage = urllib.request.Request(
            _basis() + "/v1/oauth2/token",
            data=b"grant_type=client_credentials",
            headers={"Authorization": f"Basic {ausweis}",
                     "Content-Type": "application/x-www-form-urlencoded"},
            method="POST")
        try:
            with urllib.request.urlopen(anfrage, timeout=ZEITLIMIT) as antwort:
                daten = json.loads(antwort.read().decode("utf-8"))
        except Exception as fehler:  # noqa: BLE001
            raise ZahlungFehler(f"Anmeldung bei PayPal scheiterte: {fehler}")
        _token = daten["access_token"]
        # 60 Sekunden Sicherheitsabstand: Ein Token, das waehrend der Anfrage
        # ablaeuft, kostet einen Fehlschlag mitten im Kaufvorgang.
        _token_bis = time.time() + max(int(daten.get("expires_in", 0)) - 60, 0)
        return _token


def _mit_token(pfad: str, daten: dict | None = None,
               methode: str = "POST") -> dict:
    return _abrufen(pfad, daten, methode,
                    {"Authorization": f"Bearer {_zugangstoken()}"})


# --------------------------------------------------------------------------
# Bestellen
# --------------------------------------------------------------------------

def bestellung_anlegen(domain: str, empfaenger: str, rueckkehr: str,
                       abbruch: str) -> tuple[str, str]:
    """Legt eine Bestellung an. Gibt (order_id, Weiterleitungsadresse) zurück.

    Die Zeile in unserer Datenbank entsteht **vor** der Weiterleitung. Ohne
    sie gäbe es keinen Anker für den Webhook, wenn der Käufer den Rücksprung
    abbricht.
    """
    if not aktiv():
        raise ZahlungFehler("Die Bezahlung ist derzeit nicht eingerichtet.")
    betrag = f"{PREIS_CENT // 100}.{PREIS_CENT % 100:02d}"
    antwort = _mit_token("/v2/checkout/orders", {
        "intent": "CAPTURE",
        "purchase_units": [{
            "amount": {"currency_code": WAEHRUNG, "value": betrag},
            "description": f"{PRUEFUNGEN_JE_KAUF} Website-Prüfungen für {domain}"[:127],
            "custom_id": domain[:127],
        }],
        "payment_source": {"paypal": {"experience_context": {
            "return_url": rueckkehr,
            "cancel_url": abbruch,
            "user_action": "PAY_NOW",
            "shipping_preference": "NO_SHIPPING",
            "brand_name": "websecureaudit",
            "locale": "de-DE",
        }}},
    })
    order_id = antwort.get("id")
    if not order_id:
        raise ZahlungFehler("PayPal lieferte keine Bestellnummer.")

    import datenbank
    with datenbank.sitzung() as sitzung:
        sitzung.add(datenbank.Zahlung(
            order_id=order_id, domain_name=domain, empfaenger=empfaenger or None,
            betrag_cent=PREIS_CENT, waehrung=WAEHRUNG,
            pruefungen=PRUEFUNGEN_JE_KAUF, status="angelegt"))
        sitzung.commit()

    for link in antwort.get("links", []):
        if link.get("rel") in ("payer-action", "approve"):
            return order_id, link["href"]
    raise ZahlungFehler("PayPal nannte keine Adresse zur Bezahlung.")


def _betrag_stimmt(antwort: dict, erwartet_cent: int) -> bool:
    """Prüft, dass wirklich der bestellte Betrag beglichen wurde.

    Ohne diese Prüfung liesse sich mit einer manipulierten oder fremden
    Bestellung für einen Cent freischalten.
    """
    for einheit in antwort.get("purchase_units", []):
        for erfassung in (einheit.get("payments", {}) or {}).get("captures", []):
            betrag = erfassung.get("amount", {})
            if betrag.get("currency_code") != WAEHRUNG:
                continue
            try:
                cent = round(float(betrag.get("value", "0")) * 100)
            except (TypeError, ValueError):
                continue
            if cent >= erwartet_cent and erfassung.get("status") == "COMPLETED":
                return True
    return False


def _capture_id(antwort: dict) -> str | None:
    for einheit in antwort.get("purchase_units", []):
        for erfassung in (einheit.get("payments", {}) or {}).get("captures", []):
            if erfassung.get("id"):
                return erfassung["id"]
    return None


def gutschreiben(order_id: str) -> tuple[bool, str, int]:
    """Bestätigt die Zahlung und schreibt gut. (erfolgreich, domain, stand).

    Idempotent über den Übergang `angelegt → bezahlt`: Rücksprung und
    Webhook treffen beide ein, und zweimal fünf Prüfungen wären ein
    Geschenk. Wer als Zweiter kommt, findet den Status schon auf `bezahlt`
    und schreibt nichts mehr gut.
    """
    import auftraege
    import datenbank

    with datenbank.sitzung() as sitzung:
        zahlung = (sitzung.query(datenbank.Zahlung)
                   .filter(datenbank.Zahlung.order_id == order_id)
                   .with_for_update().first())
        if zahlung is None:
            raise ZahlungFehler("Diese Bestellung ist uns nicht bekannt.")
        if zahlung.status == "bezahlt":
            # Schon gutgeschrieben. Kein Fehler – der zweite Weg ist
            # Absicherung, nicht Verdacht.
            return True, zahlung.domain_name, auftraege.guthaben_stand(
                zahlung.domain_name)
        domain = zahlung.domain_name
        erwartet = zahlung.betrag_cent
        anzahl = zahlung.pruefungen

    antwort = _mit_token(f"/v2/checkout/orders/{order_id}/capture", {})
    # Eine bereits erfasste Bestellung meldet PayPal als Fehler. Dann steht
    # die Zahlung trotzdem – wir holen den Stand und werten ihn aus.
    if antwort.get("status") != "COMPLETED":
        antwort = _mit_token(f"/v2/checkout/orders/{order_id}", methode="GET")
    if antwort.get("status") != "COMPLETED" or not _betrag_stimmt(antwort, erwartet):
        _LOG.warning("Bestellung %s nicht beglichen: %s",
                     order_id, antwort.get("status"))
        return False, domain, auftraege.guthaben_stand(domain)

    with datenbank.sitzung() as sitzung:
        zahlung = (sitzung.query(datenbank.Zahlung)
                   .filter(datenbank.Zahlung.order_id == order_id)
                   .with_for_update().first())
        if zahlung is None or zahlung.status == "bezahlt":
            return True, domain, auftraege.guthaben_stand(domain)
        zahlung.status = "bezahlt"
        zahlung.capture_id = _capture_id(antwort)
        zahlung.bezahlt_am = datetime.now(timezone.utc).replace(tzinfo=None)
        sitzung.commit()

    stand = auftraege.guthaben_aufladen(domain, anzahl)
    _LOG.info("Zahlung %s bestaetigt: %s Pruefungen fuer %s, Stand %s",
              order_id, anzahl, domain, stand)
    return True, domain, stand


# --------------------------------------------------------------------------
# Webhook
# --------------------------------------------------------------------------

def webhook_echt(kopfzeilen: dict, rumpf: str) -> bool:
    """Lässt PayPal die Echtheit der Meldung bestätigen.

    Ohne diese Prüfung könnte jeder eine Meldung an unseren Endpunkt
    schicken und sich Prüfungen gutschreiben lassen. Fehlt die Webhook-ID in
    der Umgebung, gilt die Meldung als **nicht** echt – im Zweifel lieber
    keine Gutschrift als eine erfundene.
    """
    webhook_id = os.getenv("PAYPAL_WEBHOOK_ID")
    if not webhook_id:
        _LOG.warning("PAYPAL_WEBHOOK_ID fehlt – Meldung wird verworfen")
        return False

    def kopf(name: str) -> str:
        for schluessel, wert in kopfzeilen.items():
            if schluessel.lower() == name.lower():
                return wert
        return ""

    try:
        antwort = _mit_token("/v1/notifications/verify-webhook-signature", {
            "auth_algo": kopf("PayPal-Auth-Algo"),
            "cert_url": kopf("PayPal-Cert-Url"),
            "transmission_id": kopf("PayPal-Transmission-Id"),
            "transmission_sig": kopf("PayPal-Transmission-Sig"),
            "transmission_time": kopf("PayPal-Transmission-Time"),
            "webhook_id": webhook_id,
            "webhook_event": json.loads(rumpf),
        })
    except Exception as fehler:  # noqa: BLE001
        _LOG.warning("Echtheit der Meldung nicht pruefbar: %s", fehler)
        return False
    return antwort.get("verification_status") == "SUCCESS"


def webhook_verarbeiten(kopfzeilen: dict, rumpf: str) -> bool:
    """Nimmt eine Meldung von PayPal an. True, wenn etwas gutgeschrieben wurde."""
    if not webhook_echt(kopfzeilen, rumpf):
        return False
    try:
        meldung = json.loads(rumpf)
    except ValueError:
        return False
    art = meldung.get("event_type", "")
    if art not in ("CHECKOUT.ORDER.APPROVED", "PAYMENT.CAPTURE.COMPLETED"):
        return False
    quelle = meldung.get("resource", {}) or {}
    order_id = (quelle.get("id") if art == "CHECKOUT.ORDER.APPROVED"
                else (quelle.get("supplementary_data", {})
                      .get("related_ids", {}).get("order_id")))
    if not order_id:
        return False
    try:
        erfolg, _, _ = gutschreiben(order_id)
        return erfolg
    except ZahlungFehler as fehler:
        _LOG.warning("Meldung zu %s nicht verwertbar: %s", order_id, fehler)
        return False
