"""WordPress-Standardinhalte: Beispiel-Seite, „Hallo Welt!“, Demo-Kommentar.

Sie gehören gelöscht – und sie gehören nicht in die SEO- und GEO-Bewertung.
Bis 1.19 zählte die Beispiel-Seite von proximaham als Inhaltsseite: fehlende
Meta-Description, Teilen-Knöpfe als „tote Links“ (09.10.2026).

Erkannt wird am Text, nicht am Statuscode: Viele Seiten liefern für jede
unbekannte Adresse die Startseite mit Status 200 aus (Soft-404).
"""
from __future__ import annotations

import re
import urllib.parse as urlparse

from .models import Page

MARKER = (
    (re.compile(r"Dies ist eine Beispiel-Seite|This is an example page", re.I),
     "Beispiel-Seite"),
    (re.compile(r"Willkommen bei WordPress\. Dies ist dein erster Beitrag|"
                r"Welcome to WordPress\. This is your first post", re.I),
     "Beitrag „Hallo Welt!“"),
    (re.compile(r"WordPress-Kommentator|A WordPress Commenter", re.I),
     "Demo-Kommentar"),
)
PFADE = ("/beispiel-seite/", "/sample-page/", "/hallo-welt/", "/hello-world/")


def finden(client, base: str, pages: list[Page]) -> list[tuple[str, str, Page]]:
    """(URL, Art, Seite) je gefundenem Standardinhalt."""
    kandidaten: list[Page] = list(pages)
    bekannte = {(p.final_url or p.url).rstrip("/") for p in pages}
    for pfad in PFADE:
        url = urlparse.urljoin(base, pfad)
        if url.rstrip("/") in bekannte:
            continue
        page = client.get(url)
        if page.ok and page.status == 200:
            kandidaten.append(page)
    gefunden: list[tuple[str, str, Page]] = []
    gesehen: set[tuple[str, str]] = set()
    for page in kandidaten:
        url = (page.final_url or page.url).rstrip("/")
        for muster, art in MARKER:
            if muster.search(page.html or "") and (url, art) not in gesehen:
                gesehen.add((url, art))
                gefunden.append((page.final_url or page.url, art, page))
    return gefunden
