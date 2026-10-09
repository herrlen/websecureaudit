"""Scope aus dem Crawl ableiten.

Vieles, was der Fragebogen abfragt, steht der Seite ins Gesicht geschrieben:
ein Warenkorb verrät den Shop, ein Bewertungsformular die DSA-Relevanz, ein
Chat-Widget den KI-Einsatz. Das hier leitet ab, was ableitbar ist – und sagt
dazu, woraus.

Grenze: Eine abgeleitete Antwort ist eine **Annahme**, keine Bestätigung. Sie
verhindert die Rückfrage, aber sie ersetzt keine Erklärung des Verantwortlichen.
Deshalb sind abgeleitete Werte im Gate weiterhin `scope_dependent` – sie
verhindern CONDITIONAL-Rauschen, lösen aber allein keinen Blocker aus.

Nicht ableitbar und deshalb weiterhin Fragen: Unternehmensgröße, Umsatz,
NIS2-Einstufung, Auftragsverarbeitungsverträge, tatsächliche Datenarten im
Backend, Rolle beim KI-Einsatz.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .scope import QUESTIONS, UNKNOWN, Scope

# Merkmale, die eine Website prinzipiell nicht preisgibt
NICHT_ABLEITBAR = {
    "mitarbeiterzahl", "jahresumsatz", "nis2_status", "kritis",
    "beschaeftigtendaten", "ki_rolle", "dpo", "art9_daten",
}


@dataclass
class Ableitung:
    key: str
    wert: str
    confidence: float
    belege: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"key": self.key, "wert": self.wert,
                "confidence": round(self.confidence, 2), "belege": self.belege}


def _text(ctx) -> str:
    return ctx.html_all + " " + ctx.extra.get("preconsent_html", "")


def _sichtbar(ctx) -> str:
    """Nur Text, den ein Mensch sieht – ohne Skripte und Kommentare."""
    # nur_text statt soup(): soup() gibt allen Pruefungen dasselbe Objekt,
    # und decompose() haette die Skripte auch fuer sie entfernt.
    return " ".join(ctx.nur_text(page) for page in ctx.pages)


# --------------------------------------------------------------- Einzelregeln
_B2B = re.compile(
    r"\b(b2b|firmenkunden|geschäftskunden|gewerbliche kunden|gewerbetreibende|"
    r"nur für unternehmen|nur an gewerbe\w*|händleranfrage|wiederverkäufer|"
    r"großhandel\w*|grosshandel\w*|zzgl\.? mwst|zuzüglich mwst|nettopreise|"
    r"preise netto)\b")
_B2C = re.compile(
    r"\b(inkl\.? mwst|inklusive mwst|widerrufsrecht|widerrufsbelehrung|"
    r"verbraucher|privatkunden|endkunden|kostenloser rückversand|"
    r"14 tage rückgabe)\b")


def _zielgruppe(ctx) -> Ableitung | None:
    """Zählt Seiten mit Signalen, nicht Wörter – und ohne Navigation.

    charcoal24 (09.10.2026): Der Menüpunkt „B2B“ stand auf jeder Seite und
    ergab acht B2B-Treffer gegen vier „inkl. MwSt.“ auf den Produktseiten.
    Ein Shop mit Verbraucherpreisen und eigener B2B-Seite bedient beides.
    """
    b2b_seiten, b2c_seiten = [], []
    for page in ctx.pages:
        text = ctx.nur_text(page, ohne=("script", "style", "noscript", "nav",
                                        "header", "footer")).lower()
        if _B2B.search(text):
            b2b_seiten.append(page.final_url or page.url)
        if _B2C.search(text):
            b2c_seiten.append(page.final_url or page.url)
    alles = _sichtbar(ctx).lower()
    shop = bool(ctx.stack.ecommerce) or bool(re.search(
        r"(warenkorb|in den warenkorb|zur kasse|checkout|jetzt kaufen)", alles))
    pb, pc = len(b2b_seiten), len(b2c_seiten)

    if pb and pc:
        return Ableitung("zielgruppe", "beides", 0.6,
                         [f"Verbraucher-Signale auf {pc} Seite(n) (inkl. MwSt., "
                          f"Widerruf), Geschäftskunden-Signale auf {pb} "
                          f"Seite(n), z. B. {b2b_seiten[0]}"])
    if pb:
        return Ableitung("zielgruppe", "b2b", 0.7,
                         [f"Geschäftskunden-Signale (Großhandel, Nettopreise, "
                          f"Gewerbe) auf {pb} Seite(n), keine Verbraucher-Signale"])
    if pc:
        return Ableitung("zielgruppe", "b2c", 0.75 if shop else 0.6,
                         [f"Verbraucher-Signale auf {pc} Seite(n), keine "
                          f"Geschäftskunden-Signale"])
    if shop:
        return Ableitung("zielgruppe", "b2c", 0.55,
                         ["Shop-Funktionen erkannt, keine eindeutigen "
                          "B2B-Signale – Verbrauchergeschäft angenommen"])
    return None


def _zahlungsdaten(ctx) -> Ableitung | None:
    text = _text(ctx)
    treffer = [name for name, muster in {
        "Warenkorb/Checkout": r"(warenkorb|zur kasse|checkout|add-to-cart|"
                              r"wc-add-to-cart|/cart)",
        "Stripe": r"js\.stripe\.com|stripe\.com/v3",
        "PayPal": r"paypal\.com/sdk|paypalobjects",
        "Klarna": r"klarna\.com|klarnacdn",
        "Shopify Checkout": r"/checkouts/|shopify_pay",
        "Mollie / Adyen": r"mollie\.com|adyen\.com",
    }.items() if re.search(muster, text, re.I)]
    if treffer:
        return Ableitung("zahlungsdaten", "yes", 0.85 if len(treffer) > 1 else 0.7,
                         [f"Erkannt: {', '.join(treffer)}"])
    # Abwesenheit ist hier aussagekräftig: kein Warenkorb, kein Zahlungs-SDK
    return Ableitung("zahlungsdaten", "no", 0.65,
                     ["Weder Warenkorb/Checkout noch ein Zahlungsdienst im "
                      "ausgelieferten Code gefunden"])


def _accounts(ctx) -> Ableitung | None:
    logins = ctx.extra.get("login_urls") or []
    if logins:
        return Ableitung("accounts", "yes", 0.9,
                         [f"Anmeldeflächen: {', '.join(logins[:3])}"])
    if re.search(r"(registrieren|konto erstellen|mein konto|kundenkonto|"
                 r"passwort vergessen)", _sichtbar(ctx), re.I):
        return Ableitung("accounts", "yes", 0.6,
                         ["Hinweise auf Kundenkonten im Seitentext"])
    return Ableitung("accounts", "no", 0.6,
                     ["Keine Anmeldefläche und keine Konto-Hinweise gefunden – "
                      "ein rein internes Backend bleibt dadurch unentdeckt"])


def _admin_erreichbar(ctx) -> Ableitung | None:
    if ctx.extra.get("admin_reachable"):
        return Ableitung("admin_zugang_oeffentlich", "yes", 0.9,
                         list(ctx.extra["admin_reachable"])[:3])
    return Ableitung("admin_zugang_oeffentlich", "no", 0.6,
                     ["Die geprüften Standardpfade (/wp-admin, /administrator, "
                      "/typo3 …) liefern keine erreichbare Anmeldefläche"])


def _dsa_rolle(ctx) -> Ableitung | None:
    """Nur Plattformsoftware oder sichtbare Plattformfunktionen zählen.

    Bis 1.19 genügte „Drittanbieter“ im Seitentext – das steht in jeder
    Datenschutzerklärung. Ein Shop, der eigene Ware verkauft, ist kein
    Vermittlungsdienst.
    """
    from .scope_resolver import PLATTFORM_SICHTBAR, PLATTFORM_SOFTWARE
    software = sorted({m.group(1) for m in
                       PLATTFORM_SOFTWARE.finditer(ctx.html_all)})
    ui = PLATTFORM_SICHTBAR.search(_sichtbar(ctx))
    if software:
        return Ableitung("dsa_rolle", "yes", 0.7,
                         [f"Plattformsoftware: {', '.join(software)}"])
    if ui:
        return Ableitung("dsa_rolle", "yes", 0.6,
                         [f"Plattformfunktion im Seitentext: „{ui.group(0)}“"])
    if ctx.stack.ecommerce:
        return Ableitung("dsa_rolle", "no", 0.7,
                         [f"Shop ({ctx.stack.ecommerce}) ohne Marktplatz- oder "
                          f"Community-Software – verkauft eigene Ware"])
    return Ableitung("dsa_rolle", "no", 0.7,
                     ["Weder Marktplatz-, Forum- noch Upload-Funktionen "
                      "erkannt – reiner First-Party-Auftritt"])


def _ki_einsatz(ctx) -> Ableitung | None:
    detected = ctx.extra.get("ai_detected") or {}
    hart = (detected.get("providers") or []) + (detected.get("frameworks") or []) \
        + (detected.get("widgets") or [])
    if hart:
        return Ableitung("ki_einsatz", "yes", 0.9,
                         [f"Erkannt: {', '.join(hart)}"])
    if detected.get("live_chat"):
        return None      # bewusst offen: Live-Chat ist kein KI-Nachweis
    return Ableitung("ki_einsatz", "no", 0.5,
                     ["Keine KI-Signale im ausgelieferten Code – "
                      "serverseitige KI bleibt dadurch unentdeckt"])


def _ki_provider(ctx) -> Ableitung | None:
    detected = ctx.extra.get("ai_detected") or {}
    anbieter = detected.get("providers") or []
    if anbieter:
        return Ableitung("ki_provider", ", ".join(anbieter), 0.85,
                         [f"Aufrufe an: {', '.join(anbieter)}"])
    if not (detected.get("widgets") or detected.get("frameworks")
            or detected.get("live_chat")):
        return Ableitung("ki_provider", "keiner erkannt", 0.5,
                         ["Keine KI-Endpunkte im ausgelieferten Code"])
    return None


def _ki_rolle(ctx) -> Ableitung | None:
    detected = ctx.extra.get("ai_detected") or {}
    if detected.get("providers") or detected.get("widgets"):
        return Ableitung("ki_rolle", "betreiber", 0.55,
                         ["Fremde KI-Dienste eingebunden – typischerweise "
                          "Betreiberrolle; eigene Modelle wären Anbieterrolle"])
    if not detected.get("live_chat"):
        return Ableitung("ki_rolle", "keine", 0.5, ["Kein KI-Einsatz erkannt"])
    return None


def _ki_agenten(ctx) -> Ableitung | None:
    detected = ctx.extra.get("ai_detected") or {}
    if not (detected.get("providers") or detected.get("widgets")):
        return Ableitung("ki_agenten", "no", 0.5,
                         ["Keine KI erkannt, damit auch keine Agenten"])
    return None


def _ki_entscheidungen(ctx) -> Ableitung | None:
    if re.search(r"(bonität|schufa|scoring|kreditentscheidung|"
                 r"automatisch abgelehnt|risikoprüfung)", _sichtbar(ctx), re.I):
        return Ableitung("ki_entscheidungen", "yes", 0.5,
                         ["Begriffe aus automatisierter Entscheidungsfindung "
                          "im Seitentext"])
    return None


def _drittland(ctx) -> Ableitung | None:
    from .checks.privacy import US_VENDOR_HINTS
    beobachtet = ctx.extra.get("third_party", {})
    treffer = sorted({v for d in beobachtet for k, v in US_VENDOR_HINTS.items()
                      if k in d})
    if treffer:
        return Ableitung("drittlandtransfer", "yes", 0.7,
                         [f"Anbieter mit typischem Sitz außerhalb des EWR: "
                          f"{', '.join(treffer[:8])}"])
    if beobachtet:
        return Ableitung("drittlandtransfer", "no", 0.5,
                         ["Keine typischen Drittland-Anbieter eingebunden"])
    return Ableitung("drittlandtransfer", "no", 0.6,
                     ["Keine Drittanbieter eingebunden"])


def _profiling(ctx) -> Ableitung | None:
    text = ctx.html_all
    treffer = [n for n, m in {
        "Remarketing-Pixel": r"(fbevents|doubleclick|googleadservices|"
                             r"analytics\.tiktok|ct\.pinterest)",
        "Personalisierungs-/Empfehlungs-Skript": r"(recommendation|personaliz|"
                                                 r"klaviyo|nosto|dynamic ?yield)",
        "A/B-Testing": r"(optimizely|vwo\.com|google.*optimize|ab.?test)",
    }.items() if re.search(m, text, re.I)]
    if treffer:
        return Ableitung("profiling", "yes", 0.65,
                         [f"Erkannt: {', '.join(treffer)}"])
    return Ableitung("profiling", "no", 0.55,
                     ["Keine Remarketing-, Personalisierungs- oder "
                      "Testing-Skripte eingebunden"])


def _minderjaehrige(ctx) -> Ableitung | None:
    text = _sichtbar(ctx).lower()
    if re.search(r"(ab 18|volljährig|jugendschutz|altersnachweis|"
                 r"nicht für kinder)", text):
        return Ableitung("minderjaehrige", "no", 0.6,
                         ["Altersbeschränkung im Seitentext"])
    if re.search(r"(kinder|jugendliche|schüler|spielzeug|kita|kindergarten|"
                 r"babyausstattung)", text):
        return Ableitung("minderjaehrige", "yes", 0.45,
                         ["Inhalte mit Bezug zu Kindern/Jugendlichen"])
    return None


def _betreiber_land(ctx) -> Ableitung | None:
    text = ctx.extra.get("imprint_text") or _sichtbar(ctx)
    if re.search(r"\b\d{5}\s+[A-ZÄÖÜ][\wäöüß-]+", text) and \
            re.search(r"(deutschland|germany|amtsgericht|handelsregister|"
                      r"ust-?idnr\.?\s*DE|\+49)", text, re.I):
        return Ableitung("betreiber_land", "DE", 0.75,
                         ["Deutsche Anschrift bzw. Registerangaben im Impressum"])
    for muster, land in ((r"\b\d{4}\s+[A-ZÄÖÜ][\wäöüß-]+.*(österreich|austria)|"
                          r"firmenbuch|\+43", "AT"),
                         (r"(schweiz|switzerland)|\bCHE-\d|\+41", "CH")):
        if re.search(muster, text, re.I):
            return Ableitung("betreiber_land", land, 0.6,
                             ["Landeshinweis im Impressum"])
    return None


def _zielmaerkte(ctx) -> Ableitung | None:
    from urllib.parse import urlparse
    tld = urlparse(ctx.base).netloc.rsplit(".", 1)[-1].lower()
    sprachen = set()
    for page in ctx.pages:
        soup = ctx.soup(page)
        html_tag = soup.find("html")
        if html_tag and html_tag.get("lang"):
            sprachen.add(str(html_tag["lang"]).split("-")[0].lower())
        for link in soup.find_all("link", hreflang=True):
            sprachen.add(str(link["hreflang"]).split("-")[0].lower())
    if len(sprachen) > 1:
        return Ableitung("zielmaerkte", ", ".join(sorted(sprachen)), 0.6,
                         [f"Sprachversionen: {', '.join(sorted(sprachen))}"])
    if tld in ("de", "at", "ch", "eu"):
        return Ableitung("zielmaerkte", tld.upper(), 0.55,
                         [f"Länder-TLD .{tld}, eine Sprachversion"])
    return None


def _hosting_land(ctx) -> Ableitung | None:
    server = (ctx.stack.cdn or "") + " " + (ctx.stack.server or "")
    if ctx.stack.cdn:
        return Ableitung("hosting_land", f"CDN: {ctx.stack.cdn}", 0.4,
                         [f"Auslieferung über {ctx.stack.cdn} – der "
                          f"Ursprungsserver bleibt dahinter verborgen"])
    return None


def _branche(ctx) -> Ableitung | None:
    text = _sichtbar(ctx).lower()
    kandidaten = {
        "E-Commerce / Handel": r"(warenkorb|versandkosten|lieferzeit|sortiment)",
        "Gesundheit / Medizin": r"(praxis|patient|therapie|arzt|zahnarzt|klinik)",
        "Finanzen / Versicherung": r"(versicherung|finanzierung|kredit|"
                                   r"vermögensverwaltung|bafin)",
        "Handwerk / Bau": r"(handwerk|sanierung|montage|installation|meisterbetrieb)",
        "IT / Software": r"(software|saas|api|hosting|it-dienstleist)",
        "Beratung / Agentur": r"(beratung|consulting|agentur|strategie)",
        "Industrie / Produktion": r"(fertigung|maschinenbau|produktion|"
                                  r"zulieferer|cnc)",
        "Bildung": r"(schule|kurse|seminar|weiterbildung|akademie)",
        "Gastronomie / Hotel": r"(speisekarte|reservierung|hotel|zimmer buchen)",
    }
    punkte = {name: len(re.findall(m, text)) for name, m in kandidaten.items()}
    beste = max(punkte, key=punkte.get)
    if punkte[beste] < 2:
        return None
    return Ableitung("branche", beste, 0.5,
                     [f"{punkte[beste]} Begriffstreffer im Seiteninhalt"])


def _datenarten(ctx) -> Ableitung | None:
    arten: list[str] = ["IP-Adressen und Server-Logs"]
    text = ctx.html_all
    if re.search(r'<form', text, re.I):
        felder = set(re.findall(
            r'name\s*=\s*["\']([^"\']*(?:mail|name|tel|phone|adresse|address|'
            r'plz|zip|ort|city|nachricht|message|geburt)[^"\']*)', text, re.I))
        if felder:
            arten.append(f"Formulardaten ({', '.join(sorted(felder)[:6])})")
    if ctx.extra.get("login_urls"):
        arten.append("Zugangsdaten / Kontodaten")
    if ctx.stack.ecommerce:
        arten.append("Bestell- und Lieferdaten")
    if ctx.extra.get("cmp") or ctx.stack.analytics:
        arten.append("Nutzungsdaten / Tracking-IDs")
    if len(arten) == 1:
        return None
    return Ableitung("datenarten", "; ".join(arten), 0.6,
                     ["Aus Formularfeldern, Login und Shop-Funktionen abgeleitet"])


REGELN = [_zielgruppe, _zahlungsdaten, _accounts, _admin_erreichbar, _dsa_rolle,
          _ki_einsatz, _ki_provider, _ki_rolle, _ki_agenten, _ki_entscheidungen,
          _drittland, _profiling, _minderjaehrige, _betreiber_land,
          _zielmaerkte, _hosting_land, _branche, _datenarten]


# Diese Ableitungen brauchen Signale, die erst die Prüfmodule erzeugen
# (gefundene Anmeldeflächen, erkannte KI-Dienste, Impressumstext, Consent-Tool).
# Vor deren Lauf würden sie aus dem Fehlen der Signale ein „nein" ableiten –
# und weil eine einmal gesetzte Antwort nicht mehr überschrieben wird, bliebe
# dieses falsche Nein stehen.
SIGNALABHAENGIG = {
    "accounts", "admin_zugang_oeffentlich", "ki_einsatz", "ki_provider",
    "ki_rolle", "ki_agenten", "ki_entscheidungen", "betreiber_land", "datenarten",
}


def infer(ctx, scope: Scope, nur_seiteninhalt: bool = False) -> list[Ableitung]:
    """Füllt offene Scope-Fragen aus dem Crawl. Bereits beantwortete Fragen
    werden nie überschrieben.

    ``nur_seiteninhalt`` beschränkt den Lauf auf Regeln, die allein aus dem
    ausgelieferten HTML entscheiden können – für den Durchgang vor den
    Prüfmodulen.
    """
    abgeleitet: list[Ableitung] = []
    for regel in REGELN:
        try:
            ergebnis = regel(ctx)
        except Exception:
            continue
        if not ergebnis or ergebnis.confidence < 0.5 or not scope.is_unknown(ergebnis.key):
            continue
        if nur_seiteninhalt and ergebnis.key in SIGNALABHAENGIG:
            continue
        setattr(scope, ergebnis.key, ergebnis.wert)
        scope.inferred[ergebnis.key] = ergebnis.to_dict()
        abgeleitet.append(ergebnis)
    return abgeleitet


def offene_fragen(scope: Scope) -> list[str]:
    """Was auch nach der Ableitung noch offen ist."""
    return [q.key for q in QUESTIONS if scope.is_unknown(q.key)]


def nicht_ableitbar_offen(scope: Scope) -> list[str]:
    return [k for k in offene_fragen(scope) if k in NICHT_ABLEITBAR]
