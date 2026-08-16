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


def _psi(ctx: Context) -> list[Finding]:
    key = ctx.config.psi_api_key
    if not key:
        return []
    url = ("https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
           f"?url={ctx.base}&strategy=mobile&category=performance&key={key}")
    data = ctx.client.json(url)
    if not data:
        return []
    try:
        audits = data["lighthouseResult"]["audits"]
        score = data["lighthouseResult"]["categories"]["performance"]["score"] * 100
        lcp = audits["largest-contentful-paint"]["displayValue"]
        cls = audits["cumulative-layout-shift"]["displayValue"]
        tbt = audits["total-blocking-time"]["displayValue"]
    except Exception:
        return []
    sev = (Severity.OK if score >= 90 else Severity.LOW if score >= 75
           else Severity.MEDIUM if score >= 50 else Severity.HIGH)
    return [Finding(
        id="perf.lighthouse", category=C, severity=sev,
        title=f"Lighthouse-Performance (mobil): {score:.0f}/100",
        summary=f"LCP {lcp}, CLS {cls}, TBT {tbt}",
        evidence=[f"LCP: {lcp}", f"CLS: {cls}", f"Total Blocking Time: {tbt}"],
        recommendation="Die konkreten Lighthouse-Opportunities abarbeiten "
                       "(Bilder, JS-Bundles, kritisches CSS).",
        effort_hours=(8.0, 40.0) if sev in (Severity.HIGH, Severity.MEDIUM) else (0, 0),
        tags=["frontend"], claude_fixable=True,
        fix_prompt="Werte den Lighthouse-Report aus und setze die Top-5-"
                   "Optimierungen um (Bildformate, Bundle-Splitting, "
                   "kritisches CSS, Preload des LCP-Elements).")]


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
