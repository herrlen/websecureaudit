"""Mitschnitt und Wiedergabe eines echten Prüflaufs.

Ein Golden-Test braucht eine Website, die sich nicht ändert. Dieses Modul
zeichnet alles auf, was ein Lauf von außen beobachtet – HTTP-Antworten
(einschließlich WordPress.org-, OSV- und PSI-Abfragen), DNS-TXT, MX und den
TLS-Handshake – und spielt es später ohne Netz wieder ab.

Die Uhr der TLS-Prüfung steht bei der Wiedergabe auf `meta["aufgenommen"]`:
Die Restlaufzeit des aufgezeichneten Zertifikats bleibt so, wie sie am
Aufnahmetag war, und der Test läuft nicht mit dem Zertifikat ab.

Aufnehmen (einmalig, mit Netz):

    python tests/aufnahme.py https://proximaham.com tests/fixtures/golden/proximaham.json.gz

Ergänzen (spielt Vorhandenes ab, holt nur Fehlendes live nach – für neue
Prüfungen, die zusätzliche Adressen abrufen):

    python tests/aufnahme.py --ergaenzen https://proximaham.com tests/fixtures/golden/proximaham.json.gz

Ein Ergänzen nach Wochen mischt alten und neuen Stand der Seite. Das ist
gewollt: Die Befunde aus dem Kundentest sollen stabil bleiben.
"""
from __future__ import annotations

import contextlib
import dataclasses
import datetime as dt
import gzip
import json
import re
import sys
import urllib.parse as up
from pathlib import Path
from typing import Any, Iterator

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))

from webaudit import http as http_mod  # noqa: E402
from webaudit.checks import mail as mail_mod  # noqa: E402
from webaudit.checks import tls as tls_mod  # noqa: E402
from webaudit.models import Page  # noqa: E402

# Wie im Produktivbetrieb (app.py), damit die Seite dieselben Antworten gibt
USER_AGENT = ("Mozilla/5.0 (compatible; WebSecureAudit/1.0; "
              "+https://websecureaudit.de/) AuditBot")
MAX_PAGES = 8

# Adressen, die heutige Prüfungen nicht abrufen, kommende aber brauchen:
# Pflichtseiten, WordPress-Standardinhalte, REST-Endpunkte.
ZUSATZPFADE = (
    "/impressum/", "/impressum", "/imprint/", "/legal-notice/",
    "/datenschutz/", "/datenschutzerklaerung/", "/privacy-policy/",
    "/privacy/", "/agb/", "/widerruf/", "/widerrufsbelehrung/",
    "/kontakt/", "/contact/", "/barrierefreiheit/",
    "/sample-page/", "/beispiel-seite/", "/hallo-welt/", "/hello-world/",
    "/wp-json/wp/v2/users", "/wp-json/wp/v2/pages?per_page=100",
    "/wp-json/wp/v2/posts?per_page=100", "/wp-json/wp/v2/comments",
    "/wp-json/", "/readme.html", "/wp-admin/install.php",
    "/wp-login.php", "/llms.txt",
)


def _schluessel(method: str, url: str, allow_redirects: bool,
                data: Any = None) -> str:
    teil = f"{method} {url} redirects={bool(allow_redirects)}"
    if data:
        teil += " data=" + json.dumps(data, sort_keys=True, default=str)
    return teil


class Band:
    """Der Inhalt eines Mitschnitts."""

    def __init__(self, daten: dict | None = None):
        daten = daten or {}
        self.meta: dict = daten.get("meta", {})
        self.http: dict[str, dict] = daten.get("http", {})
        self.dns_txt: dict[str, list[str]] = daten.get("dns_txt", {})
        self.dns_hat: dict[str, bool] = daten.get("dns_hat", {})
        self.tls: dict[str, Any] = daten.get("tls", {})
        self.tls_alt: dict[str, bool] = daten.get("tls_alt", {})
        self.fehlend: list[str] = []

    @classmethod
    def laden(cls, pfad: Path) -> "Band":
        with gzip.open(pfad, "rt", encoding="utf-8") as f:
            return cls(json.load(f))

    def speichern(self, pfad: Path) -> None:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        daten = {"meta": self.meta, "http": self.http, "dns_txt": self.dns_txt,
                 "dns_hat": self.dns_hat, "tls": self.tls,
                 "tls_alt": self.tls_alt}
        # mtime=0: dieselbe Aufnahme ergibt dieselbe Datei
        with open(pfad, "wb") as roh, \
                gzip.GzipFile(fileobj=roh, mode="wb", mtime=0) as gz:
            gz.write(json.dumps(daten, ensure_ascii=False, sort_keys=True,
                                indent=0).encode("utf-8"))

    def seite(self, method: str, url: str, allow_redirects: bool,
              data: Any) -> Page | None:
        # Rückfall auf den GET mit Weiterleitungen nur, wenn auch so gefragt
        # wurde – ohne Weiterleitung ist die Antwort eine andere
        kandidaten = [_schluessel(method, url, allow_redirects, data),
                      _schluessel("GET", url, allow_redirects)]
        if allow_redirects:
            kandidaten.append(_schluessel("GET", url, True))
        for k in kandidaten:
            if k in self.http:
                return Page(**self.http[k])
        return None


@contextlib.contextmanager
def abspielen(band: Band, *, live: bool = False) -> Iterator[Band]:
    """Ersetzt Netz, DNS und TLS durch den Mitschnitt.

    `live=True` holt Fehlendes aus dem Netz und schreibt es aufs Band
    (Aufnahme und Ergänzen). Ohne `live` endet eine fehlende Adresse als
    Seite mit Fehler, und `band.fehlend` nennt sie.
    """
    orig_get = http_mod.Client.get
    orig_txt, orig_hat = mail_mod._txt, mail_mod._hat_eintrag
    orig_cert = tls_mod._cert_info
    orig_alt = tls_mod._legacy_protocol_supported
    orig_jetzt = tls_mod._jetzt

    def get(self, url, *, use_cache=True, allow_redirects=True,
            stream_limit=3_000_000, method="GET", **kwargs):
        data = kwargs.get("data")
        treffer = band.seite(method, url, allow_redirects, data)
        if treffer is not None:
            return treffer
        if live:
            seite = orig_get(self, url, use_cache=use_cache,
                             allow_redirects=allow_redirects,
                             stream_limit=stream_limit, method=method, **kwargs)
            band.http[_schluessel(method, url, allow_redirects, data)] = \
                dataclasses.asdict(seite)
            return seite
        band.fehlend.append(_schluessel(method, url, allow_redirects, data))
        return Page(url=url, status=0, headers={}, html="", elapsed_ms=0.0,
                    bytes=0, final_url=url, error="nicht aufgezeichnet")

    def txt(name):
        if name not in band.dns_txt:
            if not live:
                band.fehlend.append(f"DNS TXT {name}")
                return []
            band.dns_txt[name] = orig_txt(name)
        return list(band.dns_txt[name])

    def hat(name, typ):
        k = f"{name} {typ}"
        if k not in band.dns_hat:
            if not live:
                band.fehlend.append(f"DNS {k}")
                return False
            band.dns_hat[k] = orig_hat(name, typ)
        return band.dns_hat[k]

    def cert(host, port=443, timeout=8.0, verify=True, nur_oeffentlich=False):
        k = f"{host}:{port}:{verify}"
        if k not in band.tls:
            if not live:
                band.fehlend.append(f"TLS {k}")
                raise OSError("nicht aufgezeichnet")
            try:
                band.tls[k] = {"ok": orig_cert(host, port, timeout, verify,
                                               nur_oeffentlich)}
            except Exception as exc:  # noqa: BLE001
                band.tls[k] = {"fehler": f"{type(exc).__name__}: {exc}"}
        eintrag = band.tls[k]
        if "fehler" in eintrag:
            raise OSError(eintrag["fehler"])
        # JSON macht aus Tupeln Listen; getpeercert liefert Tupel
        return json.loads(json.dumps(eintrag["ok"]), object_hook=None)

    def alt(host, port, proto, nur_oeffentlich=False):
        k = f"{host}:{port}:{int(proto)}"
        if k not in band.tls_alt:
            if not live:
                band.fehlend.append(f"TLS-alt {k}")
                return False
            band.tls_alt[k] = orig_alt(host, port, proto, nur_oeffentlich)
        return band.tls_alt[k]

    http_mod.Client.get = get
    mail_mod._txt, mail_mod._hat_eintrag = txt, hat
    tls_mod._cert_info, tls_mod._legacy_protocol_supported = cert, alt
    # Das Zertifikat im Band ist das echte vom Aufnahmetag (Let's Encrypt,
    # 90 Tage). Gegen die heutige Zeit gemessen, liefe es im Test ab, ohne
    # dass sich an der Seite etwas geändert hätte – die Restlaufzeit gilt
    # deshalb zum Zeitpunkt der Aufnahme. Neu aufnehmen ist nicht nötig.
    if not live and band.meta.get("aufgenommen"):
        aufnahme = dt.datetime.fromisoformat(band.meta["aufgenommen"]) \
            .replace(tzinfo=dt.timezone.utc)
        tls_mod._jetzt = lambda: aufnahme
    try:
        yield band
    finally:
        http_mod.Client.get = orig_get
        mail_mod._txt, mail_mod._hat_eintrag = orig_txt, orig_hat
        tls_mod._cert_info = orig_cert
        tls_mod._legacy_protocol_supported = orig_alt
        tls_mod._jetzt = orig_jetzt


def produktiv_config(psi_api_key: str | None = None):
    """Die Konfiguration wie in app._run_audit, ohne Umgebung."""
    from webaudit.config import Config
    config = Config(max_pages=MAX_PAGES, user_agent=USER_AGENT,
                    nur_oeffentliche_ziele=False)
    config.psi_api_key = psi_api_key
    return config


def _zusatz(client, ergebnis) -> None:
    """Holt Adressen nach, die kommende Prüfungen brauchen."""
    from bs4 import BeautifulSoup

    base = ergebnis.target.rstrip("/")
    host = up.urlparse(base).hostname or ""
    urls: list[str] = [base + p for p in ZUSATZPFADE]
    for seite_url in ergebnis.pages:
        seite = client.get(seite_url)
        soup = BeautifulSoup(seite.html or "", "html.parser")
        for a in soup.find_all("a", href=True):
            ziel = up.urljoin(seite_url, a["href"]).split("#")[0]
            if (up.urlparse(ziel).hostname or "").removeprefix("www.") == \
                    host.removeprefix("www.") and \
                    not re.search(r"\.(jpe?g|png|gif|webp|pdf|zip|mp4)$", ziel, re.I):
                urls.append(ziel)
        # Stylesheets: für die Prüfung auf feste Breiten im echten CSS
        for link in soup.find_all("link", href=True):
            rel = " ".join(link.get("rel") or []).lower()
            if "stylesheet" in rel:
                urls.append(up.urljoin(seite_url, link["href"]))
    gesehen: set[str] = set()
    for url in urls:
        if url in gesehen or len(gesehen) >= 120:
            continue
        gesehen.add(url)
        client.get(url)
    # Soft-404: wohin führt eine nicht existierende Seite ohne Weiterleitung?
    client.get(base + "/diese-seite-existiert-sicher-nicht-9x7",
               allow_redirects=False)


def aufnehmen(ziel: str, pfad: Path, *, ergaenzen: bool = False) -> Band:
    from webaudit.http import Client
    from webaudit.scanner import scan

    band = Band.laden(pfad) if ergaenzen and pfad.exists() else Band()
    with abspielen(band, live=True):
        ergebnis = scan(ziel, produktiv_config())
        _zusatz(Client(produktiv_config()), ergebnis)
    jetzt = dt.datetime.now().isoformat(timespec="seconds")
    band.meta.setdefault("aufgenommen", jetzt)
    if ergaenzen:
        band.meta.setdefault("ergaenzt", []).append(jetzt)
    band.meta["ziel"] = ziel
    band.speichern(pfad)
    return band


if __name__ == "__main__":
    args = sys.argv[1:]
    erg = "--ergaenzen" in args
    args = [a for a in args if a != "--ergaenzen"]
    if len(args) != 2:
        sys.exit(__doc__)
    b = aufnehmen(args[0], Path(args[1]), ergaenzen=erg)
    print(f"{len(b.http)} HTTP-Antworten, {len(b.dns_txt)} DNS-TXT, "
          f"{len(b.tls)} TLS → {args[1]}")
