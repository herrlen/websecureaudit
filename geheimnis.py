"""Zentrales Krypto-Modul: Feldverschlüsselung, Tokens, Passwort-Hashes.

Ein Kunde hinterlegt hier den Schlüssel zu seinem eigenen Shop oder
Redaktionssystem. Damit sind wir ein lohnendes Ziel: Wer unsere Datenbank
liest, hätte sonst Zugriff auf jede Kundeninstallation auf einmal. Deshalb
liegt in der Tabelle nur der Chiffretext, und der Schlüssel dazu steht in
der Umgebung – zwei Dinge, die getrennt erbeutet werden müssen.

**Format (einheitlich in allen Projekten, Krypto-Audit 2026-11):**

    v1:<keyId>:<base64url(nonce || chiffretext || tag)>

AES-256-GCM aus `cryptography`, 96-Bit-Nonce je Datensatz aus dem CSPRNG,
und als Associated Data der *Kontext* – Tabelle, Spalte und Datensatz
(z. B. ``zugang.geheim_chiffre:domain=12``). Ein Chiffretext lässt sich
damit nicht in eine andere Zeile oder Spalte kopieren. Nichts Selbstgebautes
– Verschlüsselung, die man selbst zusammensetzt, ist verlässlich kaputt.

**Schlüssel.** `ZUGANG_SCHLUESSEL` enthält einen oder mehrere durch Komma
getrennte Hauptschlüssel (32 Byte, base64url – dasselbe Format wie früher
für Fernet, `python geheimnis.py` erzeugt einen). Daraus werden per
HKDF-SHA256 getrennte Schlüssel je Zweck abgeleitet (Felder, Blind Index).
Verschlüsselt wird immer mit dem ersten, entschlüsselt mit jedem – so lässt
sich ein Schlüssel wechseln, ohne alle Datensätze gleichzeitig anzufassen.
`keyId` ist ein Fingerabdruck des Hauptschlüssels, kein Geheimnis.

**Altformat.** Datensätze von vor dem Audit sind Fernet-Tokens (AES-128-CBC
mit HMAC-SHA256, ohne Kontext). Sie bleiben lesbar; `neu_verschluesseln`
und `migration_v1_felder.py` heben sie auf v1.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import os
import secrets

_LOG = logging.getLogger("websecureaudit.geheimnis")

VERSION = "v1"
_NONCE_BYTES = 12
_INFO_FELDER = b"websecureaudit/felder/aes-256-gcm/v1"
_INFO_INDEX = b"websecureaudit/blind-index/hmac-sha256/v1"
_INFO_KEY_ID = b"websecureaudit/key-id/v1"


class GeheimnisFehler(RuntimeError):
    """Der Schlüssel fehlt oder passt nicht zum Chiffretext."""


# --------------------------------------------------------------------------
# Schlüssel
# --------------------------------------------------------------------------

def _schluessel() -> list[bytes]:
    roh = os.getenv("ZUGANG_SCHLUESSEL", "")
    return [t.strip().encode("ascii") for t in roh.split(",") if t.strip()]


def _hauptschluessel() -> list[bytes]:
    """Die Hauptschlüssel als 32 Byte, der aktuelle zuerst."""
    ergebnis = []
    for text in _schluessel():
        try:
            roh = base64.urlsafe_b64decode(text)
        except (ValueError, TypeError) as fehler:
            raise GeheimnisFehler(
                "ZUGANG_SCHLUESSEL enthält einen Eintrag, der kein "
                "base64url-Schlüssel ist.") from fehler
        if len(roh) != 32:
            raise GeheimnisFehler(
                "Jeder Schlüssel in ZUGANG_SCHLUESSEL muss 32 Byte lang sein "
                "(base64url, 44 Zeichen).")
        ergebnis.append(roh)
    if not ergebnis:
        raise GeheimnisFehler(
            "ZUGANG_SCHLUESSEL fehlt in der Umgebung. Ohne ihn dürfen keine "
            "Zugangsdaten gespeichert werden.")
    return ergebnis


def _ableiten(hauptschluessel: bytes, info: bytes) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
                info=info).derive(hauptschluessel)


def _key_id(hauptschluessel: bytes) -> str:
    return hmac.new(hauptschluessel, _INFO_KEY_ID, hashlib.sha256).hexdigest()[:8]


def aktuelle_key_id() -> str:
    return _key_id(_hauptschluessel()[0])


def konfiguriert() -> bool:
    """Kann verschlüsselt werden? Ohne das gibt es keine Zugangsverwaltung."""
    if not _schluessel():
        return False
    try:
        _hauptschluessel()
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def _kontext_bytes(kontext: str) -> bytes:
    if not kontext or not isinstance(kontext, str):
        raise GeheimnisFehler("Ohne Kontext (Tabelle, Spalte, Datensatz) wird "
                              "nichts verschlüsselt.")
    return f"websecureaudit|{kontext}".encode("utf-8")


def _b64(daten: bytes) -> str:
    return base64.urlsafe_b64encode(daten).decode("ascii").rstrip("=")


def _entb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


# --------------------------------------------------------------------------
# Feldverschlüsselung
# --------------------------------------------------------------------------

def verschluesseln(klartext: str, kontext: str) -> str:
    """Verschlüsselt mit dem aktuellen Schlüssel: ``v1:<keyId>:<payload>``."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    if not klartext:
        raise GeheimnisFehler("Nichts zu verschlüsseln.")
    aad = _kontext_bytes(kontext)
    haupt = _hauptschluessel()[0]
    nonce = secrets.token_bytes(_NONCE_BYTES)
    chiffre = AESGCM(_ableiten(haupt, _INFO_FELDER)).encrypt(
        nonce, klartext.encode("utf-8"), aad)
    return f"{VERSION}:{_key_id(haupt)}:{_b64(nonce + chiffre)}"


def ist_v1(chiffre: str) -> bool:
    return isinstance(chiffre, str) and chiffre.startswith(VERSION + ":")


def entschluesseln(chiffre: str, kontext: str) -> str:
    """Entschlüsselt v1 und das Fernet-Altformat. Wirft bei Manipulation."""
    if not chiffre:
        raise GeheimnisFehler("Kein Chiffretext.")
    if not ist_v1(chiffre):
        return _fernet_entschluesseln(chiffre)

    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    aad = _kontext_bytes(kontext)
    try:
        _, key_id, nutzlast = chiffre.split(":", 2)
        roh = _entb64(nutzlast)
    except ValueError as fehler:
        raise GeheimnisFehler("Der Chiffretext ist beschädigt.") from fehler
    if len(roh) < _NONCE_BYTES + 16:
        raise GeheimnisFehler("Der Chiffretext ist beschädigt.")
    for haupt in _hauptschluessel():
        if not hmac.compare_digest(_key_id(haupt), key_id):
            continue
        try:
            klartext = AESGCM(_ableiten(haupt, _INFO_FELDER)).decrypt(
                roh[:_NONCE_BYTES], roh[_NONCE_BYTES:], aad)
        except InvalidTag as fehler:
            raise GeheimnisFehler(
                "Der hinterlegte Wert ist manipuliert oder gehört nicht an "
                "diese Stelle.") from fehler
        return klartext.decode("utf-8")
    # Passiert, wenn der Schluessel gewechselt wurde, ohne den alten in
    # ZUGANG_SCHLUESSEL zu belassen. Die Daten sind dann nicht kaputt,
    # nur unlesbar – deshalb die deutliche Meldung.
    raise GeheimnisFehler(
        "Der hinterlegte Zugang lässt sich mit den vorhandenen Schlüsseln "
        "nicht entschlüsseln. Wurde ZUGANG_SCHLUESSEL gewechselt, ohne den "
        "alten Schlüssel zu behalten?")


def braucht_neuverschluesselung(chiffre: str) -> bool:
    """Altformat oder älterer Schlüssel – dann hebt `neu_verschluesseln` ihn."""
    if not ist_v1(chiffre):
        return True
    return chiffre.split(":", 2)[1] != aktuelle_key_id()


def neu_verschluesseln(chiffre: str, kontext: str) -> str:
    """Hebt einen Datensatz auf v1 mit dem aktuellen Schlüssel (Rotation)."""
    return verschluesseln(entschluesseln(chiffre, kontext), kontext)


def _fernet_entschluesseln(chiffre: str) -> str:
    """Nur lesen: Datensätze aus der Zeit vor v1."""
    try:
        from cryptography.fernet import Fernet, InvalidToken, MultiFernet
    except ImportError as fehler:  # pragma: no cover
        raise GeheimnisFehler(
            "Das Paket cryptography ist nicht installiert.") from fehler
    schluessel = _schluessel()
    if not schluessel:
        raise GeheimnisFehler("ZUGANG_SCHLUESSEL fehlt in der Umgebung.")
    try:
        fernet = MultiFernet([Fernet(s) for s in schluessel])
        return fernet.decrypt(chiffre.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeEncodeError) as fehler:
        raise GeheimnisFehler(
            "Der hinterlegte Zugang lässt sich mit den vorhandenen Schlüsseln "
            "nicht entschlüsseln. Wurde ZUGANG_SCHLUESSEL gewechselt, ohne den "
            "alten Schlüssel zu behalten?") from fehler


# --------------------------------------------------------------------------
# Blind Index, Tokens
# --------------------------------------------------------------------------

def blind_index(wert: str, feld: str) -> str:
    """HMAC-SHA256 über den normalisierten Wert – für suchbare Chiffrefelder.

    Hängt am *aktuellen* Hauptschlüssel; wer ihn wechselt, muss den Index
    neu berechnen.
    """
    normal = (wert or "").strip().lower()
    schluessel = _ableiten(_hauptschluessel()[0], _INFO_INDEX)
    return hmac.new(schluessel, f"{feld}\x00{normal}".encode("utf-8"),
                    hashlib.sha256).hexdigest()


def token_hash(token: str) -> str:
    """SHA-256 eines zufälligen Tokens – nur der steht in der Datenbank."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def zufallstoken(anzahl_bytes: int = 32) -> str:
    """CSPRNG, base64url. 32 Byte = 256 Bit."""
    return secrets.token_urlsafe(anzahl_bytes)


def gleich(a: str, b: str) -> bool:
    """Zeitkonstanter Vergleich für Tokens und Signaturen."""
    return hmac.compare_digest((a or "").encode("utf-8"), (b or "").encode("utf-8"))


# --------------------------------------------------------------------------
# Passwörter
# --------------------------------------------------------------------------

# Argon2id mit den OWASP-Mindestwerten (19 MiB, t=2, p=1). Mehr Speicher
# wäre stärker, aber jede Anmeldung belegt ihn: gunicorn läuft mit
# 2 Arbeitern × 4 Threads, und auch die Blindprüfung für unbekannte
# Adressen rechnet einen Hash. Ändern sich die Werte, hebt
# `passwort_braucht_neuen_hash` die Konten bei der nächsten Anmeldung.
ARGON2_SPEICHER_KIB = 19456
ARGON2_DURCHLAEUFE = 2
ARGON2_PARALLEL = 1

# Rückfall nur, wenn argon2-cffi fehlt – mit lautem Hinweis im Log, damit
# ein vergessenes `pip install` nicht die Anmeldung lahmlegt.
_PBKDF2_VERFAHREN = "pbkdf2:sha256:600000"
_argon2 = None
_argon2_geprueft = False


def _hasher():
    global _argon2, _argon2_geprueft
    if not _argon2_geprueft:
        _argon2_geprueft = True
        try:
            from argon2 import PasswordHasher, Type
            _argon2 = PasswordHasher(time_cost=ARGON2_DURCHLAEUFE,
                                     memory_cost=ARGON2_SPEICHER_KIB,
                                     parallelism=ARGON2_PARALLEL,
                                     hash_len=32, salt_len=16, type=Type.ID)
        except ImportError:
            _LOG.error("argon2-cffi fehlt – Passwörter werden mit PBKDF2 "
                       "gehasht. Bitte `pip install argon2-cffi`.")
    return _argon2


def passwort_hashen(passwort: str) -> str:
    """Argon2id-Hash im PHC-Format (`$argon2id$v=19$m=…`)."""
    hasher = _hasher()
    if hasher is not None:
        return hasher.hash(passwort)
    from werkzeug.security import generate_password_hash
    return generate_password_hash(passwort, method=_PBKDF2_VERFAHREN)


def passwort_pruefen(passwort: str, gespeichert: str | None) -> bool:
    """Timing-sicher über die Bibliothek; versteht Argon2id und die
    Werkzeug-Formate (PBKDF2, scrypt) aus der Zeit vor dem Audit."""
    if not gespeichert:
        return False
    passwort = passwort or ""
    if gespeichert.startswith("$argon2"):
        hasher = _hasher()
        if hasher is None:
            _LOG.error("Argon2-Hash ohne argon2-cffi nicht prüfbar")
            return False
        from argon2.exceptions import InvalidHashError, VerificationError
        try:
            return hasher.verify(gespeichert, passwort)
        except (VerificationError, InvalidHashError):
            return False
    from werkzeug.security import check_password_hash
    try:
        return check_password_hash(gespeichert, passwort)
    except (ValueError, TypeError):
        return False


def passwort_braucht_neuen_hash(gespeichert: str | None) -> bool:
    """Nach erfolgreicher Prüfung: Altverfahren oder alte Parameter?"""
    if not gespeichert:
        return False
    hasher = _hasher()
    if hasher is None:
        return False
    if not gespeichert.startswith("$argon2"):
        return True
    try:
        return hasher.check_needs_rehash(gespeichert)
    except Exception:  # noqa: BLE001
        return True


def schluessel_erzeugen() -> str:
    """Erzeugt einen neuen Hauptschlüssel. Für den Betrieb, nicht für den Dienst."""
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")


if __name__ == "__main__":       # pragma: no cover
    print(schluessel_erzeugen())
