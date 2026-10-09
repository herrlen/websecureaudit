"""Seitenermittlung: Sitemap, Navigation, flacher Crawl."""
from __future__ import annotations

import re
import urllib.parse as urlparse

from bs4 import BeautifulSoup

from .config import Config
from .http import Client, origin, same_host
from .models import Page

SKIP_EXT = re.compile(
    r"\.(pdf|zip|rar|7z|jpe?g|png|gif|webp|avif|svg|ico|mp4|webm|mp3|woff2?|ttf|eot|css|js)$",
    re.I,
)
SKIP_PATH = re.compile(
    r"/(wp-admin|wp-login|wp-json|admin|cart|checkout|account|logout|feed|"
    r"cdn-cgi|xmlrpc)\b", re.I,
)


def discover(client: Client, base: str, config: Config) -> list[str]:
    """Liefert eine priorisierte Liste zu prüfender URLs."""
    urls: list[str] = [base]
    seen = {base.rstrip("/")}

    def add(u: str) -> None:
        u = u.split("#")[0].rstrip("/") or u
        if not u or u in seen:
            return
        if not same_host(u, base) or SKIP_EXT.search(u) or SKIP_PATH.search(u):
            return
        if not client.allowed(u, base):   # robots.txt respektieren
            return
        seen.add(u)
        urls.append(u)

    for loc in sitemap_urls(client, base, limit=config.max_pages * 3):
        add(loc)

    home = client.get(base)
    if home.ok and home.html:
        soup = BeautifulSoup(home.html, "html.parser")
        for a in soup.find_all("a", href=True):
            add(urlparse.urljoin(home.final_url or base, a["href"]))

    return urls[: config.max_pages]


def sitemap_urls(client: Client, base: str, limit: int = 200) -> list[str]:
    """Sitemap(s) auflösen – inkl. Sitemap-Index."""
    candidates: list[str] = []
    robots = client.robots_txt(base)
    for match in re.finditer(r"(?im)^\s*sitemap:\s*(\S+)", robots):
        candidates.append(match.group(1))
    for path in ("/sitemap.xml", "/sitemap_index.xml", "/sitemap-index.xml",
                 "/wp-sitemap.xml"):
        candidates.append(urlparse.urljoin(base, path))

    found: list[str] = []
    visited: set[str] = set()
    queue = list(dict.fromkeys(candidates))
    while queue and len(found) < limit:
        sm = queue.pop(0)
        if sm in visited:
            continue
        visited.add(sm)
        page = client.get(sm)
        if not page.ok or page.status != 200 or "<" not in page.html:
            continue
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", page.html)
        if "<sitemapindex" in page.html[:2000].lower():
            queue.extend(locs[:10])
        else:
            found.extend(locs)
    return found[:limit]


def fetch_pages(client: Client, urls: list[str]) -> list[Page]:
    pages: list[Page] = []
    for url in urls:
        page = client.get(url)
        if page.ok and page.html:
            pages.append(page)
    return pages


def soup_of(page: Page) -> BeautifulSoup:
    return BeautifulSoup(page.html or "", "html.parser")


def page_origin(page: Page) -> str:
    return origin(page.final_url or page.url)


# --------------------------------------------------------------------------
# Pflichtseiten
# --------------------------------------------------------------------------
# Sie werden immer gesucht und zusätzlich zu den Inhaltsseiten geprüft – das
# Seitenbudget bleibt für Produkt- und Inhaltsseiten. Bis 1.19 holte die
# Impressumsprüfung die Seite nebenbei, ohne sie unter „Analysierte Seiten“
# zu nennen; der Bericht bewertete also eine Seite, die er nicht aufführte.
PFLICHTSEITEN = {
    "impressum": r"impressum|imprint|legal[-_ ]?notice|anbieterkennzeichnung",
    "datenschutz": r"datenschutz|privacy",
    "agb": r"\bagb\b|allgemeine[- ]geschäftsbedingungen|terms",
    "widerruf": r"widerruf|cancellation|rückgabe",
    "kontakt": r"\bkontakt\b|\bcontact\b",
    "barrierefreiheit": r"barrierefrei|accessibility",
}
PFLICHT_PFADE = {
    "impressum": ("/impressum/", "/impressum", "/imprint/", "/legal-notice/"),
    "datenschutz": ("/datenschutz/", "/datenschutzerklaerung/", "/privacy-policy/",
                    "/privacy/"),
}


def pflichtseiten(client: Client, base: str, pages: list[Page]) -> dict[str, Page]:
    """Impressum, Datenschutz, AGB, Widerruf, Kontakt, Barrierefreiheit.

    Reihenfolge der Suche: Links in der Fußzeile, dann alle Links der
    geprüften Seiten, dann übliche Pfade (nur Impressum und Datenschutz).
    """
    gefunden: dict[str, Page] = {}
    kandidaten: dict[str, list[str]] = {art: [] for art in PFLICHTSEITEN}
    for footer_zuerst in (True, False):
        for page in pages:
            soup = BeautifulSoup(page.html or "", "html.parser")
            for a in soup.find_all("a", href=True):
                if footer_zuerst and not a.find_parent("footer"):
                    continue
                url = urlparse.urljoin(page.final_url or page.url, a["href"]).split("#")[0]
                if not same_host(url, base) or SKIP_EXT.search(url):
                    continue
                text = f"{a['href']} {a.get_text(' ', strip=True)}"
                for art, muster in PFLICHTSEITEN.items():
                    if re.search(muster, text, re.I) and url not in kandidaten[art]:
                        kandidaten[art].append(url)
    geraten: set[str] = set()
    for art, pfade in PFLICHT_PFADE.items():
        for p in pfade:
            url = urlparse.urljoin(base, p)
            if url not in kandidaten[art]:
                kandidaten[art].append(url)
                geraten.add(url)

    for art, urls in kandidaten.items():
        for url in urls[:6]:
            page = client.get(url)
            # Ein verlinkter Treffer zählt, ein geratener Pfad nur mit Inhalt
            # (viele Seiten liefern für jeden Pfad eine 200er-Startseite)
            if page.ok and page.status == 200 and (
                    url not in geraten or len(page.html or "") > 800):
                gefunden[art] = page
                break
    return gefunden
