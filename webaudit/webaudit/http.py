"""HTTP-Layer: höflicher, gecachter Client mit Rate-Limit."""
from __future__ import annotations

import re
import time
import urllib.parse as urlparse
from typing import Any

import ipaddress
import socket

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .config import Config
from .models import Page



def _kann_brotli() -> bool:
    try:
        import brotli  # noqa: F401
        return True
    except ImportError:
        try:
            import brotlicffi  # noqa: F401
            return True
        except ImportError:
            return False


# Brotli nur anbieten, wenn urllib3 es auch entpacken kann. Sonst liefern
# LiteSpeed und Cloudflare br-komprimierte Antworten, und jede Prüfung sieht
# Binärsalat statt HTML – ohne Titel, ohne Plugins, ohne Fehlermeldung.
_ACCEPT_ENCODING = "gzip, deflate, br" if _kann_brotli() else "gzip, deflate"


class ZielNichtErlaubt(ValueError):
    """Das Ziel zeigt auf eine nicht öffentlich routbare Adresse."""


def _ist_oeffentlich(host: str) -> bool:
    """Löst den Host auf und verlangt öffentlich routbare Adressen."""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    for info in infos:
        adresse = ipaddress.ip_address(info[4][0])
        if not adresse.is_global or adresse.is_multicast:
            return False
    return True


def pruefe_ziel(url: str) -> None:
    """Wirft ZielNichtErlaubt, wenn die URL ins private Netz zeigt.

    Wird vor jedem Request geprüft, nicht nur beim Start: Eine öffentliche
    Adresse kann per Weiterleitung auf 127.0.0.1 oder ins interne Netz
    verweisen. Ohne diese Prüfung wäre jeder Scan ein Werkzeug, um fremde
    Netze von innen abzuklopfen.
    """
    host = urlparse.urlparse(url).hostname or ""
    if not host or not _ist_oeffentlich(host):
        raise ZielNichtErlaubt(f"Ziel nicht erlaubt: {host or url}")



class Client:
    """Dünner Wrapper um requests mit Cache, Delay und Fehler-Handling."""

    def __init__(self, config: Config):
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": config.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
            "Accept-Encoding": _ACCEPT_ENCODING,
        })
        retry = Retry(total=2, backoff_factor=0.4,
                      status_forcelist=[429, 502, 503, 504],
                      allowed_methods=["GET", "HEAD", "POST"])
        adapter = HTTPAdapter(max_retries=retry, pool_maxsize=config.concurrency * 2)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        if not config.verify_tls:
            # Bei bewusst deaktivierter Prüfung nicht bei jedem Request warnen
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        if config.auth.cookie:
            self.session.headers["Cookie"] = config.auth.cookie
        if config.auth.headers:
            self.session.headers.update(config.auth.headers)
        self._cache: dict[str, Page] = {}
        self._last_request = 0.0
        self.request_count = 0
        self._robots_rules: list[str] | None = None

    # ------------------------------------------------------------------ util
    def _throttle(self) -> None:
        wait = self.config.delay - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.monotonic()

    def get(self, url: str, *, use_cache: bool = True, allow_redirects: bool = True,
            stream_limit: int = 3_000_000, method: str = "GET",
            **kwargs: Any) -> Page:
        key = f"{method}:{url}:{allow_redirects}"
        if use_cache and key in self._cache:
            return self._cache[key]
        if self.config.nur_oeffentliche_ziele:
            try:
                pruefe_ziel(url)
            except ZielNichtErlaubt as exc:
                return Page(url=url, status=0, headers={}, html="", elapsed_ms=0.0,
                            bytes=0, error=str(exc))
        self._throttle()
        self.request_count += 1
        started = time.monotonic()
        try:
            resp = self.session.request(
                method, url,
                timeout=self.config.timeout,
                allow_redirects=allow_redirects,
                verify=self.config.verify_tls,
                **kwargs,
            )
            # Auch das Ziel nach Weiterleitungen muss oeffentlich sein.
            if self.config.nur_oeffentliche_ziele and resp.history:
                pruefe_ziel(resp.url)
            elapsed = (time.monotonic() - started) * 1000
            ctype = resp.headers.get("Content-Type", "")
            is_text = any(t in ctype for t in
                          ("text", "json", "xml", "javascript", "ecmascript")) or not ctype
            body = resp.text[:stream_limit] if is_text else ""
            page = Page(
                url=url,
                status=resp.status_code,
                headers={k.lower(): v for k, v in resp.headers.items()},
                html=body,
                elapsed_ms=elapsed,
                bytes=len(resp.content),
                redirects=[r.url for r in resp.history],
                final_url=resp.url,
            )
        except requests.exceptions.SSLError as exc:
            page = Page(url=url, status=0, headers={}, html="", elapsed_ms=0,
                        bytes=0, final_url=url, error=f"TLS-Fehler: {exc}")
        except ZielNichtErlaubt as exc:
            return Page(url=url, status=0, headers={}, html="", elapsed_ms=0.0,
                        bytes=0, error=str(exc))
        except requests.RequestException as exc:
            page = Page(url=url, status=0, headers={}, html="", elapsed_ms=0,
                        bytes=0, final_url=url, error=str(exc))
        if use_cache:
            self._cache[key] = page
        return page

    def head(self, url: str, **kwargs: Any) -> Page:
        page = self.get(url, method="HEAD", **kwargs)
        if page.status in (405, 501) or page.error:
            return self.get(url, **kwargs)
        return page

    def post(self, url: str, data: dict[str, Any] | None = None, **kwargs: Any) -> Page:
        return self.get(url, method="POST", use_cache=False, data=data, **kwargs)

    def json(self, url: str, **kwargs: Any) -> Any:
        page = self.get(url, **kwargs)
        if not page.ok:
            return None
        try:
            import json as _json
            return _json.loads(page.html)
        except Exception:
            return None

    # ---------------------------------------------------------------- robots
    def robots_txt(self, base: str) -> str:
        page = self.get(urlparse.urljoin(base, "/robots.txt"))
        return page.html if page.ok and page.status == 200 else ""

    def allowed(self, url: str, base: str) -> bool:
        """Sehr einfache robots.txt-Auswertung für den eigenen User-Agent."""
        if not self.config.follow_robots:
            return True
        if self._robots_rules is None:
            txt = self.robots_txt(base)
            rules: list[str] = []
            active = False
            for line in txt.splitlines():
                line = line.split("#")[0].strip()
                if not line:
                    continue
                if ":" not in line:
                    continue
                field, _, value = line.partition(":")
                field = field.strip().lower()
                value = value.strip()
                if field == "user-agent":
                    active = value == "*"
                elif field == "disallow" and active and value:
                    rules.append(value)
            self._robots_rules = rules
        path = urlparse.urlparse(url).path or "/"
        return not any(path.startswith(rule) for rule in self._robots_rules)


def normalize_url(url: str) -> str:
    """http(s) ergänzen, Fragment entfernen."""
    url = url.strip()
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    parsed = urlparse.urlsplit(url)
    return urlparse.urlunsplit((parsed.scheme, parsed.netloc,
                                parsed.path or "/", parsed.query, ""))


def same_host(a: str, b: str) -> bool:
    ha = urlparse.urlparse(a).netloc.lower().removeprefix("www.")
    hb = urlparse.urlparse(b).netloc.lower().removeprefix("www.")
    return ha == hb


def origin(url: str) -> str:
    p = urlparse.urlparse(url)
    return f"{p.scheme}://{p.netloc}"
