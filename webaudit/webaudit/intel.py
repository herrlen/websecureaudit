"""Versions- und Schwachstellen-Intelligenz.

Nutzt öffentliche, kostenlose APIs (kein Key nötig):
  * api.wordpress.org  – aktuelle Core-/Plugin-/Theme-Versionen
  * api.osv.dev        – Schwachstellen für npm-/Composer-Pakete
  * endoflife.date     – Support-Ende von PHP, nginx, Apache, Node …

Fällt auf eine mitgelieferte Offline-Baseline zurück, wenn kein Netz da ist.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from .http import Client

# Offline-Baseline (Stand: Mitte 2026). Wird bei Netzzugriff überschrieben.
BASELINE = {
    "wordpress": "6.8.2",
    "woocommerce": "9.9.0",
    "php_supported_min": "8.2",
    "php_eol": {
        "5.6": "2018-12-31", "7.0": "2019-01-10", "7.1": "2019-12-01",
        "7.2": "2020-11-30", "7.3": "2021-12-06", "7.4": "2022-11-28",
        "8.0": "2023-11-26", "8.1": "2025-12-31", "8.2": "2026-12-31",
        "8.3": "2027-12-31", "8.4": "2028-12-31",
    },
    "libraries": {
        # empfohlene Mindestversion (unterhalb: bekannte CVEs / EOL)
        "jquery": "3.7.1",
        "bootstrap": "5.3.3",
        "lodash": "4.17.21",
        "moment": "2.30.1",       # zusätzlich: deprecated
        "axios": "1.7.7",
        "vue": "3.4.0",
        "react": "18.3.1",
        "swiper": "11.0.0",
        "slick-carousel": "1.8.1",
        "font-awesome": "6.5.0",
        "fancybox": "5.0.0",
        "gsap": "3.12.5",
    },
    "deprecated": {
        "moment": "moment.js ist deprecated – Migration zu date-fns, Day.js oder Temporal",
        "jquery-migrate": "jQuery Migrate im Produktivbetrieb deutet auf veralteten Code hin",
        "slick-carousel": "slick ist unmaintained – Ersatz: Splide oder Swiper",
        "fancybox": "fancybox v3 ist EOL",
    },
}


def parse_version(v: str | None) -> tuple[int, ...]:
    if not v:
        return ()
    parts = re.findall(r"\d+", v)[:4]
    return tuple(int(p) for p in parts)


def is_older(current: str | None, latest: str | None) -> bool:
    cv, lv = parse_version(current), parse_version(latest)
    if not cv or not lv:
        return False
    length = max(len(cv), len(lv))
    cv += (0,) * (length - len(cv))
    lv += (0,) * (length - len(lv))
    return cv < lv


def version_gap(current: str | None, latest: str | None) -> str:
    """'major' | 'minor' | 'patch' | '' – wie weit hinterher?"""
    cv, lv = parse_version(current), parse_version(latest)
    if not cv or not lv or not is_older(current, latest):
        return ""
    if lv[0] > cv[0]:
        return "major"
    if len(lv) > 1 and len(cv) > 1 and lv[1] > cv[1]:
        return "minor"
    return "patch"


@dataclass
class Vuln:
    id: str
    summary: str
    severity: str
    fixed: str | None = None
    url: str = ""


class Intel:
    """Sammelt Versions-Fakten aus öffentlichen Quellen (mit Cache)."""

    def __init__(self, client: Client, enabled: bool = True):
        self.client = client
        self.enabled = enabled
        self.online = False
        self._notes: list[str] = []

    # -------------------------------------------------------------- WordPress
    @lru_cache(maxsize=1)
    def latest_wordpress(self) -> str:
        if self.enabled:
            data = self.client.json(
                "https://api.wordpress.org/core/version-check/1.7/")
            if isinstance(data, dict) and data.get("offers"):
                self.online = True
                return data["offers"][0].get("current", BASELINE["wordpress"])
        return BASELINE["wordpress"]

    @lru_cache(maxsize=1)
    def wp_versionsstatus(self) -> dict[str, str]:
        """Status jeder WordPress-Version: latest, outdated oder insecure.

        Quelle ist WordPress.org selbst. Damit lässt sich sagen, ob ein
        älterer Zweig noch Sicherheitsupdates bekommt – und ob die
        installierte Version darin die neueste ist.
        """
        if self.enabled:
            data = self.client.json("https://api.wordpress.org/core/stable-check/1.0/")
            if isinstance(data, dict) and data:
                return {str(k): str(v) for k, v in data.items()}
        return {}

    @lru_cache(maxsize=256)
    def latest_wp_plugin(self, slug: str) -> dict[str, Any] | None:
        if not self.enabled:
            return None
        data = self.client.json(
            f"https://api.wordpress.org/plugins/info/1.0/{slug}.json")
        if isinstance(data, dict) and data.get("version"):
            self.online = True
            return {
                "version": data.get("version"),
                "name": data.get("name", slug),
                "last_updated": data.get("last_updated", ""),
                "tested": data.get("tested", ""),
                "active_installs": data.get("active_installs", 0),
                "closed": bool(data.get("closed")),
            }
        return None

    @lru_cache(maxsize=64)
    def latest_wp_theme(self, slug: str) -> str | None:
        if not self.enabled:
            return None
        data = self.client.json(
            "https://api.wordpress.org/themes/info/1.1/"
            f"?action=theme_information&request[slug]={slug}")
        if isinstance(data, dict) and data.get("version"):
            self.online = True
            return data["version"]
        return None

    # -------------------------------------------------------------------- OSV
    @lru_cache(maxsize=256)
    def osv_query(self, package: str, version: str,
                  ecosystem: str = "npm") -> tuple[Vuln, ...]:
        if not self.enabled or not version:
            return ()
        import json as _json
        payload = _json.dumps({
            "package": {"name": package, "ecosystem": ecosystem},
            "version": version,
        })
        page = self.client.get(
            "https://api.osv.dev/v1/query", method="POST", use_cache=True,
            data=payload, headers={"Content-Type": "application/json"})
        if not page.ok:
            return ()
        try:
            data = _json.loads(page.html)
        except Exception:
            return ()
        self.online = True
        out: list[Vuln] = []
        for v in (data.get("vulns") or [])[:12]:
            sev = "unknown"
            for s in v.get("severity", []) or []:
                sev = s.get("score", sev)
            db = v.get("database_specific") or {}
            sev = db.get("severity", sev)
            fixed = None
            for aff in v.get("affected", []) or []:
                for rng in aff.get("ranges", []) or []:
                    for ev in rng.get("events", []) or []:
                        if ev.get("fixed"):
                            fixed = ev["fixed"]
            out.append(Vuln(
                id=v.get("id", "?"),
                summary=(v.get("summary") or v.get("details", ""))[:220],
                severity=str(sev).lower(),
                fixed=fixed,
                url=f"https://osv.dev/vulnerability/{v.get('id', '')}",
            ))
        return tuple(out)

    # ----------------------------------------------------------- endoflife.date
    @lru_cache(maxsize=32)
    def eol_cycles(self, product: str) -> tuple[dict[str, Any], ...]:
        if not self.enabled:
            return ()
        data = self.client.json(f"https://endoflife.date/api/{product}.json")
        if isinstance(data, list):
            self.online = True
            return tuple(data)
        return ()

    def eol_for(self, product: str, version: str | None) -> dict[str, Any] | None:
        if not version:
            return None
        cycles = self.eol_cycles(product)
        parts = parse_version(version)
        # Manche Feeds führen Zyklen als "8.2", andere als "10" – beides prüfen.
        keys = [".".join(str(p) for p in parts[:2])] if len(parts) >= 2 else []
        if parts:
            keys.append(str(parts[0]))
        for key in keys:
            for cycle in cycles:
                if str(cycle.get("cycle")) == key:
                    return cycle
        short = keys[0] if keys else ""
        if product == "php":
            eol = BASELINE["php_eol"].get(short)
            if eol:
                return {"cycle": short, "eol": eol, "_source": "baseline"}
        return None

    def notes(self) -> list[str]:
        if not self.enabled:
            return ["Externe Versionsabfragen deaktiviert (--no-intel) – "
                    "es wurde die mitgelieferte Offline-Baseline verwendet."]
        if not self.online:
            return ["Keine externen Versionsdaten erreichbar – Ergebnisse aus "
                    "der Offline-Baseline (ggf. veraltet)."]
        return self._notes
