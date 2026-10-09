"""Authentifizierte Backend-Prüfungen (WordPress, Shopify-Admin-API).

Läuft nur, wenn ein Zugang konfiguriert wurde. Liefert die Daten, die von
außen prinzipiell nicht sichtbar sind: exakte Plugin-Versionen, ausstehende
Updates, PHP-/DB-Version, Benutzerrollen, installierte Apps.

Für WordPress gibt es zwei Wege. Mit einem **Anwendungspasswort** lesen wir
die REST-Schnittstelle – der empfohlene Weg, weil ein solcher Schlüssel
einzeln widerrufbar ist und das wp-admin nicht öffnet. Mit einem **echten
Admin-Passwort** werden stattdessen die wp-admin-Seiten ausgewertet; das
deckt die Update-Übersicht mit ab, die es über REST nicht gibt.
"""
from __future__ import annotations

import datetime as dt
import re

from bs4 import BeautifulSoup

from ..context import Context
from ..sprachhilfen import plural
from ..intel import is_older
from ..models import Category, Finding, Severity

C = Category.BACKEND
CUR = Category.CURRENCY
SEC = Category.SECURITY


# ------------------------------------------------------------------ WordPress
def _wp_updates(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    base = ctx.base.rstrip("/")
    page = ctx.client.get(f"{base}/wp-admin/update-core.php", use_cache=False)
    if not page.ok or "wp-admin" not in (page.final_url or ""):
        return out
    soup = BeautifulSoup(page.html, "html.parser")
    text = soup.get_text(" ", strip=True)

    core_update = re.search(
        r"(?:Es ist eine aktualisierte Version|An updated version of WordPress "
        r"is available|Update auf Version)\s*([\d.]+)?", text)
    if core_update:
        out.append(Finding(
            id="backend.wp.core_update", category=CUR, severity=Severity.HIGH,
            title="WordPress-Core-Update steht aus"
                  + (f" (Version {core_update.group(1)})" if core_update.group(1) else ""),
            werte={"version": core_update.group(1) or "",
                   "variante": "mit_version" if core_update.group(1)
                   else "ohne_version"},
            summary="Im Backend ist ein Kern-Update verfügbar und wurde noch "
                    "nicht eingespielt.",
            evidence=[text[:300]],
            recommendation="Update nach Backup auf Staging einspielen und testen.",
            effort_hours=(1.0, 4.0), tags=["backend"], platform="wordpress",
            claude_fixable=True,
            fix_prompt="Führe das WordPress-Core-Update durch: Backup, "
                       "`wp core update` auf Staging, Smoke-Test, Produktiv-Rollout."))

    plugin_rows = re.findall(r"(\d+)\s+Plugin[- ]?Updates?", text) or \
                  re.findall(r"(\d+)\s+plugin updates?", text, re.I)
    if plugin_rows:
        count = plugin_rows[0]
        out.append(Finding(
            id="backend.wp.plugin_updates", category=CUR, severity=Severity.HIGH,
            title=f"{count} ausstehende Plugin-Updates",
            werte={"anzahl": count},
            summary="Ausstehende Plugin-Updates sind der häufigste "
                    "Kompromittierungsweg bei WordPress.",
            evidence=[f"Backend meldet {count} verfügbare Plugin-Updates"],
            recommendation="Updates gebündelt einspielen; anschließend "
                           "Auto-Updates für unkritische Plugins aktivieren.",
            effort_hours=(2.0, 10.0), tags=["backend"], platform="wordpress",
            claude_fixable=True,
            fix_prompt="Spiele alle ausstehenden Plugin-Updates auf Staging ein, "
                       "teste die Kernflows (Startseite, Kategorie, Produkt, "
                       "Warenkorb, Checkout, Kontaktformular) und dokumentiere "
                       "das Ergebnis je Plugin."))
    return out


def _wp_plugins_detail(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    base = ctx.base.rstrip("/")
    page = ctx.client.get(f"{base}/wp-admin/plugins.php", use_cache=False)
    if not page.ok:
        return out
    soup = BeautifulSoup(page.html, "html.parser")
    rows = soup.select("tr[data-plugin], tr.active, tr.inactive")
    plugins: dict[str, dict] = {}
    for row in rows:
        slug = row.get("data-plugin") or ""
        name_el = row.select_one(".plugin-title strong, .plugin-title a")
        name = name_el.get_text(strip=True) if name_el else slug
        desc = row.select_one(".plugin-version-author-uri")
        version = ""
        if desc:
            m = re.search(r"Version\s+([\d.]+)", desc.get_text(" ", strip=True))
            version = m.group(1) if m else ""
        active = "active" in (row.get("class") or [])
        if name:
            plugins[name] = {"slug": slug.split("/")[0], "version": version,
                             "active": active,
                             "update": bool(row.select_one(".update-message, .plugin-update"))}
    if not plugins:
        return out

    ctx.extra["backend_plugins"] = plugins
    inactive = [n for n, p in plugins.items() if not p["active"]]
    needs_update = [f"{n} {p['version']}" for n, p in plugins.items() if p["update"]]

    if needs_update:
        out.append(Finding(
            id="backend.wp.plugins.pending", category=CUR, severity=Severity.HIGH,
            title=f"{plural(len(needs_update), "Plugin mit verfügbarem Update", "Plugins mit verfügbarem Update")}",
            werte={"anzahl": len(needs_update)},
            summary="Exakte Liste aus dem Backend (zuverlässiger als die "
                    "Erkennung von außen).",
            evidence=needs_update,
            recommendation="Nach Backup auf Staging aktualisieren und testen.",
            effort_hours=(0.4 * len(needs_update), 1.2 * len(needs_update)),
            tags=["backend"], platform="wordpress", claude_fixable=True,
            fix_prompt="Aktualisiere die folgenden Plugins einzeln per WP-CLI mit "
                       "Zwischentests:\n" + "\n".join(f"- {p}" for p in needs_update)))
    if inactive:
        out.append(Finding(
            id="backend.wp.plugins.inactive", category=SEC, severity=Severity.MEDIUM,
            title=f"{plural(len(inactive), "inaktives Plugin installiert", "inaktive Plugins installiert")}",
            werte={"anzahl": len(inactive)},
            summary="Deaktivierte Plugins bleiben im Dateisystem und sind bei "
                    "einer Schwachstelle in bestimmten Fällen trotzdem "
                    "direkt aufrufbar. Sie werden zudem selten aktualisiert.",
            evidence=inactive,
            recommendation="Nicht benötigte Plugins vollständig deinstallieren.",
            effort_hours=(0.5, 3.0), tags=["backend"], platform="wordpress",
            claude_fixable=True,
            fix_prompt="Prüfe für die inaktiven Plugins, ob sie noch benötigt "
                       "werden, und deinstalliere die übrigen inklusive ihrer "
                       "Datenbank-Rückstände."))
    out.append(Finding(
        id="backend.wp.plugins.inventory", category=C, severity=Severity.INFO,
        title=f"Plugin-Inventar: {plural(len(plugins), 'Plugin', 'Plugins')} "
              f"({len(plugins) - len(inactive)} aktiv)",
        werte={"gesamt": len(plugins), "aktiv": len(plugins) - len(inactive)},
        summary="Vollständige Liste aus dem Backend.",
        evidence=[f"{n} {p['version']}{' (inaktiv)' if not p['active'] else ''}"
                  for n, p in sorted(plugins.items())],
        effort_hours=(0, 0), platform="wordpress"))
    if len(plugins) > 30:
        out.append(Finding(
            id="backend.wp.plugins.bloat", category=C, severity=Severity.MEDIUM,
            title=f"Sehr viele Plugins ({len(plugins)})",
            werte={"anzahl": len(plugins)},
            summary="Jedes Plugin ist Angriffsfläche, Performance-Last und "
                    "Update-Aufwand. Über 30 Plugins deuten auf gewachsenen "
                    "Wildwuchs hin.",
            recommendation="Plugin-Audit: Funktion, Notwendigkeit, Alternative "
                           "durch Theme-Code bewerten.",
            effort_hours=(6.0, 20.0), tags=["backend", "pm"], platform="wordpress",
            claude_fixable=True,
            fix_prompt="Erstelle ein Plugin-Audit: je Plugin Funktion, "
                       "Notwendigkeit, Performance-Einfluss, Alternative, "
                       "Empfehlung (behalten/ersetzen/entfernen)."))
    return out


def _wp_site_health(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    base = ctx.base.rstrip("/")
    page = ctx.client.get(f"{base}/wp-admin/site-health.php?tab=debug", use_cache=False)
    if not page.ok:
        return out
    text = BeautifulSoup(page.html, "html.parser").get_text(" ", strip=True)

    php = re.search(r"PHP-Version\s*([\d.]+)|PHP version\s*([\d.]+)", text)
    if php:
        version = php.group(1) or php.group(2)
        ctx.stack.php_version = ctx.stack.php_version or version
    db = re.search(r"(MySQL|MariaDB)[- ]?(?:Version)?\s*([\d.]+)", text)
    if db:
        out.append(Finding(
            id="backend.wp.database", category=C, severity=Severity.INFO,
            title=f"Datenbank: {db.group(1)} {db.group(2)}",
            werte={"system": db.group(1), "version": db.group(2)},
            summary="Aus Site Health ausgelesen.", effort_hours=(0, 0)))

    if re.search(r"WP_DEBUG\s*(:|=)?\s*(true|1|aktiviert)", text, re.I):
        out.append(Finding(
            id="backend.wp.debug_on", category=SEC, severity=Severity.HIGH,
            title="WP_DEBUG ist im Produktivsystem aktiviert",
            summary="Debug-Ausgaben können Pfade, SQL-Fehler und Konfigurationen "
                    "an Besucher preisgeben.",
            recommendation="`WP_DEBUG` und `WP_DEBUG_DISPLAY` in der wp-config.php "
                           "auf false setzen; Logging nur außerhalb des Webroots.",
            effort_hours=(0.3, 1.0), tags=["backend"], claude_fixable=True,
            fix_prompt="Deaktiviere WP_DEBUG/WP_DEBUG_DISPLAY im Produktivsystem "
                       "und lenke Logs außerhalb des Webroots um."))
    if re.search(r"(DISALLOW_FILE_EDIT\s*(:|=)?\s*(false|0|deaktiviert))", text, re.I):
        out.append(Finding(
            id="backend.wp.file_edit", category=SEC, severity=Severity.MEDIUM,
            title="Datei-Editor im Backend aktiv",
            summary="Ein übernommenes Admin-Konto kann über den Theme-/Plugin-Editor "
                    "direkt Schadcode einschleusen.",
            recommendation="`define('DISALLOW_FILE_EDIT', true);` in wp-config.php.",
            effort_hours=(0.2, 0.5), tags=["backend"], claude_fixable=True,
            fix_prompt="Setze DISALLOW_FILE_EDIT auf true in der wp-config.php."))
    return out


def _wp_users(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    base = ctx.base.rstrip("/")
    page = ctx.client.get(f"{base}/wp-admin/users.php", use_cache=False)
    if not page.ok:
        return out
    soup = BeautifulSoup(page.html, "html.parser")
    admins = []
    for row in soup.select("tr[id^=user-]"):
        role = row.select_one("td.role, .column-role")
        login = row.select_one("td.username strong a, .column-username strong")
        if role and login and re.search(r"admin", role.get_text(strip=True), re.I):
            admins.append(login.get_text(strip=True))
    if len(admins) > 3:
        out.append(Finding(
            id="backend.wp.many_admins", category=SEC, severity=Severity.MEDIUM,
            title=f"{len(admins)} Benutzer mit Administratorrechten",
            werte={"anzahl": len(admins)},
            summary="Jedes Admin-Konto ist ein vollwertiger Angriffsvektor. "
                    "Viele Admin-Konten sind fast immer historisch gewachsen.",
            evidence=admins,
            recommendation="Rechte nach dem Least-Privilege-Prinzip reduzieren, "
                           "ausgeschiedene Konten löschen, 2FA für alle "
                           "verbleibenden Admins verpflichtend machen.",
            effort_hours=(1.0, 4.0), tags=["backend", "pm"], claude_fixable=True,
            fix_prompt="Erstelle eine Rollen-Matrix der Admin-Konten mit Empfehlung "
                       "je Konto (belassen/herabstufen/löschen) und einem Plan zur "
                       "2FA-Einführung."))
    if any(re.fullmatch(r"admin|administrator|root|test", a, re.I) for a in admins):
        out.append(Finding(
            id="backend.wp.default_admin", category=SEC, severity=Severity.HIGH,
            title="Standard-Benutzername „admin“ vorhanden",
            summary="Der Benutzername ist die halbe Miete für Brute-Force-Angriffe.",
            evidence=[a for a in admins if re.fullmatch(r"admin|administrator|root|test", a, re.I)],
            recommendation="Konto umbenennen bzw. neues Admin-Konto mit "
                           "individuellem Namen anlegen und das alte entfernen.",
            effort_hours=(0.5, 1.5), tags=["backend"], claude_fixable=True,
            fix_prompt="Ersetze das Standard-Admin-Konto durch ein Konto mit "
                       "individuellem Benutzernamen und starkem Passwort."))
    return out


# -------------------------------------------------------------------- Shopify
def _shopify(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    auth = ctx.config.auth
    api = f"https://{auth.shopify_shop}/admin/api/{auth.shopify_api_version}"

    themes = ctx.client.json(f"{api}/themes.json") or {}
    for theme in themes.get("themes", []):
        if theme.get("role") == "main":
            updated = str(theme.get("updated_at", ""))[:10]
            out.append(Finding(
                id="backend.shopify.theme", category=C, severity=Severity.INFO,
                title=f"Aktives Theme: {theme.get('name')}",
                werte={"name": theme.get("name"), "geaendert": updated,
                       "store_id": theme.get("theme_store_id") or "Custom"},
                summary=f"Zuletzt geändert: {updated}. "
                        f"Theme-Store-ID: {theme.get('theme_store_id') or 'Custom'}",
                evidence=[f"ID {theme.get('id')}", f"Rolle: {theme.get('role')}"],
                effort_hours=(0, 0), platform="shopify"))
            try:
                age = (dt.date.today() - dt.date.fromisoformat(updated)).days
            except Exception:
                age = 0
            if age > 365:
                out.append(Finding(
                    id="backend.shopify.theme_stale", category=CUR,
                    severity=Severity.MEDIUM,
                    title=f"Theme seit {age // 30} Monaten nicht aktualisiert",
            werte={"monate": age // 30},
                    summary="Theme-Updates enthalten Performance-, Accessibility- "
                            "und Feature-Verbesserungen (z.B. neue Liquid-Objekte).",
                    recommendation="Theme-Stand gegen die aktuelle Version der "
                                   "Theme-Basis abgleichen und Anpassungen mergen.",
                    effort_hours=(8.0, 40.0), tags=["frontend"], platform="shopify",
                    claude_fixable=True,
                    fix_prompt="Vergleiche das aktive Shopify-Theme mit der aktuellen "
                               "Version der Theme-Basis, liste die Unterschiede auf "
                               "und erstelle einen Merge-Plan für die Custom-Anpassungen."))

    scripts = ctx.client.json(f"{api}/script_tags.json") or {}
    tags = scripts.get("script_tags", [])
    if len(tags) > 5:
        out.append(Finding(
            id="backend.shopify.script_tags", category=Category.PERFORMANCE,
            severity=Severity.MEDIUM,
            title=f"{plural(len(tags), "ScriptTag aktiv", "ScriptTags aktiv")}",
            werte={"anzahl": len(tags)},
            summary="Von Apps eingefügte Skripte bleiben oft nach der "
                    "Deinstallation zurück und belasten jede Seite.",
            evidence=[t.get("src", "")[:110] for t in tags],
            recommendation="ScriptTags inventarisieren und verwaiste entfernen "
                           "(Admin-API DELETE /script_tags/{id}).",
            effort_hours=(2.0, 6.0), tags=["frontend"], platform="shopify",
            claude_fixable=True,
            fix_prompt="Inventarisiere alle ScriptTags, ordne sie den installierten "
                       "Apps zu und entferne verwaiste Skripte über die Admin-API."))

    webhooks = ctx.client.json(f"{api}/webhooks.json") or {}
    if not webhooks.get("webhooks"):
        out.append(Finding(
            id="backend.shopify.webhooks", category=C, severity=Severity.LOW,
            title="Keine Webhooks konfiguriert",
            summary="Ohne Webhooks laufen Integrationen (ERP, Buchhaltung, "
                    "Fulfillment) nur über Polling.",
            recommendation="Für relevante Ereignisse (orders/create, "
                           "products/update, app/uninstalled) Webhooks einrichten.",
            effort_hours=(2.0, 8.0), tags=["backend"], platform="shopify"))

    shop = (ctx.client.json(f"{api}/shop.json") or {}).get("shop", {})
    if shop:
        out.append(Finding(
            id="backend.shopify.shop", category=C, severity=Severity.INFO,
            title=f"Shop: {shop.get('name')} ({shop.get('plan_display_name')})",
            werte={"name": shop.get("name"), "plan": shop.get("plan_display_name"),
                   "domain": shop.get("domain"), "waehrung": shop.get("currency"),
                   "land": shop.get("country_name")},
            summary=f"Domain: {shop.get('domain')}, Währung: "
                    f"{shop.get('currency')}, Land: {shop.get('country_name')}",
            evidence=[f"Erstellt: {str(shop.get('created_at', ''))[:10]}",
                      f"Zeitzone: {shop.get('iana_timezone')}"],
            effort_hours=(0, 0), platform="shopify"))
    return out


# --------------------------------------------------- WordPress über REST
def _rest(ctx: Context, pfad: str):
    """Liest einen REST-Endpunkt. None heißt: nicht verfügbar oder verwehrt."""
    import json
    page = ctx.client.get(f"{ctx.base.rstrip('/')}/wp-json/{pfad}",
                          use_cache=False)
    if not page.ok:
        return None
    try:
        return json.loads(page.html)
    except Exception:  # noqa: BLE001
        return None


def _wp_rest_plugins(ctx: Context) -> list[Finding]:
    """Plugin-Bestand mit Versionen, verglichen gegen wordpress.org.

    Das ist der Kern der Prüfung mit Zugang: Von außen ist eine
    Plugin-Version bestenfalls zu erraten, hier steht sie exakt da – auch
    von Plugins, die nach außen keine Spur hinterlassen.
    """
    plugins = _rest(ctx, "wp/v2/plugins")
    if not isinstance(plugins, list):
        return [Finding(
            id="backend.wp.rest.plugins_verwehrt", category=C,
            severity=Severity.INFO,
            title="Plugin-Übersicht über REST nicht abrufbar",
            summary="Der hinterlegte Zugang darf /wp-json/wp/v2/plugins nicht "
                    "lesen. Dafür wird die Administratorrolle benötigt; manche "
                    "Sicherheits-Plugins sperren den Endpunkt zusätzlich.",
            effort_hours=(0, 0), platform="wordpress", automated=False)]

    veraltet: list[str] = []
    inaktiv: list[str] = []
    bestand: list[str] = []
    for p in plugins:
        name = (p.get("name") or p.get("plugin") or "?")
        version = p.get("version") or "?"
        slug = (p.get("plugin") or "").split("/")[0]
        aktiv = p.get("status") == "active"
        bestand.append(f"{name} {version}" + ("" if aktiv else " (inaktiv)"))
        if not aktiv:
            inaktiv.append(f"{name} {version}")
        info = ctx.intel.latest_wp_plugin(slug) if slug else None
        neueste = (info or {}).get("version")
        if neueste and is_older(version, neueste):
            veraltet.append(f"{name}: {version} → {neueste}"
                            + ("" if aktiv else " (inaktiv)"))

    out: list[Finding] = []
    if veraltet:
        out.append(Finding(
            id="backend.wp.rest.plugins_veraltet", category=CUR,
            severity=Severity.HIGH,
            title=f"{plural(len(veraltet), "Plugin ist nicht auf dem Stand", "Plugins sind nicht auf dem Stand")}",
            werte={"anzahl": len(veraltet)},
            summary="Die Versionen stammen aus dem Backend und sind damit "
                    "exakt – nicht geraten. Veraltete Plugins sind der mit "
                    "Abstand häufigste Einbruchsweg in WordPress.",
            evidence=veraltet,
            recommendation="Updates auf einer Kopie einspielen, testen, dann "
                           "produktiv setzen. Automatische Updates für "
                           "Sicherheitsfreigaben einschalten.",
            effort_hours=(2.0, 12.0), tags=["backend"], platform="wordpress",
            claude_fixable=False))

    if inaktiv:
        out.append(Finding(
            id="backend.wp.rest.plugins_inaktiv", category=SEC,
            severity=Severity.MEDIUM,
            title=f"{plural(len(inaktiv), "inaktives Plugin liegt installiert herum", "inaktive Plugins liegen installiert herum")}",
            werte={"anzahl": len(inaktiv)},
            summary="Inaktive Plugins werden nicht ausgeführt, aber ihre "
                    "Dateien liegen im Webverzeichnis und werden oft auch "
                    "nicht aktualisiert. Eine Lücke darin ist trotzdem "
                    "erreichbar.",
            evidence=inaktiv,
            recommendation="Nicht benötigte Plugins löschen, nicht nur "
                           "deaktivieren.",
            effort_hours=(0.5, 2.0), tags=["backend"], platform="wordpress"))

    out.append(Finding(
        id="backend.wp.rest.bestand", category=C, severity=Severity.INFO,
        title=f"{plural(len(plugins), "Plugin installiert", "Plugins installiert")}",
            werte={"anzahl": len(plugins)},
        summary="Vollständiger Bestand aus dem Backend.",
        evidence=sorted(bestand), effort_hours=(0, 0),
        platform="wordpress"))
    return out


def _wp_rest_themes(ctx: Context) -> list[Finding]:
    themes = _rest(ctx, "wp/v2/themes")
    if not isinstance(themes, list):
        return []
    veraltet = []
    for t in themes:
        version = ((t.get("version") or {}) if isinstance(t.get("version"), dict)
                   else {"raw": t.get("version")}).get("raw") or t.get("version")
        name = ((t.get("name") or {}).get("rendered")
                if isinstance(t.get("name"), dict) else t.get("name")) or "?"
        slug = t.get("stylesheet") or ""
        if not (slug and version):
            continue
        neueste = ctx.intel.latest_wp_theme(slug)
        if neueste and is_older(str(version), neueste):
            veraltet.append(f"{name}: {version} → {neueste}")
    if not veraltet:
        return []
    return [Finding(
        id="backend.wp.rest.themes_veraltet", category=CUR,
        severity=Severity.MEDIUM,
        title=f"{plural(len(veraltet), "Theme ist nicht auf dem Stand", "Themes sind nicht auf dem Stand")}",
            werte={"anzahl": len(veraltet)},
        summary="Auch ein nicht aktives Theme wird mit ausgeliefert und kann "
                "eine Lücke enthalten.",
        evidence=veraltet,
        recommendation="Themes aktualisieren, nicht genutzte löschen – bis auf "
                       "ein aktuelles Standard-Theme als Rückfallweg.",
        effort_hours=(1.0, 4.0), tags=["backend"], platform="wordpress")]


def _wp_rest_users(ctx: Context) -> list[Finding]:
    nutzer = _rest(ctx, "wp/v2/users?context=edit&per_page=100")
    if not isinstance(nutzer, list):
        return []
    admins = [u for u in nutzer if "administrator" in (u.get("roles") or [])]
    out: list[Finding] = []

    if len(admins) > 3:
        out.append(Finding(
            id="backend.wp.rest.viele_admins", category=Category.AUTH,
            severity=Severity.MEDIUM,
            title=f"{len(admins)} Benutzer mit Administratorrechten",
            werte={"anzahl": len(admins)},
            summary="Jedes Administratorkonto ist ein vollwertiger Zugang zur "
                    "Website. Je mehr davon, desto grösser die Angriffsfläche "
                    "– und desto wahrscheinlicher, dass eines davon niemandem "
                    "mehr gehört.",
            evidence=[f"{u.get('name', '?')} ({u.get('slug', '?')})"
                      for u in admins],
            recommendation="Rollen auf das Nötige zurückschneiden: Redaktion "
                           "braucht Redakteur, nicht Administrator. Konten "
                           "ausgeschiedener Mitarbeiter löschen.",
            effort_hours=(0.5, 3.0), tags=["backend"], platform="wordpress"))

    verraeterisch = [u for u in nutzer
                     if (u.get("slug") or "").lower() in
                     ("admin", "administrator", "root", "webmaster")]
    if verraeterisch:
        out.append(Finding(
            id="backend.wp.rest.standardname", category=Category.AUTH,
            severity=Severity.MEDIUM,
            title="Benutzerkonto mit erratbarem Namen",
            summary="Konten wie „admin“ sind die erste Zeile jeder "
                    "Anmeldeliste, die durchprobiert wird. Der Angreifer muss "
                    "dann nur noch das Passwort raten statt beides.",
            evidence=[f"{u.get('name', '?')} ({u.get('slug', '?')})"
                      for u in verraeterisch],
            recommendation="Neues Administratorkonto mit eigenem Namen anlegen, "
                           "Inhalte übertragen, das alte löschen.",
            effort_hours=(0.5, 2.0), tags=["backend"], platform="wordpress"))
    return out


def _wp_rest_site_health(ctx: Context) -> list[Finding]:
    """PHP- und Datenbankversion aus der Site-Health-Schnittstelle."""
    daten = _rest(ctx, "wp-site-health/v1/directory-sizes")
    if daten is None:
        return []
    return [Finding(
        id="backend.wp.rest.groessen", category=C, severity=Severity.INFO,
        title="Speicherbelegung der Installation",
        summary="Aus der Site-Health-Schnittstelle.",
        evidence=[f"{k}: {(v or {}).get('size', '?')}"
                  for k, v in daten.items() if isinstance(v, dict)],
        effort_hours=(0, 0), platform="wordpress")]


def run(ctx: Context) -> list[Finding]:
    state = ctx.extra.get("auth_state")
    if not state or not state.ok:
        return []
    out: list[Finding] = []
    fns = []
    if state.mode == "wordpress_app":
        # Über REST gibt es keine Update-Übersicht; dafür sind die
        # Versionsangaben exakt und werden gegen wordpress.org geprüft.
        fns = [_wp_rest_plugins, _wp_rest_themes, _wp_rest_users,
               _wp_rest_site_health]
    elif state.mode in ("wordpress", "cookie") and ctx.stack.platform == "wordpress":
        fns = [_wp_updates, _wp_plugins_detail, _wp_site_health, _wp_users]
    elif state.mode == "shopify":
        fns = [_shopify]
    for fn in fns:
        try:
            out.extend(fn(ctx))
        except Exception as exc:  # pragma: no cover
            out.append(Finding(id=f"backend.error.{fn.__name__}", category=C,
                               severity=Severity.INFO,
                               title=f"Backend-Prüfung {fn.__name__} fehlgeschlagen",
                               summary=str(exc), effort_hours=(0, 0)))
    return out
