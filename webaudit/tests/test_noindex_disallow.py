"""noindex hinter einem Disallow – der Fehler, der sich selbst versteckt.

Ein `noindex` wirkt nur, wenn der Crawler das Dokument abrufen darf. Steht
die URL zugleich in der robots.txt gesperrt, liest niemand die Anweisung –
und die URL kann trotzdem im Index landen, allein aus Verweisen anderer
Seiten. Sie erscheint dann als Treffer ohne Inhalt.

Gefunden am 2026-08-25 auf websecureaudit.de selbst: `/website-audit`
(damals noch `/beispiel-report`)
trug `noindex` und stand zugleich unter `Disallow`, während die Startseite
fünfmal darauf verlinkte.
"""
from __future__ import annotations

import pytest

from webaudit.checks.seo import _robots_gruppen, gesperrt_fuer


# ---------------------------------------------------------------------------
# Die Regeln aus RFC 9309
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("robots,pfad,erwartet", [
    # Der einfache Fall.
    ("User-agent: *\nDisallow: /muster", "/muster", "*"),
    ("User-agent: *\nDisallow: /muster", "/hilfe", None),
    # Präfix, nicht exakte Übereinstimmung.
    ("User-agent: *\nDisallow: /a", "/abc/def", "*"),
    # Die längere Regel gewinnt.
    ("User-agent: *\nAllow: /\nDisallow: /a/geheim", "/a/geheim", "*"),
    ("User-agent: *\nDisallow: /a/\nAllow: /a/frei", "/a/frei", None),
    # Bei gleicher Länge schlägt Allow das Disallow.
    ("User-agent: *\nDisallow: /x\nAllow: /x", "/x", None),
    # Leeres Disallow heißt ausdrücklich „nichts gesperrt".
    ("User-agent: *\nDisallow:", "/irgendwas", None),
    # $ verankert das Ende.
    ("User-agent: *\nDisallow: /a$", "/a", "*"),
    ("User-agent: *\nDisallow: /a$", "/ab", None),
    # * ist ein Platzhalter.
    ("User-agent: *\nDisallow: /*.pdf", "/dok/bericht.pdf", "*"),
    ("User-agent: *\nDisallow: /*.pdf", "/dok/bericht.html", None),
])
def test_sperrregeln(robots, pfad, erwartet):
    assert gesperrt_fuer(robots, pfad) == erwartet


def test_nur_ki_crawler_gesperrt_ist_kein_indexierungsproblem():
    """Wer allein GPTBot aussperrt, hat kein Problem mit dem Index.

    Der Befund wäre dort nur Lärm – geprüft werden deshalb nur die
    Gruppen, denen eine Suchmaschine folgt.
    """
    robots = ("User-agent: *\nAllow: /\n\n"
              "User-agent: GPTBot\nDisallow: /")
    assert gesperrt_fuer(robots, "/hilfe") is None


def test_eigene_googlebot_gruppe_verdraengt_das_sternchen():
    """Googlebot liest die Sternchen-Gruppe nicht mehr, sobald es eine
    eigene gibt – auch dann nicht, wenn die eigene weniger verbietet."""
    robots = ("User-agent: *\nDisallow: /x\n\n"
              "User-agent: Googlebot\nAllow: /")
    assert gesperrt_fuer(robots, "/x") is None


def test_mehrere_agent_zeilen_teilen_sich_die_regeln():
    """`User-agent: A` und `User-agent: B` direkt untereinander bilden
    eine gemeinsame Gruppe."""
    robots = "User-agent: *\nUser-agent: Googlebot\nDisallow: /geheim"
    gruppen = _robots_gruppen(robots)
    assert ("disallow", "/geheim") in gruppen["*"]
    assert ("disallow", "/geheim") in gruppen["googlebot"]


def test_kommentare_und_leerzeichen_stoeren_nicht():
    robots = "  User-agent:  *   # alle\n  Disallow:  /muster   # das Beispiel"
    assert gesperrt_fuer(robots, "/muster") == "*"


# ---------------------------------------------------------------------------
# Der Befund
# ---------------------------------------------------------------------------

def _lauf(robots: str, seiten: dict[str, str]):
    """Führt die On-Page-Prüfung gegen ein paar erfundene Seiten."""
    from webaudit.checks import seo

    class Seite:
        def __init__(self, url, html):
            self.final_url = url
            self.html = html
            self.ok = True
            self.status = 200

    class Ctx:
        def __init__(self):
            self.robots = robots
            self.pages = [Seite(u, h) for u, h in seiten.items()]
            self.home = self.pages[0]
            self.extra = {}
            self.base = "https://beispiel.de"

        def url(self, pfad):
            return self.base + pfad

        def soup(self, seite):
            from bs4 import BeautifulSoup
            return BeautifulSoup(seite.html, "html.parser")

    return seo._onpage(Ctx())


NOINDEX = ('<html lang="de"><head><meta name="robots" content="noindex">'
           '<title>Ein ausreichend langer Titel fuer die Pruefung</title>'
           '<meta name="description" content="'
           + "x" * 130 + '"><meta name="viewport" content="width=device-width">'
           '<link rel="canonical" href="https://beispiel.de/muster">'
           '</head><body><h1>Muster</h1>'
           + ("<p>Inhalt mit genug Text. </p>" * 40) + '</body></html>')


def test_befund_erscheint_wenn_beides_zusammentrifft():
    befunde = _lauf("User-agent: *\nDisallow: /muster",
                    {"https://beispiel.de/muster": NOINDEX})
    ids = {b.id for b in befunde}
    assert "seo.noindex.disallowed" in ids
    treffer = next(b for b in befunde if b.id == "seo.noindex.disallowed")
    assert treffer.werte["anzahl"] == 1
    assert "User-agent: *" in treffer.evidence[0]


def test_kein_befund_ohne_sperre():
    """noindex allein ist eine andere Sache – dafür gibt es seo.noindex."""
    befunde = _lauf("User-agent: *\nAllow: /",
                    {"https://beispiel.de/muster": NOINDEX})
    ids = {b.id for b in befunde}
    assert "seo.noindex.disallowed" not in ids
    assert "seo.noindex" in ids


def test_kein_befund_ohne_robots_txt():
    """Ohne robots.txt gibt es keine Sperre, die etwas aufheben könnte."""
    befunde = _lauf("", {"https://beispiel.de/muster": NOINDEX})
    assert "seo.noindex.disallowed" not in {b.id for b in befunde}


def test_die_eigene_robots_txt_ist_sauber():
    """Die Regression zum Anlass: websecureaudit.de sperrt nichts mehr,
    was zugleich noindex trägt."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import app

    robots = app._robots_txt()
    # Auch die beiden alten Pfade: Eine gesperrte Weiterleitung fuehrt
    # dazu, dass Google das Ziel nie erfaehrt.
    for pfad in (app.BEISPIEL_REPORT, *app.ALTE_PFADE):
        assert gesperrt_fuer(robots, pfad) is None, (
            f"{pfad} traegt noindex und darf nicht gesperrt sein")
