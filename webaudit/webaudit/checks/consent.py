"""Consent und § 25 TDDDG: Endgerätezugriffe vor der Einwilligung.

Methodik: Die Seite wird mit einer **frischen Session ohne jeden Cookie**
abgerufen. Alles, was dabei bereits gesetzt oder eingebunden wird, geschieht
zwangsläufig vor einer Einwilligung.

Grenzen der Automatisierung, die im Report ausgewiesen werden: ein
HTTP-Client führt kein JavaScript aus. Erkannt werden deshalb serverseitig
gesetzte Cookies und im HTML bereits aktiv eingebundene Drittressourcen.
Was ein CMP später nachlädt, muss im Browser gegengeprüft werden. Ob ein
konkreter Zugriff „unbedingt erforderlich" ist, bleibt eine fachliche
Entscheidung – Cookie-Name ist keine Rechtsentscheidung.
"""
from __future__ import annotations

import re

from ..context import Context
from ..sprachhilfen import plural
from ..http import Client
from ..models import Category, Finding, Severity

C = Category.CONSENT

# Dienste, die regelmäßig einwilligungspflichtig sind
CONSENT_REQUIRED_HOSTS = {
    "google-analytics.com": "Google Analytics",
    "analytics.google.com": "Google Analytics",
    "googletagmanager.com": "Google Tag Manager / GA4",
    "googleadservices.com": "Google Ads",
    "doubleclick.net": "Google Marketing (DoubleClick)",
    "connect.facebook.net": "Meta Pixel",
    "facebook.com/tr": "Meta Pixel",
    "analytics.tiktok.com": "TikTok Pixel",
    "snap.licdn.com": "LinkedIn Insight Tag",
    "static.hotjar.com": "Hotjar",
    "script.hotjar.com": "Hotjar",
    "clarity.ms": "Microsoft Clarity",
    "static.klaviyo.com": "Klaviyo",
    "cdn.matomo.cloud": "Matomo (Cloud)",
    "bat.bing.com": "Microsoft Advertising",
    "ct.pinterest.com": "Pinterest Tag",
    "sc-static.net": "Snap Pixel",
    "hs-scripts.com": "HubSpot",
    "js.hs-analytics.net": "HubSpot Analytics",
    "cdn.jsdelivr.net/npm/@hotjar": "Hotjar",
    "youtube.com/embed": "YouTube (setzt Cookies)",
    "player.vimeo.com": "Vimeo",
    "maps.googleapis.com": "Google Maps",
    "google.com/recaptcha": "reCAPTCHA",
    "fonts.googleapis.com": "Google Fonts (extern)",
    "fonts.gstatic.com": "Google Fonts (extern)",
    "criteo.com": "Criteo",
    "outbrain.com": "Outbrain",
    "taboola.com": "Taboola",
}

# Cookie-Namen, die typischerweise einwilligungspflichtig sind
TRACKING_COOKIES = re.compile(
    r"^(_ga|_gid|_gat|_gcl|_fbp|_fbc|_ttp|_uetsid|_uetvid|_hj|_pin_|_scid|"
    r"IDE|NID|MUID|ANONCHK|SRM_B|test_cookie|__kla_id|hubspotutk|__hstc|"
    r"__hssrc|__hssc|_pk_id|_pk_ses|ln_or|bcookie|li_sugr|personalization_id)",
    re.I)

# technisch meist notwendige Cookies (Beweislast bleibt beim Betreiber)
LIKELY_NECESSARY = re.compile(
    r"^(PHPSESSID|JSESSIONID|ASP\.NET_SessionId|sessionid|csrftoken|"
    r"XSRF-TOKEN|cf_clearance|__cf_bm|__Host-|__Secure-|wordpress_sec|"
    r"wordpress_logged_in|wp-settings|woocommerce_cart_hash|"
    r"woocommerce_items_in_cart|wp_woocommerce_session|_shopify_s|_shopify_y|"
    r"cart_currency|secure_customer_sig|localization|keep_alive|"
    r"borlabs-cookie|cookieyes-consent|cookielawinfo|CookieConsent|"
    r"OptanonConsent|OptanonAlertBoxClosed|usercentrics|_cmp)", re.I)

CMP_SIGNATURES = {
    "Cookiebot": r"consent\.cookiebot\.com|CookieConsent\b",
    "Usercentrics": r"usercentrics|app\.usercentrics\.eu",
    "Borlabs Cookie": r"borlabs-cookie|BorlabsCookie",
    "Complianz": r"complianz|cmplz",
    "OneTrust": r"onetrust|otSDKStub|optanon",
    "CookieYes": r"cookieyes|cky-consent",
    "Consentmanager": r"consentmanager\.(net|de)|cmp_",
    "Didomi": r"didomi",
    "Iubenda": r"iubenda",
    "Klaro": r"klaro",
    "Real Cookie Banner": r"real-cookie-banner|rcb-",
    "TrustArc": r"trustarc|consent\.truste\.com|truste\.com/notice",
    "Shopify Customer Privacy API": r"customerPrivacy|trackingConsent",
}

REJECT_WORDS = re.compile(
    r"(alle\s+ablehnen|ablehnen|nur\s+(technisch\s+)?notwendige|"
    r"nur\s+essenzielle|reject\s+all|decline|deny\s+all|weiter\s+ohne)", re.I)
ACCEPT_WORDS = re.compile(
    r"(alle\s+akzeptieren|akzeptieren|zustimmen|alle\s+erlauben|accept\s+all|"
    r"einverstanden)", re.I)
WITHDRAW_WORDS = re.compile(
    r"(cookie[- ]einstellungen|einwilligung\s+widerrufen|consent\s+widerrufen|"
    r"privacy\s+settings|datenschutz[- ]einstellungen|cookie\s+preferences|"
    r"einstellungen\s+ändern)", re.I)


def _fresh_fetch(ctx: Context):
    """Ruft die Startseite mit einer komplett neuen Session ohne Cookies ab."""
    client = Client(ctx.config)
    client.session.cookies.clear()
    client.session.headers.pop("Cookie", None)
    return client.get(ctx.base, use_cache=False)


def _split_cookies(raw: str) -> list[str]:
    return re.split(r",(?=[^;=]+=)", raw) if raw else []


def _active_third_party(html: str) -> dict[str, list[str]]:
    """Findet einwilligungspflichtige Dienste, die *aktiv* eingebunden sind.

    Ein von einem CMP geblockter Tag trägt typischerweise `type="text/plain"`,
    `data-cmp-src`, `data-cookieconsent` o.ä. – solche Treffer werden als
    korrekt geblockt gewertet.
    """
    active: dict[str, list[str]] = {}
    tag_re = re.compile(r"<(script|iframe|img|link)\b[^>]*>", re.I)
    for match in tag_re.finditer(html):
        tag = match.group(0)
        src = re.search(r'(?:src|href|data-src)\s*=\s*["\']([^"\']+)', tag, re.I)
        if not src:
            continue
        url = src.group(1)
        blocked = bool(re.search(
            r'type\s*=\s*["\'](text/plain|opt-in|javascript/blocked)|'
            r'data-(cmp-src|cookieconsent|borlabs|cookieblock|src-cmplz|'
            r'cookiecategory|cookie-consent)', tag, re.I))
        for host, name in CONSENT_REQUIRED_HOSTS.items():
            if host in url:
                key = f"{name} ({host})"
                if blocked:
                    active.setdefault("__blocked__", []).append(key)
                else:
                    active.setdefault(key, []).append(url[:140])
    return active


# Matomo laesst sich cookiefrei betreiben. Der Aufruf steht dann im
# Zaehler-Schnipsel, meist als _paq.push(['disableCookies']). Wir erkennen
# ihn tolerant gegenueber Leerzeichen und Anfuehrungszeichen, weil das
# Schnipsel oft minifiziert ausgeliefert wird.
MATOMO_OHNE_COOKIES = re.compile(
    r"""_paq\s*\.\s*push\s*\(\s*\[\s*['"]disableCookies['"]""", re.I)


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    page = _fresh_fetch(ctx)
    if not page.ok:
        return out

    html = page.html or ""
    ctx.extra["preconsent_html"] = html

    # --- CMP vorhanden?
    cmps = [name for name, pattern in CMP_SIGNATURES.items()
            if re.search(pattern, ctx.html_all + html, re.I)]
    ctx.extra["cmp"] = cmps

    # --- Cookies vor Einwilligung
    raw_cookies = _split_cookies(page.headers.get("set-cookie", ""))
    tracking_cookies, unclear_cookies = [], []
    for cookie in raw_cookies:
        name = cookie.split("=", 1)[0].strip()
        if TRACKING_COOKIES.match(name):
            tracking_cookies.append(name)
        elif not LIKELY_NECESSARY.match(name):
            unclear_cookies.append(name)

    # --- Drittdienste vor Einwilligung
    active = _active_third_party(html)
    blocked = active.pop("__blocked__", [])
    active_services = sorted(active.keys())

    # ------------------------------------------------------------------
    if active_services or tracking_cookies:
        evidence = []
        if tracking_cookies:
            evidence.append("Cookies bereits beim ersten Aufruf gesetzt: "
                            + ", ".join(sorted(set(tracking_cookies))))
        for service in active_services:
            evidence.append(f"Aktiv eingebunden: {service}")
        out.append(Finding(
            id="consent.pre_consent_tracking", category=C, severity=Severity.HIGH,
            title="Einwilligungspflichtige Dienste laden vor der Einwilligung",
            summary="Beim Aufruf mit einer frischen Session – also ohne jede "
                    "Einwilligung – werden bereits Informationen auf dem Endgerät "
                    "gespeichert bzw. einwilligungspflichtige Dienste eingebunden. "
                    "§ 25 TDDDG verlangt dafür grundsätzlich eine vorherige "
                    "Einwilligung; die Ausnahme greift nur bei unbedingt "
                    "erforderlichen Funktionen.",
            evidence=evidence, url=page.final_url,
            recommendation="Alle nicht unbedingt erforderlichen Skripte und "
                           "Cookies bis zur Einwilligung blockieren – am "
                           "zuverlässigsten über ein CMP mit echtem Vorab-Blocking "
                           "(nicht nur nachträgliches Löschen).",
            effort_hours=(8.0, 24.0), tags=["frontend", "pm"],
            claude_fixable=True, confidence=0.95,
            manual_check="Je Dienst prüfen, ob er für den ausdrücklich gewünschten "
                         "Dienst unbedingt erforderlich ist. Zusätzlich im Browser "
                         "mit Netzwerk-Mitschnitt gegenprüfen, was nach dem "
                         "Seitenaufbau nachgeladen wird.",
            evidence_required=["consent_log"],
            fix_prompt="Sorge dafür, dass keine einwilligungspflichtigen Skripte, "
                       "Pixel oder Cookies vor einer Einwilligung geladen werden: "
                       "CMP mit Vorab-Blocking konfigurieren, Tags im Tag Manager "
                       "an den Consent-Status koppeln (Consent Mode v2), "
                       "serverseitig gesetzte Tracking-Cookies entfernen. "
                       "Belege das Ergebnis mit einem Vorher/Nachher-Mitschnitt.",
            references=["https://www.gesetze-im-internet.de/tddg/__25.html"]))

    if unclear_cookies:
        out.append(Finding(
            id="consent.unclassified_cookies", category=C, severity=Severity.MEDIUM,
            title=f"{plural(len(unclear_cookies), "Cookie ohne erkennbare Einordnung", "Cookies ohne erkennbare Einordnung")}",
            werte={"anzahl": len(unclear_cookies)},
            summary="Diese Cookies werden vor jeder Einwilligung gesetzt und "
                    "lassen sich anhand des Namens weder eindeutig als technisch "
                    "notwendig noch als einwilligungspflichtig einordnen.",
            evidence=sorted(set(unclear_cookies)),
            recommendation="Je Cookie Zweck, Speicherdauer und Notwendigkeit "
                           "dokumentieren und im Cookie-Verzeichnis ausweisen.",
            effort_hours=(2.0, 6.0), tags=["pm"], confidence=0.6,
            manual_check="Zweck und Erforderlichkeit je Cookie mit der Fachabteilung "
                         "klären – der Name allein trägt keine Rechtsentscheidung.",
            claude_fixable=True,
            fix_prompt="Erstelle ein vollständiges Cookie-Verzeichnis (Name, Anbieter, "
                       "Zweck, Rechtsgrundlage, Speicherdauer, notwendig ja/nein) "
                       "und gleiche es mit der Datenschutzerklärung ab."))

    # ------------------------------------------------------------------
    # Zaehler im Quelltext. Nicht jeder davon ist einwilligungspflichtig:
    # § 25 TDDDG setzt voraus, dass etwas auf dem Endgeraet gespeichert oder
    # ausgelesen wird. Ein Zaehler, der ohne Cookie arbeitet, tut das nicht.
    fremde_zaehler = re.search(r"gtag\(|fbq\(|dataLayer", ctx.html_all)
    matomo = "_paq.push" in ctx.html_all
    matomo_cookielos = bool(matomo and MATOMO_OHNE_COOKIES.search(ctx.html_all))

    # Ausgenommen nur, wenn Matomo der einzige Zaehler ist, er nachweislich
    # cookiefrei laeuft **und** tatsaechlich kein Trackingcookie gesetzt
    # wurde. Die Absichtserklaerung im Quelltext allein reicht nicht – erst
    # zusammen mit dem beobachteten Verhalten trägt sie.
    matomo_ausgenommen = (matomo_cookielos and not fremde_zaehler
                          and not tracking_cookies and not active_services)
    if matomo_ausgenommen:
        out.append(Finding(
            id="consent.matomo_cookielos", category=C, severity=Severity.OK,
            title="Reichweitenmessung ohne Einwilligungspflicht",
            summary="Es wurde Matomo im cookiefreien Betrieb erkannt "
                    "(`disableCookies`), und beim ersten Aufruf wurde kein "
                    "Trackingcookie gesetzt. Damit wird nichts auf dem "
                    "Endgerät gespeichert oder ausgelesen – § 25 TDDDG greift "
                    "nicht, und es ist kein Einwilligungsbanner erforderlich. "
                    "Grundlage der Verarbeitung bleibt Art. 6 Abs. 1 lit. f "
                    "DSGVO, die Messung gehört in die Datenschutzerklärung.",
            evidence=["disableCookies im Zähler gesetzt",
                      "keine Trackingcookies beim ersten Aufruf"],
            effort_hours=(0, 0), tags=["pm"], status="observed",
            references=["https://matomo.org/faq/general/"
                        "configure-matomo-to-not-use-cookies/"]))

    needs_consent = bool(active_services or blocked or tracking_cookies
                         or fremde_zaehler
                         or (matomo and not matomo_ausgenommen))
    ctx.extra["einwilligung_noetig"] = needs_consent
    if needs_consent and not cmps:
        out.append(Finding(
            id="consent.missing_cmp", category=C, severity=Severity.HIGH,
            title="Einwilligungspflichtige Dienste ohne Einwilligungsabfrage",
            summary="Es wurden einwilligungspflichtige Dienste erkannt, aber "
                    "kein Consent-Management. Damit kann keine wirksame "
                    "Einwilligung vorliegen.",
            evidence=active_services or ["Tracking-Code im Quelltext gefunden"],
            recommendation="Consent-Management-Plattform mit Vorab-Blocking "
                           "einführen und Einwilligungen protokollieren.",
            effort_hours=(8.0, 24.0), tags=["frontend", "pm"], claude_fixable=True,
            confidence=0.9,
            fix_prompt="Führe ein Consent-Management mit echtem Vorab-Blocking ein, "
                       "binde alle Tags an den Consent-Status und protokolliere "
                       "Einwilligungen nachweisbar."))
    elif cmps:
        out.append(Finding(
            id="consent.cmp_detected", category=C, severity=Severity.INFO,
            title=f"Consent-Tool erkannt: {', '.join(cmps)}",
            werte={"tools": ", ".join(cmps), "anzahl": len(blocked),
                   "variante": "mit_blocking" if blocked else "ohne_blocking"},
            summary="Ein Consent-Management ist eingebunden."
                    + (f" {len(blocked)} Dienste sind erkennbar korrekt "
                       f"vorab geblockt." if blocked else ""),
            evidence=blocked, effort_hours=(0, 0), confidence=0.9,
            manual_check="Im Inkognito-Fenster mit offenem Netzwerk-Tab prüfen, "
                         "welche Requests vor, bei Ablehnung und nach Zustimmung "
                         "tatsächlich erfolgen."))

        # --- Qualität der Abfrage (nur was im HTML sichtbar ist)
        has_reject = bool(REJECT_WORDS.search(html))
        has_accept = bool(ACCEPT_WORDS.search(html))
        if has_accept and not has_reject:
            out.append(Finding(
                id="consent.no_reject", category=C, severity=Severity.HIGH,
                title="Keine gleichwertige Ablehnmöglichkeit erkennbar",
                summary="Im ausgelieferten Banner findet sich eine Zustimmung, "
                        "aber keine gleichrangige Ablehnung. Einwilligung ist nur "
                        "freiwillig, wenn Ablehnen genauso einfach ist wie Zustimmen.",
                evidence=["Zustimmungs-Button gefunden, kein Ablehnen-Button im "
                          "ausgelieferten HTML"],
                recommendation="„Alle ablehnen“ auf der ersten Ebene, optisch "
                               "gleichwertig zum Zustimmen-Button.",
                effort_hours=(1.0, 4.0), tags=["frontend"], claude_fixable=True,
                confidence=0.55,
                manual_check="Banner im Browser ansehen – viele CMPs rendern die "
                             "Buttons erst per JavaScript. Ergebnis dokumentieren.",
                fix_prompt="Ergänze im Consent-Banner einen gleichwertigen "
                           "„Alle ablehnen\"-Button auf der ersten Ebene."))

        preselect = re.search(
            r'(checked\s*=\s*["\']?checked|defaultBlocking\s*:\s*false|'
            r'data-default\s*=\s*["\']true|preselect\w*\s*[:=]\s*true|'
            r'"?consentDefault"?\s*:\s*"?(granted|true))', html, re.I)
        if preselect:
            out.append(Finding(
                id="consent.preselected", category=C, severity=Severity.HIGH,
                title="Hinweis auf vorausgewählte Einwilligung",
                summary="Es gibt Hinweise darauf, dass Einwilligungskategorien "
                        "voreingestellt zugestimmt sind. Eine vorausgewählte "
                        "Zustimmung ist keine wirksame Einwilligung.",
                evidence=[preselect.group(0)[:160]],
                recommendation="Alle nicht notwendigen Kategorien standardmäßig "
                               "deaktivieren; Consent Mode auf 'denied' vorbelegen.",
                effort_hours=(1.0, 4.0), tags=["frontend"], claude_fixable=True,
                confidence=0.5,
                manual_check="Banner im Browser öffnen und prüfen, ob Schalter "
                             "vorab aktiviert sind.",
                fix_prompt="Stelle sicher, dass im Consent-Banner keine Kategorie "
                           "außer 'notwendig' vorausgewählt ist und der Google "
                           "Consent Mode initial auf 'denied' steht."))

    # --- Widerruf
    if cmps and not WITHDRAW_WORDS.search(ctx.html_all):
        out.append(Finding(
            id="consent.no_withdraw", category=C, severity=Severity.MEDIUM,
            title="Kein dauerhafter Weg zum Widerruf der Einwilligung",
            summary="Der Widerruf muss so einfach möglich sein wie die Erteilung. "
                    "Ein dauerhaft erreichbarer Link (z.B. im Footer) wurde nicht "
                    "gefunden.",
            recommendation="Link „Cookie-Einstellungen“ in den Footer jeder Seite, "
                           "der das Consent-Banner erneut öffnet.",
            effort_hours=(0.5, 2.0), tags=["frontend"], claude_fixable=True,
            confidence=0.75,
            fix_prompt="Ergänze im globalen Footer einen Link „Cookie-Einstellungen\", "
                       "der die Consent-Auswahl erneut öffnet, und dokumentiere den "
                       "Widerrufsweg in der Datenschutzerklärung."))

    # --- Nachweisführung
    if (active_services or cmps) and not ctx.scope.has_evidence("consent_log"):
        out.append(Finding(
            id="consent.no_proof", category=C, severity=Severity.HIGH,
            title="Kein Nachweis über erteilte Einwilligungen",
            summary="Der Verantwortliche muss nachweisen können, dass eine "
                    "Einwilligung erteilt wurde. Ein Consent-Protokoll wurde nicht "
                    "als Nachweis hinterlegt.",
            recommendation="Consent-Receipts mit Zeitpunkt, Zwecken/Kategorien, "
                           "Policy-Version und Identifikator revisionssicher "
                           "speichern und exportierbar halten.",
            effort_hours=(4.0, 12.0), tags=["backend", "pm"], automated=False,
            confidence=0.9, status="observed",
            evidence_required=["consent_log"],
            manual_check="Export eines Consent-Protokolls anfordern und "
                         "stichprobenhaft prüfen.",
            claude_fixable=True,
            fix_prompt="Implementiere eine nachweisbare Consent-Protokollierung "
                       "(Zeitpunkt, Zwecke, Policy-Version, Pseudonym-ID, "
                       "Banner-Version) inklusive Exportfunktion."))
    return out
