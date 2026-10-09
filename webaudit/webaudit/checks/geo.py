"""Punkt 3b/3c: GEO – Generative Engine Optimization und Geo-Targeting.

Teil 1 (geo_ai):    Wie gut kann die Seite von KI-Suchsystemen (ChatGPT Search,
                    Perplexity, Claude, Google AI Overviews) gelesen, verstanden
                    und zitiert werden?
Teil 2 (geo_local): Wie sauber ist die geografische/mehrsprachige Ausrichtung?
"""
from __future__ import annotations

import json
import re

from .. import crawlerzugang
from .. import kontakt as kontakt_mod
from ..context import Context
from ..sprachhilfen import plural
from ..seitentyp import ist_shop
from ..models import Category, Finding, Severity

AI = Category.GEO_AI
LOCAL = Category.GEO_LOCAL

AI_CRAWLERS = {
    "GPTBot": "ChatGPT-Training & -Suche (OpenAI)",
    "OAI-SearchBot": "ChatGPT-Suchindex (OpenAI)",
    "ChatGPT-User": "Live-Abruf durch ChatGPT-Nutzer",
    "ClaudeBot": "Claude-Index (Anthropic)",
    "Claude-User": "Live-Abruf durch Claude-Nutzer",
    "PerplexityBot": "Perplexity-Index",
    "Google-Extended": "Google Gemini / AI Overviews",
    "Applebot-Extended": "Apple Intelligence",
    "Bingbot": "Bing & Copilot",
    "meta-externalagent": "Meta AI",
}

VALUABLE_SCHEMA = {
    "Organization", "LocalBusiness", "Product", "Offer", "FAQPage",
    "HowTo", "Article", "BlogPosting", "BreadcrumbList", "WebSite",
    "Review", "AggregateRating", "Person", "Service", "Event",
}


def _hat_faq(ctx: Context) -> bool:
    """Echte FAQ: aufklappbare Fragen oder mindestens drei Frage-Überschriften
    mit Text darunter."""
    for page in ctx.pages:
        soup = ctx.soup(page)
        if len(soup.find_all("details")) >= 2:
            return True
        if soup.find(attrs={"class": re.compile(r"\bfaq|accordion", re.I)}) or \
                soup.find(id=re.compile(r"faq", re.I)):
            return True
        fragen = [h for h in soup.find_all(["h2", "h3", "h4"])
                  if h.get_text(strip=True).endswith("?")
                  and h.find_next_sibling(["p", "div", "ul"])]
        if len(fragen) >= 3:
            return True
    return False


def _jsonld(ctx: Context) -> tuple[set[str], list[str]]:
    types: set[str] = set()
    errors: list[str] = []
    for page in ctx.pages:
        for tag in ctx.soup(page).find_all(
                "script", type=re.compile("application/ld\\+json", re.I)):
            raw = tag.string or tag.get_text() or ""
            try:
                data = json.loads(raw)
            except Exception as exc:
                errors.append(f"{page.url}: JSON-LD nicht parsebar ({exc})")
                continue
            stack = [data]
            while stack:
                node = stack.pop()
                if isinstance(node, list):
                    stack.extend(node)
                elif isinstance(node, dict):
                    t = node.get("@type")
                    if isinstance(t, str):
                        types.add(t)
                    elif isinstance(t, list):
                        types.update(x for x in t if isinstance(x, str))
                    stack.extend(v for v in node.values()
                                 if isinstance(v, (dict, list)))
    return types, errors


# ---------------------------------------------------------------- GEO / KI
def _ai_visibility(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    robots = ctx.robots

    # 1) Crawler-Zugriff – robots.txt mit Gruppen, meta robots, X-Robots-Tag
    zugang = crawlerzugang.aus_ctx(ctx)
    ki_suche = [f"{n} ({z['zweck']}): {z['grund']}" for n, z in zugang.items()
                if z["art"] == crawlerzugang.KI_SUCHE and not z["erlaubt"]]
    training = [f"{n} ({z['zweck']}): {z['grund']}" for n, z in zugang.items()
                if z["art"] == crawlerzugang.KI_TRAINING and not z["erlaubt"]]
    alle_ki_suche_weg = crawlerzugang.ki_suche_gesperrt(zugang)
    if ki_suche:
        out.append(Finding(
            id="geo.ai.blocked_crawlers", category=AI,
            severity=Severity.HIGH if alle_ki_suche_weg else Severity.MEDIUM,
            title=f"{plural(len(ki_suche), "KI-Suchcrawler wird ausgesperrt", "KI-Suchcrawler werden ausgesperrt")}",
            werte={"anzahl": len(ki_suche)},
            summary="Ausgesperrte KI-Suchdienste können die Seite in Antworten "
                    "weder zitieren noch verlinken. Das kann gewollt sein – für "
                    "Sichtbarkeit in KI-Antworten ist es ein Ausschlusskriterium."
                    + (" Weil alle KI-Suchcrawler gesperrt sind, entfallen die "
                       "übrigen GEO-Empfehlungen, bis das geklärt ist."
                       if alle_ki_suche_weg else ""),
            evidence=ki_suche,
            recommendation="Bewusste Entscheidung dokumentieren. Für Sichtbarkeit "
                           "die Suchcrawler (OAI-SearchBot, ChatGPT-User, "
                           "PerplexityBot, Claude-SearchBot) zulassen; reine "
                           "Trainings-Crawler lassen sich getrennt davon sperren.",
            effort_hours=(0.25, 1.0), tags=["seo"], claude_fixable=True,
            fix_prompt="Überarbeite die robots.txt so, dass KI-Such-Crawler die "
                       "öffentlichen Inhalte lesen dürfen; Trainings-Crawler "
                       "nach Wunsch des Betreibers getrennt behandeln."))
    elif training:
        out.append(Finding(
            id="geo.ai.training_blocked", category=AI, severity=Severity.INFO,
            title=f"{len(training)} KI-Trainings-Crawler gesperrt",
            werte={"anzahl": len(training)},
            summary="Gesperrt sind nur Crawler, die Trainingsdaten sammeln. Die "
                    "Sichtbarkeit in KI-Suchantworten bleibt davon unberührt – "
                    "eine legitime Entscheidung.",
            evidence=training, effort_hours=(0, 0)))
    else:
        out.append(Finding(
            id="geo.ai.crawlers_ok", category=AI, severity=Severity.OK,
            title="KI-Crawler sind nicht blockiert",
            summary="robots.txt, meta robots und X-Robots-Tag lassen Such- und "
                    "KI-Crawler zu.",
            effort_hours=(0, 0)))
    if alle_ki_suche_weg:
        return out

    # 2) llms.txt
    llms = ctx.client.get(ctx.url("/llms.txt"))
    if not (llms.ok and llms.status == 200 and len(llms.html) > 50):
        out.append(Finding(
            id="geo.ai.llms_txt", category=AI, severity=Severity.MEDIUM,
            title="llms.txt fehlt",
            summary="llms.txt ist die entstehende Konvention, mit der KI-Systeme "
                    "eine kuratierte Übersicht der wichtigsten Inhalte in "
                    "Markdown erhalten – statt sich durch Navigations-HTML zu kämpfen.",
            recommendation="`/llms.txt` mit Kurzbeschreibung des Unternehmens und "
                           "kommentierten Links zu Kernseiten (Produkte, Preise, "
                           "FAQ, Kontakt) anlegen; optional `/llms-full.txt` mit "
                           "den Volltexten.",
            url=ctx.url("/llms.txt"), effort_hours=(2.0, 6.0), tags=["seo"],
            claude_fixable=True,
            fix_prompt="Erzeuge eine llms.txt nach der llmstxt.org-Konvention: "
                       "H1 mit Markennamen, Blockquote-Kurzbeschreibung, dann "
                       "thematische Abschnitte mit kommentierten Links auf die "
                       "wichtigsten Seiten. Leite Struktur und Inhalte aus Sitemap "
                       "und Navigation ab.",
            references=["https://llmstxt.org/"]))
    else:
        out.append(Finding(
            id="geo.ai.llms_txt.ok", category=AI, severity=Severity.OK,
            title="llms.txt vorhanden", summary=f"{len(llms.html)} Zeichen",
            werte={"zeichen": len(llms.html)},
            url=ctx.url("/llms.txt"), effort_hours=(0, 0)))

    # 3) Strukturierte Daten
    types, errors = _jsonld(ctx)
    useful = types & VALUABLE_SCHEMA
    if not types:
        out.append(Finding(
            id="geo.ai.schema.missing", category=AI, severity=Severity.HIGH,
            title="Keine strukturierten Daten (JSON-LD)",
            summary="Ohne schema.org-Auszeichnung müssen KI-Systeme Fakten wie "
                    "Preis, Verfügbarkeit, Öffnungszeiten oder Autor aus dem "
                    "Fließtext raten – die Zitierwahrscheinlichkeit sinkt deutlich.",
            werte={"variante": "shop" if ist_shop(ctx) else "allgemein"},
            recommendation="Mindestens Organization + WebSite global"
                           + (", Product/Offer auf Produktseiten" if ist_shop(ctx) else "")
                           + ", Article bei Ratgeberinhalten, BreadcrumbList "
                             "in der Navigation; FAQPage nur bei echten "
                             "Frage-Antwort-Inhalten.",
            effort_hours=(6.0, 24.0), tags=["seo", "frontend"], claude_fixable=True,
            fix_prompt="Implementiere JSON-LD strukturierte Daten: Organization und "
                       "WebSite im globalen Layout, Product+Offer (Preis, Währung, "
                       "Verfügbarkeit, GTIN) auf Produktseiten, BreadcrumbList, "
                       "FAQPage wo passend. Validiere gegen den Schema.org-Validator.",
            references=["https://validator.schema.org/"]))
    else:
        missing = []
        if "Organization" not in types and "LocalBusiness" not in types:
            missing.append("Organization/LocalBusiness (Entitäts-Identität)")
        if ctx.stack.ecommerce and "Product" not in types:
            missing.append("Product/Offer (Preis, Verfügbarkeit)")
        if "BreadcrumbList" not in types:
            missing.append("BreadcrumbList (Kontext der Seitenhierarchie)")
        # FAQPage nur, wo es echte FAQ gibt. Google zeigt FAQ-Rich-Results
        # seit 2023 nur noch für Behörden- und Gesundheitsseiten; ein
        # pauschales „FAQPage fehlt“ ist deshalb falsch.
        if "FAQPage" not in types and _hat_faq(ctx):
            missing.append("FAQPage (die Seite enthält Fragen mit Antworten)")
        if missing:
            out.append(Finding(
                id="geo.ai.schema.incomplete", category=AI, severity=Severity.MEDIUM,
                title="Strukturierte Daten unvollständig",
                summary="Vorhandene Auszeichnung deckt zentrale Entitätstypen "
                        "nicht ab.",
                evidence=[f"Gefunden: {', '.join(sorted(useful)) or '–'}",
                          *[f"Fehlt: {m}" for m in missing]],
                recommendation="Fehlende Typen ergänzen und gegen den "
                               "Schema.org-Validator prüfen.",
                effort_hours=(4.0, 16.0), tags=["seo", "frontend"], claude_fixable=True,
                fix_prompt="Ergänze die fehlenden JSON-LD-Typen: "
                           + ", ".join(missing)))
        else:
            out.append(Finding(
                id="geo.ai.schema.ok", category=AI, severity=Severity.OK,
                title="Strukturierte Daten breit abgedeckt",
                summary=f"Typen: {', '.join(sorted(useful))}",
            werte={"typen": ", ".join(sorted(useful))}, effort_hours=(0, 0)))
    if errors:
        out.append(Finding(
            id="geo.ai.schema.invalid", category=AI, severity=Severity.MEDIUM,
            title="Fehlerhaftes JSON-LD", summary="Nicht parsebares JSON-LD wird "
                                                  "vollständig ignoriert.",
            evidence=errors,
            recommendation="JSON-LD reparieren und validieren.",
            effort_hours=(1.0, 4.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Repariere die fehlerhaften JSON-LD-Blöcke der genannten Seiten."))

    # 4) Inhalt ohne JavaScript verfügbar?
    for page in ctx.pages[:5]:
        text_len = len(ctx.nur_text(page))
        if text_len < 500 and len(page.html) > 20000:
            out.append(Finding(
                id="geo.ai.js_rendered", category=AI, severity=Severity.HIGH,
                title="Inhalte werden erst per JavaScript erzeugt",
                summary="Im ausgelieferten HTML steht kaum Text. Viele KI-Crawler "
                        "rendern kein JavaScript – für sie ist die Seite praktisch leer.",
                evidence=[f"{page.url}: {text_len} Zeichen Text bei "
                          f"{len(page.html)} Zeichen HTML"],
                recommendation="Server-Side-Rendering, Static Generation oder "
                               "Prerendering für Crawler einsetzen.",
                url=page.url, effort_hours=(16.0, 80.0), tags=["frontend"],
                claude_fixable=True,
                fix_prompt="Analysiere, warum die Inhalte nur clientseitig gerendert "
                           "werden, und erarbeite einen Umstellungsplan auf SSR/SSG "
                           "oder Prerendering inkl. Aufwandsschätzung."))
            break

    # 5) Zitierfähigkeit / Content-Struktur
    soup = ctx.soup(ctx.home)
    signals, missing_signals = [], []
    text = soup.get_text(" ", strip=True)

    q_headings = [h.get_text(strip=True) for h in soup.find_all(["h2", "h3"])
                  if h.get_text(strip=True).endswith("?")]
    (signals if q_headings else missing_signals).append(
        f"{plural(len(q_headings), "Frage-Überschrift", "Frage-Überschriften")}" if q_headings
        else "Keine Frage-Überschriften (KI-Systeme matchen Nutzerfragen auf H2/H3)")

    has_lists = len(soup.find_all(["ul", "ol"])) >= 3
    (signals if has_lists else missing_signals).append(
        "Listen vorhanden" if has_lists else "Kaum Listen/Aufzählungen – "
        "extrahierbare Fakten fehlen")

    has_tables = bool(soup.find("table"))
    (signals if has_tables else missing_signals).append(
        "Tabellen vorhanden" if has_tables
        else "Keine Tabellen (Vergleichsdaten sind besonders zitierfähig)")

    has_dates = bool(re.search(
        r"(datePublished|dateModified|\b\d{1,2}\.\s*\w+\s*20\d\d)", ctx.home.html))
    (signals if has_dates else missing_signals).append(
        "Datumsangaben vorhanden" if has_dates
        else "Keine Aktualitätsangabe (KI-Systeme bevorzugen datierte Inhalte)")

    has_author = bool(re.search(r'(rel=["\']author|"author"\s*:|itemprop=["\']author)',
                                ctx.html_all))
    (signals if has_author else missing_signals).append(
        "Autorenangabe vorhanden" if has_author
        else "Keine Autoren-/Quellenangabe (E-E-A-T-Signal)")

    if len(missing_signals) >= 2:
        out.append(Finding(
            id="geo.ai.citability", category=AI,
            severity=Severity.MEDIUM if len(missing_signals) >= 3 else Severity.LOW,
            title="Inhalte sind schlecht zitierfähig aufbereitet",
            summary="KI-Systeme extrahieren bevorzugt klar abgegrenzte, datierte "
                    "und belegte Aussagen – Fließtext ohne Struktur wird selten zitiert.",
            # Was fehlt, steht zuerst: Das ist der Befund. Im gekürzten
            # PDF standen bis 1.19 nur die drei „Erfüllt“-Zeilen.
            evidence=[f"Fehlt: {s}" for s in missing_signals] +
                     [f"Erfüllt: {s}" for s in signals],
            recommendation="Frage-basierte Zwischenüberschriften, kurze "
                           "Antwortabsätze direkt darunter, Vergleichstabellen, "
                           "Aktualisierungsdatum und Autorenkennzeichnung ergänzen.",
            effort_hours=(8.0, 32.0), tags=["seo"], claude_fixable=True,
            fix_prompt="Überarbeite die Content-Struktur für KI-Sichtbarkeit: "
                       "Frage-Überschriften (H2/H3) mit 40–60-Wort-Antwort direkt "
                       "darunter, Fakten in Listen/Tabellen, sichtbares "
                       "Aktualisierungsdatum, Autorenbox mit Qualifikation, "
                       "FAQPage-Markup. Liefere konkrete Textvorschläge."))

    # 6) Entitäts-Klarheit
    about_found = any(re.search(r"/(ueber-uns|über-uns|about|unternehmen|team)",
                                p.final_url or p.url, re.I) for p in ctx.pages)
    sitemap_has_about = any(re.search(r"/(ueber-uns|about|unternehmen)", u, re.I)
                            for u in ctx.extra.get("sitemap_urls", []))
    if not (about_found or sitemap_has_about):
        out.append(Finding(
            id="geo.ai.entity", category=AI, severity=Severity.LOW,
            title="Keine erkennbare Über-uns-/Entitätsseite",
            summary="KI-Systeme brauchen eine eindeutige Beschreibung, wer das "
                    "Unternehmen ist, um es als Entität zu verankern.",
            recommendation="Über-uns-Seite mit klarer Positionierung, Gründungsjahr, "
                           "Standort, Ansprechpartnern und sameAs-Verweisen "
                           "(LinkedIn, Wikipedia, Branchenverzeichnisse) anlegen.",
            effort_hours=(4.0, 12.0), tags=["seo"], claude_fixable=True,
            fix_prompt="Erstelle eine Entitätsseite (Über uns) inkl. "
                       "Organization-Markup mit sameAs-Verweisen auf alle "
                       "offiziellen Profile."))
    return out


# --------------------------------------------------------- Geo-Targeting
def _geo_targeting(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    soup = ctx.soup(ctx.home)

    hreflang = soup.find_all("link", rel=lambda v: v and "alternate" in str(v).lower(),
                             hreflang=True)
    langs = [h.get("hreflang", "").lower() for h in hreflang]
    html_lang = (soup.find("html") or {}).get("lang", "") if soup.find("html") else ""

    # Mehrsprachigkeit nur annehmen, wenn es belastbare Signale gibt:
    # ein Übersetzungs-Plugin oder mindestens zwei verschiedene
    # Sprachpräfixe in internen Links (klassischer Sprachumschalter).
    plugin_hint = re.search(
        r"(wpml|polylang|weglot|langify|translatepress|gtranslate|"
        r"qtranslate|multilingualpress|/locales?/)", ctx.html_all, re.I)
    prefixes: set[str] = set()
    for a in soup.find_all("a", href=True):
        m = re.match(r"^(?:https?://[^/]+)?/([a-z]{2})(?:-[a-z]{2})?/",
                     a["href"].strip(), re.I)
        if m and m.group(1).lower() in {
                "de", "en", "fr", "it", "es", "nl", "pl", "pt", "da", "sv",
                "cs", "tr", "ru", "no", "fi", "hu", "ro", "el", "ja", "zh"}:
            prefixes.add(m.group(1).lower())
    multilingual_hint = bool(plugin_hint) or len(prefixes) >= 2
    multilingual_evidence = ([f"Übersetzungs-Plugin erkannt: {plugin_hint.group(1)}"]
                             if plugin_hint else
                             [f"Sprachpräfixe in internen Links: "
                              f"{', '.join(sorted(prefixes))}"])

    if hreflang:
        problems = []
        if "x-default" not in langs:
            problems.append("x-default fehlt (Fallback für unbekannte Regionen)")
        # Rückverweise nur stichprobenartig prüfbar
        for h in hreflang[:8]:
            href = h.get("href", "")
            if href and not href.startswith("http"):
                problems.append(f"hreflang-URL nicht absolut: {href}")
        dupes = [l for l in set(langs) if langs.count(l) > 1]
        if dupes:
            problems.append(f"Doppelte hreflang-Werte: {', '.join(dupes)}")
        bad = [l for l in langs if l != "x-default" and
               not re.fullmatch(r"[a-z]{2}(-[a-z]{2})?", l)]
        if bad:
            problems.append(f"Ungültige Sprachcodes: {', '.join(bad)}")
        if problems:
            out.append(Finding(
                id="geo.local.hreflang.issues", category=LOCAL,
                severity=Severity.MEDIUM, title="hreflang-Auszeichnung fehlerhaft",
                summary="Fehlerhafte hreflang-Angaben führen dazu, dass Nutzer in "
                        "der falschen Sprachversion landen oder Seiten als "
                        "Duplicate Content gewertet werden.",
                evidence=[f"Gefunden: {', '.join(langs)}"] + problems,
                recommendation="Absolute URLs, gegenseitige Rückverweise, "
                               "`x-default` ergänzen, gültige ISO-Codes verwenden.",
                effort_hours=(2.0, 8.0), tags=["seo"], claude_fixable=True,
                fix_prompt="Korrigiere die hreflang-Implementierung: absolute URLs, "
                           "vollständige gegenseitige Verweise inkl. Selbstreferenz, "
                           "x-default ergänzen, ISO-639-1/ISO-3166-Codes prüfen."))
        else:
            out.append(Finding(
                id="geo.local.hreflang.ok", category=LOCAL, severity=Severity.OK,
                title="hreflang sauber ausgezeichnet",
                summary=f"Sprachversionen: {', '.join(langs)}",
            werte={"sprachen": ", ".join(langs)}, effort_hours=(0, 0)))
    elif multilingual_hint:
        out.append(Finding(
            id="geo.local.hreflang.missing", category=LOCAL, severity=Severity.HIGH,
            title="Mehrsprachigkeit ohne hreflang",
            summary="Es gibt belastbare Hinweise auf mehrere Sprachversionen, "
                    "aber keine hreflang-Auszeichnung – Suchmaschinen ordnen "
                    "die Versionen dann falsch zu.",
            evidence=multilingual_evidence,
            recommendation="hreflang-Cluster mit gegenseitigen Verweisen und "
                           "x-default implementieren.",
            effort_hours=(4.0, 16.0), tags=["seo"], claude_fixable=True,
            fix_prompt="Implementiere vollständige hreflang-Cluster für alle "
                       "Sprach-/Länderversionen inkl. x-default und Selbstreferenz."))

    if not html_lang:
        out.append(Finding(
            id="geo.local.html_lang", category=LOCAL, severity=Severity.MEDIUM,
            title="Sprachattribut im <html>-Tag fehlt",
            summary="Ohne lang-Attribut fehlt sowohl Suchmaschinen als auch "
                    "Screenreadern und KI-Systemen die Sprachzuordnung.",
            recommendation="`<html lang=\"de-DE\">` setzen.", effort_hours=(0.2, 0.5),
            tags=["frontend"], claude_fixable=True,
            fix_prompt="Setze ein korrektes lang-Attribut (inkl. Region) im "
                       "<html>-Tag aller Sprachversionen."))

    # LocalBusiness / NAP
    types, _ = _jsonld(ctx)
    local_signals = types & {"LocalBusiness", "Store", "Restaurant", "Organization"}
    has_address = bool(re.search(
        r"(PostalAddress|streetAddress|itemprop=[\"']address)", ctx.html_all))
    phone = kontakt_mod.ermitteln(ctx).telefone

    if not local_signals or not has_address:
        out.append(Finding(
            id="geo.local.nap", category=LOCAL, severity=Severity.MEDIUM,
            title="Standortdaten nicht maschinenlesbar ausgezeichnet",
            summary="Name, Adresse und Telefonnummer (NAP) fehlen als strukturierte "
                    "Daten. Für lokale Suche, Maps-Einträge und KI-Antworten auf "
                    "Fragen wie „Anbieter in meiner Nähe“ ist das die Grundlage.",
            evidence=[f"schema.org-Typen: {', '.join(sorted(types)) or '–'}",
                      f"Adresse im Markup: {'ja' if has_address else 'nein'}",
                      f"Telefonnummer gefunden: {'ja' if phone else 'nein'}"],
            recommendation="LocalBusiness- bzw. Organization-Markup mit "
                           "PostalAddress, geo-Koordinaten, openingHoursSpecification "
                           "und areaServed ergänzen; NAP-Daten seitenweit identisch "
                           "halten und mit dem Google-Unternehmensprofil abgleichen.",
            effort_hours=(3.0, 10.0), tags=["seo"], claude_fixable=True,
            fix_prompt="Ergänze LocalBusiness-JSON-LD mit PostalAddress, geo, "
                       "openingHoursSpecification, telephone, areaServed und "
                       "sameAs. Stelle sicher, dass die NAP-Daten auf allen "
                       "Seiten identisch sind."))

    # Content-Language / Währung
    if not ctx.home.headers.get("content-language") and not html_lang:
        out.append(Finding(
            id="geo.local.content_language", category=LOCAL, severity=Severity.LOW,
            title="Kein Content-Language-Signal",
            summary="Weder HTTP-Header noch lang-Attribut geben die Sprache an.",
            recommendation="`Content-Language`-Header oder lang-Attribut setzen.",
            effort_hours=(0.3, 1.0), tags=["devops"], claude_fixable=True,
            fix_prompt="Setze Content-Language-Header bzw. lang-Attribut."))

    if ctx.stack.ecommerce:
        currency = re.search(r"(priceCurrency|data-currency)[\"']?\s*[:=]\s*[\"']?"
                             r"([A-Z]{3})", ctx.html_all)
        if not currency:
            out.append(Finding(
                id="geo.local.currency", category=LOCAL, severity=Severity.LOW,
                title="Währung nicht maschinenlesbar ausgezeichnet",
                summary="Ohne `priceCurrency` können Suchmaschinen und KI-Systeme "
                        "Preise keinem Markt zuordnen.",
                recommendation="`priceCurrency` im Offer-Markup ausgeben und "
                               "regionale Preis-/Versandinformationen ergänzen.",
                effort_hours=(1.0, 4.0), tags=["frontend"], claude_fixable=True,
                fix_prompt="Ergänze priceCurrency und regionale Versand-/"
                           "Lieferinformationen im Product/Offer-Markup."))
    return out


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for fn in (_ai_visibility, _geo_targeting):
        try:
            out.extend(fn(ctx))
        except Exception as exc:  # pragma: no cover
            out.append(Finding(id=f"geo.error.{fn.__name__}", category=AI,
                               severity=Severity.INFO,
                               title=f"Prüfung {fn.__name__} fehlgeschlagen",
                               summary=str(exc), effort_hours=(0, 0)))
    return out
