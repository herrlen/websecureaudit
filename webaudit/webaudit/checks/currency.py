"""Punkt 2: Ist die Anwendung auf dem neuesten Entwicklungsstand?

Vergleicht erkannte Versionen gegen offizielle Release-Feeds und meldet
bekannte Schwachstellen (OSV) sowie EOL-Software (endoflife.date).
"""
from __future__ import annotations

import datetime as dt
import re

from ..context import Context
from ..sprachhilfen import plural
from ..intel import BASELINE, is_older, parse_version, version_gap
from ..models import Category, Finding, Severity

C = Category.CURRENCY

GAP_SEVERITY = {"major": Severity.HIGH, "minor": Severity.MEDIUM,
                "patch": Severity.MEDIUM, "": Severity.OK}


def _core(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    stack, intel = ctx.stack, ctx.intel

    if stack.platform == "wordpress":
        latest = intel.latest_wordpress()
        current = stack.platform_version
        if not current:
            out.append(Finding(
                id="cur.wp.version_unknown", category=C, severity=Severity.INFO,
                title="WordPress-Version nicht ermittelbar",
                summary="Die Version wird verborgen (gut) oder konnte nicht "
                        "gelesen werden. Für eine belastbare Aussage wird ein "
                        "Backend-Scan benötigt (`--auth wordpress`).",
                recommendation="Backend-Scan mit Zugangsdaten ausführen.",
                effort_hours=(0.25, 0.5)))
        else:
            out.extend(_wordpress_zweig(current, latest, intel.wp_versionsstatus()))

        if stack.ecommerce == "woocommerce":
            wc_latest = BASELINE["woocommerce"]
            info = intel.latest_wp_plugin("woocommerce")
            if info:
                wc_latest = info["version"]
            if stack.ecommerce_version and is_older(stack.ecommerce_version, wc_latest):
                out.append(Finding(
                    id="cur.woo.outdated", category=C, severity=Severity.HIGH,
                    title=f"WooCommerce veraltet ({stack.ecommerce_version} → {wc_latest})",
            werte={"aktuell": stack.ecommerce_version, "neueste": wc_latest},
                    summary="WooCommerce-Lücken betreffen direkt Bestell- und "
                            "Kundendaten und werden aktiv ausgenutzt.",
                    evidence=[f"Erkannt: {stack.ecommerce_version}",
                              f"Aktuell: {wc_latest}"],
                    recommendation="Update auf Staging testen (Checkout, Zahlungen, "
                                   "Versand, Steuern), dann produktiv ausrollen.",
                    effort_hours=(3.0, 12.0), tags=["backend"],
                    platform="woocommerce", claude_fixable=True,
                    fix_prompt=f"Aktualisiere WooCommerce von "
                               f"{stack.ecommerce_version} auf {wc_latest}. "
                               f"Prüfe vorher Template-Overrides im Theme "
                               f"(woocommerce/*.php) auf Kompatibilität und "
                               f"liste notwendige Anpassungen auf."))

    if stack.platform == "shopify":
        out.append(Finding(
            id="cur.shopify.saas", category=C, severity=Severity.INFO,
            title="Shopify-Core wird von Shopify aktuell gehalten",
            summary="Der Plattformkern ist SaaS-seitig immer aktuell. Relevant "
                    "für die Aktualität sind hier Theme-Version (Online Store 2.0), "
                    "Liquid-Deprecations, installierte Apps und eigene Skripte.",
            recommendation="Theme gegen die aktuelle Dawn-/OS-2.0-Basis abgleichen; "
                           "Admin-API-Version halbjährlich anheben.",
            effort_hours=(2.0, 8.0), platform="shopify"))
        if stack.theme:
            out.append(Finding(
                id="cur.shopify.theme", category=C, severity=Severity.INFO,
                title=f"Shopify-Theme erkannt: {stack.theme}"
                      + (f" v{stack.theme_version}" if stack.theme_version else ""),
                werte={"theme": stack.theme,
                       "version": stack.theme_version or "",
                       "variante": "mit_version" if stack.theme_version
                       else "ohne_version"},
                summary="Theme-Updates enthalten Performance- und "
                        "Accessibility-Verbesserungen; Custom-Anpassungen müssen "
                        "beim Update nachgezogen werden.",
                recommendation="Theme-Anpassungen in Git versionieren und mit "
                               "Shopify CLI gegen die neue Theme-Version mergen.",
                effort_hours=(4.0, 16.0), platform="shopify"))
    return out


def _zweig(version: str) -> str:
    """WordPress zählt die ersten beiden Stellen als Hauptversion: 7.0 → 7.1
    ist ein Major-Wechsel, 7.0.1 → 7.0.7 ein Wartungs- und Sicherheitsupdate."""
    return ".".join(version.split(".")[:2])


def _wordpress_zweig(current: str, latest: str,
                     status: dict[str, str]) -> list[Finding]:
    """Zwei getrennte Aussagen statt „veraltet“:

    1. Ist der eigene Zweig auf dem neuesten Sicherheitsstand?
    2. Gibt es einen neueren Zweig?

    Bis 1.19 hieß 7.0.1 → 7.1.3 schlicht „WordPress veraltet“ (HOCH) – ob
    das ein fehlendes Sicherheitsupdate ist oder ein optionaler
    Versionssprung, blieb offen (charcoal24, 09.10.2026).
    """
    out: list[Finding] = []
    zweig = _zweig(current)
    if not status:
        # Ohne Daten von WordPress.org (offline) lässt sich der Zweig nicht
        # beurteilen – dann gilt die einfache Aussage „älter als aktuell“.
        if is_older(current, latest):
            out.append(Finding(
                id="cur.wp.outdated", category=C, severity=Severity.HIGH,
                title=f"WordPress veraltet ({current} → {latest})",
                werte={"aktuell": current, "neueste": latest, "zweig": zweig,
                       "variante": "offline"},
                summary="Ohne Abfrage bei WordPress.org ist offen, ob der "
                        "eigene Zweig noch Sicherheitsupdates bekommt.",
                evidence=[f"Erkannt: {current}", f"Aktuell: {latest}"],
                recommendation="Core-Update auf Staging einspielen, testen, "
                               "danach produktiv; automatische Minor-Updates "
                               "aktivieren.",
                effort_hours=(1.0, 3.0), tags=["backend"], platform="wordpress",
                claude_fixable=True,
                fix_prompt=f"Aktualisiere WordPress von {current} auf {latest}.",
                references=["https://wordpress.org/download/releases/"]))
        return out
    im_zweig = [v for v in status if v == zweig or v.startswith(zweig + ".")]
    zweig_neueste = max(im_zweig, key=parse_version) if im_zweig else (
        latest if _zweig(latest) == zweig else current)
    unsicher = status.get(current) == "insecure"

    if is_older(current, zweig_neueste) or unsicher:
        ziel = zweig_neueste if is_older(current, zweig_neueste) else latest
        out.append(Finding(
            id="cur.wp.outdated", category=C,
            severity=Severity.HIGH if unsicher or not status else Severity.MEDIUM,
            title=f"WordPress-Sicherheitsupdate im Zweig {zweig} fehlt "
                  f"({current} → {ziel})",
            werte={"aktuell": current, "neueste": ziel, "zweig": zweig,
                   "variante": "zweig"},
            summary=f"Die installierte Version {current} ist nicht die neueste "
                    f"ihres Zweigs {zweig}."
                    + (" WordPress.org führt sie als unsicher – es gibt bekannte, "
                       "bereits behobene Sicherheitslücken." if unsicher else "")
                    + " Updates innerhalb des Zweigs sind Wartungs- und "
                      "Sicherheitsupdates ohne neue Funktionen und gelten "
                      "als risikoarm.",
            evidence=[f"Installiert: {current}",
                      f"Neueste im Zweig {zweig}: {zweig_neueste}",
                      f"Status laut WordPress.org: {status.get(current, 'unbekannt')}"],
            recommendation=f"Update auf {ziel} einspielen (Backup vorher, danach "
                           f"Startseite, Formulare und ggf. Shop kurz prüfen) und "
                           f"automatische Wartungsupdates aktivieren.",
            effort_hours=(0.5, 1.5), tags=["backend"], platform="wordpress",
            claude_fixable=True,
            fix_prompt=f"Aktualisiere WordPress von {current} auf {ziel} "
                       f"(`wp core update --minor`), führe danach Smoke-Tests "
                       f"der Kernflows aus und aktiviere automatische "
                       f"Minor-Updates.",
            references=["https://wordpress.org/download/releases/"]))
    else:
        out.append(Finding(
            id="cur.wp.ok", category=C, severity=Severity.OK,
            title=f"WordPress-Zweig {zweig} auf aktuellem Stand ({current})",
            werte={"aktuell": current, "neueste": latest},
            summary=f"Neueste Version insgesamt: {latest}", effort_hours=(0, 0),
            platform="wordpress"))

    if _zweig(latest) != zweig and is_older(current, latest):
        # Ein Zweigwechsel ist ein Funktionsupdate. Dringend wird er erst,
        # wenn der eigene Zweig keine Sicherheitsupdates mehr bekommt.
        zweig_gepflegt = status.get(zweig_neueste) in ("latest", "outdated") \
            if status else True
        sev = Severity.INFO if zweig_gepflegt else Severity.MEDIUM
        out.append(Finding(
            id="cur.wp.branch_update", category=C, severity=sev,
            title=f"Neuer WordPress-Zweig verfügbar ({zweig} → {_zweig(latest)})",
            werte={"zweig": zweig, "neu": _zweig(latest), "neueste": latest,
                   "variante": "gepflegt" if zweig_gepflegt else "ungepflegt"},
            summary=(f"WordPress {latest} ist erschienen. Der Zweig {zweig} "
                     f"bekommt weiterhin Sicherheitsupdates; der Wechsel bringt "
                     f"neue Funktionen und kann in Ruhe geplant werden."
                     if zweig_gepflegt else
                     f"Der Zweig {zweig} bekommt keine Sicherheitsupdates mehr. "
                     f"Der Wechsel auf {_zweig(latest)} ist nötig."),
            evidence=[f"Installiert: {current}", f"Neueste: {latest}"],
            recommendation=f"Wechsel auf {latest} auf einer Staging-Kopie testen "
                           f"(Theme, Plugins, Formulare), dann produktiv ausrollen.",
            effort_hours=(0, 0) if sev is Severity.INFO else (1.0, 3.0),
            tags=["backend"], platform="wordpress", claude_fixable=True,
            fix_prompt=f"Plane den Wechsel von WordPress {current} auf {latest}: "
                       f"Kompatibilität von Theme und Plugins prüfen, auf "
                       f"Staging aktualisieren, testen, ausrollen."))
    return out


def _php_and_server(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    php = ctx.stack.php_version
    if php:
        cycle = ctx.intel.eol_for("php", php)
        eol_date = (cycle or {}).get("eol")
        expired = False
        if isinstance(eol_date, str):
            try:
                expired = dt.date.fromisoformat(eol_date) < dt.date.today()
            except ValueError:
                expired = False
        elif eol_date is True:
            expired = True
        if expired:
            out.append(Finding(
                id="cur.php.eol", category=C, severity=Severity.CRITICAL,
                title=f"PHP {php} erhält keine Sicherheitsupdates mehr",
            werte={"php": php, "eol": eol_date},
                summary=f"Support-Ende: {eol_date}. Neue PHP-Lücken werden für "
                        f"diese Version nicht mehr geschlossen.",
                evidence=[f"Erkannt: PHP {php}", f"EOL: {eol_date}"],
                recommendation=f"Auf PHP {BASELINE['php_supported_min']}+ migrieren; "
                               f"vorher Kompatibilität mit PHPCompatibility / "
                               f"Rector prüfen.",
                effort_hours=(8.0, 40.0), tags=["devops", "backend"],
                claude_fixable=True,
                fix_prompt=f"Plane und begleite die Migration von PHP {php} auf eine "
                           f"unterstützte Version: Kompatibilitätsscan des Codes "
                           f"(PHPCompatibility-Ruleset), Liste der Breaking Changes, "
                           f"Anpassung eigener Plugins/Themes, Staging-Test, Rollout.",
                references=["https://www.php.net/supported-versions.php"]))
        else:
            out.append(Finding(
                id="cur.php.ok", category=C, severity=Severity.OK,
                title=f"PHP-Version im Support ({php})",
            werte={"php": php, "eol": eol_date or "unbekannt"},
                summary=f"Support-Ende laut endoflife.date: {eol_date or 'unbekannt'}",
                effort_hours=(0, 0)))

    server = ctx.stack.server or ""
    # Nur Produkte prüfen, die es bei endoflife.date tatsächlich gibt.
    # IIS und LiteSpeed werden dort nicht geführt und würden sonst still
    # gegen einen falschen Feed laufen.
    m = re.search(r"(nginx|apache)[/ ]?([\d.]+)?", server, re.I)
    if m and m.group(2):
        product = {"apache": "apache-http-server",
                   "nginx": "nginx"}[m.group(1).lower()]
        cycle = ctx.intel.eol_for(product, m.group(2))
        if cycle and cycle.get("eol") not in (False, None):
            eol = cycle["eol"]
            try:
                expired = eol is True or dt.date.fromisoformat(str(eol)) < dt.date.today()
            except ValueError:
                expired = False
            if expired:
                out.append(Finding(
                    id="cur.server.eol", category=C, severity=Severity.HIGH,
                    title=f"Webserver-Version ohne Support ({server})",
            werte={"server": server, "name": m.group(1), "version": m.group(2), "eol": eol},
                    summary=f"{m.group(1)} {m.group(2)} hat das Support-Ende erreicht ({eol}).",
                    evidence=[f"Server-Header: {server}"],
                    recommendation="Webserver auf eine unterstützte Version anheben.",
                    effort_hours=(2.0, 8.0), tags=["devops"], claude_fixable=True,
                    fix_prompt=f"Plane das Upgrade von {server} auf eine unterstützte "
                               f"Version inkl. Konfigurationsmigration und Testplan."))
    return out


def _libraries(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for lib, version in sorted(ctx.stack.libraries.items()):
        deprecated = BASELINE["deprecated"].get(lib)
        recommended = BASELINE["libraries"].get(lib)
        vulns = ctx.intel.osv_query(lib, version) if version else ()

        if vulns:
            worst = Severity.HIGH
            if any(v.severity in ("critical",) for v in vulns):
                worst = Severity.CRITICAL
            fixed = next((v.fixed for v in vulns if v.fixed), recommended)
            out.append(Finding(
                id=f"cur.lib.vuln.{lib}", category=C, severity=worst,
                title=f"{lib} {version} hat bekannte Schwachstellen ({len(vulns)})",
                summary="Für die eingesetzte Version sind öffentlich dokumentierte "
                        "Sicherheitslücken registriert.",
                evidence=[f"{v.id}: {v.summary}" for v in vulns],
                recommendation=f"Auf {fixed or 'die aktuelle Version'} aktualisieren.",
                effort_hours=(1.0, 6.0), tags=["frontend"], claude_fixable=True,
                fix_prompt=f"Aktualisiere die Frontend-Bibliothek {lib} von {version} "
                           f"auf {fixed or 'die aktuelle Version'}. Prüfe die "
                           f"Breaking Changes, passe die Aufrufe im Theme/Template an "
                           f"und teste die betroffenen Komponenten.",
                references=[v.url for v in vulns]))
        elif version and recommended and is_older(version, recommended):
            out.append(Finding(
                id=f"cur.lib.old.{lib}", category=C,
                severity=GAP_SEVERITY.get(version_gap(version, recommended), Severity.LOW),
                title=f"{lib} veraltet ({version} → {recommended})",
                summary="Keine offene CVE gefunden, die Version liegt aber "
                        "deutlich hinter dem aktuellen Stand.",
                evidence=[f"Erkannt: {version}", f"Empfohlen: ≥ {recommended}"],
                recommendation=f"Auf {recommended} oder neuer aktualisieren.",
                effort_hours=(0.5, 4.0), tags=["frontend"], claude_fixable=True,
                fix_prompt=f"Aktualisiere {lib} von {version} auf {recommended} "
                           f"und passe betroffene Aufrufe an."))
        if deprecated:
            out.append(Finding(
                id=f"cur.lib.deprecated.{lib}", category=C, severity=Severity.LOW,
                title=f"{lib} wird nicht mehr weiterentwickelt",
                summary=deprecated,
                evidence=[f"Eingesetzt: {lib} {version or '(Version unbekannt)'}"],
                recommendation="Ersatzbibliothek einplanen und schrittweise migrieren.",
                effort_hours=(2.0, 12.0), tags=["frontend"], claude_fixable=True,
                fix_prompt=f"Erstelle einen Migrationsplan weg von {lib}: "
                           f"Fundstellen im Code auflisten, Ersatz vorschlagen, "
                           f"schrittweise ersetzen."))
    return out


def _wp_plugins(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    if ctx.stack.platform != "wordpress" or not ctx.stack.plugins:
        return out

    outdated, abandoned, unknown = [], [], []
    for slug, version in sorted(ctx.stack.plugins.items()):
        # WooCommerce hat mit cur.woo.outdated einen eigenen Befund. Hier
        # noch einmal gelistet, stand es doppelt im Bericht und doppelt im
        # Kostenrahmen.
        if slug == "woocommerce" and ctx.stack.ecommerce == "woocommerce":
            continue
        info = ctx.intel.latest_wp_plugin(slug)
        if not info:
            # Premium-Plugins kommen nicht über die automatischen Updates aus
            # dem Verzeichnis – das Update läuft über das Herstellerkonto.
            unknown.append(f"{slug} {version or ''}".strip()
                           + " – Update manuell über Lizenz/Herstellerkonto prüfen")
            continue
        if info.get("closed"):
            abandoned.append(f"{slug} (aus dem Plugin-Verzeichnis entfernt!)")
            continue
        last = str(info.get("last_updated", ""))[:10]
        if last:
            try:
                age_days = (dt.date.today() - dt.date.fromisoformat(last)).days
                if age_days > 730:
                    abandoned.append(f"{slug}: letztes Update {last} "
                                     f"({age_days // 365} Jahre her)")
            except ValueError:
                pass
        if version and is_older(version, info["version"]):
            outdated.append(f"{slug}: {version} → {info['version']}")

    if outdated:
        out.append(Finding(
            id="cur.wp.plugins.outdated", category=C, severity=Severity.HIGH,
            title=f"{plural(len(outdated), "veraltetes WordPress-Plugin", "veraltete WordPress-Plugins")}",
            werte={"anzahl": len(outdated)},
            summary="Plugin-Schwachstellen sind der mit Abstand häufigste "
                    "Kompromittierungsweg bei WordPress-Installationen.",
            evidence=outdated,
            recommendation="Updates gebündelt auf Staging einspielen, testen, "
                           "dann produktiv. Danach automatische Updates für "
                           "unkritische Plugins aktivieren.",
            effort_hours=(2.0, 10.0), tags=["backend"], platform="wordpress",
            claude_fixable=True,
            fix_prompt="Aktualisiere die folgenden WordPress-Plugins per WP-CLI "
                       "auf Staging, führe nach jedem Update einen Smoke-Test der "
                       "Kernflows aus und dokumentiere Auffälligkeiten:\n"
                       + "\n".join(f"- {o}" for o in outdated)))
    if abandoned:
        out.append(Finding(
            id="cur.wp.plugins.abandoned", category=C, severity=Severity.HIGH,
            title=f"{plural(len(abandoned), "verwaistes oder entferntes Plugin", "verwaiste oder entfernte Plugins")}",
            werte={"anzahl": len(abandoned)},
            summary="Nicht mehr gepflegte Plugins erhalten keine Sicherheitsfixes. "
                    "Aus dem Verzeichnis entfernte Plugins wurden häufig wegen einer "
                    "ungepatchten Lücke gesperrt.",
            evidence=abandoned,
            recommendation="Ersetzen oder entfernen – Priorität nach Funktion.",
            effort_hours=(4.0, 20.0), tags=["backend"], platform="wordpress",
            claude_fixable=True,
            fix_prompt="Für jedes der folgenden verwaisten Plugins: Funktion "
                       "beschreiben, gepflegte Alternative vorschlagen, "
                       "Migrationsaufwand schätzen:\n"
                       + "\n".join(f"- {a}" for a in abandoned)))
    if unknown:
        out.append(Finding(
            id="cur.wp.plugins.premium", category=C, severity=Severity.MEDIUM,
            title=f"{plural(len(unknown), "Plugin nicht im offiziellen Verzeichnis", "Plugins nicht im offiziellen Verzeichnis")}",
            werte={"anzahl": len(unknown)},
            summary="Premium-/Custom-Plugins lassen sich nicht automatisch gegen "
                    "einen Release-Feed prüfen. Genau hier fehlen Updates oft am längsten.",
            evidence=unknown,
            recommendation="Lizenzstatus und Update-Kanal je Plugin dokumentieren; "
                           "für Custom-Code ein Repository mit Review-Prozess einführen.",
            effort_hours=(1.0, 4.0), tags=["pm"], platform="wordpress"))
    return out


def _wp_standardinhalte(ctx: Context) -> list[Finding]:
    funde = ctx.extra.get("wp_standardinhalte") or []
    if not funde:
        return []
    arten = sorted({art for _, art in funde})
    return [Finding(
        id="cur.wp.default_content", category=C, severity=Severity.LOW,
        title="WordPress-Standardinhalte noch online",
        werte={"arten": ", ".join(arten)},
        summary="Beispielinhalte aus der WordPress-Installation sind noch "
                "veröffentlicht. Sie wirken unfertig, landen im Suchindex und "
                "verraten nebenbei das System.",
        evidence=[f"{art}: {url}" for url, art in funde],
        recommendation="Im WordPress-Backend löschen (Seiten → "
                       "„Beispiel-Seite“, Beiträge → „Hallo Welt!“, "
                       "Kommentare → Demo-Kommentar) und aus dem Papierkorb "
                       "entfernen; danach prüfen, dass die Adresse 404 liefert.",
        effort_hours=(0.1, 0.25), tags=["backend"], platform="wordpress",
        claude_fixable=True,
        fix_prompt="Lösche die WordPress-Standardinhalte (Beispiel-Seite, "
                   "„Hallo Welt!“, Demo-Kommentar) per WP-CLI und prüfe, dass "
                   "die Adressen 404 liefern.")]


def _generic_signals(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    html = ctx.html_all
    if re.search(r"UA-\d{4,}|google-analytics\.com/analytics\.js", html):
        out.append(Finding(
            id="cur.analytics.ua_eol", category=C, severity=Severity.MEDIUM,
            title="Universal Analytics (UA) noch eingebunden",
            summary="Universal Analytics wurde abgeschaltet – es werden keine "
                    "Daten mehr erhoben, das Skript kostet aber weiterhin Ladezeit.",
            recommendation="UA-Snippet entfernen, GA4 oder eine "
                           "datenschutzfreundliche Alternative sauber einbinden.",
            effort_hours=(1.0, 3.0), tags=["frontend", "seo"], claude_fixable=True,
            fix_prompt="Entferne das Universal-Analytics-Snippet und stelle das "
                       "Tracking vollständig auf GA4 (oder Matomo/Plausible) um."))
    if re.search(r"jquery-migrate", html, re.I):
        out.append(Finding(
            id="cur.jquery_migrate", category=C, severity=Severity.LOW,
            title="jQuery Migrate im Produktivbetrieb aktiv",
            summary="jQuery Migrate ist eine Übergangshilfe für veralteten Code "
                    "und ein verlässlicher Indikator für technische Schulden.",
            recommendation="Konsolen-Warnungen auswerten, betroffenen Code "
                           "modernisieren, Migrate anschließend deaktivieren.",
            effort_hours=(2.0, 12.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Finde alle jQuery-Aufrufe, die jQuery Migrate benötigen, "
                       "modernisiere sie und entferne das Migrate-Skript."))
    if re.search(r"<!--\s*(TODO|FIXME|HACK)", html, re.I):
        out.append(Finding(
            id="cur.todo_markers", category=C, severity=Severity.INFO,
            title="TODO/FIXME-Kommentare im ausgelieferten HTML",
            summary="Entwicklungsartefakte erreichen die Produktion.",
            recommendation="Build-Prozess mit HTML-Minifizierung und "
                           "Kommentar-Stripping einrichten.",
            effort_hours=(0.5, 2.0), tags=["frontend"]))
    return out


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for fn in (_core, _php_and_server, _libraries, _wp_plugins,
               _wp_standardinhalte, _generic_signals):
        try:
            out.extend(fn(ctx))
        except Exception as exc:  # pragma: no cover
            out.append(Finding(id=f"cur.error.{fn.__name__}", category=C,
                               severity=Severity.INFO,
                               title=f"Prüfung {fn.__name__} fehlgeschlagen",
                               summary=str(exc), effort_hours=(0, 0)))
    return out
