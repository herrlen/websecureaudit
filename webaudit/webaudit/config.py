"""Konfiguration für webaudit."""
from __future__ import annotations

import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

DEFAULT_UA = (
    "Mozilla/5.0 (compatible; webaudit/1.0; +https://example.com/webaudit) "
    "AuditBot"
)


@dataclass
class AuthConfig:
    """Zugangsdaten für authentifizierte Backend-Scans."""

    # none | wordpress_app | wordpress | shopify | cookie | basic
    #
    # wordpress_app ist der empfohlene Weg: ein Anwendungspasswort laesst
    # sich einzeln widerrufen, oeffnet nur die REST-Schnittstelle und nicht
    # das wp-admin, und es funktioniert neben Zwei-Faktor-Anmeldung.
    # `wordpress` mit echtem Passwort bleibt fuer aeltere Installationen.
    mode: str = "none"
    username: str | None = None
    password: str | None = None
    app_password: str | None = None      # WordPress-Anwendungspasswort
    login_url: str | None = None
    cookie: str | None = None            # roher Cookie-Header
    headers: dict[str, str] = field(default_factory=dict)
    shopify_shop: str | None = None      # meinshop.myshopify.com
    shopify_token: str | None = None     # Admin API Access Token
    shopify_api_version: str = "2024-10"

    @classmethod
    def from_env(cls, base: "AuthConfig | None" = None) -> "AuthConfig":
        cfg = base or cls()
        cfg.app_password = os.getenv("WEBAUDIT_APP_PASS", cfg.app_password)
        cfg.username = os.getenv("WEBAUDIT_USER", cfg.username)
        cfg.password = os.getenv("WEBAUDIT_PASS", cfg.password)
        cfg.cookie = os.getenv("WEBAUDIT_COOKIE", cfg.cookie)
        cfg.shopify_token = os.getenv("SHOPIFY_ADMIN_TOKEN", cfg.shopify_token)
        cfg.shopify_shop = os.getenv("SHOPIFY_SHOP", cfg.shopify_shop)
        if cfg.mode == "none":
            if cfg.shopify_token:
                cfg.mode = "shopify"
            elif cfg.username and cfg.app_password:
                cfg.mode = "wordpress_app"
            elif cfg.username and cfg.password:
                cfg.mode = "wordpress"
            elif cfg.cookie:
                cfg.mode = "cookie"
        return cfg


@dataclass
class RateCard:
    """Stundensätze für die Kostenindikation (EUR, netto).

    Seit 1.20 gilt ein Satz für alles (`stundensatz`, Umgebung
    WEBAUDIT_STUNDENSATZ). Die Rollen-Sätze greifen nur mit
    `rollen_saetze: true` – dann weist der Bericht sie einzeln aus. Alte
    Archive ohne `stundensatz` rechnen weiter mit ihren Rollen-Sätzen.
    """

    currency: str = "EUR"
    stundensatz: float = 85.0
    rollen_saetze: bool = False
    pm_zuschlag_min: float = 0.12   # Projektmanagement und QA
    pm_zuschlag_max: float = 0.15
    dev_backend: float = 110.0
    dev_frontend: float = 100.0
    devops: float = 125.0
    seo: float = 95.0
    pm: float = 115.0
    default: float = 105.0
    # Anteil, der durch Claude-Automatisierung eingespart werden kann
    automation_discount: float = 0.55
    contingency: float = 0.15    # Risikozuschlag auf die Gesamtsumme

    def rate_for(self, tags: list[str]) -> float:
        if not self.rollen_saetze:
            return self.stundensatz
        mapping = {
            "backend": self.dev_backend,
            "frontend": self.dev_frontend,
            "devops": self.devops,
            "seo": self.seo,
            "pm": self.pm,
        }
        for tag in tags:
            if tag in mapping:
                return mapping[tag]
        return self.default


@dataclass
class Config:
    target: str = ""
    max_pages: int = 12
    timeout: float = 20.0
    delay: float = 0.3               # Sekunden zwischen Requests (höflich)
    concurrency: int = 4
    user_agent: str = DEFAULT_UA
    verify_tls: bool = True
    # Standardmaessig nur oeffentlich routbare Ziele. Fuer Scans gegen
    # localhost (Tests, eigene Staging-Umgebung) bewusst abschaltbar.
    nur_oeffentliche_ziele: bool = False
    follow_robots: bool = True
    check_exposed_paths: bool = True
    check_external_intel: bool = True   # wordpress.org / OSV / endoflife.date
    check_broken_links: bool = True
    max_link_checks: int = 25
    psi_api_key: str | None = None      # PageSpeed Insights (optional)
    locale: str = "de"
    auth: AuthConfig = field(default_factory=AuthConfig)
    rates: RateCard = field(default_factory=RateCard)
    output_dir: str = "webaudit-report"
    ignore: list[str] = field(default_factory=list)   # Finding-IDs ignorieren

    @classmethod
    def load(cls, path: str | Path | None = None, **overrides: Any) -> "Config":
        data: dict[str, Any] = {}
        if path:
            p = Path(path)
            if p.exists():
                if yaml is None:
                    raise RuntimeError("PyYAML wird für Config-Dateien benötigt")
                data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        auth_data = data.pop("auth", {}) or {}
        rates_data = data.pop("rates", {}) or {}

        def clean(values: dict, target: type) -> dict:
            """Nur bekannte Felder übernehmen; leere YAML-Schlüssel (None)
            überschreiben keine Defaults von Sammeltypen."""
            fields = target.__dataclass_fields__
            out = {}
            for key, value in (values or {}).items():
                if key not in fields:
                    continue
                if value is None and fields[key].default is not None:
                    continue          # z.B. `ignore:` ohne Wert
                out[key] = value
            return out

        cfg = cls(**clean(data, cls))
        cfg.auth = AuthConfig(**clean(auth_data, AuthConfig))
        cfg.rates = RateCard(**clean(rates_data, RateCard))
        if os.getenv("WEBAUDIT_STUNDENSATZ"):
            cfg.rates.stundensatz = float(os.environ["WEBAUDIT_STUNDENSATZ"])
        if cfg.ignore is None:
            cfg.ignore = []
        if cfg.auth.headers is None:
            cfg.auth.headers = {}
        for key, value in overrides.items():
            if value is not None and key in cls.__dataclass_fields__:
                setattr(cfg, key, value)
        cfg.auth = AuthConfig.from_env(cfg.auth)
        cfg.psi_api_key = cfg.psi_api_key or os.getenv("PSI_API_KEY")
        return cfg

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        # Keine Secrets in den Report schreiben
        d["auth"] = {"mode": self.auth.mode, "shopify_shop": self.auth.shopify_shop}
        # Der PSI-Schluessel stand bis 1.19 in jeder abgelegten Ergebnisdatei
        d["psi_api_key"] = bool(self.psi_api_key)
        return d
