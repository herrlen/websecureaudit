"""Performance-Indikatoren (ohne Browser-Rendering) + optional PageSpeed Insights."""
from __future__ import annotations

import re

from ..context import Context
from ..models import Category, Finding, Severity

C = Category.PERFORMANCE


def _basics(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    home = ctx.home
    ttfb = home.elapsed_ms

    if ttfb > 1500:
        sev = Severity.HIGH
    elif ttfb > 800:
        sev = Severity.MEDIUM
    elif ttfb > 500:
        sev = Severity.LOW
    else:
        sev = Severity.OK
    out.append(Finding(
        id="perf.ttfb", category=C, severity=sev,
        title=f"Serverantwortzeit: {ttfb:.0f} ms",
            werte={"ms": f"{ttfb:.0f}", "variante": "ok" if sev is Severity.OK else "langsam"},
        summary="Die Antwortzeit des Servers geht direkt in LCP ein. "
                "Google empfiehlt unter 800 ms, gut sind unter 300 ms."
        if sev is not Severity.OK else "Serverantwortzeit im guten Bereich.",
        evidence=[f"{home.final_url}: {ttfb:.0f} ms, {home.bytes / 1024:.0f} KB HTML"],
        recommendation="Server-Caching (Objekt-/Page-Cache, Redis), PHP-OPcache, "
                       "besseres Hosting oder CDN mit Edge-Caching."
        if sev is not Severity.OK else "",
        effort_hours=(4.0, 24.0) if sev is not Severity.OK else (0, 0),
        tags=["devops"], claude_fixable=sev is not Severity.OK,
        fix_prompt="Analysiere die Ursachen der hohen Serverantwortzeit "
                   "(Datenbankabfragen, fehlendes Page-Caching, Plugin-Overhead) "
                   "und setze Caching-Maßnahmen um."))

    if "content-encoding" not in home.headers:
        out.append(Finding(
            id="perf.compression", category=C, severity=Severity.MEDIUM,
            title="Keine Kompression aktiv",
            summary="HTML wird unkomprimiert ausgeliefert – typischerweise "
                    "60–80 % vermeidbares Übertragungsvolumen.",
            evidence=[f"Content-Encoding-Header fehlt ({home.bytes / 1024:.0f} KB)"],
            recommendation="Brotli (bevorzugt) bzw. gzip für Text-Assets aktivieren.",
            effort_hours=(0.5, 2.0), tags=["devops"], claude_fixable=True,
            fix_prompt="Aktiviere Brotli-/gzip-Kompression für HTML, CSS, JS und "
                       "SVG in der Serverkonfiguration."))

    if home.bytes > 400_000:
        out.append(Finding(
            id="perf.html_size", category=C, severity=Severity.MEDIUM,
            title=f"HTML-Dokument sehr groß ({home.bytes / 1024:.0f} KB)",
            werte={"kb": f"{home.bytes / 1024:.0f}"},
            summary="Großes HTML verzögert den ersten Rendervorgang, besonders "
                    "auf mobilen Verbindungen.",
            recommendation="Inline-CSS/JS auslagern, Page-Builder-Ballast reduzieren, "
                           "Inhalte paginieren.",
            effort_hours=(4.0, 20.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Analysiere die Zusammensetzung des HTML-Dokuments und "
                       "reduziere die Größe (Inline-Assets auslagern, überflüssiges "
                       "Markup entfernen)."))

    # Caching statischer Assets
    soup = ctx.soup(home)
    assets = []
    for tag, attr in (("script", "src"), ("link", "href")):
        for el in soup.find_all(tag):
            val = el.get(attr)
            if val and re.search(r"\.(js|css)(\?|$)", val):
                assets.append(ctx.url(val) if val.startswith("/") else val)
    no_cache = []
    for url in assets[:8]:
        if not url.startswith("http"):
            continue
        page = ctx.client.head(url)
        cc = page.headers.get("cache-control", "")
        if not cc or "no-cache" in cc or "max-age=0" in cc:
            no_cache.append(f"{url} → Cache-Control: {cc or 'fehlt'}")
    if no_cache:
        out.append(Finding(
            id="perf.static_cache", category=C, severity=Severity.MEDIUM,
            title="Statische Assets ohne Browser-Caching",
            summary="Wiederkehrende Besucher laden CSS/JS bei jedem Aufruf neu.",
            evidence=no_cache,
            recommendation="`Cache-Control: public, max-age=31536000, immutable` "
                           "für versionierte Assets setzen.",
            effort_hours=(1.0, 4.0), tags=["devops"], claude_fixable=True,
            fix_prompt="Setze langlebige Cache-Control-Header für versionierte "
                       "statische Assets und stelle Cache-Busting sicher."))

    # Render-blockierende Ressourcen
    head = soup.find("head")
    if head:
        blocking_js = [s for s in head.find_all("script", src=True)
                       if not s.get("async") and not s.get("defer")
                       and s.get("type") != "module"]
        if len(blocking_js) > 2:
            out.append(Finding(
                id="perf.render_blocking", category=C, severity=Severity.MEDIUM,
                title=f"{len(blocking_js)} render-blockierende Skripte im <head>",
            werte={"anzahl": len(blocking_js)},
                summary="Blockierende Skripte verzögern das erste Rendering "
                        "und verschlechtern LCP direkt.",
                evidence=[s.get("src", "")[:120] for s in blocking_js[:8]],
                recommendation="`defer` bzw. `async` setzen oder Skripte ans "
                               "Seitenende verschieben; kritisches CSS inlinen.",
                effort_hours=(2.0, 8.0), tags=["frontend"], claude_fixable=True,
                fix_prompt="Mache die render-blockierenden Skripte im <head> "
                           "asynchron (defer/async) und prüfe die Auswirkungen "
                           "auf abhängige Inline-Skripte."))

    # Bilder
    imgs = soup.find_all("img")
    if imgs:
        no_dims = [i for i in imgs if not (i.get("width") and i.get("height"))]
        no_lazy = [i for i in imgs[3:] if i.get("loading") != "lazy"]
        # Moderne Formate können über src, srcset, <picture><source> oder
        # einen Bilddienst-Parameter (?format=webp) ausgeliefert werden.
        modern_blob = " ".join(
            str(i.get("src", "")) + " " + str(i.get("srcset", "")) for i in imgs)
        for source in soup.find_all("source"):
            modern_blob += " " + str(source.get("srcset", "")) + " " + \
                           str(source.get("type", ""))
        modern = len(re.findall(r"(\.|/|=|image/)(webp|avif)", modern_blob, re.I))
        if len(no_dims) / len(imgs) > 0.3:
            out.append(Finding(
                id="perf.img.dimensions", category=C, severity=Severity.MEDIUM,
                title=f"{len(no_dims)} Bilder ohne width/height",
            werte={"anzahl": len(no_dims)},
                summary="Fehlende Maßangaben verursachen Layout-Sprünge (CLS) – "
                        "einer der drei Core Web Vitals.",
                recommendation="width/height (oder aspect-ratio) an allen "
                               "<img>-Elementen setzen.",
                effort_hours=(2.0, 8.0), tags=["frontend"], claude_fixable=True,
                fix_prompt="Ergänze width/height bzw. aspect-ratio für alle Bilder "
                           "im Template, um CLS zu vermeiden."))
        if len(no_lazy) > 5:
            out.append(Finding(
                id="perf.img.lazy", category=C, severity=Severity.LOW,
                title="Bilder ohne Lazy-Loading",
                summary="Bilder außerhalb des sichtbaren Bereichs werden sofort geladen.",
                evidence=[f"{len(no_lazy)} von {len(imgs)} Bildern ohne loading=\"lazy\""],
                recommendation="`loading=\"lazy\"` unterhalb des Folds; das "
                               "LCP-Bild ausdrücklich **nicht** lazy laden, "
                               "stattdessen `fetchpriority=\"high\"`.",
                effort_hours=(1.0, 4.0), tags=["frontend"], claude_fixable=True,
                fix_prompt="Aktiviere Lazy-Loading für Bilder unterhalb des Folds "
                           "und setze fetchpriority=\"high\" für das LCP-Bild."))
        if imgs and modern == 0:
            out.append(Finding(
                id="perf.img.format", category=C, severity=Severity.MEDIUM,
                title="Keine modernen Bildformate (WebP/AVIF)",
                summary="JPEG/PNG statt WebP/AVIF bedeutet typischerweise "
                        "25–50 % unnötiges Datenvolumen.",
                recommendation="Bilder als WebP/AVIF mit <picture>-Fallback "
                               "ausliefern; im Shop automatisiert über den "
                               "Bilddienst der Plattform.",
                effort_hours=(3.0, 12.0), tags=["frontend"], claude_fixable=True,
                fix_prompt="Stelle die Bildauslieferung auf WebP/AVIF mit "
                           "responsiven srcset-Varianten um."))
    return out


def _third_party(ctx: Context) -> list[Finding]:
    from ..fingerprint import third_party_domains
    domains = third_party_domains(ctx.pages)
    if len(domains) > 12:
        return [Finding(
            id="perf.third_party", category=C, severity=Severity.MEDIUM,
            title=f"{len(domains)} Drittanbieter-Domains eingebunden",
            werte={"anzahl": len(domains)},
            summary="Jede zusätzliche Domain kostet DNS-Lookup, Verbindungsaufbau "
                    "und Ausführungszeit – und ist zugleich ein Sicherheits- und "
                    "Datenschutzrisiko.",
            evidence=[f"{d} ({n}×)" for d, n in list(domains.items())[:15]],
            recommendation="Skripte inventarisieren, nicht mehr benötigte entfernen, "
                           "Rest über Consent-Management verzögert laden.",
            effort_hours=(4.0, 16.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Erstelle ein Inventar aller Drittanbieter-Skripte mit Zweck, "
                       "Verantwortlichem und Ladezeitpunkt und schlage vor, welche "
                       "entfernt oder verzögert geladen werden können.")]
    return []


# Schwellen der Core Web Vitals, wie Google sie ansetzt.
# (Metrik, guter Wert, gerade noch, Einheit, Teiler fuer die Anzeige)
VITALS = {
    "LARGEST_CONTENTFUL_PAINT_MS": ("LCP – größter Inhalt sichtbar", 2500, 4000,
                                    "s", 1000),
    "INTERACTION_TO_NEXT_PAINT": ("INP – Reaktion auf Eingaben", 200, 500,
                                  "ms", 1),
    "CUMULATIVE_LAYOUT_SHIFT_SCORE": ("CLS – Layoutsprünge", 10, 25, "", 100),
    "EXPERIMENTAL_TIME_TO_FIRST_BYTE": ("TTFB – erste Antwort des Servers",
                                        800, 1800, "s", 1000),
}


def _zahl(wert: float, nachkomma: int) -> str:
    """Deutsche Schreibweise: Komma als Dezimaltrenner.

    Betrifft nur die Werte, die wir selbst aus dem Perzentil rechnen. Was
    Google fertig liefert, kommt ueber locale=de bereits richtig an.
    """
    return f"{wert:.{nachkomma}f}".replace(".", ",")


def _psi_abrufen(ctx: Context) -> tuple[dict | None, str]:
    """Ergebnis, sonst der Grund im Klartext.

    Der Grund steht im Bericht. Ein abgelehnter Schluessel sah bisher aus wie
    ein Netzwerkproblem, und die haeufigste Ursache – eine IP-Beschraenkung,
    die den ausgehenden Weg des Servers nicht kennt – blieb unsichtbar.
    """
    key = ctx.config.psi_api_key
    if not key:
        return None, ""
    # Nur mobil: Google bewertet seit dem Mobile-First-Index nach der
    # mobilen Fassung, und ein zweiter Abruf verdoppelt die Wartezeit.
    # locale=de: Google liefert Anzeigewerte und Beschreibungen sonst auf
    # Englisch – "4.8 s" mit Dezimalpunkt mitten in einem deutschen Bericht.
    url = ("https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
           f"?url={ctx.base}&strategy=mobile&category=performance"
           f"&locale=de&key={key}")
    seite = ctx.client.get(url)
    if seite.ok:
        try:
            import json as _json
            daten = _json.loads(seite.html)
        except Exception:  # noqa: BLE001
            return None, "Die Antwort war kein verwertbares JSON."
        return (daten, "") if daten else (None, "Die Antwort war leer.")

    # Googles Fehlertext nennt bei 403 die aufrufende Adresse – genau das,
    # was in die Beschraenkung eingetragen werden muss. Der Schluessel selbst
    # darf dabei nicht in den Bericht geraten; er steht in der angefragten
    # URL, nicht in der Antwort, deshalb wird nur die Antwort ausgewertet.
    meldung = ""
    try:
        import json as _json
        meldung = ((_json.loads(seite.html) or {}).get("error") or {}).get(
            "message", "")
    except Exception:  # noqa: BLE001
        meldung = ""
    if key and meldung:
        meldung = meldung.replace(key, "<Schlüssel>")
    if seite.status == 403:
        grund = ("Google hat den Schlüssel abgelehnt (HTTP 403). Meist ist die "
                 "IP-Beschränkung des Schlüssels enger als der Weg, den der "
                 "Server tatsächlich nimmt – oft IPv6 statt IPv4.")
    elif seite.status == 429:
        grund = "Das Kontingent des Schlüssels ist erschöpft (HTTP 429)."
    elif seite.status == 400:
        grund = ("Google konnte die Adresse nicht prüfen (HTTP 400) – sie muss "
                 "öffentlich erreichbar sein.")
    elif seite.error:
        grund = f"Die Abfrage schlug fehl: {seite.error}"
    else:
        grund = f"Die Abfrage antwortete mit HTTP {seite.status}."
    if meldung:
        grund += f" Googles Meldung: {meldung}"
    return None, grund


def _lab(data: dict) -> list[Finding]:
    """Der Laborwert: eine Messung unter genormten Bedingungen."""
    try:
        lh = data["lighthouseResult"]
        audits = lh["audits"]
        score = lh["categories"]["performance"]["score"] * 100
    except (KeyError, TypeError):
        return []

    def zeige(name: str) -> str:
        return (audits.get(name) or {}).get("displayValue", "–")

    lcp, cls, tbt = (zeige("largest-contentful-paint"),
                     zeige("cumulative-layout-shift"),
                     zeige("total-blocking-time"))
    sev = (Severity.OK if score >= 90 else Severity.LOW if score >= 75
           else Severity.MEDIUM if score >= 50 else Severity.HIGH)
    return [Finding(
        id="perf.lighthouse", category=C, severity=sev,
        title=f"Lighthouse-Performance (mobil): {score:.0f}/100",
            werte={"punkte": f"{score:.0f}", "lcp": lcp, "cls": cls, "tbt": tbt,
                    "variante": "ok" if sev is Severity.OK else "schlecht"},
        summary=f"Labormessung unter genormten Bedingungen – gedrosseltes "
                f"Mobilfunknetz, Mittelklassegerät. LCP {lcp}, CLS {cls}, "
                f"Total Blocking Time {tbt}.",
        evidence=[f"LCP: {lcp}", f"CLS: {cls}", f"Total Blocking Time: {tbt}",
                  f"Speed Index: {zeige('speed-index')}"],
        recommendation="" if sev is Severity.OK else
                       "Die aufgeführten Einzelmaßnahmen abarbeiten – sie sind "
                       "nach eingespartem Ladezeitanteil sortiert.",
        effort_hours=(8.0, 40.0) if sev in (Severity.HIGH, Severity.MEDIUM) else (0, 0),
        tags=["frontend"], claude_fixable=sev is not Severity.OK,
        fix_prompt="Werte den Lighthouse-Report aus und setze die Top-5-"
                   "Optimierungen um (Bildformate, Bundle-Splitting, "
                   "kritisches CSS, Preload des LCP-Elements).")]


def _feld(data: dict) -> list[Finding]:
    """Die Felddaten: was echte Besucher in den letzten 28 Tagen erlebt haben.

    Der wichtigere der beiden Werte. Lighthouse misst einmal im Labor,
    CrUX misst die tatsächlichen Nutzer – und danach richtet sich das
    Ranking. Fehlen die Daten, hatte die Seite zu wenig Verkehr; das ist
    keine Note, sondern eine Auskunft über die Datenlage.
    """
    feld = data.get("loadingExperience") or {}
    herkunft = "dieser Seite"
    if not feld.get("metrics"):
        feld = data.get("originLoadingExperience") or {}
        herkunft = "der gesamten Domain"
    metriken = feld.get("metrics") or {}

    if not metriken:
        return [Finding(
            id="perf.crux.keine_daten", category=C, severity=Severity.INFO,
            title="Keine Felddaten echter Nutzer verfügbar",
            summary="Google veröffentlicht Core Web Vitals aus echtem "
                    "Nutzerverkehr erst ab einer Mindestzahl von Aufrufen. "
                    "Für diese Domain reicht der Verkehr nicht – es bleibt "
                    "der Laborwert von Lighthouse.",
            effort_hours=(0, 0), tags=["frontend"], automated=False)]

    zeilen: list[str] = []
    schlechteste = Severity.OK
    for schluessel, (label, gut, mittel, einheit, teiler) in VITALS.items():
        eintrag = metriken.get(schluessel)
        if not eintrag or "percentile" not in eintrag:
            continue
        roh = eintrag["percentile"]
        wert = roh / teiler
        anzeige = (_zahl(wert, 2) if einheit == "" else
                   f"{_zahl(wert, 2)} {einheit}" if einheit == "s" else
                   f"{_zahl(wert, 0)} {einheit}")
        if roh <= gut:
            note, sev = "gut", Severity.OK
        elif roh <= mittel:
            note, sev = "verbesserungswürdig", Severity.MEDIUM
        else:
            note, sev = "schlecht", Severity.HIGH
        # TTFB ist kein Core Web Vital, sondern eine Diagnose dazu.
        if schluessel == "EXPERIMENTAL_TIME_TO_FIRST_BYTE" and sev is Severity.HIGH:
            sev = Severity.MEDIUM
        if sev.weight > schlechteste.weight:
            schlechteste = sev
        zeilen.append(f"{label}: {anzeige} – {note} "
                      f"(75. Perzentil, also drei von vier Aufrufen)")

    if not zeilen:
        return []

    gesamt = (feld.get("overall_category") or "").upper()
    urteil = {"FAST": "besteht", "AVERAGE": "besteht nicht",
              "SLOW": "besteht nicht"}.get(gesamt, "unklar")
    return [Finding(
        id="perf.crux", category=C, severity=schlechteste,
        title=f"Core Web Vitals aus echtem Nutzerverkehr: {urteil}",
            werte={"urteil": urteil, "herkunft": herkunft,
                    "variante": "ok" if schlechteste is Severity.OK else "schlecht"},
        summary=f"Gemessen an echten Besuchern {herkunft} über die letzten "
                f"28 Tage. Das ist der Wert, nach dem Google rankt – der "
                f"Laborwert von Lighthouse ist nur die Simulation dazu.",
        evidence=zeilen,
        recommendation="" if schlechteste is Severity.OK else
                       "Zuerst die Metrik angehen, die als schlecht bewertet "
                       "ist; die Einzelmaßnahmen aus Lighthouse zeigen, wo "
                       "die Zeit verloren geht.",
        effort_hours=(0, 0) if schlechteste is Severity.OK else (8.0, 40.0),
        tags=["frontend"], status="evidenced",
        references=["https://web.dev/articles/vitals"])]


def _massnahmen(data: dict) -> list[Finding]:
    """Die Einzelmaßnahmen aus Lighthouse, nach Zeitgewinn sortiert."""
    try:
        audits = data["lighthouseResult"]["audits"]
    except (KeyError, TypeError):
        return []

    chancen = []
    for kennung, audit in audits.items():
        details = audit.get("details") or {}
        if details.get("type") != "opportunity":
            continue
        gewinn = details.get("overallSavingsMs") or 0
        if gewinn < 150:      # unter einer Sechstelsekunde lohnt der Aufwand nicht
            continue
        chancen.append((gewinn, kennung, audit))

    if not chancen:
        return []
    chancen.sort(reverse=True, key=lambda c: c[0])

    zeilen = []
    for gewinn, kennung, audit in chancen[:8]:
        bytes_ = (audit.get("details") or {}).get("overallSavingsBytes") or 0
        zusatz = f", {bytes_ / 1024:.0f} KB" if bytes_ else ""
        zeilen.append(f"{audit.get('title', kennung)}: "
                      f"rund {gewinn / 1000:.1f} s{zusatz}")

    gesamt = sum(c[0] for c in chancen) / 1000
    sev = (Severity.HIGH if gesamt >= 4 else Severity.MEDIUM if gesamt >= 1.5
           else Severity.LOW)
    return [Finding(
        id="perf.massnahmen", category=C, severity=sev,
        title=f"{len(chancen)} Einzelmaßnahmen mit rund {gesamt:.1f} s Zeitgewinn",
            werte={"anzahl": len(chancen), "sekunden": f"{gesamt:.1f}"},
        summary="Lighthouse beziffert, was jede Maßnahme einspart. Die Summe "
                "ist eine Obergrenze – die Posten überschneiden sich teilweise.",
        evidence=zeilen,
        recommendation="Von oben nach unten abarbeiten. Die ersten zwei bis "
                       "drei Posten machen erfahrungsgemäß den Großteil aus.",
        effort_hours=(4.0, 32.0), tags=["frontend"], claude_fixable=True,
        fix_prompt="Setze die aufgeführten Lighthouse-Maßnahmen um, beginnend "
                   "mit der mit dem größten Zeitgewinn.")]


# --------------------------------------------------------------------------
# Strukturierte Daten fuer den Bericht
# --------------------------------------------------------------------------
# Die Befunde oben sind Fliesstext. Fuer Diagramme und Tabellen braucht der
# Bericht die Zahlen selbst – deshalb wird die Antwort zusaetzlich in eine
# schmale, stabile Form gebracht und ueber ctx.extra["psi"] weitergereicht.
# Bewusst keine Rohantwort: Die ist je nach Seite 300 KB bis 2 MB gross und
# stuende sonst in jeder abgelegten Ergebnisdatei.

# Laborwerte, die wir zeigen. Reihenfolge ist Anzeigereihenfolge.
LABOR = [
    ("largest-contentful-paint", "LCP", "Größter Inhalt sichtbar",
     "Wann der größte sichtbare Inhaltsblock fertig gezeichnet ist – meist "
     "das Titelbild oder die Überschrift. Der Wert, den ein Besucher als "
     "„die Seite ist da“ empfindet. Google nennt bis 2,5 s gut."),
    ("first-contentful-paint", "FCP", "Erster Inhalt sichtbar",
     "Wann überhaupt zum ersten Mal etwas erscheint. Bis 1,8 s gut. Ein "
     "guter FCP bei schlechtem LCP heißt: Es geht schnell los, dauert aber "
     "lange bis zum Wesentlichen."),
    ("speed-index", "SI", "Aufbaugeschwindigkeit",
     "Wie schnell sich der sichtbare Bereich füllt, gemittelt über den "
     "ganzen Aufbau. Bestraft Seiten, die ruckweise erscheinen."),
    ("total-blocking-time", "TBT", "Blockierte Zeit",
     "Wie lange der Hauptthread so beschäftigt war, dass er auf Klicks "
     "nicht reagiert hätte. Fast immer JavaScript. Bis 200 ms gut."),
    ("cumulative-layout-shift", "CLS", "Layoutsprünge",
     "Wie stark Inhalte während des Ladens verrutschen – der Grund, warum "
     "man auf den falschen Knopf tippt. Bis 0,1 gut."),
]

# Note aus dem Lighthouse-Teilwert (0..1). Dieselben Schwellen, die Google
# in der eigenen Oberflaeche als gruen/orange/rot zeigt.
def _stufe_aus_score(score: float | None) -> tuple[str, str]:
    if score is None:
        return "unbekannt", "nicht bewertet"
    if score >= 0.9:
        return "gut", "gut"
    if score >= 0.5:
        return "mittel", "verbesserungswürdig"
    return "schlecht", "schlecht"


def _labor_daten(data: dict) -> list[dict]:
    try:
        audits = data["lighthouseResult"]["audits"]
    except (KeyError, TypeError):
        return []
    raus = []
    for kennung, kuerzel, label, erklaerung in LABOR:
        audit = audits.get(kennung) or {}
        if not audit:
            continue
        stufe, note = _stufe_aus_score(audit.get("score"))
        raus.append({
            "kennung": kennung,
            "kuerzel": kuerzel,
            "label": label,
            "erklaerung": erklaerung,
            "anzeige": audit.get("displayValue", "–"),
            "wert": audit.get("numericValue"),
            "einheit": audit.get("numericUnit", ""),
            "stufe": stufe,
            "note": note,
        })
    return raus


def _feld_daten(data: dict) -> dict:
    """Die Verteilung echter Nutzer je Metrik – die Grundlage der Torte.

    CrUX liefert zu jeder Metrik drei Klassen mit ihrem Anteil. Genau das
    ist die Information, die eine einzelne Zahl unterschlaegt: Ein LCP von
    2,4 s im 75. Perzentil kann heissen, dass drei Viertel schnell laden –
    oder dass die Haelfte sehr schnell und ein Viertel sehr langsam ist.
    """
    feld = data.get("loadingExperience") or {}
    herkunft = "dieser Seite"
    if not (feld.get("metrics") or {}):
        feld = data.get("originLoadingExperience") or {}
        herkunft = "der gesamten Domain"
    metriken = feld.get("metrics") or {}
    if not metriken:
        return {"vorhanden": False, "herkunft": "", "metriken": [],
                "urteil": "", "gesamt": ""}

    KLASSEN = [("gut", "gut"), ("mittel", "verbesserungswürdig"),
               ("schlecht", "schlecht")]
    raus = []
    for schluessel, (label, gut, mittel, einheit, teiler) in VITALS.items():
        eintrag = metriken.get(schluessel)
        if not eintrag or "percentile" not in eintrag:
            continue
        roh = eintrag["percentile"]
        wert = roh / teiler
        anzeige = (_zahl(wert, 2) if einheit == "" else
                   f"{_zahl(wert, 2)} {einheit}" if einheit == "s" else
                   f"{_zahl(wert, 0)} {einheit}")
        if roh <= gut:
            stufe, note = "gut", "gut"
        elif roh <= mittel:
            stufe, note = "mittel", "verbesserungswürdig"
        else:
            stufe, note = "schlecht", "schlecht"

        # Anteile in Prozent. Google liefert Bruchteile; sie summieren sich
        # nicht immer exakt auf 1, deshalb wird der groesste Posten am Ende
        # auf 100 aufgefuellt statt drei Werte einzeln zu runden.
        verteilung = []
        roh_anteile = eintrag.get("distributions") or []
        for (stufen_key, stufen_label), anteil in zip(KLASSEN, roh_anteile):
            verteilung.append({
                "stufe": stufen_key,
                "label": stufen_label,
                "anteil": round((anteil.get("proportion") or 0) * 100),
            })
        if verteilung:
            differenz = 100 - sum(v["anteil"] for v in verteilung)
            groesster = max(verteilung, key=lambda v: v["anteil"])
            groesster["anteil"] += differenz

        raus.append({
            "schluessel": schluessel,
            "label": label,
            "kuerzel": label.split(" – ")[0],
            "anzeige": anzeige,
            "perzentil": roh,
            "stufe": stufe,
            "note": note,
            "schwelle_gut": gut,
            "verteilung": verteilung,
            "ist_vital": schluessel != "EXPERIMENTAL_TIME_TO_FIRST_BYTE",
        })

    gesamt = (feld.get("overall_category") or "").upper()
    urteil = {"FAST": "besteht", "AVERAGE": "besteht nicht",
              "SLOW": "besteht nicht"}.get(gesamt, "unklar")
    return {"vorhanden": True, "herkunft": herkunft, "metriken": raus,
            "urteil": urteil, "gesamt": gesamt}


def _massnahmen_daten(data: dict) -> dict:
    try:
        audits = data["lighthouseResult"]["audits"]
    except (KeyError, TypeError):
        return {"posten": [], "summe_s": 0.0}
    chancen = []
    for kennung, audit in audits.items():
        details = audit.get("details") or {}
        if details.get("type") != "opportunity":
            continue
        gewinn = details.get("overallSavingsMs") or 0
        if gewinn < 150:
            continue
        chancen.append({
            "kennung": kennung,
            "titel": audit.get("title", kennung),
            "beschreibung": _ohne_markdown(audit.get("description", "")),
            "sekunden": round(gewinn / 1000, 1),
            "kb": round((details.get("overallSavingsBytes") or 0) / 1024),
        })
    chancen.sort(reverse=True, key=lambda c: c["sekunden"])
    return {"posten": chancen,
            "summe_s": round(sum(c["sekunden"] for c in chancen), 1)}


_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")


def _ohne_markdown(text: str) -> str:
    """Googles Beschreibungen enthalten Markdown-Links auf web.dev.

    Im Bericht stoert die Klammerform. Der Linktext bleibt, die Adresse
    faellt weg – sie steht ohnehin bei jedem Posten in der Quelle.
    """
    return _LINK.sub(r"\1", text or "").strip()


def psi_daten(data: dict | None, grund: str, schluessel_da: bool) -> dict:
    """Alles, was der Bericht ueber PageSpeed Insights zeigen kann."""
    if data is None:
        return {"abgerufen": False,
                "schluessel_da": schluessel_da,
                "grund": grund,
                "strategie": "mobile"}
    try:
        lh = data["lighthouseResult"]
        punkte = round((lh["categories"]["performance"]["score"] or 0) * 100)
    except (KeyError, TypeError):
        return {"abgerufen": False, "schluessel_da": schluessel_da,
                "grund": "Die Antwort enthielt kein Lighthouse-Ergebnis.",
                "strategie": "mobile"}
    stufe, note = _stufe_aus_score(punkte / 100)
    return {
        "abgerufen": True,
        "schluessel_da": True,
        "grund": "",
        "strategie": "mobile",
        "geprueft_url": data.get("id", ""),
        "lighthouse_version": lh.get("lighthouseVersion", ""),
        "punkte": punkte,
        "stufe": stufe,
        "note": note,
        "labor": _labor_daten(data),
        "feld": _feld_daten(data),
        "massnahmen": _massnahmen_daten(data),
    }


def _psi(ctx: Context) -> list[Finding]:
    # Der Bericht zeigt die Zahlen selbst, nicht nur die Befundtexte. Die
    # Ablage passiert in jedem Fall – auch beim Fehlschlag, damit der
    # Bericht den Grund nennen kann, statt den Abschnitt wegzulassen.
    if not ctx.config.psi_api_key:
        ctx.extra["psi"] = psi_daten(None, "", schluessel_da=False)
        # Kein Schluessel heisst: Es gibt keine Lighthouse- und keine
        # Felddaten. Das gehoert in den Bericht, sonst sieht es aus, als
        # waere gemessen und nichts gefunden worden.
        return [Finding(
            id="perf.psi.kein_schluessel", category=C, severity=Severity.INFO,
            title="Lighthouse und Core Web Vitals nicht abgerufen",
            summary="Für die Messung mit Google Lighthouse und die Felddaten "
                    "echter Nutzer wird ein PageSpeed-Insights-Schlüssel "
                    "benötigt. Ohne ihn beruhen die Performance-Angaben nur "
                    "auf dem, was sich am Server und am Markup ablesen lässt.",
            effort_hours=(0, 0), tags=["devops"], automated=False,
            manual_check="PSI_API_KEY in der Umgebung hinterlegen "
                         "(Google Cloud Console, PageSpeed Insights API).")]

    data, grund = _psi_abrufen(ctx)
    ctx.extra["psi"] = psi_daten(data, grund, schluessel_da=True)
    if not data:
        return [Finding(
            id="perf.psi.fehler", category=C, severity=Severity.INFO,
            title="PageSpeed Insights nicht erreichbar",
            werte={"grund": grund},
            summary="Die Abfrage bei Google lieferte kein verwertbares "
                    f"Ergebnis. {grund} Die übrigen Performance-Befunde sind "
                    "davon unberührt.",
            effort_hours=(0, 0), tags=["devops"], automated=False,
            manual_check="Schlüssel in der Google Cloud Console prüfen: "
                         "API-Beschränkung auf die PageSpeed Insights API und "
                         "IP-Beschränkung auf die ausgehende Adresse des "
                         "Servers, IPv4 und IPv6.")]

    return _feld(data) + _lab(data) + _massnahmen(data)


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for fn in (_basics, _third_party, _psi):
        try:
            out.extend(fn(ctx))
        except Exception as exc:  # pragma: no cover
            out.append(Finding(id=f"perf.error.{fn.__name__}", category=C,
                               severity=Severity.INFO,
                               title=f"Prüfung {fn.__name__} fehlgeschlagen",
                               summary=str(exc), effort_hours=(0, 0)))
    return out
