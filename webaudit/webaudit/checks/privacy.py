"""Datenschutz-/DSGVO-Indikatoren (keine Rechtsberatung).

Die Prüfungen sind technische Indikatoren. Ob eine Konstellation rechtlich
zulässig ist, muss juristisch bewertet werden.
"""
from __future__ import annotations

import re

from ..context import Context
from ..models import Category, Finding, Severity

C = Category.PRIVACY

TRACKER_PATTERNS = {
    "Google Analytics": r"googletagmanager\.com/gtag|google-analytics\.com",
    "Google Tag Manager": r"googletagmanager\.com/gtm\.js",
    "Meta Pixel": r"connect\.facebook\.net",
    "TikTok Pixel": r"analytics\.tiktok\.com",
    "LinkedIn Insight": r"snap\.licdn\.com",
    "Hotjar": r"static\.hotjar\.com",
    "Microsoft Clarity": r"clarity\.ms",
    "Google Fonts (extern)": r"fonts\.googleapis\.com|fonts\.gstatic\.com",
    "Google Maps": r"maps\.googleapis\.com|google\.com/maps/embed",
    "YouTube (ohne no-cookie)": r"youtube\.com/embed",
    "reCAPTCHA": r"google\.com/recaptcha",
}

CMP_PATTERNS = r"(cookiebot|usercentrics|borlabs|complianz|onetrust|klaro|" \
               r"cookieyes|consentmanager|didomi|iubenda|cookie-?consent)"


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    html = ctx.html_all
    found = [name for name, pattern in TRACKER_PATTERNS.items()
             if re.search(pattern, html, re.I)]
    has_cmp = bool(re.search(CMP_PATTERNS, html, re.I))

    if found and not has_cmp:
        out.append(Finding(
            id="privacy.no_consent", category=C, severity=Severity.HIGH,
            title="Tracking-Dienste ohne erkennbares Consent-Management",
            summary="Einwilligungspflichtige Dienste werden geladen, ohne dass ein "
                    "Consent-Tool erkennbar ist. Nach §25 TDDDG/DSGVO ist das "
                    "abmahnfähig.",
            evidence=found,
            recommendation="Consent-Management-Plattform einsetzen und Skripte "
                           "erst nach erteilter Einwilligung laden (Consent Mode v2 "
                           "bzw. blockierendes Tag-Management).",
            effort_hours=(8.0, 24.0), tags=["frontend", "pm"], claude_fixable=True,
            fix_prompt="Implementiere ein Consent-Management: alle nicht "
                       "notwendigen Skripte erst nach Einwilligung laden, "
                       "Google Consent Mode v2 korrekt anbinden, Consent-Status "
                       "protokollieren.",
            references=["https://www.gesetze-im-internet.de/tddg/__25.html"]))
    elif found and has_cmp:
        out.append(Finding(
            id="privacy.consent_present", category=C, severity=Severity.INFO,
            title="Consent-Tool erkannt – Vorab-Laden bitte manuell prüfen",
            summary="Ein Consent-Tool ist eingebunden. Ob Tracker tatsächlich erst "
                    "nach Einwilligung laden, lässt sich nur im Browser mit "
                    "Netzwerk-Mitschnitt sicher feststellen.",
            evidence=found,
            recommendation="Im Inkognito-Fenster mit offener Netzwerkanalyse "
                           "prüfen, welche Requests vor der Einwilligung erfolgen.",
            effort_hours=(1.0, 3.0), tags=["pm"]))

    if re.search(r"fonts\.(googleapis|gstatic)\.com", html, re.I):
        out.append(Finding(
            id="privacy.google_fonts", category=C, severity=Severity.MEDIUM,
            title="Google Fonts werden extern geladen",
            summary="Beim externen Einbinden wird die IP-Adresse der Besucher an "
                    "Google übertragen – in Deutschland Gegenstand zahlreicher "
                    "Abmahnungen (LG München I, 3 O 17493/20).",
            recommendation="Schriften lokal hosten (self-hosted WOFF2) und die "
                           "externen Verweise entfernen.",
            effort_hours=(1.0, 4.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Stelle Google Fonts auf lokales Hosting um: Dateien "
                       "herunterladen, @font-face-Deklarationen erzeugen, "
                       "font-display: swap setzen, externe Verweise entfernen."))

    if re.search(r"youtube\.com/embed", html, re.I) and \
            not re.search(r"youtube-nocookie\.com", html, re.I):
        out.append(Finding(
            id="privacy.youtube", category=C, severity=Severity.LOW,
            title="YouTube-Einbettung ohne erweiterten Datenschutzmodus",
            summary="youtube.com/embed setzt Cookies vor der Interaktion.",
            recommendation="`youtube-nocookie.com` verwenden oder Zwei-Klick-Lösung.",
            effort_hours=(0.5, 3.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Stelle YouTube-Einbettungen auf youtube-nocookie.com bzw. "
                       "eine Zwei-Klick-Lösung mit Vorschaubild um."))

    out.extend(_transfers(ctx))
    out.extend(_dpia_triggers(ctx))
    return out


# Anbieter, bei denen eine Übermittlung in ein Drittland naheliegt
US_VENDOR_HINTS = {
    "google": "Google", "facebook": "Meta", "fbcdn": "Meta", "tiktok": "TikTok",
    "cloudflare": "Cloudflare", "amazonaws": "AWS", "cloudfront": "AWS",
    "microsoft": "Microsoft", "azure": "Microsoft", "hubspot": "HubSpot",
    "salesforce": "Salesforce", "mailchimp": "Intuit Mailchimp",
    "klaviyo": "Klaviyo", "stripe": "Stripe", "paypal": "PayPal",
    "hotjar": "Hotjar", "clarity.ms": "Microsoft", "linkedin": "LinkedIn",
    "twitter": "X", "x.com": "X", "openai": "OpenAI", "anthropic": "Anthropic",
    "vercel": "Vercel", "netlify": "Netlify", "sentry": "Sentry",
    "algolia": "Algolia", "typekit": "Adobe", "adobe": "Adobe",
}


# Die uebliche deutsche Haftungsformel. Sie enthaelt das Wort "Gesundheit",
# sagt aber nichts ueber verarbeitete Daten – im Gegenteil, wer sie fuehrt,
# hat sich um seine Rechtstexte gekuemmert.
HAFTUNGSFLOSKEL_RE = re.compile(
    r"(?:Verletzung|Schäden|Schaeden)[^.]{0,80}?"
    r"Leben[s]?[^.]{0,60}?(?:Körper|Koerper)[^.]{0,60}?Gesundheit"
    r"|Leben,?\s*(?:Körper|Koerper)\s*und\s*Gesundheit",
    re.I)


def _transfers(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    observed = ctx.extra.get("third_party", {})
    hits: dict[str, str] = {}
    for domain in observed:
        for needle, vendor in US_VENDOR_HINTS.items():
            if needle in domain:
                hits[domain] = vendor
                break
    if not hits:
        return out

    known = ctx.scope.is_yes("drittlandtransfer")
    documented = ctx.scope.has_evidence("scc_tia")
    # Die Variante steht neben dem Titel, damit die englische Fassung
    # dieselbe Unterscheidung treffen kann.
    if documented and known:
        severity = Severity.OK
        title = "Drittlandtransfers dokumentiert"
        stufe = "dokumentiert"
    elif ctx.scope.is_unknown("drittlandtransfer"):
        severity = Severity.CONDITIONAL
        title = "Mögliche Drittlandtransfers – Scope ungeklärt"
        stufe = "ungeklaert"
    else:
        severity = Severity.HIGH
        title = f"Mögliche Drittlandtransfers ohne hinterlegten Nachweis "
        title += f"({len(hits)} Anbieter)"
        stufe = "ohne_nachweis"

    out.append(Finding(
        id="privacy.transfer.undocumented", category=C, severity=severity,
        title=title, werte={"variante": stufe, "anzahl": len(hits)},
        summary="Es werden Dienste eingebunden, deren Anbieter typischerweise "
                "außerhalb des EWR sitzen. Ob tatsächlich eine Übermittlung "
                "stattfindet und ob sie durch Angemessenheitsbeschluss, "
                "Standardvertragsklauseln plus Transfer Impact Assessment "
                "getragen wird, lässt sich aus einem Request nicht ableiten.",
        evidence=[f"{d} → {v}" for d, v in list(hits.items())[:15]],
        recommendation="Je Anbieter Transfergrundlage klären, SCC abschließen, "
                       "TIA durchführen und in der Datenschutzerklärung ausweisen. "
                       "Alternativ auf EU-Hosting oder lokale Einbindung umstellen.",
        effort_hours=(4.0, 20.0) if severity is not Severity.OK else (0, 0),
        tags=["pm"], automated=True, confidence=0.6, scope_dependent=True,
        evidence_required=["scc_tia", "dpa"],
        manual_check="Vertragslage je Anbieter prüfen: Angemessenheitsbeschluss, "
                     "SCC-Modul, Unterauftragsverarbeiter, ergänzende Maßnahmen.",
        claude_fixable=True,
        fix_prompt="Erstelle je erkanntem Drittanbieter eine Transfer-Übersicht "
                   "(Anbieter, Region, Datenkategorien, Transfermechanismus, "
                   "Status SCC/TIA) und markiere die offenen Punkte.",
        references=["https://eur-lex.europa.eu/eli/dec_impl/2021/914/oj"]))
    return out


def _dpia_triggers(ctx: Context) -> list[Finding]:
    """Indikatoren für eine Datenschutz-Folgenabschätzung erkennen."""
    triggers: list[str] = []
    scope = ctx.scope
    html = ctx.html_all
    if scope.is_yes("art9_daten"):
        triggers.append("Besondere Kategorien nach Art. 9 DSGVO (laut Scope)")
    if scope.is_yes("profiling"):
        triggers.append("Profiling/Scoring (laut Scope)")
    if scope.is_yes("minderjaehrige"):
        triggers.append("Angebot richtet sich (auch) an Minderjährige")
    if scope.is_yes("ki_entscheidungen"):
        triggers.append("KI-gestützte Entscheidungen mit Wirkung auf Personen")
    # Wortanfang verlangen: sonst schlaegt "Systemdiagnose" als
    # Gesundheitsbezug an – im eigenen Audit genau so passiert.
    #
    # Und vorher die Rechtstexte entschaerfen: "Verletzung des Lebens, des
    # Koerpers oder der Gesundheit" ist die uebliche Haftungsformel und steht
    # in fast jedem deutschen AGB-Text. Sie als Hinweis auf
    # Gesundheitsdatenverarbeitung zu werten, meldet einen HOCH-Befund bei
    # jedem, der ordentliche Nutzungsbedingungen hat – am 2026-08-22 auf der
    # eigenen Seite aufgefallen.
    ohne_floskeln = HAFTUNGSFLOSKEL_RE.sub(" ", html)
    if re.search(r"\b(gesundheit|diagnose|patient|therapie|krankenkasse)",
                 ohne_floskeln, re.I):
        triggers.append("Gesundheitsbezogene Begriffe im Seiteninhalt")
    if re.search(r"(bewerbung|lebenslauf|karriere/bewerb)", html, re.I):
        triggers.append("Bewerbungs-/Beschäftigtendaten")
    if re.search(r"(schufa|bonität|creditreform|scoring)", html, re.I):
        triggers.append("Bonitäts-/Scoring-Bezug")
    if len(ctx.extra.get("third_party", {})) > 15:
        triggers.append("Sehr viele Drittanbieter – umfangreiche Datenweitergabe")

    if not triggers:
        return []
    have = ctx.scope.has_evidence("dpia")
    return [Finding(
        id="privacy.dpia.trigger", category=C,
        severity=Severity.OK if have else Severity.HIGH,
        title="Indikatoren für eine Datenschutz-Folgenabschätzung"
              + (" – DPIA liegt vor" if have else " – keine DPIA hinterlegt"),
        werte={"variante": "vorhanden" if have else "fehlt"},
        summary="Bei voraussichtlich hohem Risiko für die Rechte und Freiheiten "
                "natürlicher Personen ist vor der Verarbeitung eine DPIA nach "
                "Art. 35 DSGVO durchzuführen. Die folgenden Indikatoren wurden "
                "erkannt – die Schwellwertentscheidung selbst ist fachlich zu treffen.",
        evidence=triggers,
        recommendation="Schwellwertanalyse dokumentieren; bei Erforderlichkeit "
                       "DPIA vor der Verarbeitung abschließen.",
        effort_hours=(0, 0) if have else (8.0, 40.0), tags=["pm"],
        automated=True, confidence=0.5, scope_dependent=True,
        evidence_required=["dpia"],
        manual_check="Schwellwertanalyse durch Datenschutzfunktion; ggf. "
                     "Konsultation der Aufsichtsbehörde bei hohem Restrisiko.",
        claude_fixable=True,
        fix_prompt="Erstelle den Entwurf einer Schwellwertanalyse und – falls "
                   "erforderlich – die Struktur einer DPIA nach Art. 35 DSGVO "
                   "mit Beschreibung der Verarbeitung, Erforderlichkeit, "
                   "Risiken und Abhilfemaßnahmen.")]
