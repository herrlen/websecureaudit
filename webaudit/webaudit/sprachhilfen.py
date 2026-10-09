"""Kleine Sprachhelfer für Berichtstexte: Plurale und Plattformnamen.

„1 Pflichtangaben fehlen“, „1 tote Links“, „eine wordpress-Anwendung“ –
bis 1.19 in Kundenberichten (09.10.2026).
"""
from __future__ import annotations


def plural(n: int, einzahl: str, mehrzahl: str) -> str:
    """„1 Plugin“, „3 Plugins“ – die Zahl steht immer davor."""
    return f"{n} {einzahl if n == 1 else mehrzahl}"


PLATTFORMEN = {
    "wordpress": "WordPress", "woocommerce": "WooCommerce", "shopify": "Shopify",
    "shopware": "Shopware", "typo3": "TYPO3", "joomla": "Joomla", "drupal": "Drupal",
    "wix": "Wix", "squarespace": "Squarespace", "magento": "Magento",
    "next.js": "Next.js", "nuxt": "Nuxt", "gatsby": "Gatsby",
}


def plattform_name(stack) -> str:
    """„WordPress / WooCommerce“ statt „wordpress / woocommerce“."""
    def name(roh: str | None) -> str:
        if not roh or roh in ("unknown", "generic"):
            return ""
        return PLATTFORMEN.get(roh.lower(), roh[:1].upper() + roh[1:])
    teile = [t for t in (name(stack.platform), name(stack.ecommerce)) if t]
    teile = list(dict.fromkeys(teile))           # Shopify / Shopify
    return " / ".join(teile) or "keine bekannte Plattform"
