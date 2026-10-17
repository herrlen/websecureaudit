"""Zugriffsprotokoll von gunicorn ohne Einmal-Tokens.

Die Links zum Bestaetigen und zum Neusetzen des Passworts tragen ihr Token
im Pfad (`/bestaetigen/<token>`, `/passwort-neu/<token>`). In der
Datenbank steht davon nur der SHA-256 – im Zugriffsprotokoll stuende es
im Klartext, in der Anfragezeile und im Referer des Formulars, das von
dort abgeschickt wird. Wer das Protokoll liest, koennte den Link noch
einloesen, solange er gilt.

Eingebunden in `start.sh` ueber `--logger-class`.
"""
from __future__ import annotations

import re

try:  # gunicorn gibt es nur auf dem Server, nicht in jeder Testumgebung
    from gunicorn.glogging import Logger as _Basis
except ImportError:  # pragma: no cover
    _Basis = object

_TOKEN_PFAD = re.compile(r"(/(?:bestaetigen|passwort-neu)/)[^/?#\s\"]+")
# Passwortfelder in einer Anfrage per GET – das Portal wertet sie nicht aus
# (`_kein_passwort_in_der_adresse`), ins Protokoll gehoeren sie trotzdem nicht.
_PASSWORT_PARAMETER = re.compile(
    r"([?&](?:passwort2?|alt|neu2?|geheim|password)=)[^&#\s\"]*")


def schwaerzen(text):
    """Ersetzt Token und Passwoerter in einem Pfad oder einer URL durch `***`."""
    if not isinstance(text, str):
        return text
    return _PASSWORT_PARAMETER.sub(r"\1***", _TOKEN_PFAD.sub(r"\1***", text))


class OhneTokens(_Basis):
    """gunicorn-Logger, der Tokens aus allen Feldern der Zeile nimmt."""

    def atoms(self, resp, req, environ, request_time):  # noqa: D401
        werte = super().atoms(resp, req, environ, request_time)
        return {schluessel: schwaerzen(wert) for schluessel, wert in werte.items()}
