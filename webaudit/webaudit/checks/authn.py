"""Authentifizierung, Session und Zugriff.

Geprüft wird passiv: erreichbare Anmeldeflächen, erkennbare Verfahren
(Passwort, TOTP, WebAuthn/Passkey, OAuth/OIDC), Formular- und Cookie-
Eigenschaften sowie OAuth-Parameter gegen RFC 9700.

Nicht geprüft wird aktiv: es werden keine Zugangsdaten geraten und keine
Sperrmechanismen ausgelöst. Rate-Limiting, Session-Rotation nach Login und
Wiederverwendung nach Logout brauchen einen authentifizierten Testlauf und
sind als manuelle Prüfschritte ausgewiesen.
"""
from __future__ import annotations

import re
import urllib.parse as urlparse

from ..context import Context
from ..sprachhilfen import plural


def _eindeutig(urls) -> list[str]:
    """Jede Anmeldeseite einmal: ohne ?redirect_to=…&reauth=1, ohne
    Schrägstrich am Ende (proximaham listete wp-login.php viermal)."""
    raus: list[str] = []
    for url in urls:
        teile = urlparse.urlsplit(url)
        abfrage = "&".join(p for p in teile.query.split("&")
                           if p and not p.startswith(("redirect_to=", "reauth=",
                                                      "redirect=", "return")))
        sauber = urlparse.urlunsplit((teile.scheme, teile.netloc,
                                      teile.path.rstrip("/") or "/", abfrage, ""))
        if sauber not in raus:
            raus.append(sauber)
    return raus
from ..models import Category, Finding, Severity

A = Category.AUTH

LOGIN_PATHS = [
    "/login", "/anmelden", "/signin", "/account/login", "/kundenkonto",
    "/my-account", "/mein-konto", "/wp-login.php", "/wp-admin/",
    "/administrator/", "/admin", "/admin/login", "/user/login",
    "/customer/account/login", "/typo3/", "/backend",
]

ADMIN_PATHS = ["/wp-admin/", "/wp-login.php", "/administrator/", "/admin",
               "/typo3/", "/backend", "/manager/html", "/phpmyadmin/",
               "/adminer.php", "/.well-known/admin"]

MFA_HINTS = {
    "WebAuthn / Passkey": r"(navigator\.credentials|publicKey\s*:|webauthn|"
                          r"passkey|fido2|attestation)",
    "TOTP / Authenticator-App": r"(totp|authenticator|otpauth://|"
                                r"authentifizierungs?-?app|einmalcode|one[- ]time)",
    "SMS-Code": r"(sms[- ]?code|per\s+sms|mobiltan)",
    "Zwei-Faktor allgemein": r"(zwei[- ]?faktor|2fa|mfa|multi[- ]?faktor|"
                             r"two[- ]?factor|bestätigungscode)",
}


def _probe_logins(ctx: Context) -> list[tuple[str, object]]:
    found = []
    seen: set[str] = set()
    # 1) Links, die nach Anmeldung aussehen
    for a in ctx.soup(ctx.home).find_all("a", href=True):
        text = f"{a['href']} {a.get_text(' ', strip=True)}"
        if re.search(r"(login|anmelde|sign[- ]?in|konto|account|mein konto)",
                     text, re.I):
            url = urlparse.urljoin(ctx.home.final_url or ctx.base, a["href"])
            if url not in seen:
                seen.add(url)
                page = ctx.client.get(url)
                if page.ok and page.status == 200 and re.search(
                        r'type\s*=\s*["\']password', page.html or "", re.I):
                    found.append((url, page))
    # 2) typische Pfade
    for path in LOGIN_PATHS:
        url = ctx.url(path)
        if url in seen or len(found) >= 4:
            continue
        seen.add(url)
        page = ctx.client.get(url)
        if page.ok and page.status == 200 and re.search(
                r'type\s*=\s*["\']password', page.html or "", re.I):
            found.append((page.final_url or url, page))
    return found


def _login_analysis(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    logins = _probe_logins(ctx)
    ctx.extra["login_urls"] = [u for u, _ in logins]

    if not logins:
        if ctx.scope.is_yes("accounts"):
            out.append(Finding(
                id="auth.login.not_found", category=A, severity=Severity.CONDITIONAL,
                title="Laut Scope existieren Konten, es wurde aber keine "
                      "Anmeldefläche gefunden",
                summary="Die Anmeldung liegt möglicherweise hinter einer anderen "
                        "Domain, einem SSO oder ist nicht öffentlich erreichbar.",
                recommendation="Anmelde-URL für den Audit benennen, damit "
                               "Authentifizierung und Session geprüft werden können.",
                effort_hours=(0.5, 1.0), automated=True, confidence=0.8,
                manual_check="Login-URL und Testzugang bereitstellen.",
                scope_dependent=True))
        return out

    combined = "\n".join(p.html or "" for _, p in logins)
    methods = [name for name, pattern in MFA_HINTS.items()
               if re.search(pattern, combined, re.I)]
    ctx.extra["auth_methods"] = methods

    strong = "WebAuthn / Passkey" in methods
    any_mfa = bool(methods)

    if not any_mfa:
        nis2 = ctx.scope.is_yes("nis2_status") or ctx.scope.is_yes("kritis")
        out.append(Finding(
            id="auth.admin.no_mfa", category=A,
            severity=Severity.HIGH if not ctx.scope.is_unknown("nis2_status")
            else Severity.CONDITIONAL,
            title="Kein zweiter Faktor erkennbar",
            werte={"variante": "nis2" if nis2 else "allgemein"},
        summary="Auf den gefundenen Anmeldeseiten deutet nichts auf einen "
                    "zweiten Faktor hin. Eine pauschale 2FA-Pflicht für "
                    "Kundenkonten gibt es nicht – für NIS2-pflichtige "
                    "Einrichtungen nennt § 30 BSIG Multi-Faktor- bzw. "
                    "kontinuierliche Authentifizierung dagegen ausdrücklich. "
                    "Für privilegierte Zugänge ist MFA in jedem Fall Stand der Technik."
                    + (" NIS2-Pflicht laut Scope: ja." if nis2 else ""),
            evidence=[f"Geprüfte Anmeldeseiten: {', '.join(_eindeutig(u for u, _ in logins))}"],
            recommendation="Phishingresistente MFA (WebAuthn/Passkey) mindestens "
                           "für Administratoren und privilegierte Rollen "
                           "verpflichtend machen; TOTP als Fallback.",
            effort_hours=(8.0, 32.0), tags=["backend"], confidence=0.6,
            scope_dependent=True, claude_fixable=True,
            manual_check="Prüfen, ob MFA erst nach dem ersten Faktor abgefragt "
                         "wird – dann ist sie im HTML nicht sichtbar. Ebenso "
                         "prüfen, ob Recovery den zweiten Faktor aushebelt.",
            fix_prompt="Führe MFA für privilegierte Konten ein: WebAuthn/Passkey "
                       "als primäre Methode, TOTP als Fallback, Recovery-Codes "
                       "einmalig verwendbar. Dokumentiere den Recovery-Pfad so, "
                       "dass er den zweiten Faktor nicht aushebelt.",
            references=["https://www.w3.org/TR/webauthn-2/",
                        "https://www.gesetze-im-internet.de/bsig_2025/__30.html"]))
    else:
        out.append(Finding(
            id="auth.mfa.detected", category=A,
            severity=Severity.OK if strong else Severity.LOW,
            title=f"Zweiter Faktor erkennbar: {', '.join(methods)}",
            werte={"methoden": ", ".join(methods),
                   "variante": "stark" if strong else "schwach"},
            summary="Hinweise auf einen zweiten Faktor gefunden."
                    + ("" if strong else " Es wurde kein phishingresistentes "
                                         "Verfahren (WebAuthn/Passkey) erkannt – "
                                         "TOTP und SMS schützen nicht gegen "
                                         "Echtzeit-Phishing."),
            evidence=methods, effort_hours=(0, 0) if strong else (8.0, 24.0),
            tags=["backend"], confidence=0.6,
            recommendation="" if strong else "WebAuthn/Passkeys ergänzen und für "
                                             "Administratoren verpflichtend machen.",
            claude_fixable=not strong,
            fix_prompt="Ergänze WebAuthn/Passkey als phishingresistente "
                       "Authentifizierungsmethode und mache sie für privilegierte "
                       "Konten verpflichtend.",
            manual_check="Recovery-Pfad prüfen: „Passwort vergessen“ darf den "
                         "zweiten Faktor nicht umgehen."))

    if re.search(r"sms[- ]?code|per\s+sms", combined, re.I) and not strong:
        out.append(Finding(
            id="auth.mfa.sms_only", category=A, severity=Severity.MEDIUM,
            title="SMS als einziger zweiter Faktor",
            summary="SMS-Codes sind gegen SIM-Swapping und Echtzeit-Phishing nicht "
                    "wirksam und für privilegierte Zugänge nicht ausreichend.",
            recommendation="WebAuthn/Passkey oder mindestens TOTP anbieten.",
            effort_hours=(8.0, 24.0), tags=["backend"], confidence=0.6,
            claude_fixable=True,
            fix_prompt="Ersetze SMS-MFA für privilegierte Konten durch "
                       "WebAuthn/Passkey; behalte SMS höchstens als Notfall-Fallback."))

    # --- Formular- und Cookie-Eigenschaften
    for url, page in logins:
        soup = ctx.soup(page)
        # Läuft die Seite selbst über HTTP, ist das bereits als sec.no_https
        # gemeldet – dann hier nicht noch einmal aufführen.
        page_is_https = urlparse.urlparse(page.final_url or url).scheme == "https"
        for form in soup.find_all("form"):
            if not form.find("input", {"type": "password"}):
                continue
            action = (form.get("action") or "").strip()
            if action.startswith("http://") and page_is_https:
                out.append(Finding(
                    id="auth.login.insecure_action", category=A,
                    severity=Severity.CRITICAL,
                    title="Anmeldeformular sendet an einen HTTP-Endpunkt",
                    summary="Zugangsdaten verlassen den verschlüsselten Kanal.",
                    evidence=[f"{url}: action={action}"], url=url,
                    recommendation="Form-Action auf HTTPS umstellen.",
                    effort_hours=(0.5, 2.0), tags=["backend"], claude_fixable=True,
                    fix_prompt="Stelle die Action des Anmeldeformulars auf HTTPS um."))
            pw = form.find("input", {"type": "password"})
            if pw is not None:
                if (pw.get("autocomplete") or "").lower() in ("off", "false"):
                    out.append(Finding(
                        id="auth.password.autocomplete_off", category=A,
                        severity=Severity.LOW,
                        title="Passwortfeld unterbindet Passwortmanager",
                        summary="`autocomplete=\"off\"` erschwert die Nutzung von "
                                "Passwortmanagern und führt in der Praxis zu "
                                "schwächeren, wiederverwendeten Passwörtern.",
                        evidence=[url], url=url,
                        recommendation="`autocomplete=\"current-password\"` bzw. "
                                       "`new-password` verwenden.",
                        effort_hours=(0.2, 0.5), tags=["frontend"],
                        claude_fixable=True,
                        fix_prompt="Setze im Anmeldeformular autocomplete="
                                   "\"current-password\" und im Registrierungs-/"
                                   "Änderungsformular \"new-password\"."))
                maxlen = pw.get("maxlength")
                if maxlen and maxlen.isdigit() and int(maxlen) < 64:
                    out.append(Finding(
                        id="auth.password.maxlength", category=A,
                        severity=Severity.MEDIUM,
                        title=f"Passwortlänge auf {maxlen} Zeichen begrenzt",
            werte={"laenge": maxlen},
                        summary="Kurze Maximallängen verhindern Passphrasen und "
                                "deuten häufig auf unsichere Speicherung hin.",
                        evidence=[f"{url}: maxlength={maxlen}"], url=url,
                        recommendation="Mindestens 64 Zeichen zulassen, keine "
                                       "künstlichen Zeichenklassenregeln.",
                        effort_hours=(0.5, 2.0), tags=["backend"],
                        claude_fixable=True,
                        fix_prompt="Erhöhe die maximale Passwortlänge auf ≥64 "
                                   "Zeichen und prüfe die serverseitige "
                                   "Hash-Implementierung (Argon2id/bcrypt)."))

        # Session-Cookies der Anmeldefläche
        raw = page.headers.get("set-cookie", "")
        for cookie in re.split(r",(?=[^;=]+=)", raw) if raw else []:
            name = cookie.split("=", 1)[0].strip()
            low = cookie.lower()
            if not re.search(r"sess|auth|token|login", name, re.I):
                continue
            problems = [flag for flag, present in
                        (("Secure", "secure" in low),
                         ("HttpOnly", "httponly" in low),
                         ("SameSite", "samesite" in low)) if not present]
            if problems:
                out.append(Finding(
                    id="auth.session.cookie_flags", category=A, severity=Severity.HIGH,
                    title=f"Session-Cookie ohne {', '.join(problems)}",
            werte={"fehlend": ", ".join(problems)},
                    summary="Session-Cookies ohne diese Attribute sind bei XSS "
                            "oder Cross-Site-Requests direkt angreifbar.",
                    evidence=[f"{url}: {name} – fehlend: {', '.join(problems)}"],
                    url=url,
                    recommendation="Secure, HttpOnly und SameSite=Lax setzen.",
                    effort_hours=(0.5, 2.0), tags=["backend"], claude_fixable=True,
                    fix_prompt="Setze für alle Session-Cookies Secure, HttpOnly "
                               "und SameSite=Lax."))

    # Immer als manueller Prüfschritt ausweisen
    out.append(Finding(
        id="auth.session.rotation", category=A, severity=Severity.MEDIUM,
        title="Session-Rotation und Logout nicht automatisiert prüfbar",
        summary="Ob die Session-ID nach dem Login rotiert, ob Logout serverseitig "
                "invalidiert und ob Rate-Limits gegen Credential Stuffing greifen, "
                "lässt sich nur mit einem Testkonto verifizieren.",
        recommendation="Testkonto bereitstellen und die Prüfungen im "
                       "authentifizierten Lauf durchführen.",
        effort_hours=(2.0, 6.0), tags=["backend"], automated=False,
        confidence=1.0, status="observed",
        manual_check="1) Session-ID vor und nach Login vergleichen. "
                     "2) Nach Logout alte Session erneut verwenden. "
                     "3) Session Fixation testen. "
                     "4) 20 Fehlversuche: greift ein Rate-Limit? "
                     "5) Passwort-Reset invalidiert bestehende Sessions?",
        claude_fixable=True,
        fix_prompt="Erstelle einen automatisierten Testfall (Playwright), der "
                   "Session-Rotation nach Login, Invalidierung nach Logout, "
                   "Session Fixation und Rate-Limiting prüft."))
    return out


def _oauth(ctx: Context) -> list[Finding]:
    """OAuth-/OIDC-Parameter gegen RFC 9700 prüfen, soweit im HTML sichtbar."""
    out: list[Finding] = []
    urls = set(re.findall(
        r'["\'](https?://[^"\']*?/(?:oauth2?/)?(?:authorize|auth)\?[^"\']+)',
        ctx.html_all, re.I))
    if not urls:
        return out

    problems: list[str] = []
    for url in list(urls)[:8]:
        query = urlparse.parse_qs(urlparse.urlparse(url.replace("&amp;", "&")).query)
        rt = " ".join(query.get("response_type", []))
        if rt and rt != "code":
            problems.append(f"response_type={rt} (Implicit/Hybrid – nach RFC 9700 "
                            f"nicht mehr empfohlen): {url[:110]}")
        if rt == "code" and "code_challenge" not in query:
            problems.append(f"PKCE fehlt (kein code_challenge): {url[:110]}")
        if "state" not in query:
            problems.append(f"state-Parameter fehlt (CSRF-Schutz): {url[:110]}")
        if "scope" in query and "openid" in " ".join(query["scope"]) \
                and "nonce" not in query:
            problems.append(f"OIDC ohne nonce: {url[:110]}")
        if url.startswith("http://"):
            problems.append(f"Autorisierungsendpunkt über HTTP: {url[:110]}")

    if problems:
        out.append(Finding(
            id="auth.oauth.weak_parameters", category=A, severity=Severity.HIGH,
            title="OAuth-/OIDC-Flow entspricht nicht der aktuellen Security-BCP",
            summary="RFC 9700 (OAuth 2.0 Security Best Current Practice) verlangt "
                    "Authorization Code mit PKCE, state, exakte Redirect-URIs und "
                    "verzichtet auf Implicit- und Password-Grant.",
            evidence=problems,
            recommendation="Authorization Code Flow mit PKCE, state und – bei "
                           "OIDC – nonce; Tokens niemals in der URL; kurze "
                           "Token-Laufzeiten; Redirect-URIs exakt matchen.",
            effort_hours=(4.0, 16.0), tags=["backend"], confidence=0.85,
            claude_fixable=True,
            manual_check="Client-Konfiguration im IdP gegenprüfen – die "
                         "vollständige Bewertung braucht Einblick in die "
                         "Server-seitige Konfiguration (White-Box).",
            fix_prompt="Bringe den OAuth-/OIDC-Client auf RFC 9700: Authorization "
                       "Code + PKCE, state, nonce, exakte Redirect-URIs, keine "
                       "Tokens in URLs, kurze Laufzeiten, Refresh-Token-Rotation.",
            references=["https://www.rfc-editor.org/rfc/rfc9700.html"]))
    else:
        out.append(Finding(
            id="auth.oauth.detected", category=A, severity=Severity.INFO,
            title="OAuth-/OIDC-Flow erkannt",
            summary="Die sichtbaren Parameter sind unauffällig. OAuth ist ein "
                    "Autorisierungs-, kein Authentifizierungsverfahren – eine "
                    "OIDC-Anbindung ersetzt keine MFA.",
            evidence=[u[:120] for u in urls], effort_hours=(0, 0),
            confidence=0.6,
            manual_check="Client-Konfiguration im IdP prüfen (Grant-Typen, "
                         "Redirect-URIs, Token-Laufzeiten, Revocation)."))
    return out


def _admin_exposure(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    reachable: list[str] = []
    # Statuscode 200 allein genügt nicht – viele Seiten liefern eine
    # gestaltete 404-Seite. Es müssen Anmelde-/Backend-Merkmale vorkommen.
    admin_markers = re.compile(
        r'(type\s*=\s*["\']password|wp-login|wp-admin|<form[^>]+login|'
        r'name\s*=\s*["\'](pwd|password|user_login|username)|'
        r'\b(dashboard|administration|backend|anmelden|sign in|log in)\b)', re.I)
    for path in ADMIN_PATHS:
        page = ctx.client.get(ctx.url(path), allow_redirects=False)
        if not page.ok:
            continue
        if page.status == 200 and admin_markers.search(page.html or ""):
            reachable.append(f"{ctx.url(path)} → 200 (Anmelde-/Backend-Merkmale)")
        elif page.status in (301, 302) and re.search(
                r"login|auth", page.headers.get("location", ""), re.I):
            reachable.append(f"{ctx.url(path)} → {page.status} (Login-Redirect)")
    if not reachable:
        return out

    ctx.extra["admin_reachable"] = reachable
    protected = bool(ctx.extra.get("auth_methods"))
    scope_known = not ctx.scope.is_unknown("admin_zugang_oeffentlich")
    severity = (Severity.MEDIUM if protected else
                Severity.HIGH if scope_known else Severity.CONDITIONAL)
    out.append(Finding(
        id="auth.admin.exposed_no_protection", category=A, severity=severity,
        werte={"anzahl": len(reachable)},
            title=f"Administrationsinterface aus dem Internet erreichbar "
              f"({plural(len(reachable), 'Pfad', 'Pfade')})",
        summary="Öffentlich erreichbare Administration ist dauerhaftem "
                "automatisiertem Passwort-Raten ausgesetzt. Ohne zusätzliche "
                "Schutzschicht ist ein einziges schwaches Passwort ausreichend "
                "für die vollständige Übernahme.",
        evidence=reachable,
        recommendation="Zugriff auf bekannte Netze oder VPN beschränken, "
                       "zusätzlich MFA, Rate-Limiting und Alerting auf "
                       "Fehlversuche einrichten.",
        effort_hours=(4.0, 16.0), tags=["devops"], confidence=0.9,
        scope_dependent=True, claude_fixable=True,
        manual_check="Ist die Erreichbarkeit fachlich erforderlich? Falls ja: "
                     "MFA verpflichtend, IP-Allowlist oder VPN, Monitoring.",
        fix_prompt="Beschränke den Zugriff auf das Administrationsinterface "
                   "(IP-Allowlist, VPN oder zusätzlicher Auth-Layer), aktiviere "
                   "Rate-Limiting und Alerting auf fehlgeschlagene Anmeldungen."))
    return out


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for fn in (_login_analysis, _oauth, _admin_exposure):
        try:
            out.extend(fn(ctx))
        except Exception as exc:  # pragma: no cover
            out.append(Finding(id=f"auth.error.{fn.__name__}", category=A,
                               severity=Severity.INFO,
                               title=f"Prüfung {fn.__name__} fehlgeschlagen",
                               summary=str(exc), effort_hours=(0, 0)))
    return out
