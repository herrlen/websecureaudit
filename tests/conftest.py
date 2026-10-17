"""Testumgebung fuers Portal.

Die Tests laufen gegen eine SQLite-Datei statt gegen MySQL: Sie pruefen die
Ablaeufe der Anmeldung, nicht die Eigenheiten des Datenbankservers. Mails
werden eingesammelt statt verschickt, und die Erreichbarkeitspruefung der
Domain wird stillgelegt – sie fragt sonst echtes DNS.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import BigInteger
from sqlalchemy.ext.compiler import compiles

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL))
sys.path.insert(0, str(WURZEL / "portal"))
sys.path.insert(0, str(WURZEL / "webaudit"))


@compiles(BigInteger, "sqlite")
def _bigint_als_integer(typ, compiler, **kw):
    """SQLite zaehlt nur INTEGER-Primaerschluessel selbst hoch.

    In MySQL ist BIGINT AUTO_INCREMENT richtig; SQLite kennt das
    Hochzaehlen nur fuer seinen rowid-Alias INTEGER. Eine Eigenheit der
    Testdatenbank, kein Unterschied im Modell.
    """
    return "INTEGER"


@pytest.fixture()
def db(tmp_path, monkeypatch):
    import datenbank
    monkeypatch.setattr(datenbank, "_url",
                        lambda: f"sqlite:///{tmp_path / 'portal.sqlite'}")
    monkeypatch.setattr(datenbank, "_engine", None, raising=False)
    monkeypatch.setattr(datenbank, "_Sitzungsfabrik", None, raising=False)
    datenbank.anlegen()
    yield datenbank
    datenbank._engine = None
    datenbank._Sitzungsfabrik = None


@pytest.fixture()
def postfach(monkeypatch):
    """Sammelt alle Mails ein, die verschickt worden waeren."""
    import post
    gesendet: list[dict] = []

    def _fangen(empfaenger, betreff, text, html="", antwort_an=""):
        gesendet.append({"an": empfaenger, "betreff": betreff, "text": text,
                         "html": html})

    monkeypatch.setattr(post, "senden", _fangen)
    monkeypatch.setattr(post, "konfiguriert", lambda: True)
    return gesendet


@pytest.fixture()
def offene_domain(monkeypatch):
    """Nimmt der Domainpruefung den DNS-Zugriff."""
    import webaudit.http as wh
    monkeypatch.setattr(wh, "pruefe_ziel", lambda url: None)


@pytest.fixture(autouse=True)
def _nachweis_ohne_netz(monkeypatch):
    """Kein echtes DNS und kein HTTP beim Neubelegen eines Nachweises.

    Ohne Vorgabe ist nichts zu finden; Tests, die einen Treffer brauchen,
    setzen `nachweis.txt_eintraege` oder `nachweis.datei_inhalt` selbst.
    """
    import nachweis
    monkeypatch.setattr(nachweis, "txt_eintraege", lambda name: [])
    monkeypatch.setattr(nachweis, "datei_inhalt", lambda name: "")


def bestaetigen_formular(klient, pfad: str, passwort: str):
    """Löst einen Bestätigungslink über das Formular ein (GET zeigt nur
    das Formular, eingelöst wird per POST mit dem Passwort)."""
    import re
    seite = klient.get(pfad).get_data(as_text=True)
    treffer = re.search(r'name="_token" value="([^"]+)"', seite)
    assert treffer, f"kein CSRF-Feld auf {pfad}"
    return klient.post(pfad, data={"_token": treffer.group(1),
                                   "passwort": passwort})
