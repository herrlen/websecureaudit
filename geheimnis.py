"""Verschlüsselung der hinterlegten Backend-Zugänge.

Ein Kunde hinterlegt hier den Schlüssel zu seinem eigenen Shop oder
Redaktionssystem. Damit sind wir ein lohnendes Ziel: Wer unsere Datenbank
liest, hätte sonst Zugriff auf jede Kundeninstallation auf einmal. Deshalb
liegt in der Tabelle nur der Chiffretext, und der Schlüssel dazu steht in
der Umgebung – zwei Dinge, die getrennt erbeutet werden müssen.

Fernet aus `cryptography`: AES-128 im CBC-Modus mit HMAC-SHA256 darüber.
Nichts Selbstgebautes – Verschlüsselung, die man selbst zusammensetzt, ist
verlässlich kaputt.

`ZUGANG_SCHLUESSEL` darf mehrere durch Komma getrennte Schlüssel enthalten.
Verschlüsselt wird immer mit dem ersten, entschlüsselt mit jedem – so lässt
sich ein Schlüssel wechseln, ohne alle Datensätze gleichzeitig anfassen zu
müssen.
"""
from __future__ import annotations

import os


class GeheimnisFehler(RuntimeError):
    """Der Schlüssel fehlt oder passt nicht zum Chiffretext."""


def _schluessel() -> list[bytes]:
    roh = os.getenv("ZUGANG_SCHLUESSEL", "")
    return [t.strip().encode("ascii") for t in roh.split(",") if t.strip()]


def konfiguriert() -> bool:
    """Kann verschlüsselt werden? Ohne das gibt es keine Zugangsverwaltung."""
    if not _schluessel():
        return False
    try:
        _fernet()
        return True
    except Exception:  # noqa: BLE001
        return False


def _fernet():
    try:
        from cryptography.fernet import Fernet, MultiFernet
    except ImportError as fehler:  # pragma: no cover
        raise GeheimnisFehler(
            "Das Paket cryptography ist nicht installiert.") from fehler
    schluessel = _schluessel()
    if not schluessel:
        raise GeheimnisFehler(
            "ZUGANG_SCHLUESSEL fehlt in der Umgebung. Ohne ihn dürfen keine "
            "Zugangsdaten gespeichert werden.")
    return MultiFernet([Fernet(s) for s in schluessel])


def verschluesseln(klartext: str) -> str:
    if not klartext:
        raise GeheimnisFehler("Nichts zu verschlüsseln.")
    return _fernet().encrypt(klartext.encode("utf-8")).decode("ascii")


def entschluesseln(chiffre: str) -> str:
    from cryptography.fernet import InvalidToken
    try:
        return _fernet().decrypt(chiffre.encode("ascii")).decode("utf-8")
    except InvalidToken as fehler:
        # Passiert, wenn der Schluessel gewechselt wurde, ohne den alten in
        # ZUGANG_SCHLUESSEL zu belassen. Die Daten sind dann nicht kaputt,
        # nur unlesbar – deshalb die deutliche Meldung.
        raise GeheimnisFehler(
            "Der hinterlegte Zugang lässt sich mit den vorhandenen Schlüsseln "
            "nicht entschlüsseln. Wurde ZUGANG_SCHLUESSEL gewechselt, ohne den "
            "alten Schlüssel zu behalten?") from fehler


def neu_verschluesseln(chiffre: str) -> str:
    """Hebt einen Datensatz auf den aktuellen Schlüssel – für die Rotation."""
    return _fernet().rotate(chiffre.encode("ascii")).decode("ascii")


def schluessel_erzeugen() -> str:
    """Erzeugt einen neuen Schlüssel. Für den Betrieb, nicht für den Dienst."""
    from cryptography.fernet import Fernet
    return Fernet.generate_key().decode("ascii")


if __name__ == "__main__":       # pragma: no cover
    print(schluessel_erzeugen())
