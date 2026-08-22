"""Technologie-Erkennung (passiv, aus HTML + Headern)."""
from __future__ import annotations

import re
import urllib.parse as urlparse

from .models import Page, TechStack

VERSION_RE = r"(\d+(?:\.\d+){0,3})"

LIB_PATTERNS: dict[str, list[str]] = {
    "jquery": [rf"jquery[.-]{VERSION_RE}(?:\.min)?\.js",
               rf"jquery(?:\.min)?\.js\?ver={VERSION_RE}"],
    "jquery-migrate": [rf"jquery-migrate(?:\.min)?\.js\?ver={VERSION_RE}"],
    "bootstrap": [rf"bootstrap[/@.-]{VERSION_RE}", rf"bootstrap(?:\.min)?\.(?:js|css)\?ver={VERSION_RE}"],
    "react": [rf"react@{VERSION_RE}", rf"react[.-]{VERSION_RE}(?:\.min)?\.js"],
    "vue": [rf"vue@{VERSION_RE}", rf"vue[.-]{VERSION_RE}(?:\.min)?\.js"],
    "swiper": [rf"swiper[/@-]{VERSION_RE}"],
    "slick-carousel": [rf"slick[.-]{VERSION_RE}"],
    "lodash": [rf"lodash@{VERSION_RE}", rf"lodash[.-]{VERSION_RE}(?:\.min)?\.js"],
    "moment": [rf"moment[.-]{VERSION_RE}(?:\.min)?\.js", rf"moment@{VERSION_RE}"],
    "axios": [rf"axios@{VERSION_RE}"],
    "gsap": [rf"gsap@{VERSION_RE}", rf"gsap[/-]{VERSION_RE}"],
    "fancybox": [rf"fancybox[.@-]{VERSION_RE}"],
    "font-awesome": [rf"font-?awesome[/@-]{VERSION_RE}"],
    "alpinejs": [rf"alpinejs@{VERSION_RE}"],
    "htmx.org": [rf"htmx(?:\.org)?@{VERSION_RE}"],
}

FRAMEWORK_MARKERS: list[tuple[str, str]] = [
    ("Next.js", r"/_next/static/|__NEXT_DATA__"),
    ("Nuxt", r"/_nuxt/|__NUXT__"),
    ("Gatsby", r"/page-data/|___gatsby"),
    ("Astro", r"astro-island|/_astro/"),
    ("Remix", r"__remixContext"),
    ("SvelteKit", r"/_app/immutable/"),
    ("Angular", r"ng-version=|/runtime\.[0-9a-f]+\.js"),
    ("Laravel", r"laravel_session|/vendor/laravel"),
    ("Symfony", r"sf-toolbar|/bundles/"),
    ("Django", r"csrfmiddlewaretoken"),
    ("TYPO3", r"typo3temp|typo3conf"),
    ("Drupal", r"/sites/default/files|Drupal\.settings|drupal\.js"),
    # Bewusst keine blossen Wortvorkommen: "joomla", "contao", "shopware" oder
    # "prestashop" stehen auf jeder Agenturseite, die ihre Systeme aufzaehlt -
    # und auf unserer Hilfeseite. Am 2026-08-22 hat sich der eigene Bericht
    # deshalb selbst als Joomla-Installation ausgewiesen. Erkannt wird jetzt
    # an Pfaden, Parametern und Generator-Angaben, also an Spuren, die eine
    # Installation hinterlaesst und ein Fliesstext nicht.
    ("Joomla", r"/media/jui/|/media/system/js/|option=com_|"
               r"content=[\"']Joomla"),
    ("Contao", r"/files/contao|/assets/contao|data-contao"),
    ("Shopware", r"/bundles/storefront|/bundles/shopware|window\.themeJsPublicPath|"
                 r"content=[\"']Shopware"),
    ("Magento", r"/static/version|Magento_"),
    ("PrestaShop", r"var\s+prestashop|/modules/ps_|content=[\"']PrestaShop"),
    ("Wix", r"static\.parastorage\.com|wix-code"),
    ("Squarespace", r"static\.squarespace\.com"),
    ("Webflow", r"webflow\.js|data-wf-page"),
    ("Jimdo", r"jimstatic\.com|/app/module/"),
    ("HubSpot CMS", r"hs-scripts\.com|js\.hs-analytics\.net|/hs-fs/"),
]

ANALYTICS_MARKERS: list[tuple[str, str]] = [
    ("Google Analytics 4", r"gtag/js\?id=G-|googletagmanager\.com/gtag"),
    ("Google Tag Manager", r"googletagmanager\.com/gtm\.js"),
    ("Universal Analytics (EOL)", r"google-analytics\.com/analytics\.js|UA-\d{4,}"),
    ("Meta Pixel", r"connect\.facebook\.net/.*/fbevents\.js"),
    ("TikTok Pixel", r"analytics\.tiktok\.com"),
    ("Hotjar", r"static\.hotjar\.com"),
    ("Matomo", r"matomo\.js|piwik\.js"),
    ("Microsoft Clarity", r"clarity\.ms"),
    ("Plausible", r"plausible\.io/js"),
    ("Klaviyo", r"static\.klaviyo\.com"),
]

CDN_HEADER_MARKERS: list[tuple[str, str]] = [
    ("Cloudflare", "cf-ray"),
    ("Cloudflare", "cf-cache-status"),
    ("Fastly", "x-served-by"),
    ("Akamai", "x-akamai-transformed"),
    ("Vercel", "x-vercel-id"),
    ("Netlify", "x-nf-request-id"),
    ("AWS CloudFront", "x-amz-cf-id"),
    ("Shopify CDN", "x-shopid"),
    ("Sucuri", "x-sucuri-id"),
]


def _first(pattern: str, text: str) -> str | None:
    m = re.search(pattern, text, re.I)
    return m.group(1) if m and m.groups() else None


def detect(pages: list[Page]) -> TechStack:
    stack = TechStack()
    if not pages:
        return stack
    home = pages[0]
    html_all = "\n".join(p.html for p in pages)
    headers = home.headers
    header_blob = "\n".join(f"{k}: {v}" for k, v in headers.items())

    # ---- Server / Sprache
    stack.server = headers.get("server")
    powered = headers.get("x-powered-by", "")
    if powered:
        stack.evidence.append(f"X-Powered-By: {powered}")
        php = _first(rf"PHP/{VERSION_RE}", powered)
        if php:
            stack.php_version = php
    if not stack.php_version:
        for p in pages:
            php = _first(rf"PHP/{VERSION_RE}", "\n".join(
                f"{k}: {v}" for k, v in p.headers.items()))
            if php:
                stack.php_version = php
                break

    # ---- CDN
    for name, header in CDN_HEADER_MARKERS:
        if header in headers:
            stack.cdn = name
            break

    # ---- Plattform: Shopify
    if (re.search(r"cdn\.shopify\.com|Shopify\.theme|/cdn/shop/", html_all, re.I)
            or "x-shopid" in headers or "x-shopify-stage" in headers):
        stack.platform = "shopify"
        stack.ecommerce = "shopify"
        theme = re.search(r'Shopify\.theme\s*=\s*\{[^}]*"name"\s*:\s*"([^"]+)"',
                          html_all)
        if theme:
            stack.theme = theme.group(1)
        tid = re.search(r'Shopify\.theme\s*=\s*\{[^}]*"theme_store_id"\s*:\s*(\d+|null)',
                        html_all)
        if tid:
            stack.evidence.append(f"theme_store_id={tid.group(1)}")
        ver = re.search(r'"theme_version"\s*:\s*"([^"]+)"', html_all)
        if ver:
            stack.theme_version = ver.group(1)
        stack.evidence.append("Shopify-Signatur im HTML/Headern gefunden")

    # ---- Plattform: WordPress
    elif re.search(r"/wp-content/|/wp-includes/|wp-json", html_all, re.I) \
            or "wp-" in headers.get("link", ""):
        stack.platform = "wordpress"
        gen = re.search(rf'<meta[^>]+name=["\']generator["\'][^>]+content=["\']'
                        rf'WordPress\s*{VERSION_RE}', html_all, re.I)
        if gen:
            stack.platform_version = gen.group(1)
            stack.evidence.append("WP-Version aus <meta generator>")
        if not stack.platform_version:
            ver = re.search(rf"/wp-includes/[^\"']+\?ver={VERSION_RE}", html_all)
            if ver:
                stack.platform_version = ver.group(1)
                stack.evidence.append("WP-Version aus wp-includes ?ver= Parameter")
        theme = re.search(r"/wp-content/themes/([a-z0-9_\-]+)/", html_all, re.I)
        if theme:
            stack.theme = theme.group(1)
            tver = re.search(
                rf"/wp-content/themes/{re.escape(theme.group(1))}/[^\"']+\?ver={VERSION_RE}",
                html_all)
            if tver:
                stack.theme_version = tver.group(1)
        if re.search(r"woocommerce|wc-add-to-cart|/plugins/woocommerce/",
                     html_all, re.I):
            stack.ecommerce = "woocommerce"
            wc = re.search(rf"/plugins/woocommerce/[^\"']+\?ver={VERSION_RE}", html_all)
            if wc:
                stack.ecommerce_version = wc.group(1)
        for m in re.finditer(
                rf"/wp-content/plugins/([a-z0-9_\-]+)/[^\"']*?(?:\?ver={VERSION_RE})?[\"']",
                html_all, re.I):
            slug, ver = m.group(1), m.group(2)
            if slug not in stack.plugins or (ver and not stack.plugins.get(slug)):
                stack.plugins[slug] = ver

    # ---- Frameworks
    for name, pattern in FRAMEWORK_MARKERS:
        if re.search(pattern, html_all + header_blob, re.I):
            stack.frameworks[name] = None
            if stack.platform == "unknown":
                stack.platform = name.lower()
    nextv = re.search(r'"(?:buildId|nextExport)"', html_all)
    if nextv and "Next.js" in stack.frameworks:
        stack.evidence.append("Next.js Build-Marker gefunden")

    # ---- Libraries
    for lib, patterns in LIB_PATTERNS.items():
        for pattern in patterns:
            v = _first(pattern, html_all)
            if v:
                stack.libraries[lib] = v
                break
        else:
            if re.search(rf"[/\.]{re.escape(lib)}[.@/-]", html_all, re.I):
                stack.libraries.setdefault(lib, None)

    # ---- Analytics / Tracking
    for name, pattern in ANALYTICS_MARKERS:
        if re.search(pattern, html_all, re.I):
            stack.analytics.append(name)

    if stack.platform == "unknown":
        stack.platform = "generic"
    return stack


# Elemente, die eine fremde Adresse **von sich aus** abrufen. Ein <a href>
# gehoert ausdruecklich nicht dazu: Ein Link uebertraegt nichts, bis jemand
# ihn anklickt. Er als Einbindung zu zaehlen hat am 2026-08-22 auf der
# eigenen Seite einen Drittlandtransfer gemeldet, den es nicht gab - der
# PayPal-Spendenknopf ist ein Link und sonst nichts.
EINBINDUNG_RE = re.compile(
    r"""<(?:script|iframe|img|link|source|video|audio|embed|object|track)\b"""
    r"""[^>]*?(?:src|href|data-src|poster)\s*=\s*["'](https?://([^/"']+))""",
    re.I)


def third_party_domains(pages: list[Page]) -> dict[str, int]:
    """Zählt **aktiv eingebundene** Drittanbieter-Domains.

    Skripte, Rahmen, Bilder, Schriften, Medien – alles, was der Browser ohne
    Zutun der Besucherin nachlädt. Verweise (`<a href>`) zählen nicht.
    """
    counts: dict[str, int] = {}
    if not pages:
        return counts
    host = urlparse.urlparse(pages[0].final_url or pages[0].url).netloc.lower()
    for page in pages:
        for m in EINBINDUNG_RE.finditer(page.html or ""):
            domain = m.group(2).lower()
            if domain == host or domain.endswith("." + host.removeprefix("www.")):
                continue
            counts[domain] = counts.get(domain, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))


SITE_NAME_PATTERNS = (
    r'<meta[^>]+property=["\']og:site_name["\'][^>]+content=["\']([^"\']{2,80})["\']',
    r'<meta[^>]+content=["\']([^"\']{2,80})["\'][^>]+property=["\']og:site_name["\']',
    r'"@type"\s*:\s*"(?:Organization|WebSite|Store|OnlineStore)"[^{}]*?'
    r'"name"\s*:\s*"([^"]{2,80})"',
)
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
# Übliche Trennzeichen zwischen Seitentitel und Markenname
TITEL_TRENNER = re.compile(r"\s+[–—|·»-]\s+")


def site_name(pages: list[Page]) -> str | None:
    """Name der Anwendung, wie die Seite selbst ihn nennt.

    Zuerst die ausdrücklichen Angaben (og:site_name, schema.org), erst danach
    der Seitentitel – dessen letzter Abschnitt ist meist der Markenname.
    """
    for page in pages:
        html = page.html or ""
        for pattern in SITE_NAME_PATTERNS:
            treffer = re.search(pattern, html, re.I | re.S)
            if treffer:
                name = treffer.group(1).strip()
                if name:
                    return name
    for page in pages:
        match = TITLE_RE.search(page.html or "")
        if not match:
            continue
        titel = re.sub(r"\s+", " ", match.group(1)).strip()
        if not titel:
            continue
        teile = [t.strip() for t in TITEL_TRENNER.split(titel) if t.strip()]
        # Der Markenname steht üblicherweise hinten und ist kurz.
        if len(teile) > 1 and len(teile[-1]) <= 40:
            return teile[-1]
        return titel[:80]
    return None
