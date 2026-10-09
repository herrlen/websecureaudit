"""Gemeinsamer Kontext, den alle Check-Module bekommen."""
from __future__ import annotations

from dataclasses import dataclass, field

from bs4 import BeautifulSoup

from .config import Config
from .http import Client
from .intel import Intel
from .models import Page, TechStack
from .scope import Scope


@dataclass
class Context:
    base: str
    config: Config
    client: Client
    intel: Intel
    pages: list[Page] = field(default_factory=list)
    stack: TechStack = field(default_factory=TechStack)
    robots: str = ""
    scope: Scope = field(default_factory=Scope)
    extra: dict = field(default_factory=dict)
    # Impressum, Datenschutz, AGB … – zusätzlich zu den Inhaltsseiten
    pflichtseiten: dict = field(default_factory=dict)

    _soups: dict = field(default_factory=dict, repr=False)
    _texte: dict = field(default_factory=dict, repr=False)

    @property
    def home(self) -> Page:
        return self.pages[0]

    def soup(self, page: Page) -> BeautifulSoup:
        """Der geparste Seitenbaum – **gemeinsam genutzt, nicht verändern.**

        Alle Prüfungen bekommen dasselbe Objekt. Wer hier Knoten entfernt,
        nimmt sie jeder späteren Prüfung weg. Genau das ist passiert: Drei
        Stellen entfernten die Skript-Elemente, um an den sichtbaren Text zu
        kommen, und `infer` läuft als erste – danach war das JSON-LD für die
        Schema-Prüfung unsichtbar. Der Befund „keine strukturierten Daten"
        konnte deshalb bei keiner Seite je verschwinden, egal wie sauber sie
        ausgezeichnet war. Gefunden am 2026-08-22 im eigenen Audit.

        Wer nur den Text braucht, nimmt `nur_text()`.
        """
        key = page.url
        if key not in self._soups:
            self._soups[key] = BeautifulSoup(page.html or "", "html.parser")
        return self._soups[key]

    # Was beim Auslesen des sichtbaren Textes wegfällt. `nav`, `header` und
    # `footer` nur dort, wo es um den Inhalt einer einzelnen Seite geht –
    # sonst verschwände auch das Impressum in der Fußzeile.
    TEXT_OHNE = ("script", "style", "noscript")

    def nur_text(self, page: Page, ohne: tuple[str, ...] | None = None) -> str:
        """Sichtbarer Text der Seite, ohne Skripte und Stile.

        Parst **eigens** statt `soup()` zu verändern. Das Ergebnis wird je
        Seite und Filtersatz zwischengespeichert, sodass wiederholte Aufrufe
        nichts kosten.
        """
        auswahl = tuple(ohne) if ohne else self.TEXT_OHNE
        key = (page.url, auswahl)
        if key not in self._texte:
            baum = BeautifulSoup(page.html or "", "html.parser")
            for tag in baum(list(auswahl)):
                tag.decompose()
            self._texte[key] = baum.get_text(" ", strip=True)
        return self._texte[key]

    @property
    def html_all(self) -> str:
        return "\n".join(p.html or "" for p in self.pages)

    def url(self, path: str) -> str:
        import urllib.parse as up
        return up.urljoin(self.base, path)
