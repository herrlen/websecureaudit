"""Punkt 3a: Klassische SEO-Prüfung (technisch + On-Page)."""
from __future__ import annotations

import re
import urllib.parse as urlparse

from ..context import Context
from ..sprachhilfen import plural
from ..models import Category, Finding, Severity

C = Category.SEO


def _agg(ctx: Context, fid: str, title: str, severity: Severity, summary: str,
         evidence: list[str], recommendation: str,
         effort: tuple[float, float] = (1.0, 4.0),
         fix_prompt: str = "", tags: list[str] | None = None,
         werte: dict | None = None) -> Finding:
    return Finding(id=fid, category=C, severity=severity, title=title,
                   werte=werte or {},
                   summary=summary, evidence=evidence,
                   recommendation=recommendation, effort_hours=effort,
                   tags=tags or ["seo"], claude_fixable=bool(fix_prompt),
                   fix_prompt=fix_prompt)


def _robots_gruppen(robots: str) -> dict[str, list[tuple[str, str]]]:
    """Zerlegt eine robots.txt in Gruppen je User-Agent.

    Rueckgabe: Agent (klein) -> Liste von (Regel, Pfad), Regel ist
    "allow" oder "disallow". Mehrere User-agent-Zeilen hintereinander
    teilen sich die folgenden Regeln – so steht es in RFC 9309.
    """
    gruppen: dict[str, list[tuple[str, str]]] = {}
    aktuelle: list[str] = []
    letzte_war_agent = False
    for zeile in robots.splitlines():
        zeile = zeile.split("#")[0].strip()
        if not zeile or ":" not in zeile:
            continue
        feld, _, wert = zeile.partition(":")
        feld, wert = feld.strip().lower(), wert.strip()
        if feld == "user-agent":
            if not letzte_war_agent:
                aktuelle = []
            aktuelle.append(wert.lower())
            gruppen.setdefault(wert.lower(), [])
            letzte_war_agent = True
        elif feld in ("allow", "disallow"):
            letzte_war_agent = False
            for agent in aktuelle:
                gruppen.setdefault(agent, []).append((feld, wert))
    return gruppen


def _regel_passt(muster: str, pfad: str) -> int:
    """Laenge der Uebereinstimmung, oder -1.

    Beherrscht `*` als Platzhalter und `$` als Zeilenende, wie es die
    Suchmaschinen tun. Ein leeres Muster passt nie – `Disallow:` ohne
    Wert bedeutet ausdruecklich „nichts gesperrt".
    """
    if not muster:
        return -1
    ende = muster.endswith("$")
    kern = muster[:-1] if ende else muster
    if "*" in kern:
        import re as _re
        teile = [_re.escape(t) for t in kern.split("*")]
        ausdruck = ".*".join(teile) + ("$" if ende else "")
        return len(kern) if _re.match(ausdruck, pfad) else -1
    if ende:
        return len(kern) if pfad == kern else -1
    return len(kern) if pfad.startswith(kern) else -1


# Wessen Sperre ein noindex unwirksam macht. Bewusst nur die Gruppen, denen
# eine Suchmaschine folgt: Wer allein GPTBot aussperrt, hat kein
# Indexierungsproblem – der Befund waere dort nur Laerm. Googlebot folgt
# seiner eigenen Gruppe, sofern es eine gibt, sonst `*`.
INDEXIERER = ("*", "googlebot")


def gesperrt_fuer(robots: str, pfad: str,
                  agenten: tuple[str, ...] = INDEXIERER) -> str | None:
    """Welcher User-Agent darf `pfad` nicht abrufen?

    Gibt den ersten Agenten zurueck, fuer den eine Disallow-Regel
    gewinnt. Bei gleich langer Uebereinstimmung schlaegt Allow das
    Disallow, und die laengere Regel schlaegt die kuerzere; beides steht
    in RFC 9309.
    """
    gruppen = _robots_gruppen(robots)
    # Eine eigene Gruppe verdraengt `*` vollstaendig – Googlebot liest die
    # Sternchen-Gruppe nicht mehr, sobald es eine googlebot-Gruppe gibt.
    eigene = [a for a in agenten if a != "*" and a in gruppen]
    zu_pruefen = eigene or [a for a in agenten if a in gruppen]
    for agent in zu_pruefen:
        beste_laenge, beste_regel = -1, None
        for regel, muster in gruppen.get(agent, []):
            laenge = _regel_passt(muster, pfad)
            if laenge > beste_laenge or (laenge == beste_laenge
                                         and regel == "allow"):
                if laenge >= 0:
                    beste_laenge, beste_regel = laenge, regel
        if beste_regel == "disallow":
            return agent
    return None


def _onpage(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    missing_title, bad_title_len, missing_desc, bad_desc_len = [], [], [], []
    missing_h1, multi_h1, missing_canonical, noindex = [], [], [], []
    missing_lang, missing_viewport, thin = [], [], []
    img_no_alt_total = img_total = 0
    titles: dict[str, list[str]] = {}
    descs: dict[str, list[str]] = {}

    for page in ctx.pages:
        soup = ctx.soup(page)
        url = page.final_url or page.url

        title = (soup.title.get_text(strip=True) if soup.title else "")
        if not title:
            missing_title.append(url)
        else:
            titles.setdefault(title, []).append(url)
            if len(title) < 25 or len(title) > 65:
                bad_title_len.append(f"{url}: {len(title)} Zeichen – „{title[:70]}“")

        desc_tag = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
        desc = (desc_tag.get("content") or "").strip() if desc_tag else ""
        if not desc:
            missing_desc.append(url)
        else:
            descs.setdefault(desc, []).append(url)
            if len(desc) < 70 or len(desc) > 165:
                bad_desc_len.append(f"{url}: {len(desc)} Zeichen")

        h1s = soup.find_all("h1")
        if not h1s:
            missing_h1.append(url)
        elif len(h1s) > 1:
            multi_h1.append(f"{url}: {len(h1s)}× H1")

        canonical = soup.find("link", rel=lambda v: v and "canonical" in str(v).lower())
        if not canonical or not (canonical.get("href") or "").strip():
            missing_canonical.append(url)

        robots_meta = soup.find("meta", attrs={"name": re.compile("^robots$", re.I)})
        if robots_meta and "noindex" in (robots_meta.get("content") or "").lower():
            noindex.append(url)
        elif "noindex" in (page.headers or {}).get("x-robots-tag", "").lower():
            # Derselbe Ausschluss, nur im Antwort-Header – bis 1.19 übersehen
            noindex.append(f"{url} (X-Robots-Tag-Header)")

        html_tag = soup.find("html")
        if not html_tag or not html_tag.get("lang"):
            missing_lang.append(url)

        if not soup.find("meta", attrs={"name": re.compile("^viewport$", re.I)}):
            missing_viewport.append(url)

        for img in soup.find_all("img"):
            img_total += 1
            if img.get("alt") is None:
                img_no_alt_total += 1

        body = soup.find("body")
        words = len(re.findall(r"\w{3,}", body.get_text(" ", strip=True))) if body else 0
        if words < 250:
            thin.append(f"{url}: ~{words} Wörter")

    n = len(ctx.pages)
    if missing_title:
        out.append(_agg(ctx, "seo.title.missing", "Seiten ohne Title-Tag",
                        Severity.HIGH,
                        "Der Title ist das wichtigste On-Page-Signal und die "
                        "Überschrift im Suchergebnis.",
                        missing_title,
                        "Für jede Seite einen einzigartigen, 50–60 Zeichen langen "
                        "Title mit Hauptkeyword und Marke vergeben.",
                        (2.0, 8.0),
                        "Erzeuge für die genannten URLs einzigartige Title-Tags "
                        "(50–60 Zeichen, Hauptkeyword vorn, Marke hinten) und "
                        "pflege sie im CMS/Template ein."))
    if bad_title_len:
        out.append(_agg(ctx, "seo.title.length", "Title-Länge außerhalb des Optimums",
                        Severity.LOW,
                        "Zu kurze Titles verschenken Relevanz, zu lange werden "
                        "in den SERPs abgeschnitten.",
                        bad_title_len,
                        "Auf 50–60 Zeichen optimieren.", (1.0, 4.0),
                        "Kürze bzw. erweitere die genannten Title-Tags auf 50–60 Zeichen."))
    dupe_descs = {d: u for d, u in descs.items() if len(u) > 1}
    if dupe_descs:
        out.append(_agg(ctx, "seo.description.duplicate",
                        "Doppelte Meta-Descriptions",
                        Severity.LOW,
                        "Mehrere Seiten tragen dieselbe Beschreibung. Im "
                        "Suchergebnis sehen sie gleich aus, und Google ersetzt "
                        "doppelte Descriptions oft durch einen eigenen Auszug.",
                        [f"„{d[:60]}…“ ({len(d)} Zeichen) auf {len(u)} Seiten: "
                         f"{', '.join(u)}" for d, u in dupe_descs.items()],
                        "Je Seite eine eigene Description schreiben, die den "
                        "Unterschied benennt.", (0.5, 2.0),
                        "Schreibe für die genannten Seiten unterschiedliche "
                        "Meta-Descriptions.",
                        werte={"anzahl": len(dupe_descs)}))
    dupe_titles = {t: u for t, u in titles.items() if len(u) > 1}
    if dupe_titles:
        out.append(_agg(ctx, "seo.title.duplicate", "Doppelte Title-Tags",
                        Severity.MEDIUM,
                        "Identische Titles führen zu Keyword-Kannibalisierung.",
                        [f"„{t[:60]}“ auf {len(u)} Seiten: {', '.join(u)}"
                         for t, u in dupe_titles.items()],
                        "Titles pro Seite differenzieren.", (2.0, 6.0),
                        "Differenziere die doppelten Title-Tags der genannten Seiten."))
    if missing_desc:
        out.append(_agg(ctx, "seo.description.missing", "Seiten ohne Meta-Description",
                        Severity.MEDIUM,
                        "Ohne Description generiert Google ein beliebiges Snippet – "
                        "die Klickrate leidet.",
                        missing_desc,
                        "Pro Seite eine 120–155 Zeichen lange Description mit "
                        "Nutzenversprechen und Handlungsaufruf schreiben.",
                        (2.0, 8.0),
                        "Schreibe für die genannten URLs Meta-Descriptions "
                        "(120–155 Zeichen, Nutzen + CTA) und pflege sie ein."))
    if bad_desc_len:
        out.append(_agg(ctx, "seo.description.length", "Meta-Description zu kurz/lang",
                        Severity.LOW, "Snippet wird abgeschnitten oder wirkt dünn.",
                        bad_desc_len, "Auf 120–155 Zeichen bringen.", (1.0, 3.0),
                        "Optimiere die Länge der genannten Meta-Descriptions."))
    if missing_h1:
        out.append(_agg(ctx, "seo.h1.missing", "Seiten ohne H1",
                        Severity.MEDIUM,
                        "Die H1 definiert das Hauptthema für Nutzer, Suchmaschinen "
                        "und Screenreader.",
                        missing_h1, "Genau eine aussagekräftige H1 je Seite setzen.",
                        (1.0, 4.0),
                        "Ergänze auf den genannten Seiten genau eine H1 mit dem "
                        "Hauptthema der Seite."))
    if multi_h1:
        out.append(_agg(ctx, "seo.h1.multiple", "Mehrere H1-Überschriften",
                        Severity.LOW, "Unklare Dokumenthierarchie.",
                        multi_h1, "Nur eine H1 je Seite, weitere Ebenen als H2/H3.",
                        (1.0, 3.0),
                        "Reduziere auf eine H1 pro Seite und stufe die übrigen "
                        "Überschriften korrekt ein."))
    if missing_canonical:
        out.append(_agg(ctx, "seo.canonical.missing", "Canonical-Tag fehlt",
                        Severity.MEDIUM,
                        "Ohne Canonical entstehen bei Filter-/Parameter-URLs "
                        "Duplicate-Content-Probleme – im Shop besonders häufig.",
                        missing_canonical,
                        "Selbstreferenzierendes `<link rel=\"canonical\">` "
                        "mit absoluter URL ausgeben.",
                        (1.0, 4.0),
                        "Ergänze selbstreferenzierende Canonical-Tags mit "
                        "absoluten URLs im Template."))
    # Ein noindex hinter einem Disallow wird nie gelesen: Der Crawler ruft
    # das Dokument gar nicht erst ab. Google darf die URL dann trotzdem
    # indexieren – aus Verweisen anderer Seiten – und zeigt sie als
    # inhaltslosen Treffer. Der Befund steht vor seo.noindex, weil er der
    # dringendere ist: Hier wirkt die Absicht ins Gegenteil.
    if noindex and ctx.robots:
        import urllib.parse as _up

        blockiert = []
        for url in noindex:
            pfad = _up.urlparse(url).path or "/"
            agent = gesperrt_fuer(ctx.robots, pfad)
            if agent:
                blockiert.append(f"{url} – gesperrt fuer User-agent: {agent}")
        if blockiert:
            out.append(_agg(
                ctx, "seo.noindex.disallowed",
                f"{plural(len(blockiert), "Seite mit noindex, das nie gelesen wird", "Seiten mit noindex, das nie gelesen wird")}",
                Severity.HIGH,
                "Diese Seiten tragen `noindex`, sind in der robots.txt aber "
                "zugleich gesperrt. Das hebt sich gegenseitig auf: Wer die "
                "Seite nicht abrufen darf, liest das noindex nicht. "
                "Suchmaschinen duerfen die URL trotzdem indexieren – allein "
                "aus Verweisen anderer Seiten – und zeigen sie dann als "
                "Treffer ohne Inhalt. Genau das Gegenteil der Absicht.",
                blockiert,
                "Die Disallow-Regel entfernen, damit das noindex gelesen "
                "werden kann. Soll die Seite gar nicht erst abgerufen "
                "werden, stattdessen `X-Robots-Tag: noindex` als "
                "HTTP-Header setzen – der wirkt ohne das Dokument.",
                (0.3, 1.0),
                "Entferne fuer die genannten URLs die Disallow-Regel aus der "
                "robots.txt, damit das noindex wirksam wird; alternativ "
                "setze X-Robots-Tag: noindex als Antwort-Header.",
                werte={"anzahl": len(blockiert)}))

    if noindex:
        out.append(_agg(ctx, "seo.noindex", "Seiten auf noindex",
                        Severity.HIGH,
                        "Diese Seiten werden aus dem Index ausgeschlossen – "
                        "bei versehentlicher Übernahme aus der Staging-Umgebung "
                        "ein Totalausfall der Sichtbarkeit.",
                        noindex, "Prüfen, ob der Ausschluss beabsichtigt ist.",
                        (0.5, 2.0),
                        "Prüfe für die genannten URLs, ob noindex beabsichtigt ist, "
                        "und entferne es andernfalls."))
    if missing_lang:
        out.append(_agg(ctx, "seo.lang.missing", "`<html lang>` fehlt",
                        Severity.MEDIUM,
                        "Sprachauszeichnung fehlt – relevant für Suchmaschinen, "
                        "Screenreader und KI-Systeme.",
                        missing_lang, "`<html lang=\"de\">` (bzw. `de-DE`) setzen.",
                        (0.3, 1.0),
                        "Ergänze das lang-Attribut im <html>-Tag des Templates."))
    if missing_viewport:
        out.append(_agg(ctx, "seo.viewport.missing", "Viewport-Meta fehlt",
                        Severity.HIGH,
                        "Ohne Viewport-Meta ist die Seite auf Mobilgeräten nicht "
                        "korrekt nutzbar – Google indexiert mobile-first.",
                        missing_viewport,
                        "`<meta name=\"viewport\" content=\"width=device-width, "
                        "initial-scale=1\">` ergänzen.",
                        (0.3, 1.0),
                        "Ergänze das Viewport-Meta-Tag im <head> des Templates."))
    if img_total and img_no_alt_total / img_total > 0.15:
        out.append(_agg(ctx, "seo.img.alt",
                        f"{img_no_alt_total} von {img_total} Bildern ohne alt-Attribut",
                        Severity.MEDIUM,
                        "Alt-Texte sind Rankingfaktor für die Bildersuche und "
                        "zwingend für Barrierefreiheit (BFSG/EAA).",
                        [f"Anteil ohne alt: {img_no_alt_total / img_total:.0%}"],
                        "Beschreibende Alt-Texte pflegen; dekorative Bilder "
                        "mit `alt=\"\"` auszeichnen.",
                        (2.0, 10.0),
                        "Ergänze beschreibende alt-Attribute für Produkt- und "
                        "Inhaltsbilder; dekorative Bilder erhalten alt=\"\".",
                        werte={"ohne": img_no_alt_total, "gesamt": img_total}))
    if thin and len(thin) > n * 0.4:
        out.append(_agg(ctx, "seo.thin_content", "Sehr wenig Textinhalt",
                        Severity.MEDIUM,
                        "Dünne Seiten ranken schlecht und liefern KI-Systemen "
                        "nichts Zitierfähiges.",
                        thin, "Inhaltstiefe erhöhen: Anwendungsfälle, FAQ, "
                              "Spezifikationen, Ratgeberinhalte.",
                        (8.0, 40.0),
                        "Erstelle für die genannten dünnen Seiten eine "
                        "Content-Outline (Zwischenüberschriften, FAQ-Block, "
                        "interne Verlinkung) und Textentwürfe."))
    return out


def _technical(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    robots = ctx.robots

    if not robots:
        out.append(_agg(ctx, "seo.robots.missing", "robots.txt fehlt",
                        Severity.LOW,
                        "Ohne robots.txt fehlt die Steuerung des Crawlings und "
                        "der Sitemap-Verweis.",
                        [ctx.url("/robots.txt")],
                        "robots.txt mit Sitemap-Verweis anlegen.", (0.3, 1.0),
                        "Lege eine robots.txt mit Sitemap-Verweis und sinnvollen "
                        "Disallow-Regeln an."))
    else:
        from .. import crawlerzugang
        zugang = crawlerzugang.aus_ctx(ctx)
        such_gesperrt = [f"{n}: {z['grund']}" for n, z in zugang.items()
                         if z["art"] == crawlerzugang.SUCHE
                         and z["grund"].startswith("robots.txt")]
        if such_gesperrt:
            out.append(_agg(ctx, "seo.robots.blocks_all",
                            "robots.txt sperrt Suchmaschinen aus",
                            Severity.CRITICAL,
                            "Die robots.txt verbietet Google bzw. Bing, die "
                            "Startseite abzurufen – die Seite verschwindet aus "
                            "der Suche.",
                            such_gesperrt,
                            "Regel entfernen – typischer Überbleibsel aus der "
                            "Staging-Phase.", (0.2, 0.5),
                            "Entferne die Disallow-/-Regel aus der robots.txt "
                            "und prüfe die Indexierbarkeit."))
        if "sitemap:" not in robots.lower():
            out.append(_agg(ctx, "seo.robots.no_sitemap",
                            "Kein Sitemap-Verweis in der robots.txt",
                            Severity.LOW,
                            "Suchmaschinen finden die Sitemap langsamer.",
                            [], "`Sitemap: https://…/sitemap.xml` ergänzen.",
                            (0.2, 0.5),
                            "Ergänze den Sitemap-Verweis in der robots.txt."))

    sitemap = ctx.extra.get("sitemap_urls", [])
    if not sitemap:
        out.append(_agg(ctx, "seo.sitemap.missing", "Keine XML-Sitemap gefunden",
                        Severity.MEDIUM,
                        "Ohne Sitemap werden neue und tief verlinkte Seiten "
                        "deutlich langsamer erfasst.",
                        [ctx.url("/sitemap.xml")],
                        "XML-Sitemap generieren (Yoast/RankMath/Shopify erzeugt "
                        "sie automatisch) und in der Search Console einreichen.",
                        (1.0, 4.0),
                        "Richte eine automatisch aktualisierte XML-Sitemap ein "
                        "und verweise in der robots.txt darauf."))

    # www / non-www Konsistenz
    parsed = urlparse.urlparse(ctx.base)
    other_host = (parsed.netloc[4:] if parsed.netloc.startswith("www.")
                  else "www." + parsed.netloc)
    alt = f"{parsed.scheme}://{other_host}/"
    page = ctx.client.get(alt, allow_redirects=False)
    if page.ok and page.status == 200:
        out.append(_agg(ctx, "seo.host.duplicate",
                        "Seite unter www und ohne www erreichbar",
                        Severity.MEDIUM,
                        "Beide Hostvarianten liefern Status 200 – Duplicate Content "
                        "und aufgeteilte Linkkraft.",
                        [f"{ctx.base} → 200", f"{alt} → 200"],
                        "Eine Variante als kanonisch festlegen und die andere "
                        "per 301 weiterleiten.", (0.5, 2.0),
                        "Richte einen 301-Redirect von der nicht-kanonischen "
                        "Host-Variante auf die kanonische ein."))

    # 404-Handling
    probe = ctx.client.get(ctx.url("/diese-seite-existiert-sicher-nicht-9x7"),
                           allow_redirects=True)
    if probe.ok and probe.status == 200:
        # Ursache: Weiterleitung zur Startseite (typisch ein Plugin wie
        # „404 to Homepage“ oder eine Redirection-Regel) oder eine
        # Fehlerseite, die mit 200 ausgeliefert wird (Theme/Server)
        ziel = probe.final_url or ""
        zur_start = bool(probe.redirects) and \
            urlparse.urlparse(ziel).path in ("", "/")
        belege = [f"{probe.url} → {probe.status}"]
        if zur_start:
            belege.append(f"Weitergeleitet auf die Startseite ({ziel})")
            ursache = ("Ursache: Nicht existierende Adressen werden auf die "
                       "Startseite umgeleitet – meist "
                       "ein Plugin wie „404 to Homepage“ / „All 404 Redirect to "
                       "Homepage“ oder eine Regel im Redirection-Plugin.")
            massnahme = ("Das Umleitungs-Plugin bzw. die Regel deaktivieren, "
                         "sodass unbekannte Adressen eine Fehlerseite mit HTTP "
                         "404 zeigen; gezielte 301-Weiterleitungen nur für "
                         "umgezogene Seiten anlegen.")
        else:
            ursache = ("Ursache: Die Fehlerseite wird mit Status 200 "
                       "ausgeliefert – meist Theme oder Serverkonfiguration.")
            massnahme = "Fehlerseiten mit HTTP 404 (bzw. 410) ausliefern."
        out.append(_agg(ctx, "seo.soft404", "Soft-404: nicht existierende Seiten "
                                            "liefern Status 200",
                        Severity.MEDIUM,
                        "Suchmaschinen indexieren Fehlerseiten als vollwertige "
                        "Inhalte – verwässert die Qualitätsbewertung der Domain. "
                        + ursache,
                        belege, massnahme,
                        (0.25, 1.0) if zur_start else (1.0, 4.0),
                        "Sorge dafür, dass nicht existierende URLs den Statuscode "
                        "404 liefern und eine hilfreiche Fehlerseite anzeigen.",
                        werte={"variante": "umleitung" if zur_start else "status200"}))
    return out


def _social(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    soup = ctx.soup(ctx.home)
    og = {t.get("property"): (t.get("content") or "")
          for t in soup.find_all("meta", property=True)}
    missing = [p for p in ("og:title", "og:description", "og:image", "og:url")
               if not og.get(p)]
    if missing:
        # Nur nennen, was fehlt: charcoal24 hatte drei der vier Tags, die
        # Maßnahme verlangte trotzdem alle vier.
        def _bez(tag: str) -> str:
            return "og:image (1200×630)" if tag == "og:image" else tag
        liste = (", ".join(_bez(t) for t in missing[:-1]) + " und "
                 + _bez(missing[-1])) if len(missing) > 1 else _bez(missing[0])
        out.append(_agg(ctx, "seo.opengraph", "Open-Graph-Daten unvollständig",
                        Severity.LOW,
                        "Beim Teilen in sozialen Netzwerken und Messengern "
                        "entsteht kein ansprechendes Vorschaubild.",
                        [f"Fehlend: {', '.join(missing)}"],
                        f"{liste} im Template ergänzen.",
                        (0.25, 1.0) if missing == ["og:image"] else (1.0, 4.0),
                        f"Ergänze im Template: {', '.join(missing)}.",
                        werte={"fehlend": ", ".join(missing)}))
    if not soup.find("meta", attrs={"name": re.compile("^twitter:card$", re.I)}):
        out.append(_agg(ctx, "seo.twittercard", "Twitter-Card-Tags fehlen",
                        Severity.INFO, "Vorschau auf X/Twitter bleibt unvollständig.",
                        [], "`twitter:card`, `twitter:title`, `twitter:image` ergänzen.",
                        (0.5, 1.5),
                        "Ergänze Twitter-Card-Meta-Tags im Template."))
    return out


TEILEN = re.compile(
    r"(facebook\.com/sharer|facebook\.com/share\.php|facebook\.com/dialog/share|"
    r"linkedin\.com/(shareArticle|sharing/share-offsite|cws/share)|"
    r"(twitter|x)\.com/(share|intent/(tweet|post))|"
    r"pinterest\.[a-z.]+/pin/create|reddit\.com/submit|xing\.com/(spi/)?shares?|"
    r"api\.whatsapp\.com/send|wa\.me/\?|t\.me/share|telegram\.me/share|"
    r"tumblr\.com/(share|widgets/share)|getpocket\.com/(save|edit))", re.I)


def _links(ctx: Context) -> list[Finding]:
    """Tote Links und Weiterleitungsketten über alle abgerufenen Seiten.

    Eigene Links zuerst: Das Prüfbudget ist begrenzt, und ein 404 in der
    eigenen Navigation wiegt schwerer als ein toter Verweis nach draußen –
    den hat meist jemand anders zu verantworten.
    """
    out: list[Finding] = []
    if not ctx.config.check_broken_links:
        return out

    eigener_host = (urlparse.urlparse(ctx.base).hostname or "").removeprefix("www.")
    intern: list[str] = []
    extern: list[str] = []
    quelle: dict[str, str] = {}

    for seite in ctx.pages:
        basis = seite.final_url or seite.url
        for a in ctx.soup(seite).find_all("a", href=True):
            ziel = a["href"].strip()
            if ziel.startswith(("mailto:", "tel:", "javascript:", "#", "data:")):
                continue
            url = urlparse.urljoin(basis, ziel).split("#")[0]
            if not url.startswith("http"):
                continue
            # Teilen-Knöpfe: Sie leiten zum Login weiter oder antworten 404,
            # solange niemand angemeldet ist. Das ist kein toter Link.
            if TEILEN.search(url):
                continue
            host = (urlparse.urlparse(url).hostname or "").removeprefix("www.")
            liste = intern if host == eigener_host else extern
            if url not in liste:
                liste.append(url)
                quelle.setdefault(url, basis)

    budget = ctx.config.max_link_checks
    zu_pruefen = (intern + extern)[:budget]
    ungeprueft = len(intern) + len(extern) - len(zu_pruefen)

    tot_intern: list[str] = []
    tot_extern: list[str] = []
    ketten: list[str] = []
    unsicher: list[str] = []

    for url in zu_pruefen:
        page = ctx.client.head(url)
        host = (urlparse.urlparse(url).hostname or "").removeprefix("www.")
        ist_intern = host == eigener_host

        if page.error or page.status in (404, 410) or page.status >= 500:
            eintrag = (f"{url} → {page.status or page.error} "
                       f"(verlinkt auf {quelle.get(url, ctx.base)})")
            (tot_intern if ist_intern else tot_extern).append(eintrag)
            continue

        # Mehr als ein Sprung: Jeder kostet eine Anfrage, und bei internen
        # Links ist die Kette meist ein vergessener Umzug.
        if len(page.redirects) > 1:
            weg = " → ".join([*page.redirects, page.final_url or url])
            ketten.append(f"{weg} ({len(page.redirects)} Sprünge)")

        if ist_intern and url.startswith("http://"):
            unsicher.append(f"{url} (verlinkt auf {quelle.get(url, ctx.base)})")

    if tot_intern:
        out.append(_agg(
            ctx, "seo.broken_links.intern",
            f"{plural(len(tot_intern), "toter Link in der eigenen Website", "tote Links in der eigenen Website")}",
            Severity.HIGH,
            "Diese Verweise zeigen auf eigene Seiten, die es nicht mehr gibt. "
            "Besucher landen im Nichts, und Suchmaschinen verlieren den Pfad "
            "zu den dahinterliegenden Inhalten.",
            tot_intern,
            "Ziel korrigieren oder mit 301 auf die passende Nachfolgeseite "
            "weiterleiten.", (1.0, 6.0),
            "Korrigiere die toten internen Links bzw. richte 301-"
            "Weiterleitungen auf die passenden Nachfolgeseiten ein.",
            werte={"anzahl": len(tot_intern)}))

    if tot_extern:
        out.append(_agg(
            ctx, "seo.broken_links.extern",
            f"{plural(len(tot_extern), "toter Link nach außen", "tote Links nach außen")}",
            Severity.LOW,
            "Verweise auf fremde Seiten, die nicht mehr erreichbar sind. "
            "Kein Fehler der eigenen Website, aber sichtbar für jeden Besucher.",
            tot_extern,
            "Ziel aktualisieren, auf eine Archivfassung verweisen oder den "
            "Link entfernen.", (0.5, 3.0),
            "Prüfe die toten externen Links und aktualisiere oder entferne sie.",
            werte={"anzahl": len(tot_extern)}))

    if ketten:
        out.append(_agg(
            ctx, "seo.redirect_chains",
            f"{plural(len(ketten), "Link mit Weiterleitungskette", "Links mit Weiterleitungskette")}",
            Severity.LOW,
            "Jeder Sprung ist eine zusätzliche Anfrage, bevor der Inhalt "
            "kommt – auf Mobilfunk spürbar. Suchmaschinen brechen lange "
            "Ketten irgendwann ab.",
            ketten,
            "Direkt auf das Endziel verlinken; serverseitige Ketten zu einer "
            "einzigen Weiterleitung zusammenfassen.", (0.5, 4.0),
            "Ersetze verkettete Weiterleitungen durch einen direkten Verweis "
            "auf das Endziel.", werte={"anzahl": len(ketten)}))

    if unsicher:
        out.append(_agg(
            ctx, "seo.interne_http_links",
            f"{plural(len(unsicher), "interner Link zeigt noch auf http://", "interne Links zeigen noch auf http://")}",
            Severity.LOW,
            "Jeder Aufruf läuft erst unverschlüsselt und wird dann "
            "umgeleitet. Das kostet einen Sprung und öffnet ein Zeitfenster, "
            "in dem sich die Anfrage umbiegen lässt.",
            unsicher,
            "Interne Verweise auf https:// umstellen oder relativ notieren.",
            (0.5, 3.0),
            "Stelle interne Verweise von http:// auf https:// um.",
            werte={"anzahl": len(unsicher)}))

    # Keine stillen Grenzen: Wenn das Budget nicht gereicht hat, steht das da.
    if ungeprueft:
        out.append(Finding(
            id="seo.links.budget", category=C, severity=Severity.INFO,
            title=f"{ungeprueft} weitere Links nicht geprüft",
            werte={"offen": ungeprueft, "geprueft": len(zu_pruefen),
                   "gefunden": len(intern) + len(extern)},
            summary=f"Geprüft wurden {len(zu_pruefen)} von "
                    f"{len(intern) + len(extern)} gefundenen Links – zuerst die "
                    f"eigenen. Die Grenze steht in der Konfiguration "
                    f"(max_link_checks).",
            effort_hours=(0, 0), automated=False,
            manual_check="Für eine vollständige Prüfung max_link_checks "
                         "erhöhen; jeder Link kostet eine Anfrage."))
    return out


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for fn in (_onpage, _technical, _social, _links):
        try:
            out.extend(fn(ctx))
        except Exception as exc:  # pragma: no cover
            out.append(Finding(id=f"seo.error.{fn.__name__}", category=C,
                               severity=Severity.INFO,
                               title=f"Prüfung {fn.__name__} fehlgeschlagen",
                               summary=str(exc), effort_hours=(0, 0)))
    return out
