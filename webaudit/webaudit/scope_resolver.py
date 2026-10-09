"""Eine Wahrheit je Rechtsgebiet: ja, nein, unbekannt – oder wahrscheinlich.

Bis 1.19 entschied jede Regel selbst, was eine offene Scope-Frage bedeutet.
`unknown` hieß beim BFSG-Befund „Pflicht“, bei der Nachweisliste „nicht
erforderlich“ und beim Scope-Gate „ungeklärt“ – drei Aussagen in einem
Bericht (charcoal24, 09.10.2026). Hier wird der Zustand einmal bestimmt,
alle abhängigen Regeln lesen nur noch ihn.

Zustände:
    yes, no              aus einer Angabe des Verantwortlichen
    likely_yes, likely_no aus dem Crawl abgeleitet, mit Begründung
    unknown              weder Angabe noch belastbares Signal

Wirkung auf abhängige Befunde (`einordnen`):
    yes                    bleiben Befunde
    no, likely_no          entfallen (ein Nachweis heißt „nicht erforderlich“)
    unknown, likely_yes    werden „bedingt“: sichtbar, aber nicht bepreist und
                           nicht in der Note; dazu genau eine Klärung je Gebiet
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .models import Category, Finding, Severity
from .scope import Scope

JA, NEIN, OFFEN = "yes", "no", "unknown"
EHER_JA, EHER_NEIN = "likely_yes", "likely_no"

GEBIET_NAMEN = {
    "bfsg": "Barrierefreiheit (BFSG)",
    "dsa": "Digital Services Act",
    "nis2": "NIS2 / BSIG",
    "ai_act": "AI Act",
    "dpia": "Datenschutz-Folgenabschätzung",
}

# Klärungsbefund je Gebiet. Bestehende IDs bleiben stabil.
KLAERUNG_ID = {
    "bfsg": "a11y.bfsg.scope_unknown",
    "dsa": "dsa.scope.unknown",
    "nis2": "nis2.scope.unknown",
    "ai_act": "ai.scope.unknown",
    "dpia": "privacy.dpia.scope_unknown",
}

# Gebiete, deren Klärung auch bei „wahrscheinlich nein“ bleibt. BFSG: Die
# Ausnahme für B2B-Shops gilt nur, wenn Verbraucher tatsächlich
# ausgeschlossen sind – das muss der Betreiber bestätigen, nicht der Crawler.
KLAERUNG_AUCH_BEI_EHER_NEIN = {"bfsg"}

# Scope-Fragen, die eine Klärung beantworten
FRAGEN = {
    "bfsg": ("zielgruppe", "mitarbeiterzahl", "jahresumsatz"),
    "dsa": ("rolle",),
    "nis2": ("nis2_status", "kritis"),
    "ai_act": ("ki_einsatz",),
    "dpia": ("art9_daten", "profiling"),
}

# Welche Befunde von welchem Gebiet abhängen (Präfix oder genaue ID)
ABHAENGIG: list[tuple[str, str]] = [
    ("a11y.statement", "bfsg"),
    ("evid.bfsg_erklaerung", "bfsg"),
    ("dsa.", "dsa"),
    ("evid.dsa_prozess", "dsa"),
    ("nis2.", "nis2"),
    ("evid.isms", "nis2"),
    ("evid.sbom", "nis2"),
    ("privacy.dpia.trigger", "dpia"),
    ("evid.dpia", "dpia"),
    ("evid.ai_", "ai_act"),
]

# Plattformsoftware: Erst sie macht aus einer Website einen Hosting- oder
# Plattformdienst im Sinne des DSA. Wörter wie „Drittanbieter“ oder
# „Bewertung“ stehen in jeder Datenschutzerklärung und jedem Shop.
PLATTFORM_SOFTWARE = re.compile(
    r"/plugins/(dokan|wc-multivendor|wcfm|wc-vendors|dc-woocommerce-multi-vendor|"
    r"multivendorx|yith-woocommerce-multi-vendor|bbpress|buddypress|wpforo|"
    r"peepso|asgaros-forum|ultimate-member|wp-job-manager|classified|adverts|"
    r"directorist|geodirectory|hivepress|listingpro)/", re.I)
PLATTFORM_SICHTBAR = re.compile(
    r"(verkäufer werden|als händler registrieren|become a vendor|"
    r"anzeige aufgeben|inserat aufgeben|neues thema erstellen|"
    r"beitrag erstellen|eigene inhalte hochladen)", re.I)


@dataclass
class Stand:
    wert: str
    begruendung: str = ""
    quelle: str = ""          # angabe | abgeleitet | ""

    @property
    def offen(self) -> bool:
        return self.wert in (OFFEN, EHER_JA)

    def to_dict(self) -> dict:
        return {"wert": self.wert, "begruendung": self.begruendung,
                "quelle": self.quelle}


@dataclass
class ScopeStatus:
    gebiete: dict[str, Stand] = field(default_factory=dict)
    # Kontextfelder, die selbst kein Rechtsgebiet sind
    zielgruppe: Stand = field(default_factory=lambda: Stand(OFFEN))
    rolle: Stand = field(default_factory=lambda: Stand(OFFEN))

    def wert(self, gebiet: str) -> str:
        if gebiet == "zielgruppe":
            return self.zielgruppe.wert
        if gebiet == "rolle":
            return self.rolle.wert
        return self.gebiete.get(gebiet, Stand(OFFEN)).wert

    def flach(self) -> dict[str, str]:
        d = {k: v.wert for k, v in self.gebiete.items()}
        d["zielgruppe"] = self.zielgruppe.wert
        d["rolle"] = self.rolle.wert
        return d

    def to_dict(self) -> dict:
        d = {k: v.to_dict() for k, v in self.gebiete.items()}
        d["zielgruppe"] = self.zielgruppe.to_dict()
        d["rolle"] = self.rolle.to_dict()
        return d


# --------------------------------------------------------------------------
def _angabe(scope: Scope, key: str) -> str | None:
    """Wert, den der Verantwortliche angegeben hat – nicht abgeleitet."""
    if scope.is_unknown(key) or scope.is_inferred(key):
        return None
    return str(getattr(scope, key, OFFEN)).strip().lower()


def _abgeleitet(scope: Scope, key: str) -> tuple[str, str] | None:
    if not scope.is_inferred(key) or scope.is_unknown(key):
        return None
    eintrag = scope.inferred.get(key) or {}
    belege = "; ".join(eintrag.get("belege") or [])
    return str(getattr(scope, key)).strip().lower(), belege


def _ja(v: str | None) -> bool:
    return v in ("yes", "ja", "true")


def _nein(v: str | None) -> bool:
    return v in ("no", "nein", "false")


def _kleinstunternehmen(scope: Scope) -> bool | None:
    """True/False nach Angabe, None wenn offen. < 10 Beschäftigte und
    höchstens 2 Mio. EUR Jahresumsatz."""
    ma = _angabe(scope, "mitarbeiterzahl")
    if ma is None:
        return None
    try:
        zahl = int(re.sub(r"\D", "", ma) or "0")
    except ValueError:
        return None
    if zahl >= 10:
        return False
    umsatz = _angabe(scope, "jahresumsatz")
    if umsatz is None:
        return None
    try:
        mio = float(re.sub(r"[^\d.,]", "", umsatz).replace(",", ".") or "0")
    except ValueError:
        return None
    return mio <= 2


def _zielgruppe(scope: Scope) -> Stand:
    v = _angabe(scope, "zielgruppe")
    if v in ("b2b", "b2c", "beides"):
        return Stand(v, "Angabe des Verantwortlichen", "angabe")
    abg = _abgeleitet(scope, "zielgruppe")
    if abg and abg[0] in ("b2b", "b2c", "beides"):
        return Stand(f"likely_{abg[0]}", abg[1], "abgeleitet")
    return Stand(OFFEN, "Keine Angabe und keine eindeutigen Signale")


def _rolle(scope: Scope, ctx) -> Stand:
    v = _angabe(scope, "rolle")
    if v and v != OFFEN:
        return Stand(v, "Angabe des Verantwortlichen", "angabe")
    dsa = _angabe(scope, "dsa_rolle")
    if _ja(dsa):
        return Stand("plattform", "Angabe: fremde Inhalte werden gespeichert "
                                  "oder verbreitet", "angabe")
    html = ctx.html_all if ctx is not None else ""
    sichtbar = " ".join(ctx.nur_text(p) for p in ctx.pages) if ctx is not None else ""
    software = sorted({m.group(1) for m in PLATTFORM_SOFTWARE.finditer(html)})
    ui = PLATTFORM_SICHTBAR.search(sichtbar)
    if software or ui:
        belege = (f"Plattformsoftware: {', '.join(software)}" if software
                  else f"Plattformfunktion im Seitentext: „{ui.group(0)}“")
        return Stand("likely_plattform", belege, "abgeleitet")
    if _nein(dsa):
        return Stand("keine", "Angabe: keine fremden Inhalte", "angabe")
    if ctx is not None and ctx.stack.ecommerce:
        return Stand("likely_eigener_shop",
                     f"Shop ({ctx.stack.ecommerce}) ohne Marktplatz- oder "
                     "Community-Software – verkauft eigene Ware", "abgeleitet")
    return Stand("likely_keine", "Weder Marktplatz-, Forum- noch "
                                 "Upload-Funktionen erkannt", "abgeleitet")


def _bfsg(scope: Scope, ctx, zg: Stand) -> Stand:
    klein = _kleinstunternehmen(scope)
    shop = bool(ctx is not None and ctx.stack.ecommerce) or \
        _ja(_angabe(scope, "zahlungsdaten")) or scope.is_yes("zahlungsdaten")
    if zg.quelle == "angabe":
        if zg.wert == "b2b":
            return Stand(NEIN, "Nur Geschäftskunden (Angabe)", "angabe")
        if klein is True:
            return Stand(NEIN, "Kleinstunternehmen (Angabe) – ausgenommen", "angabe")
        if klein is False:
            return Stand(JA, "Verbrauchergeschäft und kein Kleinstunternehmen "
                             "(Angabe)", "angabe")
        return Stand(OFFEN, "Verbrauchergeschäft angegeben; offen ist, ob ein "
                            "Kleinstunternehmen vorliegt (unter 10 Beschäftigte "
                            "und höchstens 2 Mio. EUR Umsatz)")
    if zg.wert == "likely_b2b":
        return Stand(EHER_NEIN, f"Wahrscheinlich nur Geschäftskunden: "
                                f"{zg.begruendung}", "abgeleitet")
    if zg.wert in ("likely_b2c", "likely_beides") and shop:
        return Stand(EHER_JA, f"Shop mit Verbraucherbezug: {zg.begruendung}",
                     "abgeleitet")
    if not shop:
        return Stand(EHER_NEIN, "Kein Shop und keine Vertragsabschlüsse mit "
                                "Verbrauchern erkannt", "abgeleitet")
    return Stand(OFFEN, "Zielgruppe und Unternehmensgröße nicht angegeben")


def _dsa(rolle: Stand) -> Stand:
    r = rolle.wert.removeprefix("likely_")
    plattform = r in ("marktplatz", "hosting", "plattform")
    if rolle.quelle == "angabe":
        return Stand(JA if plattform else NEIN, f"Rolle: {r} (Angabe)", "angabe")
    if rolle.wert == OFFEN:
        return Stand(OFFEN, "Rolle nicht bestimmbar")
    return Stand(EHER_JA if plattform else EHER_NEIN,
                 rolle.begruendung, "abgeleitet")


def _nis2(scope: Scope) -> Stand:
    status, kritis = _angabe(scope, "nis2_status"), _angabe(scope, "kritis")
    if _ja(status) or _ja(kritis):
        return Stand(JA, "Als (besonders) wichtige Einrichtung angegeben", "angabe")
    if _nein(status) and not _ja(kritis):
        return Stand(NEIN, "Nicht erfasst (Angabe)", "angabe")
    return Stand(OFFEN, "Sektor, Beschäftigtenzahl und Umsatz nicht angegeben")


def _ai_act(scope: Scope, ctx) -> Stand:
    v = _angabe(scope, "ki_einsatz")
    if _ja(v):
        return Stand(JA, "KI-Einsatz angegeben", "angabe")
    if _nein(v):
        return Stand(NEIN, "Kein KI-Einsatz (Angabe)", "angabe")
    erkannt = (ctx.extra.get("ai_detected") or {}) if ctx is not None else {}
    if erkannt.get("providers") or erkannt.get("widgets") or erkannt.get("frameworks"):
        return Stand(EHER_JA, "KI-Dienste im ausgelieferten Code erkannt",
                     "abgeleitet")
    return Stand(EHER_NEIN, "Keine KI im ausgelieferten Code – serverseitige "
                            "KI bleibt von außen unsichtbar", "abgeleitet")


# Erhebung besonderer Kategorien: Formularfelder, nicht Fließtext. Ein
# Lachs-Großhändler, der „Omega-3“ und „gesund“ schreibt, erhebt keine
# Gesundheitsdaten (proximaham, 09.10.2026).
_ERHEBUNG_ART9 = re.compile(
    r'<(?:input|select|textarea)[^>]+name=["\'][^"\']*(diagnos|krankheit|'
    r'gesundheit|allergi|medikament|religion|konfession|gewerkschaft|'
    r'sexuell|ethni|biometr)', re.I)


def _dpia(scope: Scope, ctx) -> Stand:
    for key, grund in (("art9_daten", "besondere Kategorien (Art. 9)"),
                       ("profiling", "Profiling/Scoring"),
                       ("ki_entscheidungen", "KI-Entscheidungen mit Rechtswirkung"),
                       ("minderjaehrige", "Minderjährige")):
        if _ja(_angabe(scope, key)):
            return Stand(JA, f"Angabe: {grund}", "angabe")
    html = ctx.html_all if ctx is not None else ""
    treffer = sorted({m.group(1).lower() for m in _ERHEBUNG_ART9.finditer(html)})
    if treffer:
        return Stand(EHER_JA, f"Formularfelder erheben möglicherweise "
                              f"besondere Kategorien: {', '.join(treffer)}",
                     "abgeleitet")
    return Stand(EHER_NEIN, "Keine Erhebung besonderer Kategorien, kein "
                            "Profiling erkannt", "abgeleitet")


def aufloesen(scope: Scope, ctx=None) -> ScopeStatus:
    zg = _zielgruppe(scope)
    rolle = _rolle(scope, ctx)
    return ScopeStatus(
        gebiete={
            "bfsg": _bfsg(scope, ctx, zg),
            "dsa": _dsa(rolle),
            "nis2": _nis2(scope),
            "ai_act": _ai_act(scope, ctx),
            "dpia": _dpia(scope, ctx),
        },
        zielgruppe=zg, rolle=rolle)


# --------------------------------------------------------------------------
def gebiet_von(fid: str) -> str | None:
    if fid in KLAERUNG_ID.values():
        return None
    for praefix, gebiet in ABHAENGIG:
        if fid == praefix or fid.startswith(praefix):
            return gebiet
    return None


def _klaerung(gebiet: str, stand: Stand) -> Finding:
    """Neue Klärung für Gebiete ohne eigenen Klärungsbefund."""
    name = GEBIET_NAMEN[gebiet]
    return Finding(
        id=KLAERUNG_ID[gebiet], category=Category.PRIVACY,
        severity=Severity.CONDITIONAL,
        title=f"Klärung nötig: {name}",
        summary=f"Ob {name} hier greift, lässt sich von außen nicht sicher "
                f"bestimmen. {stand.begruendung}.",
        recommendation="Die Scope-Frage beantworten; abhängige Punkte sind "
                       "bis dahin als bedingt ausgewiesen.",
        effort_hours=(0, 0), automated=False, scope_dependent=True)


def einordnen(findings: list[Finding], status: ScopeStatus) -> list[Finding]:
    """Wendet den Scope-Zustand auf alle Befunde an. Gibt die neue Liste zurück."""
    raus: list[Finding] = []
    klaerungen: dict[str, Finding] = {}
    for f in findings:
        if f.id in KLAERUNG_ID.values():
            gebiet = next(g for g, k in KLAERUNG_ID.items() if k == f.id)
            klaerungen.setdefault(gebiet, f)
            continue
        gebiet = gebiet_von(f.id)
        if gebiet is None:
            raus.append(f)
            continue
        stand = status.gebiete[gebiet]
        name = GEBIET_NAMEN[gebiet]
        if f.id.startswith("evid."):
            raus.append(_nachweis(f, gebiet, stand))
            continue
        if stand.wert == JA:
            raus.append(f)
        elif stand.wert in (NEIN, EHER_NEIN):
            continue            # entfällt: Pflicht greift nicht
        else:
            f.klasse = "bedingt"
            f.haengt_ab = gebiet
            hinweis = f"Bedingt – abhängig von der Klärung „{name}“."
            if hinweis not in f.evidence:
                f.evidence.insert(0, hinweis)
            raus.append(f)

    # Genau eine Klärung je Gebiet, das sie braucht
    for gebiet, stand in status.gebiete.items():
        braucht = stand.offen or (stand.wert == EHER_NEIN and
                                  gebiet in KLAERUNG_AUCH_BEI_EHER_NEIN)
        if not braucht:
            continue
        f = klaerungen.get(gebiet) or _klaerung(gebiet, stand)
        f.klasse = "klaerung"
        f.severity = Severity.CONDITIONAL
        f.haengt_ab = gebiet
        f.effort_hours = (0, 0)
        if stand.quelle == "abgeleitet":
            zeile = (f"Einschätzung aus dem Crawl: "
                     f"{'wahrscheinlich ja' if stand.wert == EHER_JA else 'wahrscheinlich nein'}"
                     f" – {stand.begruendung}")
            if zeile not in f.evidence:
                f.evidence.insert(0, zeile)
        raus.append(f)
    return raus


def _nachweis(f: Finding, gebiet: str, stand: Stand) -> Finding:
    """Nachweise eines Gebiets: nie „Mangel“ und „nicht erforderlich“ zugleich."""
    name = GEBIET_NAMEN[gebiet]
    if f.id.endswith(".ok"):
        return f
    basis = f.id.removesuffix(".na")
    if stand.wert == JA:
        return f
    klaerung_offen = stand.wert == EHER_NEIN and gebiet in KLAERUNG_AUCH_BEI_EHER_NEIN
    if stand.wert in (NEIN, EHER_NEIN) and not klaerung_offen:
        if f.id.endswith(".na"):
            f.summary = (f"Nicht erforderlich: {stand.begruendung}."
                         + (" Aus dem Crawl abgeleitet – bei abweichender "
                            "Sachlage neu bewerten." if stand.quelle == "abgeleitet"
                            else ""))
            return f
        # Ein Mangel, obwohl die Pflicht nicht greift: wird „nicht erforderlich“
        return Finding(
            id=f"{basis}.na", category=f.category, severity=Severity.INFO,
            title=f.title.replace("Nachweis fehlt:", "Nachweis derzeit nicht "
                                                     "erforderlich:"),
            werte=f.werte, summary=f"Nicht erforderlich: {stand.begruendung}.",
            frameworks=f.frameworks, effort_hours=(0, 0), automated=False,
            scope_dependent=True, klasse="manual_check")
    # offen: abhängig von Klärung, nie „nicht erforderlich“
    titel = re.sub(r"^Nachweis (derzeit nicht erforderlich|fehlt):",
                   "Nachweis abhängig von Klärung:", f.title)
    return Finding(
        id=f"{basis}.bedingt", category=f.category, severity=Severity.INFO,
        title=titel, werte=f.werte,
        summary=f"Ob dieser Nachweis nötig ist, hängt von der Klärung "
                f"„{name}“ ab. {stand.begruendung}.",
        frameworks=f.frameworks, effort_hours=(0, 0), automated=False,
        scope_dependent=True, klasse="manual_check", haengt_ab=gebiet)
