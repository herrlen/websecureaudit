"""Datenmodelle für webaudit."""
from __future__ import annotations

import dataclasses
import enum
from dataclasses import dataclass, field
from typing import Any


class Severity(enum.Enum):
    """Schweregrad eines Befunds.

    BLOCKER und CONDITIONAL steuern zusätzlich die Go-Live-Entscheidung:
    BLOCKER verhindert die Freigabe, CONDITIONAL bedeutet „Scope ungeklärt –
    Freigabe erst nach Klärung".
    """

    BLOCKER = ("blocker", 6, "Go-Live-Blocker")
    CRITICAL = ("critical", 5, "Kritisch")
    HIGH = ("high", 4, "Hoch")
    MEDIUM = ("medium", 3, "Mittel")
    LOW = ("low", 2, "Niedrig")
    CONDITIONAL = ("conditional", 1.5, "Klärung nötig")
    INFO = ("info", 1, "Info")
    OK = ("ok", 0, "Bestanden")

    def __init__(self, key: str, weight: float, label_de: str):
        self.key = key
        self.weight = weight
        self.label_de = label_de

    @classmethod
    def from_key(cls, key: str) -> "Severity":
        for member in cls:
            if member.key == key:
                return member
        raise ValueError(f"Unbekannte Severity: {key}")

    def __lt__(self, other: "Severity") -> bool:
        return self.weight < other.weight


class Category(enum.Enum):
    SECURITY = ("security", "Sicherheit", "security")
    AUTH = ("auth", "Authentifizierung & Zugriff", "security")
    CURRENCY = ("currency", "Aktualität / Entwicklungsstand", "currency")
    SEO = ("seo", "SEO", "visibility")
    GEO_AI = ("geo_ai", "GEO – KI-Sichtbarkeit", "visibility")
    GEO_LOCAL = ("geo_local", "GEO – Geo-Targeting / i18n", "visibility")
    PERFORMANCE = ("performance", "Performance & Core Web Vitals", "visibility")
    ACCESSIBILITY = ("accessibility", "Barrierefreiheit / BFSG", "legal")
    BACKEND = ("backend", "Backend / Betrieb", "currency")
    PRIVACY = ("privacy", "Datenschutz / DSGVO", "legal")
    CONSENT = ("consent", "Consent & TDDDG §25", "legal")
    LEGAL = ("legal", "Pflichtangaben & Informationspflichten", "legal")
    NIS2 = ("nis2", "NIS2 / BSIG", "legal")
    DSA = ("dsa", "Digital Services Act", "legal")
    AI_GOVERNANCE = ("ai_governance", "KI-Governance / AI Act", "ai")
    AI_SECURITY = ("ai_security", "KI-Sicherheit", "ai")
    EVIDENCE = ("evidence", "Nachweise & Dokumentation", "evidence")

    def __init__(self, key: str, label_de: str, group: str = "security"):
        self.key = key
        self.label_de = label_de
        self.group = group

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

    # --- Go-Live-/Compliance-Dimensionen -------------------------------
    frameworks: list[str] = field(default_factory=list)
    # z.B. ["GDPR-Art-7", "TDDDG-25", "OWASP-ASVS-5.0"]
    confidence: float = 0.9        # wie sicher ist die *Beobachtung* (nicht die Rechtsfolge)
    status: str = "observed"       # observed | evidenced | verified
    automated: bool = True         # maschinell festgestellt?
    manual_check: str = ""         # was ein Mensch zusätzlich prüfen muss
    evidence_required: list[str] = field(default_factory=list)
    blocks_golive: bool = False    # verhindert die Produktionsfreigabe
    scope_dependent: bool = False  # gilt nur, wenn ein Scope-Merkmal zutrifft
    accepted: bool = False         # formal akzeptiertes Restrisiko

    @property
    def is_issue(self) -> bool:
        return self.severity not in (Severity.OK, Severity.INFO)

    @property
    def needs_manual_review(self) -> bool:
        return bool(self.manual_check) or self.severity is Severity.CONDITIONAL

    def to_dict(self) -> dict[str, Any]:
        d = dataclasses.asdict(self)
        d["category"] = self.category.key
        d["severity"] = self.severity.key
        d["effort_hours"] = list(self.effort_hours)
        return d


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

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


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
    def blockers(self) -> list[Finding]:
        return [f for f in self.findings if f.blocks_golive and not f.accepted]

    @property
    def open_questions(self) -> list[Finding]:
        return [f for f in self.findings if f.severity is Severity.CONDITIONAL]

    def find(self, finding_id: str) -> Finding | None:
        return next((f for f in self.findings if f.id == finding_id), None)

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
