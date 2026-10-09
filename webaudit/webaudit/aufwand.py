"""Aufwand je Befund nach Plattform und Umfang.

Bis 1.19 trug jeder Befund eine Pauschale, die für Individualsoftware
gedacht war: 6–24 h für JSON-LD, das ein SEO-Plugin in WordPress in einer
Stunde ausgibt; 8–40 h für ein zu großes Titelbild; jede Header-Zeile ein
eigener Posten. Ergebnis: 20.000–104.000 € für Seiten, die in ein bis drei
Arbeitstagen in Ordnung zu bringen sind (Kundentests vom 09.10.2026).

Die Matrix nennt je Befund und Plattform (Basis-h, Basis-h) plus optional
Stunden je betroffener Seite. Was nicht in der Matrix steht, behält den
Aufwand aus der Prüfung. `custom` ist der Rückfall für alles, was kein
bekanntes CMS ist.
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import Finding

WP, WOO, SHOPIFY, CUSTOM = "wordpress", "woocommerce", "shopify", "custom"


@dataclass(frozen=True)
class Satz:
    basis: tuple[float, float]
    je_seite: tuple[float, float] = (0.0, 0.0)


# Befund → {Plattform → Satz}. WooCommerce erbt von WordPress.
MATRIX: dict[str, dict[str, Satz]] = {
    # --- Sicherheit (die Header kommen als Paket, siehe PAKETE)
    "sec.csp": {WP: Satz((2.0, 3.0)), SHOPIFY: Satz((2.0, 4.0)),
                CUSTOM: Satz((3.0, 8.0))},
    "expo.wp_users": {WP: Satz((0.25, 0.5))},
    "expo.xmlrpc": {WP: Satz((0.25, 0.5))},
    "expo.securitytxt.missing": {WP: Satz((0.1, 0.25)), CUSTOM: Satz((0.1, 0.25))},
    "auth.admin.exposed_no_protection": {WP: Satz((0.5, 1.5))},
    "sec.form.csrf": {WP: Satz((1.0, 3.0))},
    # --- Aktualität
    "cur.wp.plugins.outdated": {WP: Satz((0.5, 1.0), (0.1, 0.2))},
    "cur.wp.plugins.premium": {WP: Satz((0.25, 0.5))},
    "cur.wp.plugins.abandoned": {WP: Satz((1.0, 3.0), (0.5, 2.0))},
    "cur.woo.outdated": {WOO: Satz((1.0, 2.0))},
    "cur.wp.outdated": {WP: Satz((0.5, 1.0))},
    "cur.jquery_migrate": {WP: Satz((0.5, 1.5))},
    # --- Recht und Datenschutz
    "consent.missing_cmp": {WP: Satz((3.0, 5.0)), SHOPIFY: Satz((2.0, 4.0)),
                            CUSTOM: Satz((4.0, 10.0))},
    "consent.pre_consent_tracking": {WP: Satz((2.0, 4.0))},
    "privacy.transfer.undocumented": {WP: Satz((0.5, 1.5))},
    "legal.imprint.incomplete": {WP: Satz((0.25, 1.0)), CUSTOM: Satz((0.25, 1.0))},
    "legal.privacy_policy.incomplete": {WP: Satz((1.0, 3.0)), CUSTOM: Satz((1.0, 3.0))},
    "legal.vendor_disclosure_gap": {WP: Satz((0.5, 1.5))},
    "mail.dmarc": {WP: Satz((0.5, 1.0)), CUSTOM: Satz((0.5, 1.0))},
    "mail.dmarc.missing": {WP: Satz((0.5, 1.0)), CUSTOM: Satz((0.5, 1.0))},
    # --- Ladezeit und Mobil
    "perf.lcp": {WP: Satz((1.0, 2.0)), SHOPIFY: Satz((1.0, 3.0)),
                 CUSTOM: Satz((2.0, 6.0))},
    "perf.lighthouse": {WP: Satz((2.0, 6.0)), CUSTOM: Satz((4.0, 12.0))},
    "perf.massnahmen": {WP: Satz((2.0, 6.0)), CUSTOM: Satz((4.0, 12.0))},
    "perf.static_cache": {WP: Satz((0.5, 1.0))},
    "perf.render_blocking": {WP: Satz((1.0, 2.0))},
    "perf.img.format": {WP: Satz((0.5, 2.0))},
    "perf.img.lazy": {WP: Satz((0.25, 1.0))},
    "mobile.viewport.zoom": {WP: Satz((0.25, 0.5)), CUSTOM: Satz((0.25, 0.5))},
    "mobile.feste_breite": {WP: Satz((0.5, 1.0), (0.1, 0.3))},
    # --- SEO (je Seite: Texte im SEO-Plugin bzw. CMS pflegen)
    "seo.description.missing": {WP: Satz((0.25, 0.5), (0.1, 0.2)),
                                CUSTOM: Satz((0.25, 0.5), (0.1, 0.25))},
    "seo.description.length": {WP: Satz((0.0, 0.25), (0.1, 0.15))},
    "seo.description.duplicate": {WP: Satz((0.0, 0.25), (0.1, 0.15))},
    # Meist eine Titel-Vorlage im SEO-Plugin („%title% – Marke“), nicht
    # Handarbeit je Seite
    "seo.title.length": {WP: Satz((0.25, 0.5)), CUSTOM: Satz((0.0, 0.25), (0.05, 0.1))},
    "seo.title.missing": {WP: Satz((0.25, 0.5), (0.1, 0.2))},
    "seo.title.duplicate": {WP: Satz((0.0, 0.25), (0.1, 0.2))},
    "seo.h1.missing": {WP: Satz((0.25, 0.5), (0.1, 0.2))},
    "seo.thin_content": {WP: Satz((0.0, 0.0), (0.25, 0.75))},
    "seo.opengraph": {WP: Satz((0.25, 0.5))},
    "seo.robots.no_sitemap": {WP: Satz((0.1, 0.25))},
    "seo.sitemap.missing": {WP: Satz((0.25, 0.5))},
    "seo.soft404": {WP: Satz((0.25, 0.5))},
    "seo.canonical.missing": {WP: Satz((0.25, 1.0))},
    "seo.lang.missing": {WP: Satz((0.1, 0.25))},
    # --- GEO
    "geo.ai.schema.missing": {WP: Satz((1.0, 2.0)), CUSTOM: Satz((3.0, 8.0))},
    "geo.ai.schema.incomplete": {WP: Satz((0.5, 1.5)), CUSTOM: Satz((2.0, 6.0))},
    "geo.local.nap": {WP: Satz((0.5, 1.0)), CUSTOM: Satz((1.0, 3.0))},
    "geo.ai.citability": {WP: Satz((1.0, 2.0)), CUSTOM: Satz((1.0, 3.0))},
    "geo.ai.llms_txt": {WP: Satz((0.5, 1.0)), CUSTOM: Satz((0.5, 1.5))},
    "geo.ai.entity": {WP: Satz((1.0, 2.0)), CUSTOM: Satz((1.0, 3.0))},
    # --- Barrierefreiheit
    "a11y.heading_order": {WP: Satz((0.5, 1.5))},
    "a11y.skiplink": {WP: Satz((0.25, 0.75))},
    "a11y.landmarks": {WP: Satz((0.5, 2.0))},
    "a11y.labels": {WP: Satz((0.25, 0.5), (0.05, 0.1))},
    "a11y.statement": {WP: Satz((1.0, 2.0)), CUSTOM: Satz((1.0, 2.0))},
}

# Pakete: mehrere Befunde, ein Posten. Der erste vorhandene Befund trägt den
# Paketaufwand, die übrigen verweisen darauf.
PAKETE: dict[str, tuple[tuple[str, ...], tuple[float, float], str]] = {
    "security_header": (
        ("sec.hsts", "sec.hsts.weak", "sec.xcto", "sec.referrer",
         "sec.permissions", "sec.clickjacking", "sec.coop"),
        (1.0, 2.0), "Security-Header-Paket"),
}

# Dokumente aus der Checkliste: mit Vorlage 1–3 h je Dokument
DOKUMENT = (1.0, 3.0)


def plattform(stack) -> str:
    if stack.ecommerce == "woocommerce":
        return WOO
    if stack.platform == "wordpress":
        return WP
    if stack.platform == "shopify":
        return SHOPIFY
    return CUSTOM


def _satz(fid: str, plattform_: str) -> Satz | None:
    zeile = MATRIX.get(fid)
    if not zeile:
        return None
    if plattform_ in zeile:
        return zeile[plattform_]
    if plattform_ == WOO and WP in zeile:
        return zeile[WP]
    return zeile.get(CUSTOM)


def _betroffene_seiten(f: Finding) -> int:
    """Anzahl betroffener Einträge – die Prüfungen listen sie vollständig."""
    zeilen = [e for e in f.evidence if not e.startswith(("Teilaspekt:", "  ",
                                                         "Bedingt"))]
    return max(1, len(zeilen))


def schaetzen(f: Finding, plattform_: str) -> tuple[float, float] | None:
    satz = _satz(f.id, plattform_)
    if satz is None:
        return None
    n = _betroffene_seiten(f) if satz.je_seite != (0.0, 0.0) else 0
    lo = satz.basis[0] + satz.je_seite[0] * n
    hi = satz.basis[1] + satz.je_seite[1] * n
    return round(lo, 2), round(hi, 2)


def anwenden(findings: list[Finding], stack) -> None:
    """Setzt den Aufwand aller Befunde nach Matrix und Paketen."""
    p = plattform(stack)
    for f in findings:
        if f.klasse not in ("befund", "bedingt") or not f.is_issue:
            continue
        geschaetzt = schaetzen(f, p)
        if geschaetzt is not None:
            f.effort_hours = geschaetzt

    for paket, (ids, aufwand, name) in PAKETE.items():
        mitglieder = [f for f in findings if f.id in ids and f.is_issue
                      and f.klasse == "befund"]
        if not mitglieder:
            continue
        traeger = mitglieder[0]
        traeger.effort_hours = aufwand
        traeger.werte = dict(traeger.werte, paket=paket, paket_name=name,
                             paket_mitglieder=", ".join(m.id for m in mitglieder))
        for m in mitglieder[1:]:
            m.effort_hours = (0, 0)
            m.werte = dict(m.werte, paket=paket, paket_name=name,
                           paket_traeger=traeger.id)
