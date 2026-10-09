"""Dürfen Such- und KI-Crawler die Seite lesen?

robots.txt (nach RFC 9309, mit Gruppen), `<meta name="robots">` und der
Antwort-Header `X-Robots-Tag` – je Crawler eine Antwort. Die GEO-Empfehlungen
setzen darauf auf: Wer die KI-Suchcrawler aussperrt, braucht zuerst diesen
Befund, nicht eine llms.txt.

Bis 1.19 erkannte die KI-Prüfung nur Gruppen mit genau einer User-agent-Zeile,
und `seo.robots.blocks_all` schlug bei jedem `Disallow: /` an – auch wenn es
nur GPTBot galt.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

SUCHE, KI_SUCHE, KI_TRAINING = "suche", "ki_suche", "ki_training"


@dataclass(frozen=True)
class Crawler:
    name: str
    zweck: str
    art: str


CRAWLER = (
    Crawler("Googlebot", "Google-Suche", SUCHE),
    Crawler("Bingbot", "Bing, Copilot und ChatGPT-Websuche (Bing-Index)", SUCHE),
    Crawler("OAI-SearchBot", "ChatGPT-Suche (OpenAI)", KI_SUCHE),
    Crawler("ChatGPT-User", "Live-Abruf durch ChatGPT", KI_SUCHE),
    Crawler("PerplexityBot", "Perplexity-Suche", KI_SUCHE),
    Crawler("Claude-SearchBot", "Claude-Suche (Anthropic)", KI_SUCHE),
    Crawler("Claude-User", "Live-Abruf durch Claude", KI_SUCHE),
    Crawler("Google-Extended", "Gemini-Training (nicht die Google-Suche)", KI_TRAINING),
    Crawler("GPTBot", "OpenAI-Training", KI_TRAINING),
    Crawler("ClaudeBot", "Anthropic-Training", KI_TRAINING),
    Crawler("CCBot", "Common Crawl (Trainingsdaten vieler Modelle)", KI_TRAINING),
)


def _robots_meta(html: str) -> dict[str, str]:
    """name → content für robots, googlebot, bingbot … aus den Meta-Tags."""
    raus: dict[str, str] = {}
    for tag in re.findall(r"<meta\b[^>]*>", html or "", re.I):
        name = re.search(r'name\s*=\s*["\']([^"\']+)', tag, re.I)
        inhalt = re.search(r'content\s*=\s*["\']([^"\']*)', tag, re.I)
        if name and inhalt and name.group(1).lower() in (
                "robots", "googlebot", "bingbot", "gptbot", "claudebot"):
            raus[name.group(1).lower()] = inhalt.group(1).lower()
    return raus


def _x_robots(header: str) -> dict[str, str]:
    """X-Robots-Tag: „noindex“ oder „googlebot: noindex, nofollow“."""
    raus: dict[str, str] = {}
    for teil in re.split(r",\s*(?=[a-z-]+\s*:)", header or "", flags=re.I):
        if ":" in teil and not re.match(r"\s*(unavailable_after)", teil, re.I):
            bot, _, wert = teil.partition(":")
            raus[bot.strip().lower()] = wert.strip().lower()
        elif teil.strip():
            raus["robots"] = (raus.get("robots", "") + "," + teil.strip().lower()).strip(",")
    return raus


def ermitteln(robots: str, home_html: str, home_headers: dict) -> dict[str, dict]:
    """Je Crawler: erlaubt?, Grund, Art."""
    from .checks.seo import gesperrt_fuer

    meta = _robots_meta(home_html)
    header = _x_robots(home_headers.get("x-robots-tag", ""))
    raus: dict[str, dict] = {}
    for c in CRAWLER:
        token = c.name.lower()
        gruende: list[str] = []
        agent = gesperrt_fuer(robots or "", "/", (token, "*"))
        if agent:
            gruende.append(f"robots.txt: Disallow für User-agent {agent}")
        # noindex betrifft das Indexieren, nicht das Lesen – für Such- und
        # KI-Suchdienste läuft es auf dasselbe hinaus: Die Seite erscheint nicht.
        if c.art in (SUCHE, KI_SUCHE):
            for quelle, werte in (("meta robots", meta), ("X-Robots-Tag", header)):
                for schluessel in ("robots", token):
                    if "noindex" in werte.get(schluessel, "") or \
                            "none" in werte.get(schluessel, "").split(","):
                        gruende.append(f"{quelle}: noindex"
                                       + (f" ({schluessel})" if schluessel != "robots" else ""))
        raus[c.name] = {"erlaubt": not gruende, "grund": "; ".join(gruende),
                        "art": c.art, "zweck": c.zweck}
    return raus


def aus_ctx(ctx) -> dict[str, dict]:
    if "crawler_zugang" not in ctx.extra:
        ctx.extra["crawler_zugang"] = ermitteln(
            ctx.robots, ctx.home.html or "", ctx.home.headers or {})
    return ctx.extra["crawler_zugang"]


def ki_suche_gesperrt(zugang: dict[str, dict]) -> bool:
    """Alle KI-Suchcrawler gesperrt – GEO-Empfehlungen laufen dann ins Leere."""
    ki = [z for z in zugang.values() if z["art"] == KI_SUCHE]
    return bool(ki) and not any(z["erlaubt"] for z in ki)
