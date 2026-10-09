"""Punkt 1: Öffentlich erreichbare Dateien/Pfade, die nicht öffentlich sein sollten.

Ausschließlich einfache GET-Requests auf statische Pfade – keine Exploits,
keine Brute-Force, keine Payloads.
"""
from __future__ import annotations

import re

from ..context import Context
from ..models import Category, Finding, Severity

C = Category.SECURITY

# (Pfad, ID, Titel, Severity, Erwartungs-Signatur im Body)
COMMON = [
    ("/.git/HEAD", "expo.git", "Git-Repository öffentlich erreichbar",
     Severity.CRITICAL, r"ref:\s*refs/"),
    ("/.env", "expo.env", ".env-Datei öffentlich erreichbar",
     Severity.CRITICAL, r"(APP_KEY|DB_PASSWORD|SECRET|API_KEY|DATABASE_URL)"),
    ("/.svn/entries", "expo.svn", "SVN-Metadaten öffentlich", Severity.HIGH, r"\d+"),
    ("/.DS_Store", "expo.dsstore", ".DS_Store öffentlich", Severity.LOW, r"Bud1|\x00"),
    ("/composer.json", "expo.composer", "composer.json öffentlich lesbar",
     Severity.LOW, r'"require"'),
    ("/package.json", "expo.packagejson", "package.json öffentlich lesbar",
     Severity.LOW, r'"dependencies"|"devDependencies"'),
    ("/phpinfo.php", "expo.phpinfo", "phpinfo() öffentlich erreichbar",
     Severity.HIGH, r"PHP Version|phpinfo\(\)"),
    ("/server-status", "expo.serverstatus", "Apache server-status öffentlich",
     Severity.MEDIUM, r"Apache Server Status"),
    ("/.well-known/security.txt", "expo.securitytxt", "security.txt",
     Severity.OK, r"Contact:"),
]

WORDPRESS = [
    ("/wp-config.php.bak", "expo.wpconfig.bak", "Backup der wp-config.php erreichbar",
     Severity.CRITICAL, r"DB_PASSWORD|DB_NAME"),
    ("/wp-config.php~", "expo.wpconfig.tilde", "wp-config.php~ erreichbar",
     Severity.CRITICAL, r"DB_PASSWORD|DB_NAME"),
    ("/wp-config.txt", "expo.wpconfig.txt", "wp-config.txt erreichbar",
     Severity.CRITICAL, r"DB_PASSWORD|DB_NAME"),
    ("/wp-content/debug.log", "expo.debuglog", "WordPress debug.log öffentlich",
     Severity.HIGH, r"PHP (Notice|Warning|Fatal)|Stack trace"),
    ("/wp-content/uploads/", "expo.uploads_listing", "Directory-Listing in /uploads/",
     Severity.MEDIUM, r"Index of /"),
    ("/wp-json/wp/v2/users", "expo.wp_users", "Benutzerliste über die WP-REST-API",
     Severity.MEDIUM, r'"slug"\s*:'),
    ("/xmlrpc.php", "expo.xmlrpc", "XML-RPC aktiv",
     Severity.MEDIUM, r"XML-RPC server accepts POST requests only"),
    ("/readme.html", "expo.wp_readme", "WordPress readme.html (verrät Version)",
     Severity.LOW, r"WordPress"),
    ("/wp-admin/install.php", "expo.wp_install", "install.php erreichbar",
     Severity.HIGH, r"WordPress|Installation"),
]

BACKUPS = [
    "/backup.zip", "/backup.sql", "/dump.sql", "/db.sql", "/database.sql",
    "/site.zip", "/www.zip", "/backup.tar.gz",
]

REMEDIATION = {
    "expo.git": "Verzeichnis `.git` aus dem Webroot entfernen bzw. serverseitig "
                "sperren (`location ~ /\\.git { deny all; }`) und alle im Repo "
                "enthaltenen Secrets rotieren.",
    "expo.env": "`.env` aus dem Webroot nehmen, Zugriff sperren und **alle** darin "
                "enthaltenen Zugangsdaten sofort rotieren.",
    "expo.wp_users": "REST-API-Userendpunkt für nicht angemeldete Nutzer sperren "
                     "(Filter `rest_endpoints`) – erschwert gezieltes Passwort-Raten.",
    "expo.xmlrpc": "xmlrpc.php sperren, sofern nicht für Jetpack/App benötigt.",
    "expo.debuglog": "`WP_DEBUG_LOG` deaktivieren bzw. Logdatei außerhalb des "
                     "Webroots ablegen und die alte Datei löschen.",
    "expo.uploads_listing": "Directory-Listing abschalten (`autoindex off;` / "
                            "`Options -Indexes`).",
}


def _readme(url: str, path: str, body: str, page) -> Finding:
    """readme.html verrät nur dann etwas, wenn eine Version darin steht.

    Aktuelle WordPress-Versionen liefern die readme.html ohne
    Versionsnummer aus. Bis 1.19 hieß der Befund trotzdem „verrät Version“.
    """
    version = re.search(r"Version\s+(\d+\.\d+(?:\.\d+)?)", body[:8000], re.I)
    if version:
        return Finding(
            id="expo.wp_readme", category=C, severity=Severity.LOW,
            title=f"WordPress readme.html verrät die Version ({version.group(1)})",
            url=url, werte={"pfad": path, "variante": "offen",
                            "version": version.group(1)},
            summary=f"`{path}` nennt die installierte WordPress-Version. "
                    "Das erleichtert gezielte Angriffe auf bekannte Lücken.",
            evidence=[f"{url} → 200", f"Gefunden: „{version.group(0)}“"],
            recommendation=f"Zugriff auf `{path}` sperren oder die Datei "
                           "entfernen (sie kommt mit jedem Update wieder – "
                           "Sperre in der Serverkonfiguration ist dauerhaft).",
            effort_hours=(0.25, 0.5), tags=["devops"], claude_fixable=True,
            fix_prompt=f"Sperre `{path}` in der Serverkonfiguration.")
    return Finding(
        id="expo.wp_readme", category=C, severity=Severity.INFO,
        title="WordPress erkennbar (readme.html erreichbar)",
        url=url, werte={"pfad": path, "variante": "erkennbar"},
        summary=f"`{path}` ist erreichbar, nennt aber keine Version. Es zeigt "
                "nur, dass WordPress im Einsatz ist – das verraten auch die "
                "Pfade jeder Seite.",
        evidence=[f"{url} → 200 ({page.bytes} Bytes), keine Versionsangabe"],
        recommendation=f"Optional: `{path}` sperren.",
        effort_hours=(0, 0), tags=["devops"])


# Das Installationsformular – erst dann kann jemand die Seite übernehmen
_INSTALL_FORMULAR = re.compile(
    r'(name=["\']weblog_title|id=["\']setup["\']|name=["\']admin_password|'
    r'language-continue|setup-config\.php)', re.I)
_BEREITS = re.compile(r"(already installed|bereits installiert|"
                      r"Du scheinst WordPress bereits|Sie scheinen WordPress bereits)",
                      re.I)


def _install(url: str, path: str, body: str) -> Finding:
    """install.php: Gefahr nur, wenn das Formular erscheint.

    Auf einer installierten Seite zeigt sie „bereits installiert“ – das
    ist kein Einfallstor. Bis 1.19 hieß das trotzdem HOCH und Phase 0,
    „Gefahr im Verzug“ (charcoal24, 09.10.2026).
    """
    if _INSTALL_FORMULAR.search(body[:20000]) and not _BEREITS.search(body[:20000]):
        return Finding(
            id="expo.wp_install", category=C, severity=Severity.CRITICAL,
            title="WordPress-Installationsformular öffentlich erreichbar",
            url=url, werte={"pfad": path, "variante": "formular"},
            summary="Wer die Seite aufruft, kann die Installation abschließen "
                    "und mit eigener Datenbank und eigenem Administrator die "
                    "Website übernehmen.",
            evidence=[f"{url} → 200 mit Installationsformular"],
            recommendation="Installation sofort abschließen oder `/wp-admin/"
                           "install.php` sperren; prüfen, ob die Seite schon "
                           "übernommen wurde.",
            effort_hours=(0.5, 1.0), tags=["devops"], claude_fixable=True,
            fix_prompt="Sperre /wp-admin/install.php und prüfe die "
                       "Administratorkonten auf Fremdzugänge.")
    return Finding(
        id="expo.wp_install", category=C, severity=Severity.LOW,
        title="install.php erreichbar (zeigt „bereits installiert“)",
        url=url, werte={"pfad": path, "variante": "installiert"},
        summary="Die Datei meldet nur, dass WordPress bereits installiert ist. "
                "Ein Einfallstor ist das nicht; sie verrät lediglich, dass "
                "WordPress läuft.",
        evidence=[f"{url} → 200, Hinweis „bereits installiert“"
                  if _BEREITS.search(body[:20000]) else f"{url} → 200"],
        recommendation=f"Optional `{path}` in der Serverkonfiguration sperren.",
        effort_hours=(0.1, 0.25), tags=["devops"], claude_fixable=True,
        fix_prompt=f"Sperre `{path}` in der Serverkonfiguration.")


def _check_path(ctx: Context, path: str, fid: str, title: str,
                severity: Severity, signature: str) -> Finding | None:
    url = ctx.url(path)
    page = ctx.client.get(url, allow_redirects=False)
    if not page.ok or page.status != 200:
        return None
    body = page.html or ""
    if signature and not re.search(signature, body[:8000], re.I):
        return None
    if fid == "expo.wp_readme":
        return _readme(url, path, body, page)
    if fid == "expo.wp_install":
        return _install(url, path, body)
    if severity is Severity.OK:
        return Finding(id=fid, category=C, severity=Severity.OK,
                       title=f"{title} vorhanden", url=url,
                       # Dieselbe ID trifft beide Faelle - vorhanden ist hier
                       # gut, sonst schlecht. Die Variante entscheidet.
                       werte={"pfad": path, "variante": "ok"},
                       summary="Guter Praxis-Nachweis.", effort_hours=(0, 0))
    return Finding(
        id=fid, category=C, severity=severity, title=title, url=url,
        werte={"pfad": path, "variante": "offen"},
        summary=f"`{path}` liefert HTTP 200 mit erwartetem Inhalt.",
        evidence=[f"{url} → 200 ({page.bytes} Bytes)", body[:200].strip()],
        recommendation=REMEDIATION.get(
            fid, f"Zugriff auf `{path}` serverseitig unterbinden oder die Datei entfernen."),
        effort_hours=(0.3, 2.0), tags=["devops"], claude_fixable=True,
        fix_prompt=f"Sperre bzw. entferne den öffentlich erreichbaren Pfad `{path}` "
                   f"und verifiziere anschließend, dass er 403/404 liefert. "
                   f"{REMEDIATION.get(fid, '')}",
    )


def run(ctx: Context) -> list[Finding]:
    if not ctx.config.check_exposed_paths:
        return []
    out: list[Finding] = []
    checks = list(COMMON)
    if ctx.stack.platform == "wordpress":
        checks += WORDPRESS
    for path, fid, title, sev, sig in checks:
        finding = _check_path(ctx, path, fid, title, sev, sig)
        if finding:
            out.append(finding)

    if not any(f.id == "expo.securitytxt" for f in out):
        out.append(Finding(
            id="expo.securitytxt.missing", category=C, severity=Severity.LOW,
            title="security.txt fehlt",
            summary="Ohne /.well-known/security.txt haben Sicherheitsforscher "
                    "keinen definierten Meldeweg.",
            recommendation="`/.well-known/security.txt` mit Contact-, Policy- und "
                           "Expires-Feld anlegen (RFC 9116).",
            url=ctx.url("/.well-known/security.txt"),
            effort_hours=(0.3, 1.0), tags=["devops"], claude_fixable=True,
            fix_prompt="Erzeuge eine RFC-9116-konforme security.txt unter "
                       "/.well-known/security.txt.",
            references=["https://securitytxt.org/"],
        ))

    # Backups nur stichprobenartig
    found_backups = []
    for path in BACKUPS:
        page = ctx.client.head(ctx.url(path), allow_redirects=False)
        if not (page.ok and page.status == 200):
            continue
        # HEAD liefert keinen Body – deshalb Content-Length auswerten und nur
        # ersatzweise auf die tatsächlich gelesene Größe zurückfallen.
        try:
            size = int(page.headers.get("content-length", "") or 0)
        except ValueError:
            size = 0
        size = size or page.bytes
        ctype = page.headers.get("content-type", "")
        if size > 512 and "text/html" not in ctype:
            found_backups.append(f"{ctx.url(path)} ({size} Bytes, {ctype or 'ohne Content-Type'})")
    if found_backups:
        out.append(Finding(
            id="expo.backup_archive", category=C, severity=Severity.CRITICAL,
            title="Backup-Archiv öffentlich herunterladbar",
            summary="Ein öffentlich erreichbares Backup enthält typischerweise "
                    "Datenbank-Zugangsdaten, Kundendaten und den kompletten Quellcode.",
            evidence=found_backups,
            recommendation="Archiv sofort entfernen, Zugangsdaten rotieren, "
                           "Zugriffslogs auf Downloads prüfen.",
            effort_hours=(1.0, 4.0), tags=["devops"], claude_fixable=True,
            fix_prompt="Entferne die öffentlich erreichbaren Backup-Archive aus dem "
                       "Webroot, sperre den Pfad und erstelle eine Checkliste zur "
                       "Rotation der betroffenen Zugangsdaten.",
        ))
    return out
