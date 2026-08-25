"""Punkt 5: Automatisierter Behebungs-Projektplan für Claude.

Erzeugt aus den Befunden ein ausführbares Arbeitspaket:

  claude-fixes/
    PROJEKTPLAN.md     – Projektplan mit Rollen, Gates, Ablauf
    CLAUDE.md          – Projektkontext, den Claude Code beim Start liest
    tasks.json         – maschinenlesbare Aufgabenliste (sortiert, mit Gates)
    prompts/<id>.md    – ein vollständiger Arbeitsauftrag je Befund
    .mcp.json          – Vorschlag für die benötigten Konnektoren
    run.sh             – Runner, der die Aufgaben der Reihe nach abarbeitet
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .models import Category, Finding, ScanResult, Severity
from .roadmap import PHASES, assign_phase

# ---------------------------------------------------------------- Konnektoren
CONNECTORS = {
    "wordpress": [
        {
            "name": "filesystem",
            "zweck": "Zugriff auf das ausgecheckte Theme-/Plugin-Repository, "
                     "damit Claude Code Änderungen direkt im Quellcode vornimmt.",
            "typ": "MCP (offiziell)",
            "config": {"command": "npx",
                       "args": ["-y", "@modelcontextprotocol/server-filesystem",
                                "./"]},
            "pflicht": True,
        },
        {
            "name": "github",
            "zweck": "Branch je Maßnahme, Pull Request, Review, CI-Status. "
                     "Sorgt dafür, dass keine Änderung ungeprüft live geht.",
            "typ": "MCP (offiziell)",
            "config": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-github"],
                       "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": "${GITHUB_TOKEN}"}},
            "pflicht": True,
        },
        {
            "name": "wp-cli-bridge",
            "zweck": "WP-CLI auf dem Staging-System ausführen (Updates, "
                     "Datenbank-Suchen/Ersetzen, Cache-Flush, Site-Health). "
                     "Als schlanker eigener MCP-Server oder abgesicherter "
                     "SSH-Wrapper mit Kommando-Allowlist umsetzen.",
            "typ": "Eigenentwicklung (klein)",
            "config": {"command": "./scripts/wp-cli-mcp.sh",
                       "env": {"WP_SSH_HOST": "${STAGING_HOST}",
                               "WP_PATH": "${STAGING_PATH}"}},
            "pflicht": True,
        },
    ],
    "shopify": [
        {
            "name": "shopify-dev-mcp",
            "zweck": "Offizieller Shopify-MCP-Server: Liquid-/Admin-API-Doku, "
                     "GraphQL-Schema-Validierung, Theme-Best-Practices.",
            "typ": "MCP (offiziell)",
            "config": {"command": "npx", "args": ["-y", "@shopify/dev-mcp@latest"]},
            "pflicht": True,
        },
        {
            "name": "filesystem",
            "zweck": "Zugriff auf das per `shopify theme pull` ausgecheckte Theme.",
            "typ": "MCP (offiziell)",
            "config": {"command": "npx",
                       "args": ["-y", "@modelcontextprotocol/server-filesystem", "./"]},
            "pflicht": True,
        },
        {
            "name": "github",
            "zweck": "Theme-Versionierung, PR-Workflow, Deploy über GitHub-Action "
                     "mit Shopify CLI.",
            "typ": "MCP (offiziell)",
            "config": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-github"],
                       "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": "${GITHUB_TOKEN}"}},
            "pflicht": True,
        },
    ],
    "generic": [
        {
            "name": "filesystem",
            "zweck": "Zugriff auf das Projekt-Repository.",
            "typ": "MCP (offiziell)",
            "config": {"command": "npx",
                       "args": ["-y", "@modelcontextprotocol/server-filesystem", "./"]},
            "pflicht": True,
        },
        {
            "name": "github",
            "zweck": "Branches, Pull Requests, CI.",
            "typ": "MCP (offiziell)",
            "config": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-github"],
                       "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": "${GITHUB_TOKEN}"}},
            "pflicht": True,
        },
    ],
}

OPTIONAL_CONNECTORS = [
    {
        "name": "webaudit",
        "zweck": "Dieses Audit-Tool selbst als Konnektor: nach jeder Maßnahme "
                 "erneut scannen und prüfen, ob der Befund verschwunden ist. "
                 "`webaudit mcp` startet den mitgelieferten MCP-Server.",
        "typ": "In diesem Paket enthalten",
        "config": {"command": "webaudit", "args": ["mcp"]},
        "pflicht": True,
    },
    {
        "name": "playwright",
        "zweck": "Automatisierte Regressionstests der Kernflows (Startseite, "
                 "Produktseite, Warenkorb, Checkout) nach jeder Änderung.",
        "typ": "MCP (offiziell)",
        "config": {"command": "npx", "args": ["-y", "@playwright/mcp@latest"]},
        "pflicht": False,
    },
    {
        "name": "sentry",
        "zweck": "Fehler nach dem Deployment sofort erkennen – wichtigstes "
                 "Abbruchkriterium für automatische Rollouts.",
        "typ": "MCP (offiziell)",
        "config": {"url": "https://mcp.sentry.dev/mcp"},
        "pflicht": False,
    },
    {
        "name": "slack",
        "zweck": "Statusmeldungen und Freigabe-Anfragen in den Projektkanal.",
        "typ": "MCP (offiziell)",
        "config": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-slack"],
                   "env": {"SLACK_BOT_TOKEN": "${SLACK_BOT_TOKEN}"}},
        "pflicht": False,
    },
]

# Befunde, die niemals ohne menschliche Freigabe ausgerollt werden dürfen
GATE_PATTERNS = [
    (r"^consent\.", "Consent-Änderungen betreffen Rechtspflichten – "
                    "Freigabe durch Datenschutz"),
    (r"^legal\.", "Rechtstexte nur nach juristischer Prüfung veröffentlichen"),
    (r"^ai\.", "KI-Änderungen: Freigabe durch Datenschutz und Fachbereich"),
    (r"^evid\.", "Nachweise sind Dokumente der Organisation – "
                 "Entwurf ja, Freigabe durch die Fachfunktion"),
    (r"^nis2\.|^dsa\.", "Regulatorische Einstufung: juristische Freigabe"),
    (r"^auth\.", "Änderungen an der Authentifizierung können Nutzer aussperren"),
    (r"^cur\.(wp|woo)\.", "Kern-/Shop-Update: Staging-Test und Freigabe zwingend"),
    (r"^cur\.php\.eol", "PHP-Migration: Infrastruktur-Änderung mit Ausfallrisiko"),
    (r"^expo\.", "Zugangsdaten-Rotation und Löschungen nur nach Rücksprache"),
    (r"^sec\.csp", "CSP kann Funktionen brechen – erst Report-Only, dann scharf"),
    (r"^privacy\.", "Rechtliche Bewertung erforderlich"),
    (r"^backend\.wp\.(many_admins|default_admin)", "Benutzerkonten: Freigabe nötig"),
]


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def needs_gate(finding: Finding) -> str | None:
    for pattern, reason in GATE_PATTERNS:
        if re.match(pattern, finding.id):
            return reason
    if finding.severity in (Severity.BLOCKER, Severity.CRITICAL):
        return "Kritischer Befund – Vier-Augen-Prinzip"
    return None


def build_tasks(result: ScanResult) -> list[dict]:
    tasks: list[dict] = []
    order = {p["key"]: i for i, p in enumerate(PHASES)}
    for finding in result.issues:
        if not finding.claude_fixable:
            continue
        phase = assign_phase(finding)
        tasks.append({
            "id": finding.id,
            "slug": _slug(finding.id),
            "title": finding.title,
            "phase": phase,
            "phase_order": order[phase],
            "severity": finding.severity.key,
            "category": finding.category.key,
            "url": finding.url or result.target,
            "hours_min": finding.effort_hours[0],
            "hours_max": finding.effort_hours[1],
            "gate": needs_gate(finding),
            "verify": f"webaudit scan {result.target} --expect-resolved {finding.id}",
            "prompt_file": f"prompts/{_slug(finding.id)}.md",
        })
    weight = {"blocker": 6, "critical": 5, "high": 4, "medium": 3,
              "low": 2, "conditional": 1.5, "info": 1, "ok": 0}
    tasks.sort(key=lambda t: (t["phase_order"], -weight.get(t["severity"], 0)))
    return tasks


def _prompt_body(finding: Finding, result: ScanResult) -> str:
    stack = result.stack
    evidence = "\n".join(f"- {e}" for e in finding.evidence) or "- (keine)"
    refs = "\n".join(f"- {r}" for r in finding.references) or "- (keine)"
    gate = needs_gate(finding)
    frameworks = ", ".join(finding.frameworks) or "–"
    manual = f"\n## Zusätzlich manuell zu prüfen\n{finding.manual_check}\n" \
        if finding.manual_check else ""
    needed = ("\n## Erforderliche Nachweise\n"
              + "\n".join(f"- {e}" for e in finding.evidence_required) + "\n") \
        if finding.evidence_required else ""
    blocker = ("\n> **Dieser Befund blockiert die Freigabe.** Er ist vor der "
               "Freigabe zu schließen.\n") if finding.blocks_golive else ""
    return f"""# Arbeitsauftrag: {finding.title}

**Befund-ID:** `{finding.id}`
**Zielsystem:** {result.target}
**Plattform:** {stack.platform}{f" / {stack.ecommerce}" if stack.ecommerce else ""}
**Schweregrad:** {finding.severity.label_de}
**Kategorie:** {finding.category.label_de}
**Normbezug:** {frameworks}
**Beobachtungssicherheit:** {finding.confidence:.0%} · **Status:** {finding.status}
**Geschätzter Aufwand:** {finding.effort_hours[0]}–{finding.effort_hours[1]} h
{blocker}
## Problem
{finding.summary}

## Belege aus dem Scan
{evidence}

## Fachliche Empfehlung
{finding.recommendation or "–"}
{manual}{needed}
## Auftrag
{finding.fix_prompt}

## Arbeitsweise (verbindlich)
1. Arbeite **ausschließlich auf Staging**. Kein direkter Zugriff auf Produktion.
2. Lege vor der ersten Änderung einen Branch an: `fix/{_slug(finding.id)}`.
3. Ändere nur, was für diesen Befund nötig ist – keine Sammel-Commits.
4. Dokumentiere jede Änderung im Commit mit Bezug auf die Befund-ID.
5. Führe nach der Änderung die Verifikation aus:
   `webaudit scan {result.target} --expect-resolved {finding.id}`
6. Öffne einen Pull Request mit Vorher/Nachher-Beleg und Rollback-Hinweis.
7. Wenn du unsicher bist oder eine Änderung Kundendaten, Zahlungsflüsse oder
   Zugangsdaten berührt: **abbrechen und Rückfrage stellen**.

## Freigabe
{("⚠️ **Manuelle Freigabe erforderlich:** " + gate) if gate else
 "Automatischer Rollout nach grünem Verifikations-Scan zulässig."}

## Referenzen
{refs}
"""


def _claude_md(result: ScanResult, tasks: list[dict]) -> str:
    stack = result.stack
    return f"""# Projektkontext – Automatisierte Behebung {result.target}

Dieses Verzeichnis enthält Arbeitsaufträge, die aus einem webaudit-Scan vom
{result.started_at[:10]} erzeugt wurden.

## System
- **Ziel:** {result.target}
- **Plattform:** {stack.platform}{f" / {stack.ecommerce}" if stack.ecommerce else ""}
- **Version:** {stack.platform_version or "unbekannt"}
- **Theme:** {stack.theme or "unbekannt"}
- **Server:** {stack.server or "unbekannt"}{f", PHP {stack.php_version}" if stack.php_version else ""}

## Grundregeln
1. **Niemals direkt auf Produktion arbeiten.** Alle Änderungen laufen über
   Staging und einen Pull Request.
2. **Ein Befund = ein Branch = ein PR.** Keine gebündelten Änderungen.
3. **Vor jeder Änderung Backup prüfen** (Dateien und Datenbank).
4. **Nach jeder Änderung verifizieren** mit
   `webaudit scan {result.target} --expect-resolved <befund-id>`.
5. **Bei Zweifeln stoppen.** Lieber eine Rückfrage als ein kaputter Checkout.
6. Änderungen an Zahlungsflüssen, Kundendaten, DNS oder Zugangsdaten sind
   **immer** freigabepflichtig.

## Kernflows, die nach jeder Änderung funktionieren müssen
- Startseite lädt mit Status 200
- Kategorie-/Kollektionsseite mit Produkten
- Produktdetailseite inkl. Varianten
- In den Warenkorb legen
- Checkout bis zur Zahlungsauswahl
- Kontakt-/Newsletterformular absenden
- Login im Kundenkonto

## Aufgaben
{len(tasks)} automatisierbare Aufgaben, sortiert nach Phase und Schweregrad –
siehe `tasks.json` und `prompts/`.
"""


def _projektplan(result: ScanResult, tasks: list[dict], plan: dict,
                 connectors: list[dict]) -> str:
    by_phase: dict[str, list[dict]] = {}
    for t in tasks:
        by_phase.setdefault(t["phase"], []).append(t)

    lines = [
        f"# Projektplan: automatisierte Behebung – {result.target}",
        "",
        f"Erstellt aus dem webaudit-Scan vom {result.started_at[:10]}.",
        "",
        "## Zielbild",
        "",
        "Die im Audit gefundenen Mängel werden nicht per Ticket-Ping-Pong "
        "abgearbeitet, sondern als Kette aus vorbereiteten Arbeitsaufträgen, die "
        "Claude Code über die unten genannten Konnektoren weitgehend selbstständig "
        "umsetzt. Der Mensch entscheidet, prüft und gibt frei – die Ausführung, "
        "Dokumentation und Verifikation laufen automatisiert.",
        "",
        "## Rollen",
        "",
        "| Rolle | Verantwortung |",
        "|---|---|",
        "| Auftraggeber (Marketing) | Priorisierung, Freigabe von Gates, Abnahme |",
        "| Technischer Ansprechpartner | Staging-Zugang, Deployment-Freigabe, Rollback |",
        "| Claude Code (Agent) | Umsetzung, Tests, PR-Erstellung, Verifikationsscan |",
        "| Reviewer | Code-Review der PRs, Vier-Augen-Prinzip bei kritischen Änderungen |",
        "",
        "## Voraussetzungen (Woche 0)",
        "",
        "1. Staging-Umgebung, die der Produktion entspricht (Daten anonymisiert).",
        "2. Git-Repository für Theme/Plugins/Custom-Code – ohne Versionierung "
        "keine sichere Automatisierung.",
        "3. Backup- und Rollback-Verfahren dokumentiert und **einmal getestet**.",
        "4. Zugangsdaten in einem Secret-Store, nicht in Dateien.",
        "5. Konnektoren eingerichtet (siehe unten) und mit einem Testlauf geprüft.",
        "",
        "## Benötigte Konnektoren",
        "",
        "| Konnektor | Typ | Zweck | Status |",
        "|---|---|---|---|",
    ]
    for c in connectors:
        lines.append(f"| `{c['name']}` | {c['typ']} | {c['zweck']} | "
                     f"{'**erforderlich**' if c['pflicht'] else 'optional'} |")

    lines += [
        "",
        "Die fertige Konfiguration liegt in `.mcp.json`. Platzhalter `${...}` "
        "vor dem ersten Lauf mit echten Werten aus dem Secret-Store belegen.",
        "",
        "## Ablauf je Aufgabe",
        "",
        "```",
        "  Aufgabe aus tasks.json",
        "        │",
        "        ├─ Branch anlegen (fix/<befund-id>)",
        "        ├─ Änderung auf Staging umsetzen",
        "        ├─ Kernflow-Tests (Playwright)",
        "        ├─ Verifikationsscan: webaudit --expect-resolved <id>",
        "        │        └─ rot? → zurück zur Umsetzung (max. 2 Versuche, dann Eskalation)",
        "        ├─ Pull Request mit Vorher/Nachher-Beleg",
        "        ├─ [Gate] menschliche Freigabe, falls markiert",
        "        └─ Merge & Deployment → Nachkontrolle nach 24 h",
        "```",
        "",
        "## Phasen",
        "",
    ]

    for phase_def in PHASES:
        key = phase_def["key"]
        phase_tasks = by_phase.get(key, [])
        phase_obj = next((p for p in plan["phases"] if p.key == key), None)
        if not phase_tasks and not (phase_obj and phase_obj.items):
            continue
        lines += [
            f"### {phase_def['name']} ({phase_def['window']})",
            "",
            phase_def["goal"],
            "",
        ]
        if phase_obj:
            lines += [
                f"**Aufwand gesamt:** {phase_obj.hours_min:.0f}–{phase_obj.hours_max:.0f} h · "
                f"**Kostenindikation:** {phase_obj.cost_min:,.0f}–{phase_obj.cost_max:,.0f} "
                f"{plan['currency']}".replace(",", "."),
                "",
            ]
        if phase_tasks:
            lines += ["| # | Aufgabe | Schwere | Aufwand | Freigabe nötig |",
                      "|---|---|---|---|---|"]
            for i, t in enumerate(phase_tasks, 1):
                lines.append(
                    f"| {i} | {t['title']} | {t['severity']} | "
                    f"{t['hours_min']:.1f}–{t['hours_max']:.1f} h | "
                    f"{'ja – ' + t['gate'] if t['gate'] else 'nein'} |")
            lines.append("")
        manual = [i for i in (phase_obj.items if phase_obj else [])
                  if not i.finding.claude_fixable]
        if manual:
            lines += ["**Manuell zu erledigen (nicht automatisierbar):**", ""]
            lines += [f"- {i.finding.title}" for i in manual]
            lines.append("")

    auto = plan["automation"]
    lines += [
        "## Wirtschaftlichkeit",
        "",
        f"- Automatisierbare Befunde: **{auto['count']} von {len(result.issues)}** "
        f"({auto['share']} %)",
        f"- Darin gebundener Aufwand: bis zu **{auto['hours_max']:.0f} h**",
        f"- Erwartete Einsparung durch Automatisierung "
        f"(≈{auto['discount']:.0%} der betroffenen Positionen): "
        f"**bis {auto['savings_max']:,.0f} {plan['currency']}**".replace(",", "."),
        "",
        "Die Einsparung entsteht nicht dadurch, dass niemand mehr hinschaut, "
        "sondern dadurch, dass Recherche, Umsetzung, Dokumentation und "
        "Nachkontrolle nicht mehr manuell erfolgen. Review und Freigabe bleiben "
        "beim Menschen.",
        "",
        "## Abbruchkriterien",
        "",
        "Der automatisierte Lauf stoppt sofort, wenn:",
        "",
        "- ein Kernflow-Test fehlschlägt,",
        "- die Fehlerrate im Monitoring nach dem Deployment steigt,",
        "- eine Änderung Zahlungs- oder Kundendaten berühren würde,",
        "- zwei Korrekturversuche für denselben Befund erfolglos bleiben.",
        "",
        "## Betrieb nach Projektende",
        "",
        "- Wöchentlicher automatischer Scan mit Diff zum Vorlauf",
        "- Monatlicher Update-Zyklus (Staging → Test → Produktion)",
        "- Quartalsweiser Vollreport an die Geschäftsführung",
        "",
    ]
    return "\n".join(lines)


def _runner(tasks: list[dict], target: str) -> str:
    return f"""#!/usr/bin/env bash
# Automatisierte Abarbeitung der Audit-Befunde für {target}
# Voraussetzung: Claude Code CLI installiert und .mcp.json konfiguriert.
#
# Empfohlener erster Lauf:  DRY_RUN=1 ./run.sh
set -euo pipefail

DRY_RUN="${{DRY_RUN:-0}}"
TASKS="$(dirname "$0")/tasks.json"
TARGET="{target}"

jq -c '.[]' "$TASKS" | while read -r task; do
  id=$(echo "$task"      | jq -r '.id')
  title=$(echo "$task"   | jq -r '.title')
  prompt=$(echo "$task"  | jq -r '.prompt_file')
  gate=$(echo "$task"    | jq -r '.gate // empty')

  echo ""
  echo "=============================================================="
  echo "  $id – $title"
  echo "=============================================================="

  if [ -n "$gate" ]; then
    echo "  ⚠  Freigabe erforderlich: $gate"
    read -r -p "  Fortfahren? [j/N] " answer
    [ "$answer" = "j" ] || {{ echo "  übersprungen"; continue; }}
  fi

  if [ "$DRY_RUN" = "1" ]; then
    echo "  (Dry-Run) würde ausführen: claude -p < $prompt"
    continue
  fi

  claude -p "$(cat "$(dirname "$0")/$prompt")" \\
    --permission-mode acceptEdits \\
    --allowedTools "Read,Edit,Write,Bash,mcp__github,mcp__filesystem" \\
    || {{ echo "  ✗ Aufgabe fehlgeschlagen – Abbruch"; exit 1; }}

  echo "  → Verifikation"
  webaudit scan "$TARGET" --expect-resolved "$id" || {{
    echo "  ✗ Befund weiterhin vorhanden – manuelle Prüfung nötig"
    exit 1
  }}
  echo "  ✓ erledigt"
done

echo ""
echo "Alle Aufgaben abgearbeitet. Abschluss-Scan:"
webaudit scan "$TARGET" --out ./nachher-report
"""


def generate(result: ScanResult, plan: dict, out_dir: str | Path) -> dict:
    out = Path(out_dir) / "claude-fixes"
    (out / "prompts").mkdir(parents=True, exist_ok=True)

    tasks = build_tasks(result)
    platform = result.stack.platform if result.stack.platform in CONNECTORS else "generic"
    connectors = CONNECTORS[platform] + OPTIONAL_CONNECTORS

    for finding in result.issues:
        if not finding.claude_fixable:
            continue
        (out / "prompts" / f"{_slug(finding.id)}.md").write_text(
            _prompt_body(finding, result), encoding="utf-8")

    (out / "tasks.json").write_text(
        json.dumps(tasks, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "CLAUDE.md").write_text(_claude_md(result, tasks), encoding="utf-8")
    (out / "PROJEKTPLAN.md").write_text(
        _projektplan(result, tasks, plan, connectors), encoding="utf-8")
    (out / ".mcp.json").write_text(json.dumps(
        {"mcpServers": {c["name"]: c["config"] for c in connectors}},
        indent=2, ensure_ascii=False), encoding="utf-8")
    runner = out / "run.sh"
    runner.write_text(_runner(tasks, result.target), encoding="utf-8")
    runner.chmod(0o755)

    return {
        "dir": str(out),
        "tasks": tasks,
        "connectors": connectors,
        "task_count": len(tasks),
        "gated": len([t for t in tasks if t["gate"]]),
        # Die Titel und die Befunde selbst: Der Bericht setzt den Titel in
        # seiner Sprache, "manual" bleibt der deutsche Wortlaut fuer alles,
        # was den Plan direkt liest (tasks.json, PROJEKTPLAN.md).
        "manual": [f.title for f in result.issues if not f.claude_fixable],
        "manual_findings": [f for f in result.issues if not f.claude_fixable],
    }
