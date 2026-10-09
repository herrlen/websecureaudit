"""Crawler-Zugang: robots.txt mit Gruppen, meta robots, X-Robots-Tag."""
from __future__ import annotations

from webaudit import crawlerzugang as cz


def test_gemeinsame_gruppe_mehrerer_bots():
    """Bis 1.19 nur erkannt, wenn ein Bot allein in seiner Gruppe stand."""
    robots = ("User-agent: GPTBot\nUser-agent: OAI-SearchBot\nDisallow: /\n\n"
              "User-agent: *\nDisallow: /wp-admin/\n")
    z = cz.ermitteln(robots, "", {})
    assert not z["GPTBot"]["erlaubt"] and not z["OAI-SearchBot"]["erlaubt"]
    assert z["Googlebot"]["erlaubt"] and z["PerplexityBot"]["erlaubt"]


def test_nur_gptbot_gesperrt_ist_kein_suchproblem():
    z = cz.ermitteln("User-agent: GPTBot\nDisallow: /\n", "", {})
    assert z["Googlebot"]["erlaubt"]
    assert not cz.ki_suche_gesperrt(z)


def test_sternchen_sperrt_alle_ohne_eigene_gruppe():
    z = cz.ermitteln("User-agent: *\nDisallow: /\n\nUser-agent: Googlebot\nAllow: /\n",
                     "", {})
    assert z["Googlebot"]["erlaubt"]
    assert not z["Bingbot"]["erlaubt"]
    assert cz.ki_suche_gesperrt(z)


def test_x_robots_tag_header_und_meta():
    z = cz.ermitteln("", "", {"x-robots-tag": "noindex, nofollow"})
    assert not z["Googlebot"]["erlaubt"] and "X-Robots-Tag" in z["Googlebot"]["grund"]
    assert z["GPTBot"]["erlaubt"]          # Training betrifft noindex nicht
    z = cz.ermitteln("", '<meta name="googlebot" content="noindex">', {})
    assert not z["Googlebot"]["erlaubt"] and z["Bingbot"]["erlaubt"]


def test_alle_neun_crawler_aus_dem_auftrag():
    namen = {c.name for c in cz.CRAWLER}
    assert {"Googlebot", "Bingbot", "Google-Extended", "GPTBot", "OAI-SearchBot",
            "ChatGPT-User", "ClaudeBot", "PerplexityBot", "CCBot"} <= namen
