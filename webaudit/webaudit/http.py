"""HTTP-Layer: höflicher, gecachter Client mit Rate-Limit."""
from __future__ import annotations

import ipaddress
import re
import socket
import time
import urllib.parse as urlparse
from dataclasses import dataclass, field
from typing import Any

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

# Weiterleitungen folgt der Client selbst, damit jeder Schritt einzeln geprüft
# wird – auf das Ziel und darauf, ob Zugangsdaten mitgehen dürfen.
MAX_WEITERLEITUNGEN = 5
_WEITERLEITUNG = {301, 302, 303, 307, 308}

# Mit nur_oeffentliche_ziele: nur Web-Schemata auf ihren Standardports.
# Sonst taugte der Scanner als Portscanner (https://ziel:22/, :6379 …).
ERLAUBTE_SCHEMATA = {"http", "https"}
ERLAUBTE_PORTS = {80, 443}

# NAT64 bettet eine IPv4-Adresse in IPv6 ein; entscheidend ist die IPv4.
_NAT64 = (ipaddress.ip_network("64:ff9b::/96"),
          ipaddress.ip_network("64:ff9b:1::/48"))


class ZielNichtErlaubt(ValueError):
    """Das Ziel zeigt auf eine nicht öffentlich routbare Adresse."""


def adresse_erlaubt(adresse: str | ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """True nur für öffentlich routbare Unicast-Adressen.

    Gesperrt: privat, Loopback, Link-Local (auch 169.254.169.254, die
    Metadaten-Adresse der Cloud-Anbieter), CGNAT 100.64/10, Multicast,
    reserviert, unspezifiziert – und dieselben Netze, wenn sie in IPv6
    eingebettet sind (IPv4-mapped, NAT64, 6to4, Teredo, IPv4-kompatibel).
    """
    if isinstance(adresse, str):
        try:
            adresse = ipaddress.ip_address(adresse.split("%", 1)[0])
        except ValueError:
            return False
    if adresse.version == 6:
        if adresse.ipv4_mapped is not None:
            return adresse_erlaubt(adresse.ipv4_mapped)
        for netz in _NAT64:
            if adresse in netz:
                return adresse_erlaubt(ipaddress.IPv4Address(int(adresse) & 0xFFFFFFFF))
        if adresse.sixtofour is not None:
            return adresse_erlaubt(adresse.sixtofour)
        if adresse.teredo is not None:
            return all(adresse_erlaubt(a) for a in adresse.teredo)
        if int(adresse) >> 32 == 0:      # ::a.b.c.d, ::1, ::
            return False
    if (adresse.is_private or adresse.is_loopback or adresse.is_link_local
            or adresse.is_multicast or adresse.is_reserved
            or adresse.is_unspecified):
        return False
    return adresse.is_global


def aufloesen(host: str, port: int = 443) -> list[str]:
    """Löst den Host einmal auf und liefert die geprüften Adressen.

    Ist auch nur eine Adresse nicht öffentlich, gilt das ganze Ziel als
    gesperrt – sonst entschiede der Zufall der Reihenfolge.
    """
    if not host:
        raise ZielNichtErlaubt("Ziel ohne Host")
    try:
        infos = socket.getaddrinfo(host.strip("[]"), port,
                                   type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError, OSError):
        raise ZielNichtErlaubt(f"Ziel nicht auflösbar: {host}")
    adressen: list[str] = []
    for info in infos:
        ip = str(info[4][0]).split("%", 1)[0]
        if not adresse_erlaubt(ip):
            raise ZielNichtErlaubt(f"Ziel nicht erlaubt: {host}")
        if ip not in adressen:
            adressen.append(ip)
    if not adressen:
        raise ZielNichtErlaubt(f"Ziel nicht auflösbar: {host}")
    return adressen


def _schema_und_port(url: str) -> tuple[str, str, int]:
    teile = urlparse.urlsplit(url)
    schema = (teile.scheme or "").lower()
    try:
        port = teile.port
    except ValueError:
        raise ZielNichtErlaubt(f"Ungültiger Port: {url}")
    if schema not in ERLAUBTE_SCHEMATA:
        raise ZielNichtErlaubt(f"Schema nicht erlaubt: {schema or url}")
    port = port or (443 if schema == "https" else 80)
    if port not in ERLAUBTE_PORTS:
        raise ZielNichtErlaubt(f"Port nicht erlaubt: {port}")
    return schema, (teile.hostname or ""), port


def pruefe_ziel(url: str) -> list[str]:
    """Wirft ZielNichtErlaubt, wenn die URL ins private Netz zeigt.

    Prüft Schema (http/https), Port (80/443) und jede aufgelöste Adresse.
    Liefert die geprüften Adressen. Der Client prüft so vor jedem Request
    und vor jedem Weiterleitungsschritt; die Verbindung geht dann an genau
    die geprüfte Adresse (`_GepinnterAdapter`), damit eine zweite
    DNS-Antwort (DNS-Rebinding) nicht doch ins interne Netz führt.
    """
    _schema, host, port = _schema_und_port(url)
    if not host:
        raise ZielNichtErlaubt(f"Ziel nicht erlaubt: {url}")
    return aufloesen(host, port)


class _GepinnterAdapter(HTTPAdapter):
    """Verbindet zur einmal aufgelösten und geprüften Adresse.

    Die URL des Requests bleibt unverändert – Cookies, Host-Header und
    Zertifikatsprüfung beziehen sich weiter auf den Namen. Nur der Socket
    geht an die IP; SNI und Hostnamen-Abgleich laufen über server_hostname.
    """

    def get_connection_with_tls_context(self, request, verify, proxies=None,
                                        cert=None):
        schema, host, port = _schema_und_port(request.url)
        ip = aufloesen(host, port)[0]
        _host_params, pool_kwargs = self.build_connection_pool_key_attributes(
            request, verify, cert)
        pool_kwargs = dict(pool_kwargs)
        if schema == "https":
            pool_kwargs["server_hostname"] = host
        netloc = urlparse.urlsplit(request.url).netloc.rsplit("@", 1)[-1]
        request.headers["Host"] = netloc
        return self.poolmanager.connection_from_host(
            ip, port=port, scheme=schema, pool_kwargs=pool_kwargs)


def origin_schluessel(url: str) -> str:
    """scheme://host:port in Kleinschrift, Standardport ausgeschrieben."""
    teile = urlparse.urlsplit(url or "")
    schema = (teile.scheme or "").lower()
    host = (teile.hostname or "").lower().rstrip(".")
    try:
        port = teile.port
    except ValueError:
        return ""
    port = port or {"https": 443, "http": 80}.get(schema, 0)
    if not schema or not host:
        return ""
    return f"{schema}://{host}:{port}"


@dataclass
class Zugang:
    """Zugangsdaten, die nur an einen Origin gehen.

    `origin=None` heißt: der Origin des Scan-Ziels (config.target) zum
    Zeitpunkt des Requests. `pfad` begrenzt zusätzlich auf ein Pfadpräfix.
    """

    origin: str | None = None
    pfad: str = ""
    headers: dict[str, str] = field(default_factory=dict)
    basic: tuple[str, str] | None = None
    art: str = ""


class Client:
    """Dünner Wrapper um requests mit Cache, Delay und Fehler-Handling.

    Zugangsdaten (Basic-Auth, Cookie, eigene Header, Shopify-Token) hängen
    nie an der Session, sondern werden je Request und je
    Weiterleitungsschritt nur dann gesetzt, wenn der Origin genau passt.
    Externe Links, Fremd-Assets, Formularziele, PageSpeed und Intel-Abrufe
    sehen sie nie. Fremde Origins laufen zudem über eine eigene Session,
    damit auch die Cookies aus der Anmeldung beim Ziel bleiben.
    """

    def __init__(self, config: Config, mit_zugang: bool = True):
        self.config = config
        self.session = self._neue_session()
        self._fremd = self._neue_session()
        if not config.verify_tls:
            # Bei bewusst deaktivierter Prüfung nicht bei jedem Request warnen
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        self.zugaenge: list[Zugang] = []
        if mit_zugang and (config.auth.cookie or config.auth.headers):
            headers = dict(config.auth.headers or {})
            if config.auth.cookie:
                headers["Cookie"] = config.auth.cookie
            self.zugaenge.append(Zugang(headers=headers, art="config"))
        self._cache: dict[str, Page] = {}
        self._last_request = 0.0
        self.request_count = 0
        self._robots_rules: list[str] | None = None

    def _neue_session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update({
            "User-Agent": self.config.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
            "Accept-Encoding": _ACCEPT_ENCODING,
        })
        retry = Retry(total=2, backoff_factor=0.4,
                      status_forcelist=[429, 502, 503, 504],
                      allowed_methods=["GET", "HEAD", "POST"],
                      redirect=False)
        if self.config.nur_oeffentliche_ziele:
            if not hasattr(HTTPAdapter, "get_connection_with_tls_context"):
                # Ohne den Haken liefe der Adapter ungepinnt – lieber gar nicht
                raise RuntimeError("requests >= 2.32.3 nötig (SSRF-Schutz)")
            # Kein Proxy und keine .netrc aus der Umgebung: Beides umginge
            # die gepinnte Verbindung oder brächte fremde Zugangsdaten mit.
            session.trust_env = False
            adapter: HTTPAdapter = _GepinnterAdapter(
                max_retries=retry, pool_maxsize=self.config.concurrency * 2)
        else:
            adapter = HTTPAdapter(max_retries=retry,
                                  pool_maxsize=self.config.concurrency * 2)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session

    # -------------------------------------------------------------- Zugänge
    def ziel_origin(self) -> str:
        return origin_schluessel(self.config.target)

    def zugang_setzen(self, zugang: Zugang) -> None:
        self.zugaenge.append(zugang)

    def zugang_entfernen(self, art: str) -> None:
        self.zugaenge = [z for z in self.zugaenge if z.art != art]

    def _zugang_fuer(self, url: str) -> tuple[dict[str, str], tuple[str, str] | None]:
        ziel = origin_schluessel(url)
        headers: dict[str, str] = {}
        basic = None
        if not ziel:
            return headers, basic
        pfad = urlparse.urlsplit(url).path or "/"
        for zugang in self.zugaenge:
            erwartet = (origin_schluessel(zugang.origin) if zugang.origin
                        else self.ziel_origin())
            if not erwartet or erwartet != ziel:
                continue
            if zugang.pfad and not pfad.startswith(zugang.pfad):
                continue
            headers.update(zugang.headers)
            if zugang.basic:
                basic = zugang.basic
        return headers, basic

    def _session_fuer(self, url: str) -> requests.Session:
        ziel = self.ziel_origin()
        return self.session if ziel and origin_schluessel(url) == ziel \
            else self._fremd

    # ------------------------------------------------------------------ util
    def _throttle(self) -> None:
        wait = self.config.delay - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.monotonic()

    def _senden(self, method: str, url: str, kwargs: dict[str, Any]) -> requests.Response:
        """Ein einzelner Request ohne automatische Weiterleitung.

        Mit nur_oeffentliche_ziele löst `_GepinnterAdapter` den Namen genau
        einmal auf, prüft jede Adresse und verbindet zur geprüften – auch
        bei jedem Weiterleitungsschritt.
        """
        if self.config.nur_oeffentliche_ziele:
            _schema_und_port(url)
        eigene, basic = self._zugang_fuer(url)
        headers = dict(kwargs.pop("headers", None) or {})
        # Aufrufer dürfen keine Zugangsdaten an fremde Origins schmuggeln:
        # Die Zugangs-Header kommen zuletzt und nur bei passendem Origin.
        headers.update(eigene)
        return self._session_fuer(url).request(
            method, url,
            timeout=self.config.timeout,
            allow_redirects=False,
            verify=self.config.verify_tls,
            headers=headers or None,
            auth=basic,
            **kwargs,
        )

    def get(self, url: str, *, use_cache: bool = True, allow_redirects: bool = True,
            stream_limit: int = 3_000_000, method: str = "GET",
            **kwargs: Any) -> Page:
        key = f"{method}:{url}:{allow_redirects}"
        if use_cache and key in self._cache:
            return self._cache[key]
        if self.config.nur_oeffentliche_ziele:
            try:
                _schema_und_port(url)
            except ZielNichtErlaubt as exc:
                return Page(url=url, status=0, headers={}, html="", elapsed_ms=0.0,
                            bytes=0, error=str(exc))
        self._throttle()
        self.request_count += 1
        started = time.monotonic()
        try:
            verlauf: list[str] = []
            aktuell = url
            resp = self._senden(method, aktuell, dict(kwargs))
            while allow_redirects and resp.status_code in _WEITERLEITUNG \
                    and resp.headers.get("Location"):
                if len(verlauf) >= MAX_WEITERLEITUNGEN:
                    raise requests.TooManyRedirects(
                        f"Mehr als {MAX_WEITERLEITUNGEN} Weiterleitungen")
                verlauf.append(resp.url or aktuell)
                aktuell = urlparse.urljoin(resp.url or aktuell,
                                           resp.headers["Location"])
                aktuell = urlparse.urlunsplit(
                    urlparse.urlsplit(aktuell)._replace(fragment=""))
                resp.close()
                naechste = dict(kwargs)
                # Ein Formularrumpf (beim WordPress-Login mit Passwort) geht
                # nie an einen anderen Origin weiter, auch nicht bei 307/308.
                anderer_origin = (origin_schluessel(aktuell)
                                  != origin_schluessel(verlauf[-1]))
                if resp.status_code == 303 or anderer_origin or (
                        resp.status_code in (301, 302) and method == "POST"):
                    if method not in ("GET", "HEAD"):
                        method = "GET"
                    for feld in ("data", "json", "files"):
                        naechste.pop(feld, None)
                    kwargs = naechste
                resp = self._senden(method, aktuell, dict(naechste))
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
                redirects=verlauf,
                # Wie bisher bei requests: die normalisierte URL
                final_url=resp.url or aktuell,
            )
        except ZielNichtErlaubt as exc:
            return Page(url=url, status=0, headers={}, html="", elapsed_ms=0.0,
                        bytes=0, error=str(exc))
        except requests.exceptions.SSLError as exc:
            page = Page(url=url, status=0, headers={}, html="", elapsed_ms=0,
                        bytes=0, final_url=url, error=f"TLS-Fehler: {exc}")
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
