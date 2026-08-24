"""Fehlermeldungen mit Schlüssel.

Die Prüfungen im Portal liegen in Modulen, die von Sprachen nichts wissen
und auch nichts wissen sollen – `anmeldung`, `mfa`, `domains`, `zugaenge`
laufen auch aus dem Cronjob heraus, wo es keine Sitzung und keine Seite
gibt. Deshalb tragen ihre Ausnahmen weiterhin einen deutschen Text; der
Schlüssel kommt nur dazu.

Übersetzt wird erst dort, wo die Sprache bekannt ist: in der Route, kurz
bevor die Meldung auf die Seite geht. Ohne Schlüssel bleibt es beim
deutschen Text – lieber eine deutsche Zeile als eine leere.

Dieselbe Bauart wie `EingabeFehler` in app.py; hier steht sie in einem
eigenen Modul, weil sich vier Module darauf stützen.
"""
from __future__ import annotations


class MitSchluessel(ValueError):
    """Eine vom Nutzer behebbare Meldung, die sich übersetzen lässt."""

    def __init__(self, text: str, schluessel: str = "", **werte):
        super().__init__(text)
        self.schluessel = schluessel
        self.werte = werte


def uebersetzt(exc: Exception, sprache: str) -> str:
    """Die Meldung in der gewünschten Sprache, sonst der deutsche Text."""
    import portaltexte
    import sprachen

    schluessel = getattr(exc, "schluessel", "")
    if not schluessel or sprachen.normalisieren(sprache) == sprachen.STANDARD:
        return str(exc)
    try:
        return portaltexte.t(schluessel, sprache, **getattr(exc, "werte", {}))
    except KeyError:
        return str(exc)
