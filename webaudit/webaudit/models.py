"""Datenmodelle für webaudit."""
from __future__ import annotations

import dataclasses
import enum
from dataclasses import dataclass, field
from typing import Any


class Severity(enum.Enum):
    """Schweregrad eines Befunds.

    BLOCKER und CONDITIONAL steuern zusätzlich die Freigabeentscheidung:
    BLOCKER verhindert die Freigabe, CONDITIONAL bedeutet „Scope ungeklärt –
    Freigabe erst nach Klärung".
    """

    BLOCKER = ("blocker", 6, "Blocker", "Blocker")
    CRITICAL = ("critical", 5, "Kritisch", "Critical")
    HIGH = ("high", 4, "Hoch", "High")
    MEDIUM = ("medium", 3, "Mittel", "Medium")
    LOW = ("low", 2, "Niedrig", "Low")
    CONDITIONAL = ("conditional", 1.5, "Klärung nötig", "Needs clarification")
    INFO = ("info", 1, "Info", "Info")
    OK = ("ok", 0, "Bestanden")

    def __init__(self, key: str, weight: float, label_de: str,
                 label_en: str = ""):
        self.key = key
        self.weight = weight
        self.label_de = label_de
        self.label_en = label_en or label_de

    def label(self, sprache: str = "de") -> str:
        """Die Beschriftung in der gewünschten Sprache.

        `label_de` bleibt als Feld bestehen: Ergebnisdateien aelterer Laeufe
        und der Vergleich zweier Laeufe greifen darauf zu.
        """
        return self.label_en if sprache == "en" else self.label_de

    @classmethod
    def from_key(cls, key: str) -> "Severity":
        for member in cls:
            if member.key == key:
                return member
        raise ValueError(f"Unbekannte Severity: {key}")

    def __lt__(self, other: "Severity") -> bool:
        return self.weight < other.weight


class Category(enum.Enum):
    SECURITY = ("security", "Sicherheit", "security", "Security")
    AUTH = ("auth", "Authentifizierung & Zugriff", "security",
            "Authentication & access")
    CURRENCY = ("currency", "Aktualität / Entwicklungsstand", "currency",
                "Currency / development status")
    SEO = ("seo", "SEO", "visibility", "SEO")
    GEO_AI = ("geo_ai", "GEO – KI-Sichtbarkeit", "visibility",
              "GEO – AI visibility")
    GEO_LOCAL = ("geo_local", "GEO – Geo-Targeting / i18n", "visibility",
                 "GEO – geo-targeting / i18n")
    PERFORMANCE = ("performance", "Performance & Core Web Vitals", "visibility",
                   "Performance & Core Web Vitals")
    MOBILE = ("mobile", "Mobile Nutzbarkeit", "visibility", "Mobile usability")
    ACCESSIBILITY = ("accessibility", "Barrierefreiheit / BFSG", "legal",
                     "Accessibility / BFSG")
    BACKEND = ("backend", "Backend / Betrieb", "currency",
               "Backend / operations")
    PRIVACY = ("privacy", "Datenschutz / DSGVO", "legal",
               "Data protection / GDPR")
    CONSENT = ("consent", "Consent & TDDDG §25", "legal",
               "Consent & TDDDG § 25")
    LEGAL = ("legal", "Pflichtangaben & Informationspflichten", "legal",
             "Mandatory disclosures & information duties")
    NIS2 = ("nis2", "NIS2 / BSIG", "legal", "NIS2 / BSIG")
    DSA = ("dsa", "Digital Services Act", "legal", "Digital Services Act")
    AI_GOVERNANCE = ("ai_governance", "KI-Governance / AI Act", "ai",
                     "AI governance / AI Act")
    AI_SECURITY = ("ai_security", "KI-Sicherheit", "ai", "AI security")
    EVIDENCE = ("evidence", "Nachweise & Dokumentation", "evidence",
                "Evidence & documentation")

    def __init__(self, key: str, label_de: str, group: str = "security",
                 label_en: str = ""):
        self.key = key
        self.label_de = label_de
        self.label_en = label_en or label_de
        self.group = group

    def label(self, sprache: str = "de") -> str:
        return self.label_en if sprache == "en" else self.label_de

    @classmethod
    def from_key(cls, key: str) -> "Category":
        for member in cls:
            if member.key == key:
                return member
        raise ValueError(f"Unbekannte Kategorie: {key}")


@dataclass
class Finding:
    """Ein einzelner Prüfbefund."""

    id: str                        # stabile ID, z.B. "sec.csp.missing"
    title: str
    category: Category
    severity: Severity
    summary: str = ""              # was ist das Problem
    evidence: list[str] = field(default_factory=list)
    recommendation: str = ""       # was ist zu tun
    url: str | None = None
    effort_hours: tuple[float, float] = (0.5, 1.0)
    claude_fixable: bool = False   # kann Claude das automatisiert beheben?
    fix_prompt: str = ""           # Prompt-Baustein für die Automatisierung
    references: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    platform: str | None = None    # wordpress | woocommerce | shopify | generic
    # Werte, die in einem gebauten Titel oder Text stecken – etwa die Anzahl
    # gefundener Felder. Der deutsche Text setzt sie selbst ein (f-String);
    # die Uebersetzung in befundtexte.py braucht sie einzeln, weil sie den
    # fertigen Satz nicht mehr auseinandernehmen kann. Nur dynamische Befunde
    # fuellen das Feld, alle uebrigen bleiben leer.
    werte: dict = field(default_factory=dict)

    # --- Freigabe- und Compliance-Dimensionen -------------------------------
    frameworks: list[str] = field(default_factory=list)
    # z.B. ["GDPR-Art-7", "TDDDG-25", "OWASP-ASVS-5.0"]
    confidence: float = 0.9        # wie sicher ist die *Beobachtung* (nicht die Rechtsfolge)
    status: str = "observed"       # observed | evidenced | verified
    automated: bool = True         # maschinell festgestellt?
    manual_check: str = ""         # was ein Mensch zusätzlich prüfen muss
    evidence_required: list[str] = field(default_factory=list)
    blocks_golive: bool = False    # verhindert die Freigabe
    scope_dependent: bool = False  # gilt nur, wenn ein Scope-Merkmal zutrifft
    accepted: bool = False         # formal akzeptiertes Restrisiko

    # --- Einordnung (seit 1.20) ----------------------------------------------
    # befund       belegter Mangel: Note, Phasenplan, Umsetzungskosten
    # klaerung     offene Scope-Frage, genau eine je Rechtsgebiet
    # bedingt      Mangel nur, falls die Klärung „ja“ ergibt – sichtbar, aber
    #              nicht in Note und Kosten
    # manual_check von außen nicht prüfbar (Nachweise, Session-Handling):
    #              Checkliste, kein Schweregrad, nicht in Note und Kosten
    klasse: str = "befund"
    haengt_ab: str = ""            # Rechtsgebiet bei klaerung/bedingt
    # Ursache, nach der Befunde gebündelt werden (Block B), und die IDs der
    # Befunde, die im Hauptbefund aufgegangen sind
    root_cause: str = ""
    related_ids: list[str] = field(default_factory=list)

    @property
    def is_issue(self) -> bool:
        return self.severity not in (Severity.OK, Severity.INFO)

    @property
    def ist_befund(self) -> bool:
        """Zählt für Note, Phasenplan und Umsetzungskosten."""
        return self.is_issue and self.klasse == "befund"

    @property
    def needs_manual_review(self) -> bool:
        return bool(self.manual_check) or self.severity is Severity.CONDITIONAL

    def to_dict(self) -> dict[str, Any]:
        d = dataclasses.asdict(self)
        d["category"] = self.category.key
        d["severity"] = self.severity.key
        d["effort_hours"] = list(self.effort_hours)
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Finding":
        """Gegenstück zu to_dict – aus einem abgelegten Ergebnis.

        Unbekannte Schlüssel werden übergangen: Ein altes Archiv soll sich
        auch dann noch laden lassen, wenn das Modell inzwischen Felder
        dazubekommen hat.
        """
        felder = {f.name for f in dataclasses.fields(cls)}
        werte = {k: v for k, v in data.items() if k in felder}
        werte["category"] = Category.from_key(data["category"])
        werte["severity"] = Severity.from_key(data["severity"])
        # Zahlen so uebernehmen, wie sie im Archiv stehen: aus 1 darf beim
        # Laden keine 1.0 werden, sonst steht im Bericht "1.0–3.0 h".
        aufwand = data.get("effort_hours") or (0, 0)
        werte["effort_hours"] = (aufwand[0], aufwand[1])
        return cls(**werte)


@dataclass
class Page:
    """Eine abgerufene Seite."""

    url: str
    status: int
    headers: dict[str, str]
    html: str
    elapsed_ms: float
    bytes: int
    redirects: list[str] = field(default_factory=list)
    final_url: str = ""
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None and 200 <= self.status < 400


@dataclass
class TechStack:
    """Erkannter Technologie-Stack."""

    platform: str = "unknown"          # wordpress | shopify | generic ...
    platform_version: str | None = None
    ecommerce: str | None = None       # woocommerce | shopify | shopware ...
    ecommerce_version: str | None = None
    theme: str | None = None
    theme_version: str | None = None
    server: str | None = None
    php_version: str | None = None
    frameworks: dict[str, str | None] = field(default_factory=dict)
    libraries: dict[str, str | None] = field(default_factory=dict)
    plugins: dict[str, str | None] = field(default_factory=dict)
    cdn: str | None = None
    analytics: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    # Woher eine Version stammt (Komponente → readme | generator | asset |
    # bundle) und welche widersprechenden Werte verworfen wurden. Im Bericht
    # steht je Komponente genau eine Version.
    versionsquellen: dict[str, str] = field(default_factory=dict)
    versionskonflikte: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TechStack":
        felder = {f.name for f in dataclasses.fields(cls)}
        return cls(**{k: v for k, v in (data or {}).items() if k in felder})


@dataclass
class ScanResult:
    target: str
    started_at: str = ""
    finished_at: str = ""
    duration_s: float = 0.0
    stack: TechStack = field(default_factory=TechStack)
    findings: list[Finding] = field(default_factory=list)
    pages: list[str] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    gate: Any = None               # golive.Gate – nach dem Scan gesetzt

    def add(self, finding: Finding) -> Finding:
        self.findings.append(finding)
        return finding

    def by_category(self, category: Category) -> list[Finding]:
        return [f for f in self.findings if f.category is category]

    @property
    def issues(self) -> list[Finding]:
        return [f for f in self.findings if f.is_issue]

    @property
    def befunde(self) -> list[Finding]:
        """Belegte Mängel – Grundlage für Note und Umsetzungskosten."""
        return [f for f in self.findings if f.ist_befund]

    def nach_klasse(self, klasse: str) -> list[Finding]:
        return [f for f in self.findings if f.klasse == klasse
                and f.severity is not Severity.OK]

    @property
    def blockers(self) -> list[Finding]:
        return [f for f in self.findings if f.blocks_golive and not f.accepted]

    @property
    def open_questions(self) -> list[Finding]:
        return [f for f in self.findings if f.severity is Severity.CONDITIONAL]

    def find(self, finding_id: str) -> Finding | None:
        return next((f for f in self.findings if f.id == finding_id), None)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ScanResult":
        ergebnis = cls(
            target=data.get("target", ""),
            started_at=data.get("started_at", ""),
            finished_at=data.get("finished_at", ""),
            duration_s=float(data.get("duration_s") or 0.0),
            stack=TechStack.from_dict(data.get("stack") or {}),
            pages=list(data.get("pages") or []),
            meta=dict(data.get("meta") or {}),
            errors=list(data.get("errors") or []),
        )
        ergebnis.findings = [Finding.from_dict(f) for f in data.get("findings") or []]
        return ergebnis

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration_s": round(self.duration_s, 2),
            "stack": self.stack.to_dict(),
            "pages": self.pages,
            "meta": self.meta,
            "errors": self.errors,
            "findings": [f.to_dict() for f in self.findings],
        }
