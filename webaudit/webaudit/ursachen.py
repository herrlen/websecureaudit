"""Befunde nach Ursache bündeln: eine Ursache, ein Befund, ein Preis.

Bis 1.19 erzeugte ein einziger Google-Fonts-Embed bei proximaham zwei
Blocker und fünf weitere Befunde mit zusammen 34–112 Stunden Aufwand – und
als Hauptempfehlung ein Consent-Banner. Bei charcoal24 stand der Tag Manager
in sechs Befunden, jQuery Migrate und DMARC je zweimal.

Ablauf:
1. `zuordnen` gibt jedem Befund einen `root_cause` (vendor:google_fonts,
   consent:no_cmp, lib:jquery-migrate, mail:dmarc …).
2. `buendeln` macht aus jeder Ursache einen Hauptbefund. Er behält seine ID
   (stabil), die übrigen stehen in `related_ids` und als Teilaspekte in den
   Belegen. Aufwand: der des Bündels laut Regel, sonst das Maximum – nie die
   Summe. Maßnahme und Schweregrad richten sich nach der Ursache.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import vendors as vendor_db
from .models import Finding, Severity


@dataclass(frozen=True)
class Regel:
    haupt: tuple[str, ...]                 # Wunsch-Hauptbefunde, in Reihenfolge
    titel: str = ""
    massnahme: str = ""
    schweregrad: Severity | None = None    # None: höchster im Bündel
    aufwand: tuple[float, float] | None = None
    summary: str = ""


REGELN: dict[str, Regel] = {
    "vendor:google_fonts": Regel(
        haupt=("privacy.google_fonts",),
        titel="Google Fonts werden vom Google-Server geladen",
        summary="Beim Seitenaufruf lädt der Browser Schriften von Google und "
                "überträgt dabei die IP-Adresse des Besuchers in die USA – ohne "
                "Einwilligung. Das LG München I hat das 2022 als Verstoß "
                "gewertet; seitdem folgen Abmahnwellen. Die Lösung ist kein "
                "Consent-Banner, sondern lokal gehostete Schriften: Dann "
                "entfällt die Übertragung und mit ihr jede Einwilligungsfrage.",
        massnahme="Schriften lokal hosten: Die Schriftdateien (WOFF2) auf den "
                  "eigenen Server legen und die Verweise auf fonts.googleapis.com "
                  "und fonts.gstatic.com entfernen. WordPress: Theme-Option "
                  "„Google Fonts lokal laden“ oder ein Plugin wie OMGF; danach im "
                  "Quelltext prüfen, dass keine Google-Font-URL mehr auftaucht, "
                  "und Google Fonts aus der Datenschutzerklärung streichen. Ein "
                  "Consent-Banner ist dafür nicht nötig.",
        schweregrad=Severity.HIGH, aufwand=(0.5, 1.5)),
    "consent:no_cmp": Regel(
        haupt=("consent.missing_cmp", "consent.pre_consent_tracking",
               "privacy.no_consent"),
        titel="Einwilligungspflichtige Dienste laden ohne Einwilligung",
        massnahme="Consent-Management-Plattform mit echtem Vorab-Blocking "
                  "einführen und Google Consent Mode v2 aktivieren: Tag Manager "
                  "und Google-Dienste starten mit Status „denied“ und werden "
                  "erst nach Einwilligung freigeschaltet. Alle Tags im Tag "
                  "Manager an den Consent-Status koppeln, Einwilligungen "
                  "protokollieren (Nachweis) und die Dienste in der "
                  "Datenschutzerklärung nennen."),
    "consent:cmp_config": Regel(
        haupt=("consent.pre_consent_tracking", "privacy.no_consent"),
        titel="Dienste laden trotz Consent-Banner vor der Einwilligung",
        massnahme="Das vorhandene Consent-Tool auf Vorab-Blocking umstellen "
                  "und Google Consent Mode v2 einrichten; danach im Browser mit "
                  "leerem Cache prüfen, dass vor der Zustimmung nichts lädt."),
    "lib:jquery-migrate": Regel(
        haupt=("cur.jquery_migrate", "cur.lib.deprecated.jquery-migrate")),
    "mail:dmarc": Regel(haupt=("mail.dmarc", "mail.dmarc.missing")),
    "perf:mobil": Regel(
        haupt=("perf.lcp", "perf.lighthouse", "perf.crux", "perf.massnahmen")),
    "markup:lang": Regel(haupt=("seo.lang.missing", "geo.local.html_lang")),
}

# Befunde, deren Ursache feststeht
FESTE_URSACHE = {
    "privacy.google_fonts": "vendor:google_fonts",
    "cur.jquery_migrate": "lib:jquery-migrate",
    "cur.lib.deprecated.jquery-migrate": "lib:jquery-migrate",
    "mail.dmarc": "mail:dmarc",
    "mail.dmarc.rua": "mail:dmarc",
    "perf.lcp": "perf:mobil",
    "perf.lighthouse": "perf:mobil",
    "perf.massnahmen": "perf:mobil",
    "perf.crux": "perf:mobil",
    "seo.lang.missing": "markup:lang",
    "geo.local.html_lang": "markup:lang",
}

# Befunde, die aus fehlender Einwilligung folgen
CONSENT_FOLGEN = ("consent.missing_cmp", "consent.pre_consent_tracking",
                  "privacy.no_consent", "consent.no_proof")
# Befunde über Anbieter, die der Ursache ihrer Anbieter folgen
ANBIETER_FOLGEN = ("privacy.transfer.undocumented", "legal.vendor_disclosure_gap")


def _anbieter(f: Finding) -> list[vendor_db.Vendor]:
    return vendor_db.aus_text(f.evidence + [f.summary])


def zuordnen(findings: list[Finding], third_party: dict | None = None,
             cmp_vorhanden: bool = False) -> None:
    """Setzt `root_cause` an allen Befunden, deren Ursache sich bestimmen lässt."""
    # Was tatsächlich lädt: eingebundene Domains und die Belegzeilen der
    # Consent-Befunde. Nicht Zusammenfassungen oder Empfehlungen – die
    # nennen Dienste beispielhaft („z. B. Google Analytics“).
    domains = list((third_party or {}).keys())
    eingebunden = [v for v in (vendor_db.finde(d) for d in domains) if v]
    for f in findings:
        if f.id in CONSENT_FOLGEN:
            for v in vendor_db.aus_text(f.evidence):
                if v not in eingebunden:
                    eingebunden.append(v)

    cmp_dienste = [v for v in eingebunden
                   if v.einwilligung and v.kategorie in vendor_db.CMP_KATEGORIEN]
    nur_schriften = not cmp_dienste and any(v.kategorie == "fonts"
                                            for v in eingebunden)
    if cmp_dienste:
        dienst_ursache = "consent:cmp_config" if cmp_vorhanden else "consent:no_cmp"
    elif nur_schriften:
        # Einziger einwilligungsrelevanter Dienst sind Schriften: lokal hosten,
        # kein Banner, keine Blockade.
        dienst_ursache = "vendor:google_fonts"
    else:
        dienst_ursache = ""

    for f in findings:
        if f.root_cause:
            continue
        if f.id in FESTE_URSACHE:
            f.root_cause = FESTE_URSACHE[f.id]
        elif f.id in CONSENT_FOLGEN and dienst_ursache:
            f.root_cause = dienst_ursache
        elif f.id in ANBIETER_FOLGEN:
            betroffen = _anbieter(f)
            if betroffen and all(v.kategorie == "fonts" for v in betroffen):
                f.root_cause = "vendor:google_fonts"
            elif dienst_ursache.startswith("consent:") and any(
                    v in cmp_dienste for v in betroffen):
                f.root_cause = dienst_ursache


def buendeln(findings: list[Finding]) -> tuple[list[Finding], dict[str, str]]:
    """Bündelt nach `root_cause`. Gibt (neue Liste, {aufgegangen: haupt}) zurück.

    Gebündelt werden nur Befunde der Klasse „befund“ mit Mangel. Bündel aus
    einem einzigen Befund bleiben unverändert – bis auf Maßnahme und
    Schweregrad, wenn die Ursache sie vorgibt.
    """
    gruppen: dict[str, list[Finding]] = {}
    for f in findings:
        if f.root_cause and f.klasse == "befund" and f.is_issue:
            gruppen.setdefault(f.root_cause, []).append(f)

    aufgegangen: dict[str, str] = {}
    weg: set[int] = set()
    for ursache, gruppe in gruppen.items():
        regel = REGELN.get(ursache, Regel(haupt=()))
        haupt = _hauptbefund(gruppe, regel)
        rest = [f for f in gruppe if f is not haupt]
        if regel.titel and (rest or ursache.startswith("vendor:")):
            haupt.title = regel.titel
        if regel.summary:
            haupt.summary = regel.summary
        if regel.massnahme:
            haupt.recommendation = regel.massnahme
        if regel.schweregrad is not None:
            haupt.severity = regel.schweregrad
        else:
            haupt.severity = max((f.severity for f in gruppe),
                                 key=lambda s: s.weight)
        if regel.aufwand is not None:
            haupt.effort_hours = regel.aufwand
        else:
            haupt.effort_hours = (max(f.effort_hours[0] for f in gruppe),
                                  max(f.effort_hours[1] for f in gruppe))
        if not rest:
            continue
        teilaspekte = []
        for f in rest:
            teilaspekte.append(f"Teilaspekt: {f.title}")
            teilaspekte += [f"  {e}" for e in f.evidence
                            if not e.startswith("Blocker:")]
            haupt.related_ids.append(f.id)
            aufgegangen[f.id] = haupt.id
            weg.add(id(f))
            for fw in f.frameworks:
                if fw not in haupt.frameworks:
                    haupt.frameworks.append(fw)
            for r in f.references:
                if r not in haupt.references:
                    haupt.references.append(r)
            haupt.claude_fixable = haupt.claude_fixable or f.claude_fixable
        haupt.evidence = list(haupt.evidence) + teilaspekte
    return [f for f in findings if id(f) not in weg], aufgegangen


def _hauptbefund(gruppe: list[Finding], regel: Regel) -> Finding:
    for wunsch in regel.haupt:
        for f in gruppe:
            if f.id == wunsch:
                return f
    return max(gruppe, key=lambda f: f.severity.weight)
