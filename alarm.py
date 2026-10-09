"""Admin-Alarme: Fehler auf unserer Seite gehen an den Betreiber.

Ein abgelaufener PSI-Schlüssel betraf am 09.10.2026 jeden Bericht eines
Tages, und niemand merkte es – der Hinweis stand nur im Kundenbericht.
Solche Fehler gehören zum Betreiber, nicht zum Kunden.

Empfänger: ADMIN_MAIL (Standard: die Absenderadresse). Optional zusätzlich
ADMIN_WEBHOOK – eine URL, die ein JSON {"art", "betreff", "text"} per POST
bekommt (Slack, ntfy, Matrix …).

Gleiche Alarme werden gedrosselt: höchstens einer je Art in ALARM_PAUSE_H
Stunden (Standard 6). Ohne Drossel käme bei abgelaufenem Schlüssel eine
Mail je Auftrag.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import os
from pathlib import Path

_LOG = logging.getLogger("websecureaudit.alarm")


def _stand_datei() -> Path:
    basis = Path(os.environ.get("DATEN_DIR",
                                Path(__file__).resolve().parent / "daten"))
    return basis / "alarme.json"


def _empfaenger() -> str:
    return (os.getenv("ADMIN_MAIL") or os.getenv("MAIL_FROM")
            or "info@websecureaudit.de")


def _gedrosselt(art: str, jetzt: dt.datetime) -> bool:
    """True, wenn diese Art kürzlich schon gemeldet wurde. Merkt sich sonst
    den Zeitpunkt."""
    pause = dt.timedelta(hours=float(os.getenv("ALARM_PAUSE_H", "6")))
    datei = _stand_datei()
    try:
        stand = json.loads(datei.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        stand = {}
    zuletzt = stand.get(art)
    if zuletzt:
        try:
            if jetzt - dt.datetime.fromisoformat(zuletzt) < pause:
                return True
        except ValueError:
            pass
    stand[art] = jetzt.isoformat(timespec="seconds")
    try:
        datei.parent.mkdir(parents=True, exist_ok=True)
        datei.write_text(json.dumps(stand), encoding="utf-8")
    except OSError:
        _LOG.warning("Alarmstand nicht speicherbar: %s", datei)
    return False


def melden(art: str, betreff: str, text: str, *, drosseln: bool = True) -> bool:
    """Meldet einen Alarm. Gibt True zurück, wenn er verschickt wurde.

    Wirft nie: Ein Alarm darf den Auftrag, der ihn auslöst, nicht kippen.
    """
    _LOG.error("ADMIN-ALARM %s: %s – %s", art, betreff, text)
    if drosseln and _gedrosselt(art, dt.datetime.now()):
        _LOG.info("Alarm %s gedrosselt", art)
        return False
    verschickt = False
    try:
        import post
        post.senden(_empfaenger(), f"[websecureaudit] {betreff}", text)
        verschickt = True
    except Exception:  # noqa: BLE001
        _LOG.exception("Alarm-Mail nicht zustellbar")
    haken = os.getenv("ADMIN_WEBHOOK")
    if haken:
        try:
            import requests
            requests.post(haken, json={"art": art, "betreff": betreff,
                                       "text": text}, timeout=10)
            verschickt = True
        except Exception:  # noqa: BLE001
            _LOG.exception("Alarm-Webhook nicht erreichbar")
    return verschickt


# --------------------------------------------------------------------------
# Texte je Alarmart
# --------------------------------------------------------------------------
def psi_text(grund: str, domain: str = "", empfaenger: str = "",
             zurueckgehalten: bool = False) -> tuple[str, str]:
    betreff = "PageSpeed Insights: Schlüssel oder Kontingent gestört"
    zeilen = [
        "Die Ladezeitmessung mit Google PageSpeed Insights schlägt wegen der "
        "Konfiguration fehl.",
        "",
        f"Grund: {grund}",
        "",
        "Zu tun: Schlüssel in der Google Cloud Console prüfen bzw. erneuern "
        "(APIs & Dienste → Anmeldedaten). API-Beschränkung auf die PageSpeed "
        "Insights API, IP-Beschränkung auf die ausgehenden Adressen des "
        "Servers (IPv4 und IPv6). Danach PSI_API_KEY in der Umgebung setzen.",
    ]
    if domain:
        zeilen += ["", f"Betroffener Auftrag: {domain}"
                   + (f" für {empfaenger}" if empfaenger else "")]
        zeilen.append(
            "Der Bericht wurde zurückgehalten (Status „zurueckgehalten“). Nach "
            "der Reparatur die Prüfung erneut einreihen." if zurueckgehalten else
            "Der Bericht ging mit dem Hinweis „Ladezeitmessung wird "
            "nachgereicht“ raus. Nach der Reparatur die Prüfung erneut "
            "anstoßen und die Messung nachreichen.")
    zeilen += ["", "Weitere Alarme dieser Art kommen frühestens in "
               f"{os.getenv('ALARM_PAUSE_H', '6')} Stunden; das Log "
               "verzeichnet jeden betroffenen Auftrag."]
    return betreff, "\n".join(zeilen)
