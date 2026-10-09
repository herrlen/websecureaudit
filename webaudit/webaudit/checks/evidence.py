"""Dokumentarische Nachweise.

Ein Crawler kann feststellen, *dass* ein Drittanbieter kontaktiert wird –
nicht, ob dafür ein Auftragsverarbeitungsvertrag existiert. Diese Kontrollen
sind deshalb bewusst nicht automatisierbar: sie prüfen, ob der jeweilige
Nachweis hinterlegt wurde, und heben den Befund-Status von OBSERVED auf
EVIDENCED.
"""
from __future__ import annotations

from ..context import Context
from ..models import Category, Finding, Severity
from ..scope import EVIDENCE_ITEMS

E = Category.EVIDENCE

SEVERITY_MAP = {
    "blocker": Severity.HIGH,   # Blocker-Status vergibt golive.annotate()
    "high": Severity.HIGH,
    "medium": Severity.MEDIUM,
    "low": Severity.LOW,
}

# Wann ist ein Nachweis überhaupt erforderlich?
REQUIRED_WHEN = {
    "ropa": lambda ctx: True,
    "loeschkonzept": lambda ctx: True,
    "dsar_prozess": lambda ctx: True,
    "incident_runbook": lambda ctx: True,
    "backup_restore": lambda ctx: True,
    "dpa": lambda ctx: bool(ctx.extra.get("third_party")),
    # SCC und TIA nur für Anbieter ohne DPF-Zertifizierung
    "scc_tia": lambda ctx: (not ctx.scope.is_no("drittlandtransfer")
                            and ctx.extra.get("transfer_ohne_dpf", True)),
    # Auch ohne CMP: Einwilligungspflichtige Dienste brauchen einen Nachweis.
    # Bis 1.19 hieß es dann „nicht erforderlich“ – neben „Kein Nachweis über
    # erteilte Einwilligungen“ (HOCH) im selben Bericht.
    "consent_log": lambda ctx: bool(ctx.extra.get("cmp")
                                    or ctx.extra.get("einwilligung_noetig")),
    "lia": lambda ctx: True,
    "dpia": lambda ctx: (ctx.scope.is_yes("art9_daten")
                         or ctx.scope.is_yes("profiling")
                         or ctx.scope.is_yes("ki_entscheidungen")
                         or ctx.scope.is_yes("minderjaehrige")),
    "isms": lambda ctx: ctx.scope.is_yes("nis2_status") or ctx.scope.is_yes("kritis"),
    "pentest": lambda ctx: not ctx.scope.is_no("accounts"),
    "sbom": lambda ctx: ctx.scope.is_yes("nis2_status"),
    "ai_inventory": lambda ctx: _ai(ctx),
    "ai_classification": lambda ctx: _ai(ctx),
    "ai_redteam": lambda ctx: _ai(ctx),
    "ai_impact": lambda ctx: _ai(ctx) and not ctx.scope.is_no("ki_entscheidungen"),
    "vendor_assessment": lambda ctx: bool(ctx.extra.get("third_party")),
    "bfsg_erklaerung": lambda ctx: str(ctx.scope.zielgruppe).lower() in
                                   ("b2c", "beides"),
    "dsa_prozess": lambda ctx: ctx.scope.is_yes("dsa_rolle"),
}


def _ai(ctx: Context) -> bool:
    detected = ctx.extra.get("ai_detected") or {}
    return (ctx.scope.is_yes("ki_einsatz")
            or bool(detected.get("providers") or detected.get("widgets")
                    or detected.get("frameworks")))


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for key, item in EVIDENCE_ITEMS.items():
        required = REQUIRED_WHEN.get(key, lambda ctx: True)(ctx)
        have = ctx.scope.has_evidence(key)
        detail = ctx.scope.evidence_detail(key)

        if have:
            zustand = ctx.scope.evidence_status(key)
            selbstauskunft = zustand == "declared"
            out.append(Finding(
                id=f"evid.{key}.ok", category=E, severity=Severity.OK,
                title=(f"Nachweis erklärt: {item['titel']}" if selbstauskunft
                       else f"Nachweis vorhanden: {item['titel']}"),
                werte={"titel": item.get("titel_en", item["titel"]),
                       "wann": item.get("wann_en", item["wann"]),
                       "detail": detail, "schluessel": key,
                       "variante": "erklaert" if selbstauskunft
                       else "vorhanden"},
                summary=f"Hinterlegt als: {detail}",
                frameworks=list(item["frameworks"]),
                effort_hours=(0, 0), automated=False,
                status="declared" if selbstauskunft else "evidenced",
                manual_check=("Selbstauskunft ohne hinterlegtes Artefakt. Für die "
                              "Rechenschaftspflicht das Dokument anfordern und "
                              "unter `evidence." + key + "` als Pfad oder URL "
                              "hinterlegen."
                              if selbstauskunft else
                              "Inhaltliche Prüfung auf Aktualität und "
                              "Vollständigkeit bleibt Aufgabe der Fachfunktion.")))
            continue

        if not required:
            out.append(Finding(
                id=f"evid.{key}.na", category=E, severity=Severity.INFO,
                title=f"Nachweis derzeit nicht erforderlich: {item['titel']}",
                werte={"titel": item.get("titel_en", item["titel"]),
                       "wann": item.get("wann_en", item["wann"])},
                summary=f"Erforderlich {item['wann']}. Nach aktuellem Scope "
                        f"nicht einschlägig – bei Scope-Änderung neu bewerten.",
                frameworks=list(item["frameworks"]), effort_hours=(0, 0),
                automated=False, scope_dependent=True))
            continue

        severity = SEVERITY_MAP.get(item["severity"], Severity.MEDIUM)
        out.append(Finding(
            id=f"evid.{key}", category=E, severity=severity,
            title=f"Nachweis fehlt: {item['titel']}",
            werte={"titel": item.get("titel_en", item["titel"]),
                   "wann": item.get("wann_en", item["wann"]),
                   "schluessel": key},
            summary=f"Erforderlich {item['wann']}. Diese Anforderung lässt sich "
                    f"technisch nicht von außen prüfen – ohne hinterlegten "
                    f"Nachweis bleibt die Rechenschaftspflicht offen.",
            evidence=[f"Status: {detail}"],
            frameworks=list(item["frameworks"]),
            recommendation=f"{item['titel']} erstellen bzw. beibringen und im "
                           f"Scope-File unter `evidence.{key}` hinterlegen.",
            effort_hours=(4.0, 24.0), tags=["pm"], automated=False,
            confidence=1.0, status="observed",
            evidence_required=[key],
            manual_check=f"Dokument anfordern, auf Aktualität prüfen und "
                         f"unter `evidence.{key}` verlinken.",
            claude_fixable=True,
            fix_prompt=f"Erstelle einen Entwurf für: {item['titel']} "
                       f"({', '.join(item['frameworks'])}). Leite Inhalte aus dem "
                       f"Scan-Ergebnis ab (erkannte Dienste, Datenflüsse, "
                       f"Technologie-Stack) und markiere alle Stellen, die die "
                       f"Fachabteilung ergänzen muss."))
    return out
