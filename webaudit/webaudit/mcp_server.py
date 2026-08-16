"""Minimaler MCP-Server (stdio), damit Claude webaudit direkt aufrufen kann.

Start:  webaudit mcp

Konfiguration in .mcp.json:
    { "mcpServers": { "webaudit": { "command": "webaudit", "args": ["mcp"] } } }

Bereitgestellte Werkzeuge:
    scan_website     – vollständiger Scan, liefert Zusammenfassung + Befunde
    verify_finding   – prüft, ob ein konkreter Befund behoben ist
    list_findings    – Befunde eines gespeicherten JSON-Reports filtern
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from . import __version__, scoring
from .config import Config
from .roadmap import build as build_roadmap
from .roadmap import to_dict as roadmap_to_dict
from .scanner import scan

PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "scan_website",
        "description": "Prüft eine Webanwendung auf Sicherheitsprobleme, veraltete "
                       "Komponenten sowie SEO- und GEO-Optimierung und liefert "
                       "Scores, Befunde und einen Phasenplan mit Kostenindikation.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "URL oder Domain"},
                "max_pages": {"type": "integer", "default": 12},
                "categories": {
                    "type": "array", "items": {"type": "string"},
                    "description": "Optional filtern: security, currency, seo, "
                                   "geo_ai, geo_local, performance, accessibility, "
                                   "privacy, backend",
                },
                "min_severity": {
                    "type": "string",
                    "enum": ["critical", "high", "medium", "low", "info"],
                    "default": "low",
                },
                "external_intel": {"type": "boolean", "default": True},
            },
            "required": ["url"],
        },
    },
    {
        "name": "verify_finding",
        "description": "Prüft nach einer Korrektur, ob ein konkreter Befund "
                       "(z.B. sec.hsts) noch besteht. Liefert resolved=true/false.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "finding_id": {"type": "string"},
            },
            "required": ["url", "finding_id"],
        },
    },
    {
        "name": "list_findings",
        "description": "Liest einen gespeicherten webaudit-JSON-Report und gibt "
                       "die Befunde gefiltert zurück.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "report_path": {"type": "string"},
                "category": {"type": "string"},
                "min_severity": {"type": "string", "default": "low"},
                "only_automatable": {"type": "boolean", "default": False},
            },
            "required": ["report_path"],
        },
    },
]

WEIGHT = {"critical": 5, "high": 4, "medium": 3, "low": 2, "info": 1, "ok": 0}


def _run_scan(args: dict[str, Any]) -> dict[str, Any]:
    cfg = Config()
    cfg.max_pages = int(args.get("max_pages", 12))
    cfg.check_external_intel = bool(args.get("external_intel", True))
    result = scan(args["url"], cfg)
    summary = scoring.summarize(result)
    plan = build_roadmap(result, cfg.rates)

    threshold = WEIGHT.get(args.get("min_severity", "low"), 2)
    categories = args.get("categories")
    findings = [
        {
            "id": f.id, "title": f.title, "severity": f.severity.key,
            "category": f.category.key, "summary": f.summary,
            "evidence": f.evidence[:5], "recommendation": f.recommendation,
            "effort_hours": list(f.effort_hours), "claude_fixable": f.claude_fixable,
            "fix_prompt": f.fix_prompt, "url": f.url,
        }
        for f in result.issues
        if WEIGHT[f.severity.key] >= threshold
        and (not categories or f.category.key in categories)
    ]
    return {
        "target": result.target,
        "scanned_at": result.started_at,
        "stack": result.stack.to_dict(),
        "summary": summary,
        "roadmap": roadmap_to_dict(plan),
        "findings": findings,
        "errors": result.errors,
    }


def _verify(args: dict[str, Any]) -> dict[str, Any]:
    cfg = Config()
    cfg.max_pages = 5
    result = scan(args["url"], cfg)
    hit = next((f for f in result.issues if f.id == args["finding_id"]), None)
    return {
        "finding_id": args["finding_id"],
        "resolved": hit is None,
        "detail": "Befund nicht mehr nachweisbar" if hit is None
                  else f"Befund besteht weiterhin: {hit.title}",
        "evidence": hit.evidence[:5] if hit else [],
    }


def _list(args: dict[str, Any]) -> dict[str, Any]:
    data = json.loads(Path(args["report_path"]).read_text(encoding="utf-8"))
    findings = data.get("result", data).get("findings", [])
    threshold = WEIGHT.get(args.get("min_severity", "low"), 2)
    out = [
        f for f in findings
        if WEIGHT.get(f["severity"], 0) >= threshold
        and (not args.get("category") or f["category"] == args["category"])
        and (not args.get("only_automatable") or f.get("claude_fixable"))
    ]
    return {"count": len(out), "findings": out}


HANDLERS = {"scan_website": _run_scan, "verify_finding": _verify,
            "list_findings": _list}


def _respond(msg_id: Any, result: Any = None, error: dict | None = None) -> None:
    payload: dict[str, Any] = {"jsonrpc": "2.0", "id": msg_id}
    if error:
        payload["error"] = error
    else:
        payload["result"] = result
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def serve() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        method, msg_id = msg.get("method"), msg.get("id")

        if method == "initialize":
            _respond(msg_id, {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "webaudit", "version": __version__},
            })
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            _respond(msg_id, {"tools": TOOLS})
        elif method == "tools/call":
            params = msg.get("params", {})
            name = params.get("name")
            handler = HANDLERS.get(name)
            if not handler:
                _respond(msg_id, error={"code": -32601,
                                        "message": f"Unbekanntes Werkzeug: {name}"})
                continue
            try:
                data = handler(params.get("arguments", {}) or {})
                _respond(msg_id, {"content": [{
                    "type": "text",
                    "text": json.dumps(data, ensure_ascii=False, indent=2),
                }]})
            except Exception as exc:
                _respond(msg_id, {"content": [{"type": "text",
                                               "text": f"Fehler: {exc}"}],
                                  "isError": True})
        elif msg_id is not None:
            _respond(msg_id, error={"code": -32601,
                                    "message": f"Unbekannte Methode: {method}"})
    return 0
