"""Welche Art Website: Shop für Verbraucher, Shop für Gewerbe, Firmenauftritt, Blog.

Bis 1.19 standen Shop-Texte in jedem Bericht: „Kreditkarten-Skimmer im
Checkout“ beim Firmenauftritt eines Großhändlers, „B2C-Onlineshops“ beim
Ratgeberblog (proximaham, 09.10.2026). Befundtexte mit Shop-Bezug fragen
hier nach, welche Variante sie zeigen.
"""
from __future__ import annotations

import re

SHOP_B2C, SHOP_B2B, CORPORATE, BLOG = "shop_b2c", "shop_b2b", "corporate", "blog"


def seitentyp(ctx) -> str:
    stack = getattr(ctx, "stack", None)
    if stack is not None and stack.ecommerce:
        zg = str(getattr(getattr(ctx, "scope", None), "zielgruppe", "")).lower()
        return SHOP_B2B if zg == "b2b" else SHOP_B2C
    urls = [p.final_url or p.url for p in getattr(ctx, "pages", [])]
    artikel = sum(1 for u in urls if re.search(r"/(blog|news|magazin|ratgeber)/|/20\d\d/", u))
    if artikel >= max(2, len(urls) // 2):
        return BLOG
    return CORPORATE


def ist_shop(ctx) -> bool:
    return seitentyp(ctx) in (SHOP_B2C, SHOP_B2B)
