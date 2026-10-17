"""Anmeldung an Backends für den authentifizierten Scan.

Unterstützt:
  * wordpress_app – Anwendungspasswort über die REST-Schnittstelle
  * wordpress – Login über wp-login.php (Benutzer/Passwort)
  * shopify   – Admin-API mit Access-Token
  * cookie    – vorhandenen Session-Cookie mitgeben
  * basic     – HTTP-Basic-Auth
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .config import Config
from .http import Client, Zugang, origin_schluessel

# Shopify nimmt das Admin-Token nur unter <shop>.myshopify.com/admin an.
# Nur dorthin darf es gehen – nie an die Shop-Domain des Kunden oder an
# einen Host, den jemand als "Shop" eingetragen hat.
_SHOPIFY_SHOP = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}\.myshopify\.com$")


@dataclass
class AuthState:
    ok: bool
    mode: str
    detail: str = ""
    user_display: str | None = None


def login(client: Client, base: str, config: Config) -> AuthState:
    auth = config.auth
    if auth.mode == "none":
        return AuthState(False, "none", "Kein Backend-Zugang konfiguriert")

    if auth.mode == "basic":
        if not (auth.username and auth.password):
            return AuthState(False, "basic", "Benutzername/Passwort fehlen")
        client.zugang_setzen(Zugang(origin=origin_schluessel(base),
                                    basic=(auth.username, auth.password),
                                    art="basic"))
        page = client.get(base, use_cache=False)
        return AuthState(page.ok, "basic",
                         f"HTTP-Basic-Auth: Status {page.status}")

    if auth.mode == "cookie":
        if not auth.cookie:
            return AuthState(False, "cookie", "Kein Cookie übergeben")
        client.zugang_entfernen("cookie")
        client.zugang_setzen(Zugang(origin=origin_schluessel(base),
                                    headers={"Cookie": auth.cookie},
                                    art="cookie"))
        return AuthState(True, "cookie", "Session-Cookie gesetzt "
                                         "(Gültigkeit wird beim Zugriff geprüft)")

    if auth.mode == "wordpress_app":
        return _wordpress_app(client, base, config)

    if auth.mode == "wordpress":
        return _wordpress_login(client, base, config)

    if auth.mode == "shopify":
        return _shopify_check(client, config)

    return AuthState(False, auth.mode, "Unbekannter Auth-Modus")


def _wordpress_app(client: Client, base: str, config: Config) -> AuthState:
    """Anwendungspasswort gegen die REST-Schnittstelle.

    WordPress nimmt Anwendungspasswoerter als HTTP-Basic-Auth entgegen –
    aber nur an /wp-json, nicht am wp-admin. Genau das ist der Vorzug: Der
    Schluessel taugt zum Lesen des Bestands und nicht zum Anmelden.

    Die Leerzeichen, die WordPress beim Anzeigen einfuegt, gehoeren nicht
    zum Passwort.
    """
    auth = config.auth
    if not (auth.username and auth.app_password):
        return AuthState(False, "wordpress_app",
                         "Benutzername oder Anwendungspasswort fehlt")

    # Nur an den Origin des Ziels – nicht an verlinkte Seiten, Fremd-Assets
    # oder PageSpeed. Bei Fehlschlag wieder entfernen.
    client.zugang_setzen(Zugang(origin=origin_schluessel(base),
                                basic=(auth.username,
                                       auth.app_password.replace(" ", "")),
                                art="wordpress_app"))
    ziel = f"{base.rstrip('/')}/wp-json/wp/v2/users/me?context=edit"
    page = client.get(ziel, use_cache=False)

    if page.status == 401:
        client.zugang_entfernen("wordpress_app")
        return AuthState(False, "wordpress_app",
                         "Anwendungspasswort abgelehnt (401). Ist es noch "
                         "gültig, und passt der Benutzername?")
    if page.status == 404:
        client.zugang_entfernen("wordpress_app")
        return AuthState(False, "wordpress_app",
                         "Keine REST-Schnittstelle unter /wp-json erreichbar. "
                         "Manche Sicherheits-Plugins sperren sie ab.")
    if not page.ok:
        client.zugang_entfernen("wordpress_app")
        return AuthState(False, "wordpress_app",
                         f"REST-Schnittstelle antwortete mit "
                         f"{page.status or page.error}")

    import json
    try:
        me = json.loads(page.html)
        name = me.get("name") or auth.username
        rollen = me.get("roles") or []
    except Exception:  # noqa: BLE001
        client.zugang_entfernen("wordpress_app")
        return AuthState(False, "wordpress_app",
                         "Antwort der REST-Schnittstelle nicht lesbar")

    if "administrator" not in rollen:
        # Kein Abbruch: Mit weniger Rechten sind weniger Pruefungen moeglich,
        # aber die, die gehen, sind es wert.
        return AuthState(True, "wordpress_app",
                         f"Angemeldet als {name} (Rollen: {', '.join(rollen) or 'keine'}). "
                         f"Ohne Administratorrolle bleiben Plugin- und "
                         f"Benutzerübersicht verschlossen.",
                         user_display=name)
    return AuthState(True, "wordpress_app",
                     f"Angemeldet als {name} über Anwendungspasswort",
                     user_display=name)


def _wordpress_login(client: Client, base: str, config: Config) -> AuthState:
    auth = config.auth
    if not (auth.username and auth.password):
        return AuthState(False, "wordpress", "Benutzername/Passwort fehlen")
    login_url = auth.login_url or f"{base.rstrip('/')}/wp-login.php"

    # Test-Cookie holen (WordPress verlangt wordpress_test_cookie)
    client.get(login_url, use_cache=False)
    # Mit Domain, sonst ginge das Cookie an jeden Host
    from urllib.parse import urlsplit
    client.session.cookies.set("wordpress_test_cookie", "WP Cookie check",
                               domain=urlsplit(login_url).hostname or "")

    page = client.post(login_url, data={
        "log": auth.username,
        "pwd": auth.password,
        "wp-submit": "Anmelden",
        "redirect_to": f"{base.rstrip('/')}/wp-admin/",
        "testcookie": "1",
    }, allow_redirects=True)

    logged_in = any("wordpress_logged_in" in c.name for c in client.session.cookies)
    if not logged_in:
        reason = "Anmeldung fehlgeschlagen"
        if re.search(r"(zwei|two).?faktor|2fa|otp", page.html or "", re.I):
            reason += " – Zwei-Faktor-Authentifizierung aktiv. Bitte den " \
                      "Cookie-Modus verwenden (--auth cookie --cookie \"…\")."
        elif re.search(r"captcha|recaptcha", page.html or "", re.I):
            reason += " – CAPTCHA auf der Login-Seite. Bitte Cookie-Modus verwenden."
        elif page.status == 0:
            reason += f" – {page.error}"
        return AuthState(False, "wordpress", reason)

    admin = client.get(f"{base.rstrip('/')}/wp-admin/", use_cache=False)
    user = None
    m = re.search(r'Angemeldet als|howdy|Willkommen,?\s*([^<]{2,40})',
                  admin.html or "", re.I)
    if m and m.lastindex:
        user = (m.group(1) or "").strip()
    return AuthState(True, "wordpress", "Erfolgreich am WP-Backend angemeldet", user)


def _shopify_check(client: Client, config: Config) -> AuthState:
    auth = config.auth
    if not (auth.shopify_shop and auth.shopify_token):
        return AuthState(False, "shopify", "Shop-Domain oder Admin-Token fehlt")
    shop = auth.shopify_shop.strip().lower().removeprefix("https://").rstrip("/")
    if not _SHOPIFY_SHOP.match(shop):
        return AuthState(False, "shopify",
                         "Shop-Domain muss auf .myshopify.com enden")
    auth.shopify_shop = shop
    client.zugang_setzen(Zugang(origin=f"https://{shop}", pfad="/admin/",
                                headers={"X-Shopify-Access-Token":
                                         auth.shopify_token},
                                art="shopify"))
    url = (f"https://{auth.shopify_shop}/admin/api/"
           f"{auth.shopify_api_version}/shop.json")
    data = client.json(url)
    if not data or "shop" not in data:
        return AuthState(False, "shopify",
                         "Admin-API nicht erreichbar – Token/Scopes prüfen "
                         "(benötigt u.a. read_themes, read_script_tags, read_products)")
    shop = data["shop"]
    return AuthState(True, "shopify",
                     f"Verbunden mit {shop.get('name')} "
                     f"({shop.get('plan_display_name', '?')})",
                     shop.get("email"))
