"""Bekannte Drittanbieter: Kategorie, Sitz, Einwilligung, DPF.

Bis 1.19 steckte dieses Wissen in sieben getrennten Wörterbüchern, und keins
kannte den Unterschied zwischen einer Schrift und einem Tracker. Google Fonts
erzeugte deshalb dieselben Consent-Blocker wie der Tag Manager – und die
Empfehlung „Consent-Banner einführen“, wo „Schriften lokal hosten“ die
richtige Antwort ist (proximaham, 09.10.2026).

Kategorien:
    tracking     Reichweitenmessung, Analyse
    marketing    Werbung, Remarketing, Social-Pixel
    tag_manager  lädt weitere Dienste nach
    fonts        Schriften
    captcha      Bot-Schutz
    embed        Video, Karten, Social-Embeds, Widgets
    cdn          Auslieferung von Bibliotheken
    payment      Zahlungsdienste
    chat         Chat und Support
    consent      Consent-Management selbst

`dpf`: Der US-Anbieter ist nach dem EU-US Data Privacy Framework zertifiziert
(Angemessenheitsbeschluss vom 10.07.2023). Stand der Zertifizierung ändert
sich; der Bericht empfiehlt deshalb immer, sie auf dataprivacyframework.gov
zu prüfen. `None` heißt: nicht bekannt.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Vendor:
    key: str
    name: str
    kategorie: str
    domains: tuple[str, ...]          # Domain-Endungen
    sitz: str = "US"                  # US | EU | EWR | ...
    dpf: bool | None = None
    einwilligung: bool = True         # vor dem Laden einwilligungspflichtig?
    firma: str = ""                   # für die Datenschutzerklärung


VENDORS: tuple[Vendor, ...] = (
    Vendor("google_fonts", "Google Fonts", "fonts",
           ("fonts.googleapis.com", "fonts.gstatic.com"), dpf=True,
           firma="Google LLC"),
    Vendor("gtm", "Google Tag Manager", "tag_manager",
           ("googletagmanager.com",), dpf=True, firma="Google LLC"),
    Vendor("ga4", "Google Analytics", "tracking",
           ("google-analytics.com", "analytics.google.com"), dpf=True,
           firma="Google LLC"),
    Vendor("google_ads", "Google Ads / DoubleClick", "marketing",
           ("googleadservices.com", "doubleclick.net", "googlesyndication.com"),
           dpf=True, firma="Google LLC"),
    Vendor("recaptcha", "Google reCAPTCHA", "captcha",
           ("recaptcha.net", "www.google.com/recaptcha", "www.google.com"),
           dpf=True, firma="Google LLC"),
    Vendor("google_maps", "Google Maps", "embed",
           ("maps.googleapis.com", "maps.google.com", "maps.gstatic.com"),
           dpf=True, firma="Google LLC"),
    Vendor("youtube", "YouTube", "embed",
           ("youtube.com", "youtube-nocookie.com", "ytimg.com"), dpf=True,
           firma="Google LLC"),
    Vendor("meta_pixel", "Meta Pixel", "marketing",
           ("connect.facebook.net", "facebook.com/tr"), dpf=True,
           firma="Meta Platforms Inc."),
    Vendor("linkedin", "LinkedIn Insight", "marketing",
           ("snap.licdn.com", "px.ads.linkedin.com"), dpf=True,
           firma="LinkedIn (Microsoft)"),
    Vendor("tiktok", "TikTok Pixel", "marketing",
           ("analytics.tiktok.com",), dpf=None, firma="TikTok"),
    Vendor("pinterest", "Pinterest Tag", "marketing", ("ct.pinterest.com",),
           dpf=True, firma="Pinterest Inc."),
    Vendor("clarity", "Microsoft Clarity", "tracking", ("clarity.ms",), dpf=True,
           firma="Microsoft Corp."),
    Vendor("hotjar", "Hotjar", "tracking", ("hotjar.com", "hotjar.io"),
           sitz="EU", firma="Hotjar Ltd. (Malta)"),
    Vendor("matomo_cloud", "Matomo Cloud", "tracking", ("matomo.cloud",),
           sitz="EU", firma="InnoCraft"),
    Vendor("vimeo", "Vimeo", "embed", ("vimeo.com", "vimeocdn.com"), dpf=True,
           firma="Vimeo.com Inc."),
    Vendor("adobe_fonts", "Adobe Fonts", "fonts", ("use.typekit.net", "p.typekit.net"),
           dpf=True, firma="Adobe Inc."),
    Vendor("fontawesome", "Font Awesome CDN", "fonts",
           ("use.fontawesome.com", "kit.fontawesome.com"), dpf=None,
           firma="Fonticons Inc."),
    Vendor("cloudflare_cdn", "Cloudflare (cdnjs)", "cdn",
           ("cdnjs.cloudflare.com",), dpf=True, einwilligung=False,
           firma="Cloudflare Inc."),
    Vendor("jsdelivr", "jsDelivr", "cdn", ("cdn.jsdelivr.net",), sitz="EU",
           einwilligung=False),
    Vendor("unpkg", "unpkg", "cdn", ("unpkg.com",), dpf=True, einwilligung=False),
    Vendor("gravatar", "Gravatar", "embed", ("gravatar.com",), dpf=True,
           firma="Automattic Inc."),
    Vendor("stripe", "Stripe", "payment", ("js.stripe.com", "stripe.com"),
           dpf=True, einwilligung=False, firma="Stripe Inc."),
    Vendor("paypal", "PayPal", "payment", ("paypal.com", "paypalobjects.com"),
           sitz="EU", einwilligung=False, firma="PayPal (Europe) S.à r.l."),
    Vendor("klarna", "Klarna", "payment", ("klarna.com", "klarnacdn.net"),
           sitz="EU", einwilligung=False),
    Vendor("mollie", "Mollie", "payment", ("mollie.com",), sitz="EU",
           einwilligung=False),
    Vendor("zendesk", "Zendesk", "chat", ("zdassets.com", "zendesk.com"),
           dpf=True, firma="Zendesk Inc."),
    Vendor("intercom", "Intercom", "chat", ("intercom.io", "intercomcdn.com"),
           dpf=True, firma="Intercom Inc."),
    Vendor("hubspot", "HubSpot", "marketing", ("hs-scripts.com", "hubspot.com",
                                               "hs-analytics.net"), dpf=True,
           firma="HubSpot Inc."),
    Vendor("mailchimp", "Mailchimp", "marketing", ("list-manage.com", "chimpstatic.com"),
           dpf=True, firma="Intuit Inc."),
    Vendor("calendly", "Calendly", "embed", ("calendly.com",), dpf=True),
    Vendor("trustedshops", "Trusted Shops", "embed", ("trustedshops.com",
                                                      "trustedshops.de"), sitz="EU"),
    Vendor("cookiebot", "Cookiebot", "consent", ("cookiebot.com",), sitz="EU",
           einwilligung=False),
    Vendor("usercentrics", "Usercentrics", "consent", ("usercentrics.eu",),
           sitz="EU", einwilligung=False),
)

# Diese Kategorien brauchen eine Consent-Management-Plattform, wenn sie vor
# der Einwilligung laden. Schriften nicht: Dort ist lokales Hosten die
# Lösung, ein Banner nur eine Notlösung.
CMP_KATEGORIEN = {"tracking", "marketing", "tag_manager", "captcha", "embed", "chat"}


def finde(domain_oder_url: str) -> Vendor | None:
    """Der Anbieter zu einer Domain oder URL – sonst None."""
    text = domain_oder_url.lower()
    text = re.sub(r"^https?://", "", text)
    host = text.split("/")[0]
    # Längste Endung zuerst: www.google.com/recaptcha vor www.google.com
    kandidaten = sorted(((d, v) for v in VENDORS for d in v.domains),
                        key=lambda p: -len(p[0]))
    for d, v in kandidaten:
        if "/" in d:
            if text.startswith(d) or f".{d}" in text:
                return v
        elif host == d or host.endswith("." + d):
            return v
    return None


def aus_text(zeilen: list[str]) -> list[Vendor]:
    """Alle Anbieter, die in Belegzeilen vorkommen (Domains oder Namen)."""
    gefunden: list[Vendor] = []
    for zeile in zeilen:
        for wort in re.findall(r"[a-z0-9.-]+\.[a-z]{2,}(?:/[a-z]+)?", zeile.lower()):
            v = finde(wort)
            if v and v not in gefunden:
                gefunden.append(v)
        for v in VENDORS:
            if v.name.lower() in zeile.lower() and v not in gefunden:
                gefunden.append(v)
    return gefunden
