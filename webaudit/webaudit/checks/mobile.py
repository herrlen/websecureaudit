"""Mobile Nutzbarkeit – was sich ohne Browser-Rendering feststellen lässt.

Ehrlichkeit über die Grenze: Tap-Ziele und tatsächliche Schriftgrößen
ergeben sich erst aus dem gerenderten Layout. Ohne Browser lassen sie sich
nicht messen, und ein „48 px sind es nicht" wäre hier geraten. Was das
Markup dagegen sicher hergibt, ist eine ganze Reihe handfester Fehler:
unterdrückter Zoom, feste Pixelbreiten, falsche Tastaturen auf
Eingabefeldern, zu kleine Grundschrift.

Der gemessene Teil – Layoutverschiebung, Ladezeit auf Mobilfunk – kommt aus
Lighthouse und den CrUX-Felddaten in `performance.py`. Die beiden Module
ergänzen sich: hier das Markup, dort die Messung.

Bewusst nicht hier: der fehlende Viewport-Tag und Bilder ohne Maßangabe.
Beides steht bereits als `seo.viewport.missing` und `perf.img.dimensions`
im Bericht. Denselben Mangel zweimal aufzuführen, verdoppelt die Befundzahl
und nicht die Erkenntnis.
"""
from __future__ import annotations

import re

from ..context import Context
from ..sprachhilfen import plural
from ..seitentyp import SHOP_B2C, seitentyp
from ..models import Category, Finding, Severity

C = Category.MOBILE

# Breiter als das schmalste verbreitete Geraet (iPhone SE, 320 CSS-Pixel).
# Alles darueber in einer festen Breite erzeugt waagerechtes Scrollen.
SCHMALSTES_GERAET = 320

# Feld heisst so -> diese Eingabeart gehoert dazu. Der falsche Typ bedeutet
# auf dem Telefon die falsche Tastatur: Wer eine Telefonnummer auf der
# Buchstabentastatur eintippen soll, tippt sie falsch oder gar nicht.
TASTATUREN = [
    (re.compile(r"e[-_]?mail|^mail$", re.I), "email", "E-Mail-Tastatur mit @"),
    (re.compile(r"tel|phone|fon|mobil|handy", re.I), "tel", "Nummernblock"),
    (re.compile(r"plz|zip|postal", re.I), "text",
     "Nummernblock über inputmode=numeric"),
    (re.compile(r"url|website|webseite", re.I), "url", "URL-Tastatur mit /"),
]


def _viewport(ctx: Context) -> list[Finding]:
    soup = ctx.soup(ctx.home)
    tag = soup.find("meta", attrs={"name": re.compile(r"^viewport$", re.I)})
    if tag is None:
        # Der fehlende Viewport steht bereits als `seo.viewport.missing` im
        # Bericht. Ihn hier ein zweites Mal zu melden, verdoppelte nur die
        # Befundzahl – dieselbe Zeile Arbeit, zwei Haken zum Abarbeiten.
        return []

    inhalt = (tag.get("content") or "").lower()
    out: list[Finding] = []

    if "width=device-width" not in inhalt.replace(" ", ""):
        out.append(Finding(
            id="mobile.viewport.breite", category=C, severity=Severity.MEDIUM,
            title="Viewport ohne width=device-width",
            summary="Eine feste Viewport-Breite passt sich der Gerätebreite "
                    "nicht an; auf schmalen Geräten entsteht waagerechtes "
                    "Scrollen.",
            evidence=[f"content=\"{inhalt}\""],
            recommendation="width=device-width setzen.",
            effort_hours=(0.25, 1.0), tags=["frontend"], claude_fixable=True))

    # Zoom unterdrueckt? Das ist zugleich ein Verstoss gegen WCAG 1.4.4 und
    # damit ein BFSG-Thema - deshalb steht der Rahmen mit im Befund.
    kein_zoom = "user-scalable=no" in inhalt.replace(" ", "")
    max_scale = re.search(r"maximum-scale\s*=\s*([\d.]+)", inhalt)
    zu_klein = max_scale is not None and float(max_scale.group(1)) < 2
    if kein_zoom or zu_klein:
        grund = ("user-scalable=no" if kein_zoom
                 else f"maximum-scale={max_scale.group(1)}")
        out.append(Finding(
            id="mobile.viewport.zoom", category=C, severity=Severity.HIGH,
            title=f"Zoom ist unterdrückt ({grund})",
            werte={"grund": grund,
                   "variante": "shop" if seitentyp(ctx) == SHOP_B2C else "allgemein"},
            summary="Wer schlecht sieht, kann die Seite nicht vergrößern. "
                    "WCAG 2.1 fordert unter 1.4.4 mindestens 200 %"
                    + (" – seit dem BFSG ist das für B2C-Shops eine "
                       "Rechtspflicht, nicht nur eine Empfehlung"
                       if seitentyp(ctx) == SHOP_B2C else "")
                    + ". iOS ignoriert die Sperre inzwischen, Android nicht.",
            evidence=[f"content=\"{inhalt}\""],
            recommendation="user-scalable und maximum-scale ersatzlos "
                           "streichen. Wenn das Layout beim Zoomen bricht, "
                           "ist das Layout das Problem, nicht der Zoom.",
            effort_hours=(0.25, 4.0), tags=["frontend"],
            frameworks=["BFSG", "WCAG-1.4.4"], claude_fixable=True,
            fix_prompt="Entferne user-scalable=no und maximum-scale aus dem "
                       "Viewport-Tag."))
    return out


# `max-width` ist ausdruecklich die empfohlene Loesung und darf hier nicht
# mittreffen – am 2026-08-20 an der eigenen Seite aufgefallen, die sechsmal
# ein voellig korrektes `max-width:1180px` gemeldet bekam. Die Lookbehinds
# sorgen dafuer, dass nur ein alleinstehendes `width` und `min-width` zaehlen.
BREITE = re.compile(r"(?<![-\w])(?:min-)?width\s*:\s*(\d{3,5})px", re.I)


def css_regeln(css: str) -> list[tuple[list[str], str, str]]:
    """Zerlegt CSS in (Media-Bedingungen, Selektor, Deklarationen).

    Bewusst klein: Es reicht, Blöcke zu verschachteln und @media-Bedingungen
    mitzuführen. Kommentare fallen vorher weg.
    """
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    regeln: list[tuple[list[str], str, str]] = []
    stapel: list[str] = []          # offene Block-Köpfe
    kopf_start = 0
    i = 0
    while i < len(css):
        z = css[i]
        if z == "{":
            stapel.append(css[kopf_start:i].strip())
            kopf_start = i + 1
        elif z == "}":
            if stapel:
                kopf = stapel.pop()
                inhalt = css[kopf_start:i]
                if not kopf.startswith("@") and "{" not in inhalt:
                    medien = [k for k in stapel if k.lower().startswith("@media")]
                    regeln.append((medien, kopf, inhalt))
            kopf_start = i + 1
        i += 1
    return regeln


def _gilt_bei(medien: list[str], breite: int) -> bool:
    """Gilt eine Regel bei dieser Viewport-Breite? min-width über der Breite
    heißt nein; max-width unter der Breite ebenfalls."""
    for m in medien:
        for wert in re.findall(r"min-width\s*:\s*(\d+)px", m, re.I):
            if int(wert) > breite:
                return False
        for wert in re.findall(r"max-width\s*:\s*(\d+)px", m, re.I):
            if int(wert) < breite:
                return False
    return True


def _ueberlaeuft(deklarationen: str) -> int | None:
    """Feste Breite über dem schmalsten Gerät, die nicht durch max-width
    gedeckelt ist."""
    breiten = [int(w) for w in BREITE.findall(deklarationen)]
    if not breiten or max(breiten) <= SCHMALSTES_GERAET:
        return None
    deckel = re.search(r"(?<![-\w])max-width\s*:\s*(\d+(?:\.\d+)?)(%|vw|px)",
                       deklarationen, re.I)
    if deckel:
        zahl, einheit = float(deckel.group(1)), deckel.group(2).lower()
        if einheit in ("%", "vw") and zahl <= 100:
            return None
        if einheit == "px" and zahl <= SCHMALSTES_GERAET:
            return None
    return max(breiten)


def _feste_breiten(ctx: Context) -> list[Finding]:
    """Feste Pixelbreiten, die breiter sind als das schmalste Gerät."""
    soup = ctx.soup(ctx.home)
    treffer: list[str] = []

    for el in soup.find_all(style=True):
        breite = _ueberlaeuft(el.get("style", ""))
        if breite:
            treffer.append(f"<{el.name} style=\"…width:{breite}px…\">")

    # Nur Regeln, die bei 320 px gelten. Bis 1.19 zählte jede Zahl hinter
    # „width:“ – auch Container-Breiten in @media (min-width: 992px) und
    # sogar die Media-Bedingung selbst (proximaham, 09.10.2026).
    for block in soup.find_all("style"):
        for medien, selektor, dekl in css_regeln(block.get_text()):
            if not _gilt_bei(medien, SCHMALSTES_GERAET):
                continue
            breite = _ueberlaeuft(dekl)
            if breite:
                treffer.append(f"<style>: {selektor[:80]} {{ width:{breite}px }}")

    # Das width-Attribut an Tabellen ist die alte Variante desselben Fehlers.
    # Bilder bleiben bewusst aussen vor: Dort ist `width` samt `height`
    # genau das, was `perf.img.dimensions` gegen Layoutspruenge verlangt.
    # Beides zu melden hiesse, dem Kunden zwei sich widersprechende
    # Anweisungen zu geben.
    for el in soup.find_all("table", width=True):
        wert = str(el.get("width", "")).strip().rstrip("px")
        if wert.isdigit() and int(wert) > SCHMALSTES_GERAET:
            treffer.append(f"<table width=\"{wert}\">")

    if not treffer:
        return []
    return [Finding(
        id="mobile.feste_breite", category=C, severity=Severity.MEDIUM,
        title=f"{plural(len(treffer), "Element mit fester Breite über", "Elemente mit fester Breite über")} {SCHMALSTES_GERAET} px",
        werte={"anzahl": len(treffer), "breite": SCHMALSTES_GERAET},
        summary="Feste Pixelbreiten passen sich schmalen Geräten nicht an. "
                "Die Folge ist waagerechtes Scrollen – der Besucher schiebt "
                "die Seite hin und her, um einen Satz zu Ende zu lesen.",
        evidence=treffer,
        recommendation="max-width statt width, Prozent- oder rem-Angaben, und "
                       "Tabellen in einen Container mit overflow-x:auto legen.",
        effort_hours=(2.0, 12.0), tags=["frontend"], claude_fixable=True,
        fix_prompt="Ersetze feste Pixelbreiten durch max-width mit "
                   "prozentualer oder rem-basierter Angabe, damit das Layout "
                   "auf 320 px Breite umbricht.",
        manual_check="Die Seite auf 320 px Breite ansehen und prüfen, ob "
                     "waagerecht gescrollt werden muss.")]


def _tastaturen(ctx: Context) -> list[Finding]:
    """Eingabefelder, die auf dem Telefon die falsche Tastatur öffnen."""
    soup = ctx.soup(ctx.home)
    falsch: list[str] = []
    for feld in soup.find_all("input"):
        typ = (feld.get("type") or "text").lower()
        if typ not in ("text", ""):
            continue
        kennung = " ".join(str(feld.get(a) or "") for a in
                           ("name", "id", "placeholder", "autocomplete"))
        for muster, erwartet, tastatur in TASTATUREN:
            if not muster.search(kennung):
                continue
            if erwartet == "text" and feld.get("inputmode"):
                break
            falsch.append(
                f"<input type=\"text\" name=\"{feld.get('name', '?')}\"> → "
                f"{tastatur}")
            break

    if not falsch:
        return []
    return [Finding(
        id="mobile.tastatur", category=C, severity=Severity.LOW,
        title=f"{plural(len(falsch), "Eingabefeld öffnet die falsche Tastatur", "Eingabefelder öffnen die falsche Tastatur")}",
        werte={"anzahl": len(falsch)},
        summary="Auf dem Telefon bestimmt der Feldtyp die Tastatur. Eine "
                "Telefonnummer auf der Buchstabentastatur einzutippen, kostet "
                "Zeit und erzeugt Fehleingaben – im Checkout kostet es "
                "Bestellungen.",
        evidence=falsch,
        recommendation="type=\"email\", type=\"tel\", type=\"url\" bzw. "
                       "inputmode=\"numeric\" setzen und autocomplete ergänzen.",
        effort_hours=(0.5, 3.0), tags=["frontend"], claude_fixable=True,
        fix_prompt="Setze für E-Mail-, Telefon-, PLZ- und URL-Felder den "
                   "passenden input type bzw. inputmode und ein sinnvolles "
                   "autocomplete-Attribut.")]


def _schriftgroesse(ctx: Context) -> list[Finding]:
    """Grundschriftgröße unter 16 px – auf dem Telefon zoomt iOS dann Formulare."""
    soup = ctx.soup(ctx.home)
    treffer = []
    muster = re.compile(
        r"(?:^|[{;,]|\s)(body|html|input|select|textarea|p)\s*(?:,[^{]*)?\{[^}]*?"
        r"font-size\s*:\s*(\d{1,2})px", re.I | re.S)
    for block in soup.find_all("style"):
        for m in muster.finditer(block.get_text()):
            if int(m.group(2)) < 16:
                treffer.append(f"{m.group(1)} {{ font-size: {m.group(2)}px }}")

    if not treffer:
        return []
    return [Finding(
        id="mobile.schriftgroesse", category=C, severity=Severity.LOW,
        title="Grundschrift unter 16 px",
        summary="Unter 16 px zoomt iOS beim Antippen eines Eingabefelds "
                "automatisch hinein und kehrt nicht zurück – der Besucher "
                "steht danach in einer verschobenen Seite. Fließtext unter "
                "16 px ist zudem auf kleinen Geräten schlecht lesbar.",
        evidence=sorted(set(treffer)),
        recommendation="Grundschrift auf 16 px (1 rem) setzen, kleinere Größen "
                       "nur für Nebenangaben.",
        effort_hours=(0.5, 4.0), tags=["frontend"], claude_fixable=True,
        fix_prompt="Setze die Grundschriftgröße auf 16px und hebe die "
                   "Schriftgröße von input, select und textarea auf "
                   "mindestens 16px an.")]


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for fn in (_viewport, _feste_breiten, _tastaturen, _schriftgroesse):
        try:
            out.extend(fn(ctx))
        except Exception as exc:  # pragma: no cover
            out.append(Finding(
                id=f"mobile.error.{fn.__name__}", category=C,
                severity=Severity.INFO,
                title=f"Prüfung {fn.__name__} fehlgeschlagen",
                summary=str(exc), effort_hours=(0, 0)))
    # Ein Freispruch waere falsch, solange der Viewport ganz fehlt – der
    # Befund dazu steht nur in einer anderen Kategorie.
    hat_viewport = ctx.soup(ctx.home).find(
        "meta", attrs={"name": re.compile(r"^viewport$", re.I)}) is not None
    if hat_viewport and not any(f.is_issue for f in out):
        out.append(Finding(
            id="mobile.ok", category=C, severity=Severity.OK,
            title="Keine mobilen Mängel im Markup gefunden",
            summary="Viewport, Breiten und Eingabefelder sind in Ordnung. "
                    "Tap-Ziele und das tatsächliche Layout lassen sich ohne "
                    "Browser nicht messen – dafür stehen die Lighthouse-Werte "
                    "und die Felddaten unter Performance.",
            effort_hours=(0, 0), tags=["frontend"]))
    return out
