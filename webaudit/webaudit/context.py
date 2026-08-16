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

    _soups: dict = field(default_factory=dict, repr=False)

    @property
    def home(self) -> Page:
        return self.pages[0]

    def soup(self, page: Page) -> BeautifulSoup:
        key = page.url
        if key not in self._soups:
            self._soups[key] = BeautifulSoup(page.html or "", "html.parser")
        return self._soups[key]

    @property
    def html_all(self) -> str:
        return "\n".join(p.html or "" for p in self.pages)

    def url(self, path: str) -> str:
        import urllib.parse as up
        return up.urljoin(self.base, path)
