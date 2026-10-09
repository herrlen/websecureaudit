"""Punkt 1: Sicherheits-Header, Cookies, CORS, Mixed Content, Formulare."""
from __future__ import annotations

import re
import urllib.parse as urlparse

from ..context import Context
from ..seitentyp import ist_shop
from ..models import Category, Finding, Severity

C = Category.SECURITY


def _f(**kw) -> Finding:
    kw.setdefault("category", C)
    return Finding(**kw)


# --------------------------------------------------------------------- Header
HEADER_SPECS = [
    {
        "header": "strict-transport-security",
        "id": "sec.hsts",
        "title": "HSTS-Header fehlt",
        "severity": Severity.HIGH,
        "summary": "Ohne Strict-Transport-Security kann ein Angreifer im selben "
                   "Netz die erste Verbindung auf HTTP downgraden (SSL-Stripping).",
        "recommendation": "Header setzen: `Strict-Transport-Security: max-age=31536000; includeSubDomains`. Optional `preload` – nur, wenn alle Subdomains dauerhaft HTTPS können: Der Eintrag in die Preload-Liste der Browser ist praktisch nicht rückgängig zu machen.",
        "effort": (0.5, 1.5),
        "tags": ["devops"],
    },
    {
        "header": "content-security-policy",
        "id": "sec.csp",
        "title": "Content-Security-Policy fehlt",
        "severity": Severity.HIGH,
        "summary": "Ohne CSP kann eingeschleustes JavaScript (XSS, kompromittiertes "
                   "Drittanbieter-Skript) ungehindert laufen.",
        "recommendation": "CSP zunächst im Report-Only-Modus ausrollen, Verstöße "
                          "sammeln, dann scharf schalten.",
        # Nur bei Shops: Dort setzen Kreditkarten-Skimmer an
        "shop": {"summary": "Ohne CSP kann eingeschleustes JavaScript (XSS, "
                            "kompromittiertes Third-Party-Skript, Magecart-"
                            "Skimmer im Checkout) ungehindert laufen.",
                 "recommendation": "CSP zunächst im Report-Only-Modus "
                                   "ausrollen, Verstöße sammeln, dann scharf "
                                   "schalten. Für Shops besonders wichtig, da "
                                   "Kreditkarten-Skimmer genau hier ansetzen."},
        "effort": (4.0, 16.0),
        "tags": ["frontend", "devops"],
    },
    {
        "header": "x-content-type-options",
        "id": "sec.xcto",
        "title": "X-Content-Type-Options fehlt",
        "severity": Severity.MEDIUM,
        "summary": "Browser dürfen den Content-Type erraten (MIME-Sniffing).",
        "recommendation": "`X-Content-Type-Options: nosniff` setzen.",
        "effort": (0.2, 0.5),
        "tags": ["devops"],
    },
    {
        "header": "referrer-policy",
        "id": "sec.referrer",
        "title": "Referrer-Policy fehlt",
        "severity": Severity.LOW,
        "summary": "Vollständige URLs (inkl. Suchbegriffen, Token in Query-Strings) "
                   "werden an Drittseiten weitergegeben.",
        "recommendation": "`Referrer-Policy: strict-origin-when-cross-origin` setzen.",
        "effort": (0.2, 0.5),
        "tags": ["devops"],
    },
    {
        "header": "permissions-policy",
        "id": "sec.permissions",
        "title": "Permissions-Policy fehlt",
        "severity": Severity.LOW,
        "summary": "Eingebettete Skripte/Iframes dürfen Kamera, Mikrofon, "
                   "Geolocation etc. anfragen.",
        "recommendation": "`Permissions-Policy: geolocation=(), camera=(), "
                          "microphone=(), payment=(self)` setzen.",
        "effort": (0.3, 1.0),
        "tags": ["devops"],
    },
    {
        "header": "cross-origin-opener-policy",
        "id": "sec.coop",
        "title": "Cross-Origin-Opener-Policy fehlt",
        "severity": Severity.INFO,
        "summary": "COOP isoliert den Browsing-Context gegen Cross-Origin-Angriffe.",
        "recommendation": "`Cross-Origin-Opener-Policy: same-origin` prüfen "
                          "(Achtung bei OAuth-Popups und Payment-Iframes).",
        "effort": (0.5, 2.0),
        "tags": ["devops"],
    },
]


def check_headers(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    h = ctx.home.headers
    for spec in HEADER_SPECS:
        name = spec["header"]
        if name in h:
            continue
        shop = "shop" in spec and ist_shop(ctx)
        texte = spec["shop"] if shop else spec
        out.append(_f(
            id=spec["id"], title=spec["title"], severity=spec["severity"],
            summary=texte["summary"], recommendation=texte["recommendation"],
            werte={"variante": "shop"} if shop else {},
            evidence=[f"Antwort-Header `{name}` nicht vorhanden auf {ctx.home.final_url}"],
            url=ctx.home.final_url, effort_hours=spec["effort"], tags=spec["tags"],
            claude_fixable=True,
            fix_prompt=f"Setze den HTTP-Header `{name}` gemäß Empfehlung "
                       f"({spec['recommendation']}) in der Server-/Plattform-"
                       f"Konfiguration und verifiziere ihn anschließend per curl.",
            references=[f"https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/{name}"],
        ))

    # HSTS-Qualität
    hsts = h.get("strict-transport-security", "")
    if hsts:
        m = re.search(r"max-age=(\d+)", hsts)
        age = int(m.group(1)) if m else 0
        problems = []
        if age < 15552000:
            problems.append(f"max-age zu kurz ({age}s, empfohlen ≥ 31536000)")
        if "includesubdomains" not in hsts.lower():
            problems.append("includeSubDomains fehlt")
        if problems:
            out.append(_f(
                id="sec.hsts.weak", title="HSTS-Konfiguration zu schwach",
                severity=Severity.MEDIUM,
                summary="HSTS ist gesetzt, greift aber nicht vollständig.",
                evidence=[hsts] + problems,
                recommendation="`max-age=31536000; includeSubDomains` verwenden. "
                               "`preload` nur optional und nur, wenn alle "
                               "Subdomains dauerhaft HTTPS können – der Eintrag "
                               "in die Preload-Liste ist praktisch nicht "
                               "rückgängig zu machen.",
                url=ctx.home.final_url, effort_hours=(0.2, 0.5), tags=["devops"],
                claude_fixable=True,
                fix_prompt="Korrigiere den Strict-Transport-Security-Header auf "
                           "max-age=31536000; includeSubDomains.",
            ))

    # CSP-Qualität
    csp = h.get("content-security-policy", "")
    if csp:
        weak = []
        if "unsafe-inline" in csp:
            weak.append("'unsafe-inline' erlaubt Inline-Skripte – XSS-Schutz stark reduziert")
        if "unsafe-eval" in csp:
            weak.append("'unsafe-eval' erlaubt eval()")
        if re.search(r"(script-src|default-src)[^;]*\*", csp):
            weak.append("Wildcard (*) in script-src/default-src")
        if "object-src" not in csp:
            weak.append("object-src 'none' fehlt")
        if "frame-ancestors" not in csp:
            weak.append("frame-ancestors fehlt (Clickjacking)")
        if weak:
            out.append(_f(
                id="sec.csp.weak", title="Content-Security-Policy ist zu permissiv",
                severity=Severity.MEDIUM,
                summary="Eine CSP ist vorhanden, hebt ihren Schutz aber teilweise auf.",
                evidence=[csp[:400]] + weak,
                recommendation="Nonce-/Hash-basierte CSP statt 'unsafe-inline'; "
                               "object-src 'none'; frame-ancestors 'self'; base-uri 'self'.",
                url=ctx.home.final_url, effort_hours=(4.0, 12.0),
                tags=["frontend"], claude_fixable=True,
                fix_prompt="Härte die bestehende CSP: ersetze 'unsafe-inline' durch "
                           "Nonces/Hashes, ergänze object-src 'none', base-uri 'self', "
                           "frame-ancestors 'self'. Liefere eine Report-Only-Variante "
                           "für den Testbetrieb mit.",
            ))

    # Clickjacking
    if "frame-ancestors" not in csp and "x-frame-options" not in h:
        out.append(_f(
            id="sec.clickjacking", title="Kein Clickjacking-Schutz",
            severity=Severity.MEDIUM,
            summary="Die Seite kann in einen fremden Iframe eingebettet und "
                    "für Klick-Hijacking missbraucht werden.",
            evidence=["Weder X-Frame-Options noch CSP frame-ancestors gesetzt"],
            recommendation="`X-Frame-Options: SAMEORIGIN` und/oder "
                           "CSP `frame-ancestors 'self'` setzen.",
            url=ctx.home.final_url, effort_hours=(0.2, 0.5), tags=["devops"],
            claude_fixable=True,
            fix_prompt="Ergänze Clickjacking-Schutz per X-Frame-Options: SAMEORIGIN "
                       "und CSP frame-ancestors 'self'.",
        ))

    # Informationslecks
    leaks = []
    for header in ("x-powered-by", "x-aspnet-version", "x-generator",
                   "x-drupal-cache", "x-redirect-by"):
        if header in h:
            leaks.append(f"{header}: {h[header]}")
    server = h.get("server", "")
    if re.search(r"\d+\.\d+", server):
        leaks.append(f"server: {server}")
    if leaks:
        out.append(_f(
            id="sec.info_leak", title="Software-Versionen werden preisgegeben",
            severity=Severity.LOW,
            summary="Header verraten konkrete Versionen und erleichtern "
                    "automatisierten Angreifern die Auswahl passender Exploits.",
            evidence=leaks, url=ctx.home.final_url,
            recommendation="`X-Powered-By` entfernen (`expose_php = Off`), "
                           "Server-Tokens abschalten (`server_tokens off;` / "
                           "`ServerTokens Prod`).",
            effort_hours=(0.3, 1.0), tags=["devops"], claude_fixable=True,
            fix_prompt="Entferne versionsverratende HTTP-Header "
                       "(X-Powered-By, Server-Tokens) in der Serverkonfiguration.",
        ))
    return out


# -------------------------------------------------------------------- Cookies
def check_cookies(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    raw: list[str] = []
    for page in ctx.pages[:3]:
        sc = page.headers.get("set-cookie")
        if sc:
            raw.extend(re.split(r",(?=[^;=]+=)", sc))
    if not raw:
        return out

    insecure, no_httponly, no_samesite = [], [], []
    for cookie in raw:
        name = cookie.split("=", 1)[0].strip()
        low = cookie.lower()
        session_like = re.search(
            r"sess|auth|token|login|wordpress_logged|wp-|cart|customer|_shopify_s",
            name, re.I)
        if "secure" not in low:
            insecure.append(name)
        if session_like and "httponly" not in low:
            no_httponly.append(name)
        if "samesite" not in low:
            no_samesite.append(name)

    if insecure:
        out.append(_f(
            id="sec.cookie.secure", title="Cookies ohne Secure-Flag",
            severity=Severity.MEDIUM,
            summary="Cookies ohne `Secure` können über unverschlüsselte "
                    "Verbindungen abfließen.",
            evidence=[f"Betroffen: {', '.join(insecure)}"],
            recommendation="Alle Cookies mit `Secure` ausliefern.",
            effort_hours=(0.5, 2.0), tags=["backend"], claude_fixable=True,
            fix_prompt="Setze das Secure-Flag für alle Cookies "
                       "(Plattform-/Framework-Session-Konfiguration).",
        ))
    if no_httponly:
        out.append(_f(
            id="sec.cookie.httponly", title="Session-Cookies ohne HttpOnly",
            severity=Severity.HIGH,
            summary="Session-Cookies sind per JavaScript auslesbar – "
                    "bei einem XSS ist die Sitzungsübernahme trivial.",
            evidence=[f"Betroffen: {', '.join(no_httponly)}"],
            recommendation="`HttpOnly` für alle Session-/Auth-Cookies setzen.",
            effort_hours=(0.5, 2.0), tags=["backend"], claude_fixable=True,
            fix_prompt="Setze HttpOnly für alle Session- und Auth-Cookies.",
        ))
    if no_samesite:
        out.append(_f(
            id="sec.cookie.samesite", title="Cookies ohne SameSite-Attribut",
            severity=Severity.LOW,
            summary="Ohne SameSite sind CSRF-Angriffe leichter möglich.",
            evidence=[f"Betroffen: {', '.join(no_samesite)}"],
            recommendation="`SameSite=Lax` (bzw. `None; Secure` für Cross-Site-"
                           "Zahlungsflows) setzen.",
            effort_hours=(0.5, 2.0), tags=["backend"], claude_fixable=True,
            fix_prompt="Ergänze SameSite=Lax für alle Cookies, Ausnahmen nur "
                       "für dokumentierte Cross-Site-Flows.",
        ))
    return out


# ------------------------------------------------------------- Mixed / CORS
SUBRESOURCE_TAGS = {"img": "src", "script": "src", "iframe": "src",
                    "source": "src", "video": "src", "audio": "src",
                    "embed": "src", "track": "src", "object": "data",
                    "form": "action"}
# link-Relationen, bei denen die Ressource tatsächlich geladen wird
LOADED_REL = {"stylesheet", "preload", "prefetch", "icon", "shortcut",
              "apple-touch-icon", "manifest", "modulepreload"}


def check_mixed_content(ctx: Context) -> list[Finding]:
    """Nur tatsächlich geladene Ressourcen zählen – ein <a href="http://…">
    ist ein normaler Link und kein Mixed Content."""
    out: list[Finding] = []
    hits: list[str] = []
    for page in ctx.pages:
        soup = ctx.soup(page)
        candidates: list[str] = []
        for tag, attr in SUBRESOURCE_TAGS.items():
            for el in soup.find_all(tag):
                value = el.get(attr)
                if value:
                    candidates.append(value)
                srcset = el.get("srcset")
                if srcset:
                    candidates.extend(part.strip().split(" ")[0]
                                      for part in srcset.split(","))
        for el in soup.find_all("link", href=True):
            rels = {str(r).lower() for r in (el.get("rel") or [])}
            if rels & LOADED_REL:
                candidates.append(el["href"])
        for url in candidates:
            if not url.lower().startswith("http://"):
                continue
            if url.startswith("http://localhost") or url.startswith("http://127."):
                continue
            hits.append(f"{page.url} → {url}")
    if hits:
        out.append(_f(
            id="sec.mixed_content", title="Mixed Content (HTTP-Ressourcen auf HTTPS-Seite)",
            severity=Severity.MEDIUM,
            summary="Unverschlüsselt geladene Ressourcen werden von Browsern "
                    "blockiert oder als unsicher markiert.",
            evidence=hits,
            recommendation="Alle Ressourcen auf https:// umstellen; "
                           "`upgrade-insecure-requests` in der CSP ergänzen.",
            effort_hours=(1.0, 4.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Ersetze alle http://-Ressourcenverweise durch https:// "
                       "(Templates, Datenbank-Inhalte, Theme-Assets) und ergänze "
                       "upgrade-insecure-requests in der CSP.",
        ))
    return out


def check_cors(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    h = ctx.home.headers
    acao = h.get("access-control-allow-origin", "")
    acac = h.get("access-control-allow-credentials", "").lower()
    if acao == "*" and acac == "true":
        out.append(_f(
            id="sec.cors.wildcard_creds",
            title="CORS: Wildcard-Origin zusammen mit Credentials",
            severity=Severity.HIGH,
            summary="Jede fremde Seite darf authentifizierte Requests lesen.",
            evidence=[f"Access-Control-Allow-Origin: {acao}",
                      f"Access-Control-Allow-Credentials: {acac}"],
            recommendation="Origin-Allowlist statt Wildcard verwenden.",
            effort_hours=(1.0, 3.0), tags=["backend"], claude_fixable=True,
            fix_prompt="Ersetze die CORS-Wildcard durch eine explizite "
                       "Origin-Allowlist; Credentials nur für erlaubte Origins.",
        ))
    elif acao == "*":
        out.append(_f(
            id="sec.cors.wildcard", title="CORS erlaubt beliebige Origins",
            severity=Severity.LOW,
            summary="Access-Control-Allow-Origin: * – bei öffentlichen Assets "
                    "unkritisch, bei API-Endpunkten prüfen.",
            evidence=[f"Access-Control-Allow-Origin: {acao}"],
            recommendation="Für datenführende Endpunkte auf Allowlist umstellen.",
            effort_hours=(0.5, 2.0), tags=["backend"],
        ))
    return out


# ------------------------------------------------------------------ Formulare
# Öffentliche Formulare ohne Zustandsänderung in einem Konto. Sie tragen
# bewusst keinen Nonce: WooCommerce lässt „In den Warenkorb“ ohne Nonce,
# weil Nonces das Page-Caching brechen. Ein CSRF-Angriff braucht eine
# Sitzung, deren Rechte er missbraucht – Suche, Warenkorb, Newsletter mit
# Double-Opt-in, Kontakt, Kommentar und Login haben keine solche.
OEFFENTLICH = re.compile(
    r"(variations_form|\bcart\b|add-to-cart|add_to_cart|woocommerce-product|"
    r"search|suche|searchform|newsletter|mailpoet|subscribe|abonn|"
    r"wpforms|wpcf7|contact|kontakt|comment|login|loginform|register|"
    r"lostpassword|lost_password)", re.I)


def _oeffentlich(form) -> bool:
    if (form.get("role") or "").lower() == "search":
        return True
    merkmale = " ".join([
        form.get("id") or "", " ".join(form.get("class") or []),
        form.get("action") or "", form.get("name") or "",
        " ".join((i.get("name") or "") + " " + (i.get("type") or "")
                 for i in form.find_all(["input", "button"]))])
    return bool(OEFFENTLICH.search(merkmale))


def check_forms(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    insecure_action, no_csrf, pw_over_http = [], [], []
    for page in ctx.pages:
        soup = ctx.soup(page)
        for form in soup.find_all("form"):
            action = (form.get("action") or "").strip()
            method = (form.get("method") or "get").lower()
            has_pw = bool(form.find("input", {"type": "password"}))
            fields = " ".join(
                (i.get("name") or "") for i in form.find_all("input"))
            if action.startswith("http://"):
                insecure_action.append(f"{page.url}: action={action}")
                if has_pw:
                    pw_over_http.append(f"{page.url}: Passwortfeld an {action}")
            if method == "post" and not _oeffentlich(form) and not re.search(
                    r"csrf|token|nonce|_wpnonce|authenticity", fields, re.I):
                label = (form.get("id") or form.get("class") or action or "?")
                no_csrf.append(f"{page.url}: <form action={action or '/'}> ({label})")

    if pw_over_http:
        out.append(_f(
            id="sec.form.password_http", title="Passwortübertragung über HTTP",
            severity=Severity.CRITICAL,
            summary="Zugangsdaten werden unverschlüsselt übertragen.",
            evidence=pw_over_http,
            recommendation="Form-Action sofort auf HTTPS umstellen.",
            effort_hours=(0.5, 2.0), tags=["backend"], claude_fixable=True,
            fix_prompt="Stelle alle Formular-Actions mit Passwortfeldern auf HTTPS um.",
        ))
    elif insecure_action:
        out.append(_f(
            id="sec.form.http_action", title="Formulare senden an HTTP-Endpunkte",
            severity=Severity.HIGH,
            summary="Formulardaten verlassen den verschlüsselten Kanal.",
            evidence=insecure_action,
            recommendation="Alle Form-Actions auf HTTPS umstellen.",
            effort_hours=(0.5, 2.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Stelle alle Formular-Actions auf https:// um.",
        ))
    if no_csrf:
        out.append(_f(
            id="sec.form.csrf", title="POST-Formulare ohne erkennbaren CSRF-Token",
            severity=Severity.MEDIUM,
            summary="Ohne CSRF-Token können Aktionen im Namen eingeloggter "
                    "Nutzer ausgelöst werden. Hinweis: manche Frameworks setzen "
                    "den Token per JavaScript – bitte manuell gegenprüfen.",
            evidence=no_csrf,
            recommendation="Für Formulare, die im Konto etwas ändern: "
                           "CSRF-Token serverseitig erzeugen und validieren "
                           "(WordPress: `wp_nonce_field()` / `check_admin_referer()`). "
                           "Öffentliche Formulare wie Warenkorb, Suche oder "
                           "Newsletter brauchen keinen.",
            effort_hours=(2.0, 8.0), tags=["backend"], claude_fixable=True,
            fix_prompt="Ergänze CSRF-Schutz für alle POST-Formulare "
                       "(Token-Generierung + serverseitige Validierung) und "
                       "dokumentiere, welche Formulare bereits geschützt waren.",
        ))
    return out


# -------------------------------------------------------------- HTTP→HTTPS
def check_https_redirect(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    parsed = urlparse.urlparse(ctx.base)
    if parsed.scheme != "https":
        out.append(_f(
            id="sec.no_https", title="Seite wird nicht über HTTPS ausgeliefert",
            severity=Severity.CRITICAL,
            summary="Ohne TLS sind alle Inhalte und Eingaben mitlesbar und manipulierbar.",
            evidence=[ctx.base], recommendation="TLS-Zertifikat einrichten "
                                                "(Let's Encrypt) und alles auf HTTPS erzwingen.",
            effort_hours=(2.0, 8.0), tags=["devops"], claude_fixable=True,
            fix_prompt="Richte TLS ein und erzwinge HTTPS per 301-Redirect.",
        ))
        return out

    http_url = "http://" + parsed.netloc + "/"
    page = ctx.client.get(http_url, allow_redirects=False)
    if page.error:
        return out
    location = page.headers.get("location", "")
    if page.status in (301, 308) and location.startswith("https://"):
        return out
    if page.status in (302, 303, 307) and location.startswith("https://"):
        out.append(_f(
            id="sec.https_redirect.temporary",
            title="HTTP→HTTPS-Weiterleitung ist nur temporär (302)",
            severity=Severity.LOW,
            summary="Ein 301 signalisiert Browsern und Suchmaschinen die dauerhafte "
                    "Umstellung und vererbt Linkkraft.",
            evidence=[f"{http_url} → {page.status} {location}"],
            recommendation="Auf 301 (permanent) umstellen.",
            effort_hours=(0.2, 0.5), tags=["devops", "seo"], claude_fixable=True,
            fix_prompt="Ändere die HTTP→HTTPS-Weiterleitung von 302 auf 301.",
        ))
    elif not location.startswith("https://"):
        out.append(_f(
            id="sec.https_redirect.missing",
            title="Keine Weiterleitung von HTTP auf HTTPS",
            severity=Severity.HIGH,
            summary="Die Seite bleibt unter http:// erreichbar – Nutzer und "
                    "Suchmaschinen landen auf der unverschlüsselten Variante.",
            evidence=[f"{http_url} → Status {page.status}, Location: {location or '–'}"],
            recommendation="Server-seitigen 301-Redirect auf https:// einrichten.",
            effort_hours=(0.5, 2.0), tags=["devops"], claude_fixable=True,
            fix_prompt="Richte einen 301-Redirect von http:// auf https:// ein "
                       "(inkl. www-Variante) und teste alle vier Kombinationen.",
        ))
    return out


def run(ctx: Context) -> list[Finding]:
    findings: list[Finding] = []
    for fn in (check_https_redirect, check_headers, check_cookies,
               check_mixed_content, check_cors, check_forms):
        try:
            findings.extend(fn(ctx))
        except Exception as exc:  # pragma: no cover - Robustheit
            findings.append(_f(
                id=f"sec.error.{fn.__name__}", title=f"Prüfung {fn.__name__} fehlgeschlagen",
                severity=Severity.INFO, summary=str(exc)))
    return findings
