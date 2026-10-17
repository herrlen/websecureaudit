"""Reichweitenmessung über die eigene Domain – Matomo hinter einem Proxy.

Warum überhaupt ein Proxy? Die Matomo-Installation liegt unter einer
anderen Domain (`analytics.klatxt.de`) und in einem anderen mittwald-Projekt;
ein Virtualhost `analytics.websecureaudit.de` auf dieselbe App ist deshalb
nicht möglich. Ohne Proxy stünde im Netzwerk-Tab jeder Besucherin eine
fremde Domain, Inhaltsblocker würden einen erheblichen Teil der Messungen
schlucken, und die Datenschutzerklärung müsste eine Drittanbieter-Verbindung
ausweisen, die es sachlich gar nicht gibt – Betreiber und Server sind
dieselben.

Deshalb geht der Zähler über `/stat` und `/stat.js` auf dieser Domain. Der
Browser spricht nur mit uns, und wir reichen serverseitig weiter.

**Cookielos, mit gekürzter Adresse.** `disableCookies` im Zähler heißt: Es
wird nichts auf dem Endgerät gespeichert oder ausgelesen, § 25 TDDDG greift
also nicht und es braucht kein Einwilligungsbanner. Die IP kürzen wir
**hier**, bevor sie Matomo überhaupt erreicht – nicht erst in Matomos
eigener Anonymisierung. Der Unterschied ist wesentlich: So hängt die Zusage
aus der Datenschutzerklärung nicht an einer Einstellung, die jemand später
in der Oberfläche umstellen kann.

Der Preis der Cookiefreiheit: Wiederkehrende Besucher werden teilweise als
neu gezählt. Das ist bekannt und gewollt – ein Banner, das drei Viertel
wegklicken, misst am Ende weniger.

Ohne `MATOMO_URL`, `MATOMO_SITE_ID` und `MATOMO_TOKEN` in der Umgebung ist
alles hier still: kein Zähler im HTML, keine Route, kein Fehler.
"""
from __future__ import annotations

import ipaddress
import logging
import os
import re
import threading
import time
import urllib.parse
import urllib.request

_LOG = logging.getLogger("websecureaudit.matomo")

# Wie lange die ausgelieferte matomo.js im Speicher bleibt. Sie ändert sich
# nur bei einem Matomo-Update; einmal am Tag nachfragen reicht.
JS_CACHE_SEKUNDEN = 24 * 3600
# Kurz gehalten: Ist Matomo langsam oder weg, darf das keinen Arbeiterthread
# binden. Eine verlorene Messung ist folgenlos, eine hängende Seite nicht.
ZEITLIMIT = 4.0

_js_inhalt: bytes | None = None
_js_geholt: float = 0.0
_js_sperre = threading.Lock()


def _url() -> str:
    return (os.getenv("MATOMO_URL") or "").rstrip("/")


def site_id() -> str:
    return os.getenv("MATOMO_SITE_ID") or ""


def aktiv() -> bool:
    """Alles drei nötig: Ohne Token dürfte der Proxy die Adresse nicht setzen,
    und dann trüge jede Messung die IP unseres Servers."""
    return bool(_url() and site_id() and os.getenv("MATOMO_TOKEN"))


def ip_kuerzen(ip: str) -> str:
    """Kürzt die Adresse, bevor sie den eigenen Server verlässt.

    IPv4 auf zwei Bytes, IPv6 auf die ersten 48 Bit. Beides lässt eine grobe
    Verortung nach Land zu und macht die Adresse als Kennzeichen einer Person
    unbrauchbar.
    """
    try:
        adresse = ipaddress.ip_address(ip.strip())
    except ValueError:
        return ""
    if adresse.version == 4:
        teile = str(adresse).split(".")
        return f"{teile[0]}.{teile[1]}.0.0"
    netz = ipaddress.ip_network(f"{adresse}/48", strict=False)
    return str(netz.network_address)


def js() -> bytes | None:
    """Der Zähler selbst, von uns ausgeliefert statt von Matomo.

    Zwischengespeichert, damit nicht jeder Seitenaufruf eine zweite Anfrage
    nach sich zieht.
    """
    global _js_inhalt, _js_geholt
    if not aktiv():
        return None
    with _js_sperre:
        frisch = _js_inhalt is not None and (time.time() - _js_geholt) < JS_CACHE_SEKUNDEN
        if frisch:
            return _js_inhalt
        try:
            anfrage = urllib.request.Request(
                f"{_url()}/matomo.js",
                headers={"User-Agent": "websecureaudit-proxy"})
            with urllib.request.urlopen(anfrage, timeout=ZEITLIMIT) as antwort:
                _js_inhalt = antwort.read()
                _js_geholt = time.time()
        except Exception as fehler:  # noqa: BLE001
            # Kein Zähler ist besser als eine kaputte Seite.
            _LOG.warning("matomo.js nicht erreichbar: %s", fehler)
            return _js_inhalt          # notfalls der alte Stand, sonst None
    return _js_inhalt


# Vom Browser gesendete Werte, die der Proxy niemals durchreicht: Sie würden
# die Zuordnung oder die Adresse überschreiben, und beides bestimmen wir.
# Seit 2026-10-17 gilt zusätzlich eine Positivliste (ERLAUBT): Der Proxy
# hängt unser Token an, und mit dem Token nimmt Matomo auch Werte an, die
# sonst nur ein Administrator setzen darf – Besucher-ID (cid), Ort
# (country, region, city, lat, long), Zeitpunkt (cdt), User-Agent (ua).
GESPERRT = {"token_auth", "cip", "idsite", "cdt", "cdt_utc", "cid", "uid",
            "country", "region", "city", "lat", "long", "ua", "force_api_session"}

# Was der Zähler im Browser tatsächlich schickt (Matomo-Tracking-API).
ERLAUBT = {
    "action_name", "url", "urlref", "rand", "apiv", "h", "m", "s", "res",
    "pv_id", "pf_net", "pf_srv", "pf_tfr", "pf_dm1", "pf_dm2", "pf_onl",
    "ca", "e_c", "e_a", "e_n", "e_v", "link", "download", "search",
    "search_cat", "search_count", "send_image", "ping", "c_n", "c_p", "c_t",
    "c_i", "c_e", "uadata", "cs",
}
_DIMENSION = re.compile(r"^dimension\d{1,3}$")

MAX_WERT = 2048          # Zeichen je Wert
MAX_GESAMT = 8192        # Bytes je weitergereichtem Aufruf
# Einfache Grenze je (ungekürzter) Adresse und insgesamt, im Speicher: Der
# Proxy soll niemandem erlauben, Matomo mit unserem Token zu fluten.
JE_ADRESSE_PRO_MINUTE = 60
GESAMT_PRO_MINUTE = 1200

_grenze_sperre = threading.Lock()
_aufrufe: dict[str, list[float]] = {}
_alle: list[float] = []


def _zu_viele(ip: str) -> bool:
    jetzt = time.monotonic()
    with _grenze_sperre:
        _alle[:] = [t for t in _alle if jetzt - t < 60]
        eigene = [t for t in _aufrufe.get(ip, []) if jetzt - t < 60]
        if len(_alle) >= GESAMT_PRO_MINUTE or len(eigene) >= JE_ADRESSE_PRO_MINUTE:
            _aufrufe[ip] = eigene
            return True
        eigene.append(jetzt)
        _aufrufe[ip] = eigene
        _alle.append(jetzt)
        if len(_aufrufe) > 10000:          # nicht unbegrenzt wachsen
            for alt in [k for k, v in _aufrufe.items() if not v or jetzt - v[-1] >= 60]:
                del _aufrufe[alt]
        return False


def _erlaubt(schluessel: str) -> bool:
    return (schluessel in ERLAUBT or bool(_DIMENSION.match(schluessel))) \
        and schluessel not in GESPERRT


def zaehlen(params: dict[str, str], ip: str) -> None:
    """Reicht einen Messaufruf an Matomo weiter. Wirft nie."""
    if not aktiv():
        return
    daten = {k: str(v)[:MAX_WERT] for k, v in params.items()
             if k and not k.startswith("_") and _erlaubt(k)}
    if not daten:
        return
    if len(urllib.parse.urlencode(daten)) > MAX_GESAMT:
        return
    if _zu_viele(ip or "-"):
        return
    daten["idsite"] = site_id()
    daten["rec"] = "1"
    gekuerzt = ip_kuerzen(ip)
    if gekuerzt:
        daten["cip"] = gekuerzt
    daten["token_auth"] = os.getenv("MATOMO_TOKEN", "")
    try:
        anfrage = urllib.request.Request(
            f"{_url()}/matomo.php",
            data=urllib.parse.urlencode(daten).encode("ascii"),
            headers={"User-Agent": (params.get("_ua") or "websecureaudit-proxy")[:512],
                     "Content-Type": "application/x-www-form-urlencoded"})
        urllib.request.urlopen(anfrage, timeout=ZEITLIMIT).read(1)
    except Exception as fehler:  # noqa: BLE001
        _LOG.warning("Messaufruf nicht zugestellt: %s", fehler)


def schnipsel() -> str:
    """Das Stück HTML für die Seiten. Leer, solange nichts eingerichtet ist.

    `disableCookies` und `setDoNotTrack` stehen **vor** `trackPageView` –
    sonst liefe der erste Aufruf noch mit Cookie.
    """
    if not aktiv():
        return ""
    return (
        "<script>"
        "var _paq=window._paq=window._paq||[];"
        "_paq.push(['disableCookies']);"
        "_paq.push(['setDoNotTrack',true]);"
        "_paq.push(['setSecureCookie',true]);"
        "_paq.push(['trackPageView']);"
        "_paq.push(['enableLinkTracking']);"
        "(function(){"
        "_paq.push(['setTrackerUrl','/stat']);"
        f"_paq.push(['setSiteId','{site_id()}']);"
        "var d=document,g=d.createElement('script'),"
        "s=d.getElementsByTagName('script')[0];"
        "g.async=true;g.src='/stat.js';s.parentNode.insertBefore(g,s);"
        "})();"
        "</script>")
