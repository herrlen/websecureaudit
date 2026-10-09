"""Scope-Modell für das Website-Audit.

Rechtsfolgen hängen von Merkmalen ab, die eine Website von außen nicht
preisgibt: Unternehmensgröße, Rolle, Datenarten, Zielgruppe, NIS2-Status.
Fehlende Angaben werden deshalb konsequent als ``unknown`` geführt und
niemals als „nicht anwendbar" behandelt – sie erzeugen CONDITIONAL-Befunde
und verhindern eine Freigabe mit Status PASS.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

UNKNOWN = "unknown"
YES = "yes"
NO = "no"
TRISTATE = (YES, NO, UNKNOWN)

# Dateiendungen, bei denen eine Angabe als Pfad gemeint ist. Ohne diese
# Unterscheidung würde eine beschreibende Antwort („RoPA v4.2, Stand …")
# als fehlende Datei gewertet.
DOKUMENT_ENDUNGEN = (".pdf", ".md", ".doc", ".docx", ".odt", ".txt", ".rtf",
                     ".xls", ".xlsx", ".csv", ".zip", ".json", ".yml", ".yaml")


def _ist_pfadangabe(text: str) -> bool:
    """Ist die Angabe als Dateipfad gemeint – und nicht als Beschreibung?"""
    if " " in text or "," in text:
        return False
    return (text.startswith(("/", "./", "../", "~/"))
            or text.lower().endswith(DOKUMENT_ENDUNGEN))


@dataclass
class ScopeQuestion:
    key: str
    frage: str
    warum: str
    beeinflusst: list[str]


# Reihenfolge = Reihenfolge im generierten Fragebogen
QUESTIONS: list[ScopeQuestion] = [
    ScopeQuestion("betreiber_land", "In welchem Land sitzt der Verantwortliche?",
                  "Bestimmt anwendbares nationales Recht (z.B. TDDDG, DDG, BFSG).",
                  ["DSGVO", "TDDDG", "DDG", "BFSG"]),
    ScopeQuestion("zielmaerkte", "Welche Länder/Märkte werden adressiert?",
                  "Marktortprinzip der DSGVO und Sprach-/Rechtspflichten.",
                  ["DSGVO Art. 3", "Verbraucherrecht"]),
    ScopeQuestion("hosting_land", "In welchem Land/Region wird gehostet?",
                  "Grundlage für die Bewertung von Drittlandtransfers.",
                  ["DSGVO Kap. V"]),
    ScopeQuestion("zielgruppe", "B2C, B2B oder beides?",
                  "BFSG gilt für bestimmte B2C-Dienstleistungen; "
                  "Verbraucherschutzpflichten unterscheiden sich.",
                  ["BFSG", "Verbraucherrecht"]),
    ScopeQuestion("minderjaehrige", "Richtet sich das Angebot (auch) an Minderjährige?",
                  "Verschärfte Anforderungen an Einwilligung und Werbung.",
                  ["DSGVO Art. 8", "DSA"]),
    ScopeQuestion("mitarbeiterzahl", "Zahl der Beschäftigten?",
                  "Kleinstunternehmen sind bei BFSG-Dienstleistungen ausgenommen; "
                  "NIS2-Größenkriterien.",
                  ["BFSG", "NIS2"]),
    ScopeQuestion("jahresumsatz", "Jahresumsatz in Mio. EUR?",
                  "Größenkriterien für BFSG-Ausnahme und NIS2-Einstufung.",
                  ["BFSG", "NIS2"]),
    ScopeQuestion("branche", "Branche / Sektor?",
                  "NIS2 knüpft an Sektoren aus den Anlagen des BSIG an.",
                  ["NIS2"]),
    ScopeQuestion("nis2_status", "Besonders wichtige / wichtige Einrichtung nach BSIG?",
                  "Entscheidet, ob der Maßnahmenkatalog des § 30 BSIG verbindlich ist.",
                  ["NIS2 / § 30 BSIG"]),
    ScopeQuestion("kritis", "KRITIS-Betreiber?",
                  "Zusätzliche Nachweis- und Meldepflichten.",
                  ["BSIG"]),
    ScopeQuestion("datenarten", "Welche personenbezogenen Daten werden verarbeitet?",
                  "Bestimmt Rechtsgrundlage, DPIA-Relevanz und Schutzbedarf.",
                  ["DSGVO Art. 6, 9, 35"]),
    ScopeQuestion("art9_daten", "Werden besondere Kategorien nach Art. 9 DSGVO verarbeitet?",
                  "Gesundheits-, Biometrie-, Weltanschauungsdaten u.a. brauchen "
                  "eine zusätzliche Ausnahme.",
                  ["DSGVO Art. 9"]),
    ScopeQuestion("beschaeftigtendaten", "Werden Beschäftigtendaten verarbeitet?",
                  "Zusätzliche nationale Vorgaben (§ 26 BDSG-Kontext).",
                  ["BDSG"]),
    ScopeQuestion("zahlungsdaten", "Werden Zahlungen abgewickelt?",
                  "PCI-DSS-Kontext, erhöhte Sicherheitsanforderungen, "
                  "Skimming-Risiko im Checkout.",
                  ["PCI-DSS", "DSGVO Art. 32"]),
    ScopeQuestion("accounts", "Gibt es Benutzerkonten oder Logins?",
                  "Authentifizierung, Session-Sicherheit, Betroffenenrechte.",
                  ["OWASP ASVS", "DSGVO Art. 32"]),
    ScopeQuestion("admin_zugang_oeffentlich",
                  "Ist das Administrationsinterface aus dem Internet erreichbar?",
                  "Bestimmt, ob MFA für privilegierte Zugänge Blocker-Charakter hat.",
                  ["NIS2 § 30", "OWASP"]),
    ScopeQuestion("drittlandtransfer", "Werden Daten in Drittländer übermittelt?",
                  "Erfordert Transfermechanismus und ggf. Transfer Impact Assessment.",
                  ["DSGVO Kap. V"]),
    ScopeQuestion("dsa_rolle",
                  "Werden fremde Inhalte gespeichert oder öffentlich verbreitet "
                  "(Marktplatz, UGC, Bewertungen, Community)?",
                  "Entscheidet über die DSA-Vermittler-/Plattformrolle.",
                  ["DSA"]),
    ScopeQuestion("rolle",
                  "Welche Rolle hat die Website: eigener Shop, Marktplatz, "
                  "Hosting, Online-Plattform oder keine davon?",
                  "Der DSA gilt nur für Vermittlungs-, Hosting- und "
                  "Plattformdienste – nicht für einen Shop, der eigene Ware "
                  "verkauft.",
                  ["DSA"]),
    ScopeQuestion("ki_einsatz", "Wird KI eingesetzt (Chatbot, Empfehlungen, "
                                "Generierung, Agenten, Scoring)?",
                  "Löst AI-Act-Rollen- und Risikoklassifizierung aus.",
                  ["AI Act"]),
    ScopeQuestion("ki_rolle", "Rolle beim KI-Einsatz: Anbieter oder Betreiber?",
                  "Anbieter und Betreiber haben unterschiedliche Pflichten.",
                  ["AI Act"]),
    ScopeQuestion("ki_entscheidungen",
                  "Trifft die KI Entscheidungen mit Rechtswirkung oder "
                  "erheblicher Beeinträchtigung?",
                  "Relevanz für Art. 22 DSGVO und AI-Act-Hochrisiko-Einstufung.",
                  ["DSGVO Art. 22", "AI Act"]),
    ScopeQuestion("ki_agenten", "Darf die KI eigenständig Aktionen ausführen "
                                "(Tools, APIs, Bestellungen, E-Mails)?",
                  "Agentische Systeme brauchen serverseitige Autorisierung "
                  "und Freigabepunkte.",
                  ["OWASP Agentic"]),
    ScopeQuestion("ki_provider", "Welcher KI-Anbieter, welche Region?",
                  "Lieferketten-, Drittland- und Verfügbarkeitsrisiko.",
                  ["DSGVO Kap. V", "NIS2"]),
    ScopeQuestion("profiling", "Findet Profiling oder Scoring statt?",
                  "DPIA-Indikator, Informationspflichten, Werbebeschränkungen.",
                  ["DSGVO Art. 35", "DSA"]),
    ScopeQuestion("dpo", "Ist ein Datenschutzbeauftragter benannt?",
                  "Benennungspflicht nach Art. 37 DSGVO / § 38 BDSG.",
                  ["DSGVO Art. 37"]),
]

TRISTATE_KEYS = {
    "minderjaehrige", "nis2_status", "kritis", "art9_daten", "beschaeftigtendaten",
    "zahlungsdaten", "accounts", "admin_zugang_oeffentlich", "drittlandtransfer",
    "dsa_rolle", "ki_einsatz", "ki_entscheidungen", "ki_agenten", "profiling", "dpo",
}


@dataclass
class Scope:
    """Antworten auf den Scope-Fragebogen. Alles defaultet auf ``unknown``."""

    betreiber_land: str = UNKNOWN
    zielmaerkte: str = UNKNOWN
    hosting_land: str = UNKNOWN
    zielgruppe: str = UNKNOWN            # b2c | b2b | beides | unknown
    minderjaehrige: str = UNKNOWN
    mitarbeiterzahl: str = UNKNOWN
    jahresumsatz: str = UNKNOWN
    branche: str = UNKNOWN
    nis2_status: str = UNKNOWN
    kritis: str = UNKNOWN
    datenarten: str = UNKNOWN
    art9_daten: str = UNKNOWN
    beschaeftigtendaten: str = UNKNOWN
    zahlungsdaten: str = UNKNOWN
    accounts: str = UNKNOWN
    admin_zugang_oeffentlich: str = UNKNOWN
    drittlandtransfer: str = UNKNOWN
    dsa_rolle: str = UNKNOWN
    # eigener_shop | marktplatz | hosting | plattform | keine | unknown
    rolle: str = UNKNOWN
    ki_einsatz: str = UNKNOWN
    ki_rolle: str = UNKNOWN              # anbieter | betreiber | beides | unknown
    ki_entscheidungen: str = UNKNOWN
    ki_agenten: str = UNKNOWN
    ki_provider: str = UNKNOWN
    profiling: str = UNKNOWN
    dpo: str = UNKNOWN

    # Nachweise: Pfad, URL oder "vorhanden"/"nicht_vorhanden"
    evidence: dict[str, Any] = field(default_factory=dict)
    # formal akzeptierte Restrisiken: {"finding_id": "Begründung"}
    accepted_risks: dict[str, str] = field(default_factory=dict)
    # aus dem Crawl abgeleitete Antworten: {"key": {wert, confidence, belege}}
    inferred: dict[str, Any] = field(default_factory=dict)

    # ------------------------------------------------------------------
    @classmethod
    def load(cls, path: str | Path | None) -> "Scope":
        if not path:
            return cls()
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"Scope-Datei nicht gefunden: {p}")
        if yaml is None:  # pragma: no cover
            raise RuntimeError("PyYAML wird für Scope-Dateien benötigt")
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        known = {f.name for f in fields(cls)}
        clean: dict[str, Any] = {}
        for key, value in data.items():
            if key not in known or value is None:
                continue
            if isinstance(value, bool):
                value = YES if value else NO
            clean[key] = value if not isinstance(value, (int, float)) else str(value)
        scope = cls(**clean)
        scope.evidence = {k: v for k, v in (data.get("evidence") or {}).items()
                          if v is not None}
        scope.accepted_risks = dict(data.get("accepted_risks") or {})
        return scope

    def is_yes(self, key: str) -> bool:
        return str(getattr(self, key, UNKNOWN)).strip().lower() in ("yes", "ja", "true")

    def is_no(self, key: str) -> bool:
        return str(getattr(self, key, UNKNOWN)).strip().lower() in ("no", "nein", "false")

    def is_unknown(self, key: str) -> bool:
        value = str(getattr(self, key, UNKNOWN)).strip().lower()
        return value in ("", UNKNOWN, "unbekannt", "tbd", "?")

    def unknown_keys(self) -> list[str]:
        return [q.key for q in QUESTIONS if self.is_unknown(q.key)]

    def is_inferred(self, key: str) -> bool:
        return key in self.inferred

    def confidence_of(self, key: str) -> float:
        return float(self.inferred.get(key, {}).get("confidence", 1.0))

    def confirmed(self) -> "Scope":
        """Sicht ohne die aus dem Crawl abgeleiteten Werte.

        Für Blocker-Entscheidungen: eine Annahme aus dem Crawl darf eine
        Freigabe nicht verhindern, eine Aussage des
        Verantwortlichen schon.
        """
        import copy
        strikt = copy.copy(self)
        strikt.inferred = {}
        for key in self.inferred:
            setattr(strikt, key, UNKNOWN)
        return strikt

    def unbestaetigt(self, mindest_konfidenz: float = 0.6) -> list[str]:
        """Abgeleitete Angaben, die zu unsicher sind, um sie stehen zu lassen."""
        return [k for k, v in self.inferred.items()
                if float(v.get("confidence", 0)) < mindest_konfidenz]

    def confirmed_keys(self) -> list[str]:
        """Vom Menschen beantwortet – nicht abgeleitet."""
        return [q.key for q in QUESTIONS
                if not self.is_unknown(q.key) and not self.is_inferred(q.key)]

    def answered_ratio(self) -> float:
        return 1 - len(self.unknown_keys()) / len(QUESTIONS)

    def evidence_status(self, key: str) -> str:
        """Wie belastbar ist der hinterlegte Nachweis?

        ``missing``   nichts angegeben oder ausdrücklich verneint
        ``broken``    Pfad angegeben, Datei aber nicht auffindbar
        ``file``      Datei liegt vor
        ``linked``    URL hinterlegt
        ``declared``  Freitext oder true: Selbstauskunft ohne Artefakt
        """
        value = self.evidence.get(key)
        if value is None or value is False:
            return "missing"
        text = str(value).strip()
        if text.lower() in ("", "no", "nein", "false", "nicht_vorhanden", "offen",
                            "fehlt"):
            return "missing"
        if text.lower().startswith(("http://", "https://")):
            return "linked"
        if value is True or text.lower() in ("yes", "ja", "true", "vorhanden"):
            return "declared"
        if _ist_pfadangabe(text):
            return "file" if Path(text).exists() else "broken"
        # Freitext („RoPA v4.2, Stand 2026-06-30") ist eine Selbstauskunft.
        # Sie zählt als Nachweis, wird aber als solche ausgewiesen.
        return "declared"

    def has_evidence(self, key: str) -> bool:
        return self.evidence_status(key) in ("file", "linked", "declared")

    def evidence_detail(self, key: str) -> str:
        status = self.evidence_status(key)
        value = self.evidence.get(key)
        text = "" if value is None else str(value).strip()
        if status == "missing":
            return "nicht angegeben" if value is None else "als fehlend erklärt"
        if status == "linked":
            return f"verlinkt: {text}"
        if status == "file":
            return f"{text} (Datei gefunden)"
        if status == "broken":
            return f"{text} (DATEI FEHLT)"
        if value is True or text.lower() in ("yes", "ja", "true", "vorhanden"):
            return "als vorhanden erklärt (Selbstauskunft, kein Artefakt hinterlegt)"
        return f"{text} (Selbstauskunft, kein Artefakt hinterlegt)"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["unknown_count"] = len(self.unknown_keys())
        d["inferred_count"] = len(self.inferred)
        d["confirmed_count"] = len(self.confirmed_keys())
        d["answered_ratio"] = round(self.answered_ratio(), 2)
        return d


# Nachweise, die das Audit kennt: key -> (Titel, Rechtsgrundlage, wann erforderlich)
EVIDENCE_ITEMS: dict[str, dict[str, Any]] = {
    "ropa": {
        "titel": "Verzeichnis von Verarbeitungstätigkeiten (RoPA)",
        "frameworks": ["GDPR-Art-30"],
        "wann": "immer, wenn personenbezogene Daten verarbeitet werden",
        "titel_en": "Record of processing activities (RoPA)",
        "wann_en": "always, where personal data is processed",
        "severity": "high",
    },
    "dpia": {
        "titel": "Datenschutz-Folgenabschätzung",
        "frameworks": ["GDPR-Art-35"],
        "wann": "bei voraussichtlich hohem Risiko (Profiling, Art.-9-Daten, KI-Scoring)",
        "titel_en": "Data protection impact assessment",
        "wann_en": "where a high risk is likely (profiling, Art. 9 data, AI scoring)",
        "severity": "blocker",
    },
    "lia": {
        "titel": "Interessenabwägung (Legitimate Interest Assessment)",
        "frameworks": ["GDPR-Art-6-1-f"],
        "wann": "wenn eine Verarbeitung auf berechtigtem Interesse beruht",
        "titel_en": "Legitimate interest assessment",
        "wann_en": "where processing rests on legitimate interest",
        "severity": "high",
    },
    "dpa": {
        "titel": "Auftragsverarbeitungsverträge aller Dienstleister",
        "frameworks": ["GDPR-Art-28"],
        "wann": "sobald ein externer Dienstleister personenbezogene Daten verarbeitet",
        "titel_en": "Data processing agreements with all service providers",
        "wann_en": "as soon as an external provider processes personal data",
        "severity": "high",
    },
    "scc_tia": {
        "titel": "Standardvertragsklauseln und Transfer Impact Assessment",
        "frameworks": ["GDPR-Kap-V", "SCC-2021/914"],
        "wann": "bei Übermittlung in Drittländer ohne Angemessenheitsbeschluss",
        "titel_en": "Standard contractual clauses and transfer impact assessment",
        "wann_en": "for transfers to third countries without an adequacy decision",
        "severity": "high",
    },
    "consent_log": {
        "titel": "Consent-Protokoll / Nachweisführung",
        "frameworks": ["GDPR-Art-7-1"],
        "wann": "sobald Einwilligungen eingeholt werden",
        "titel_en": "Consent log / record of consents",
        "wann_en": "as soon as consents are collected",
        "severity": "high",
    },
    "loeschkonzept": {
        "titel": "Lösch- und Aufbewahrungskonzept",
        "frameworks": ["GDPR-Art-5-1-e"],
        "wann": "immer",
        "titel_en": "Deletion and retention policy",
        "wann_en": "always",
        "severity": "high",
    },
    "dsar_prozess": {
        "titel": "Prozess für Betroffenenrechte (getestet)",
        "frameworks": ["GDPR-Art-15-22"],
        "wann": "immer",
        "titel_en": "Process for data subject rights (tested)",
        "wann_en": "always",
        "severity": "high",
    },
    "incident_runbook": {
        "titel": "Incident-Response- und Meldeprozess (72 Stunden)",
        "frameworks": ["GDPR-Art-33", "NIS2-§32-BSIG"],
        "wann": "immer",
        "titel_en": "Incident response and notification process (72 hours)",
        "wann_en": "always",
        "severity": "high",
    },
    "isms": {
        "titel": "ISMS-Nachweis / Risikoregister",
        "frameworks": ["ISO-27001", "NIS2-§30-BSIG"],
        "wann": "bei NIS2-Pflicht oder vertraglicher Anforderung",
        "titel_en": "ISMS evidence / risk register",
        "wann_en": "where NIS2 applies or a contract requires it",
        "severity": "blocker",
    },
    "pentest": {
        "titel": "Penetrationstest oder Sicherheitsprüfung",
        "frameworks": ["GDPR-Art-32-1-d", "NIS2-§30-BSIG"],
        "wann": "vor der Verarbeitung bei relevanter Datenverarbeitung",
        "titel_en": "Penetration test or security review",
        "wann_en": "before processing, where relevant data processing takes place",
        "severity": "medium",
    },
    "sbom": {
        "titel": "SBOM / Software-Stückliste",
        "frameworks": ["NIS2-§30-BSIG", "OWASP-A03:2025"],
        "wann": "bei NIS2-Pflicht, sonst empfohlen",
        "titel_en": "SBOM / software bill of materials",
        "wann_en": "where NIS2 applies, otherwise recommended",
        "severity": "medium",
    },
    "ai_inventory": {
        "titel": "KI-Inventar / AI-BOM inkl. Modellversionen",
        "frameworks": ["AI-Act", "ISO-42001"],
        "wann": "sobald KI eingesetzt wird",
        "titel_en": "AI inventory / AI BOM including model versions",
        "wann_en": "as soon as AI is in use",
        "severity": "blocker",
    },
    "ai_classification": {
        "titel": "AI-Act-Klassifizierung je KI-Funktion",
        "frameworks": ["AI-Act-Art-6", "AI-Act-Annex-III"],
        "wann": "sobald KI eingesetzt wird",
        "titel_en": "AI Act classification per AI function",
        "wann_en": "as soon as AI is in use",
        "severity": "blocker",
    },
    "ai_redteam": {
        "titel": "KI-Red-Team-Bericht (Prompt Injection, RAG, Tools)",
        "frameworks": ["OWASP-GenAI-2026", "OWASP-AISVS-1.0"],
        "wann": "bei produktivem LLM-Einsatz",
        "titel_en": "AI red-team report (prompt injection, RAG, tools)",
        "wann_en": "where an LLM is in production use",
        "severity": "blocker",
    },
    "ai_impact": {
        "titel": "AI Impact Assessment",
        "frameworks": ["ISO-42005", "AI-Act"],
        "wann": "bei KI mit Wirkung auf Personen",
        "titel_en": "AI impact assessment",
        "wann_en": "for AI that affects people",
        "severity": "high",
    },
    "vendor_assessment": {
        "titel": "Lieferanten-/Vendor-Risikobewertung",
        "frameworks": ["NIS2-§30-BSIG", "GDPR-Art-28"],
        "wann": "bei externen Dienstleistern und KI-Providern",
        "titel_en": "Supplier / vendor risk assessment",
        "wann_en": "for external service providers and AI providers",
        "severity": "high",
    },
    "bfsg_erklaerung": {
        "titel": "Erklärung zur Barrierefreiheit",
        "frameworks": ["BFSG"],
        "wann": "bei erfassten B2C-Dienstleistungen",
        "titel_en": "Accessibility statement",
        "wann_en": "for B2C services that are covered",
        "severity": "high",
    },
    "dsa_prozess": {
        "titel": "Melde- und Abhilfeverfahren (Notice-and-Action)",
        "frameworks": ["DSA-Art-16"],
        "wann": "bei Hosting-/Plattformrolle",
        "titel_en": "Notice-and-action procedure",
        "wann_en": "for a hosting or platform role",
        "severity": "high",
    },
    "backup_restore": {
        "titel": "Getestetes Backup- und Wiederherstellungsverfahren",
        "frameworks": ["GDPR-Art-32-1-c", "NIS2-§30-BSIG"],
        "wann": "immer",
        "titel_en": "Tested backup and restore procedure",
        "wann_en": "always",
        "severity": "high",
    },
}


def template_yaml() -> str:
    """Erzeugt einen kommentierten Fragebogen zum Ausfüllen."""
    lines = [
        "# webaudit – Scope-Fragebogen für das Website-Audit",
        "#",
        "# Jede Frage ist mit 'yes', 'no' oder einem konkreten Wert zu beantworten.",
        "# 'unknown' bedeutet: das Audit kann keine Freigabe erteilen, sondern",
        "# meldet REVIEW_REQUIRED. Das ist Absicht – fehlender Scope ist kein 'nein'.",
        "",
    ]
    for q in QUESTIONS:
        lines.append(f"# {q.frage}")
        lines.append(f"#   Warum: {q.warum}")
        lines.append(f"#   Betrifft: {', '.join(q.beeinflusst)}")
        if q.key in TRISTATE_KEYS:
            lines.append(f"#   Erlaubt: yes | no | unknown")
        lines.append(f"{q.key}: {UNKNOWN}")
        lines.append("")
    lines += [
        "# ------------------------------------------------------------------",
        "# Nachweise. Am belastbarsten ist ein Pfad zur Datei oder eine URL.",
        "# Freitext oder true zaehlt als Selbstauskunft und wird im Report als",
        "# solche ausgewiesen. 'nicht_vorhanden' / false bedeutet: fehlt.",
        "evidence:",
    ]
    for key, item in EVIDENCE_ITEMS.items():
        lines.append(f"  # {item['titel']} – {', '.join(item['frameworks'])}")
        lines.append(f"  #   erforderlich: {item['wann']}")
        lines.append(f"  {key}: null")
    lines += [
        "",
        "# ------------------------------------------------------------------",
        "# Formal akzeptierte Restrisiken. Schlüssel = Befund-ID, Wert = Begründung",
        "# inkl. Freigebendem und Datum. Akzeptierte Befunde blockieren den",
        "# die Freigabe nicht mehr, bleiben aber im Report sichtbar.",
        "accepted_risks: {}",
        "#  sec.csp: \"Risiko akzeptiert bis 2026-10-01, Freigabe: M. Muster (CISO)\"",
        "",
    ]
    return "\n".join(lines)
