"""Freigabe-Gate: aus Befunden, Scope und Nachweisen eine Freigabeentscheidung.

    FREIGEGEBEN = PASS
      nur wenn
        keine BLOCKER offen
        UND alle Pflicht-Scope-Fragen beantwortet
        UND alle HIGH-Findings behoben oder formal akzeptiert
        UND erforderliche manuelle Evidenzen vorhanden
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .controls import (MIN_BLOCKER_CONFIDENCE, blocker_reason, frameworks_for,
                       would_block)
from .models import Finding, ScanResult, Severity
from .scope import Scope

PASS = "PASS"
REVIEW = "REVIEW_REQUIRED"
BLOCKED = "BLOCKED"

VERDICT_LABEL = {
    PASS: "Freigegeben",
    REVIEW: "Freigabe nur nach manueller Prüfung",
    BLOCKED: "Freigabe blockiert",
}
VERDICT_COLOR = {PASS: "#16a34a", REVIEW: "#ca8a04", BLOCKED: "#dc2626"}


@dataclass
class Gate:
    verdict: str = REVIEW
    blockers: list[Finding] = field(default_factory=list)
    high: list[Finding] = field(default_factory=list)
    conditionals: list[Finding] = field(default_factory=list)
    accepted: list[Finding] = field(default_factory=list)
    open_scope: list[str] = field(default_factory=list)
    inferred: list[dict] = field(default_factory=list)
    unconfirmed: list[str] = field(default_factory=list)
    missing_evidence: list[dict] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    manual_reviews: list[Finding] = field(default_factory=list)

    @property
    def label(self) -> str:
        return VERDICT_LABEL[self.verdict]

    @property
    def color(self) -> str:
        return VERDICT_COLOR[self.verdict]

    def to_dict(self) -> dict:
        return {
            "verdict": self.verdict,
            "label": self.label,
            "reasons": self.reasons,
            "blockers": [f.id for f in self.blockers],
            "high_open": [f.id for f in self.high],
            "conditionals": [f.id for f in self.conditionals],
            "accepted": [f.id for f in self.accepted],
            "open_scope_questions": self.open_scope,
            "inferred_scope": [dict(i) for i in self.inferred],
            "unconfirmed_scope": self.unconfirmed,
            "missing_evidence": [e["key"] for e in self.missing_evidence],
            "manual_reviews": [f.id for f in self.manual_reviews],
        }

    @classmethod
    def from_dict(cls, data: dict, result: ScanResult) -> "Gate":
        """Gegenstück zu to_dict.

        Die Listen halten nur Befund-IDs; die Objekte kommen aus dem bereits
        geladenen Ergebnis. Fehlt eine ID – etwa weil ein Befund umbenannt
        wurde –, wird sie übergangen statt das Laden abzubrechen.
        """
        def befunde(schluessel: str) -> list[Finding]:
            treffer = []
            for fid in data.get(schluessel) or []:
                gefunden = result.find(fid)
                if gefunden is not None:
                    treffer.append(gefunden)
            return treffer

        gate = cls(verdict=data.get("verdict", REVIEW))
        gate.reasons = list(data.get("reasons") or [])
        gate.blockers = befunde("blockers")
        gate.high = befunde("high_open")
        gate.conditionals = befunde("conditionals")
        gate.accepted = befunde("accepted")
        gate.manual_reviews = befunde("manual_reviews")
        gate.open_scope = list(data.get("open_scope_questions") or [])
        gate.unconfirmed = list(data.get("unconfirmed_scope") or [])
        # Aeltere Archive halten hier nur die Schluessel. Fehlende Felder
        # werden ergaenzt, damit der Report auch aus so einem Archiv rendert.
        gate.inferred = []
        for eintrag in data.get("inferred_scope") or []:
            if isinstance(eintrag, str):
                eintrag = {"key": eintrag}
            gate.inferred.append({"key": eintrag.get("key", "?"),
                                  "wert": eintrag.get("wert", "–"),
                                  "confidence": eintrag.get("confidence", 0.0),
                                  "belege": eintrag.get("belege", []),
                                  **eintrag})
        from .scope import EVIDENCE_ITEMS
        gate.missing_evidence = [
            {"key": k, "titel": EVIDENCE_ITEMS.get(k, {}).get("titel", k)}
            for k in data.get("missing_evidence") or []]
        return gate


def annotate(result: ScanResult, scope: Scope) -> None:
    """Reichert alle Befunde um Normbezüge, Blocker-Status und Akzeptanz an.

    Blocker werden ausschließlich gegen **bestätigte** Scope-Angaben vergeben.
    Was nur aus dem Crawl abgeleitet wurde, erzeugt stattdessen den Hinweis
    „wird zum Blocker, sobald bestätigt“.
    """
    strikt = scope.confirmed()
    for finding in result.findings:
        if not finding.frameworks:
            finding.frameworks = frameworks_for(finding.id)

        if finding.id in scope.accepted_risks:
            finding.accepted = True
            note = scope.accepted_risks[finding.id]
            if note and note not in finding.evidence:
                finding.evidence.append(f"Formal akzeptiert: {note}")

        if finding.severity in (Severity.OK, Severity.INFO):
            continue

        if finding.accepted:
            continue

        # Nur belegte Mängel können die Freigabe blockieren
        if finding.klasse != "befund":
            continue

        reason = blocker_reason(finding, strikt)
        if reason:
            finding.blocks_golive = True
            finding.severity = Severity.BLOCKER
            if reason not in finding.evidence:
                finding.evidence.insert(0, f"Blocker: {reason}")
            continue

        # Regel würde greifen, aber Beobachtung oder Scope-Angabe sind noch
        # nicht belastbar genug. Das wird ausgewiesen, statt es zu schlucken.
        latent = would_block(finding, scope)
        if not latent:
            continue
        if finding.confidence < MIN_BLOCKER_CONFIDENCE:
            hint = (f"Wird zum Blocker, sobald die Beobachtung bestätigt "
                    f"ist (aktuell nur {finding.confidence:.0%} Sicherheit): {latent}")
        else:
            hint = (f"Wird zum Blocker, sobald die aus dem Crawl "
                    f"abgeleitete Scope-Angabe bestätigt ist: {latent}")
        if hint not in finding.manual_check:
            finding.manual_check = (finding.manual_check + " " + hint).strip()


def evaluate(result: ScanResult, scope: Scope) -> Gate:
    """Berechnet die Freigabeentscheidung. `annotate` muss vorher gelaufen sein."""
    from .scope import EVIDENCE_ITEMS

    gate = Gate()
    gate.blockers = [f for f in result.findings
                     if f.blocks_golive and not f.accepted]
    gate.accepted = [f for f in result.findings if f.accepted]
    # Nachweise zaehlen hier nicht mit: Sie sind von aussen nicht pruefbar und
    # stehen als Checkliste im Report.
    gate.high = [f for f in result.findings
                 if f.severity in (Severity.HIGH, Severity.CRITICAL)
                 and not f.accepted and f.klasse == "befund"]
    gate.conditionals = [f for f in result.findings
                         if f.klasse == "klaerung" and not f.accepted]
    gate.manual_reviews = [f for f in result.findings
                           if f.needs_manual_review and f.is_issue]
    gate.open_scope = scope.unknown_keys()
    gate.inferred = [dict(v, key=k) for k, v in scope.inferred.items()]
    gate.unconfirmed = scope.unbestaetigt()
    gate.missing_evidence = [
        {"key": f.id.removeprefix("evid."),
         "titel": EVIDENCE_ITEMS.get(f.id.removeprefix("evid."), {}).get("titel", f.title)}
        for f in result.findings
        if f.id.startswith("evid.") and f.is_issue and not f.accepted
    ]

    if gate.blockers:
        gate.verdict = BLOCKED
        gate.reasons.append(
            f"{len(gate.blockers)} Blocker offen: "
            + ", ".join(f.title for f in gate.blockers[:5])
            + (" …" if len(gate.blockers) > 5 else ""))
        return gate

    if gate.open_scope:
        gate.verdict = REVIEW
        n = len(gate.open_scope)
        gate.reasons.append(
            f"{n} Scope-{'Frage' if n == 1 else 'Fragen'} unbeantwortet – ohne "
            f"diese Angaben lässt sich die Anwendbarkeit von BFSG, NIS2, DSA "
            f"und AI Act nicht bestimmen.")
    if gate.high:
        gate.verdict = REVIEW
        n = len(gate.high)
        gate.reasons.append(
            f"{n} {'Befund mit hoher Priorität ist' if n == 1 else 'Befunde mit hoher Priorität sind'}"
            f" weder behoben noch formal akzeptiert.")
    if gate.missing_evidence:
        # Bewusst ohne Einfluss auf das Urteil: Ein Scanner sieht nicht, ob ein
        # Dokument existiert. Der Hinweis nennt die Checkliste, mehr nicht.
        n = len(gate.missing_evidence)
        gate.reasons.append(
            f"Hinweis, ohne Einfluss auf dieses Urteil: "
            f"{n} Nachweis{'' if n == 1 else 'e'} der Checkliste "
            f"{'ist' if n == 1 else 'sind'} nicht hinterlegt – "
            + ", ".join(e["titel"] for e in gate.missing_evidence[:4])
            + (" …" if len(gate.missing_evidence) > 4 else "")
            + ". Ob sie vorliegen, kann von aussen niemand feststellen.")
    if gate.unconfirmed:
        gate.verdict = REVIEW
        n = len(gate.unconfirmed)
        gate.reasons.append(
            f"{n} aus dem Crawl abgeleitete Scope-{'Angabe ist' if n == 1 else 'Angaben sind'} "
            f"zu unsicher und {'muss' if n == 1 else 'müssen'} bestätigt werden: "
            + ", ".join(gate.unconfirmed))
    if gate.conditionals:
        gate.verdict = REVIEW
        n = len(gate.conditionals)
        gate.reasons.append(
            f"{n} {'Kontrolle ist' if n == 1 else 'Kontrollen sind'} "
            f"scope-abhängig und {'braucht' if n == 1 else 'brauchen'} eine "
            f"fachliche Entscheidung.")

    if not gate.reasons:
        gate.verdict = PASS
        gate.reasons.append(
            "Keine Blocker, keine offenen Scope-Fragen, keine unbehandelten "
            "Hochrisiko-Befunde, alle erforderlichen Nachweise vorhanden.")
        if gate.inferred:
            gate.reasons.append(
                f"{len(gate.inferred)} Scope-Angaben wurden aus dem Crawl "
                f"abgeleitet und sind im Anhang mit Beleg ausgewiesen – sie "
                f"gelten als Annahme, nicht als Zusicherung.")
        if gate.accepted:
            gate.reasons.append(
                f"{len(gate.accepted)} Restrisiken wurden formal akzeptiert und "
                f"bleiben dokumentiert.")
    return gate


def status_of(finding: Finding) -> str:
    """OBSERVED / EVIDENCED / VERIFIED – siehe Evidenzmodell."""
    return finding.status.upper()


def summary_counts(result: ScanResult) -> dict[str, int]:
    return {
        "blocker": len([f for f in result.findings
                        if f.severity is Severity.BLOCKER]),
        "conditional": len([f for f in result.findings
                            if f.severity is Severity.CONDITIONAL]),
        "manual": len([f for f in result.findings if f.needs_manual_review]),
        "automated": len([f for f in result.findings if f.automated]),
    }
