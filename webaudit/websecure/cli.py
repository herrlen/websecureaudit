"""Kommandozeile: websecure check|rules|baseline|init."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .rules import (MANUAL_RULES, RULES, SEVERITY_LABEL, SEVERITY_ORDER,
                    by_id, groups)
from .scanner import Report, read_baseline, scan, write_baseline

__version__ = "1.0.0"

C = {"critical": "\033[1;91m", "high": "\033[93m", "medium": "\033[33m",
     "low": "\033[94m", "ok": "\033[92m", "dim": "\033[2m", "bold": "\033[1m",
     "reset": "\033[0m"}
ICON = {"critical": "⛔", "high": "🟠", "medium": "🟡", "low": "🔵"}


def col(text: str, key: str) -> str:
    if not sys.stdout.isatty():
        return text
    return f"{C.get(key, '')}{text}{C['reset']}"


# ------------------------------------------------------------------- Ausgabe
def render_text(report: Report, verbose: bool = False) -> str:
    out: list[str] = []
    counts = report.counts
    letter, label = report.grade

    out.append("")
    out.append(col("  websecure – Sicherheitsstatus", "bold"))
    out.append(col("  " + "─" * 64, "dim"))
    out.append(f"  Projekt   {report.root}")
    out.append(f"  Dateien   {report.files_scanned} geprüft, "
               f"{report.files_skipped} übersprungen "
               f"({report.duration_s:.1f}s)")
    farbe = ("ok" if letter in "AB" else "medium" if letter == "C" else "critical")
    out.append(f"  Status    {col(f'{report.score}/100  Note {letter} – {label}', farbe)}")
    out.append(col("  " + "─" * 64, "dim"))
    out.append("  " + "   ".join(
        col(f"{ICON[s]} {counts[s]} {SEVERITY_LABEL[s].lower()}", s)
        for s in ("critical", "high", "medium", "low")))
    if report.suppressed or report.baselined:
        out.append(col(f"  ({report.suppressed} unterdrückt, "
                       f"{report.baselined} in Baseline)", "dim"))
    out.append("")

    if not report.findings:
        out.append(col("  Keine Regelverstöße gefunden.", "ok"))
        out.append("")
    else:
        aktuelle_gruppe = None
        for f in report.findings:
            if f.rule.group != aktuelle_gruppe:
                aktuelle_gruppe = f.rule.group
                out.append(col(f"  ── {aktuelle_gruppe} " + "─" * (60 - len(aktuelle_gruppe)), "dim"))
            ort = f"{f.path}:{f.line}" if f.line else f.path
            out.append(f"  {ICON[f.rule.severity]} {col(f.rule.id, f.rule.severity)}"
                       f"  {f.rule.title}")
            out.append(col(f"      {ort}", "dim"))
            if f.excerpt and f.line:
                out.append(col(f"      │ {f.excerpt[:110]}", "dim"))
            if verbose:
                out.append(f"      Warum: {f.rule.why}")
                out.append(f"      Fix:   {f.rule.fix}")
            out.append("")

    manual = [m for m in MANUAL_RULES]
    out.append(col("  Nicht automatisch prüfbar – bitte selbst bestätigen:", "bold"))
    for rid, titel, sev, _ in manual:
        out.append(f"    ☐ {col(rid, sev)}  {titel}")
    out.append("")
    if report.findings and not verbose:
        out.append(col("  Details mit -v, Erklärung einer Regel mit "
                       "`websecure rules WS-201`.", "dim"))
        out.append("")
    return "\n".join(out)


def render_markdown(report: Report) -> str:
    letter, label = report.grade
    counts = report.counts
    L = [f"# Sicherheitsstatus – {Path(report.root).name}", "",
         f"**{report.score}/100 · Note {letter} – {label}**", "",
         f"{report.files_scanned} Dateien geprüft · "
         f"⛔ {counts['critical']} kritisch · 🟠 {counts['high']} hoch · "
         f"🟡 {counts['medium']} mittel · 🔵 {counts['low']} niedrig", ""]
    if report.baselined:
        L += [f"_{report.baselined} bekannte Funde aus der Baseline ausgeblendet._", ""]

    if report.findings:
        aktuelle = None
        for f in report.findings:
            if f.rule.group != aktuelle:
                aktuelle = f.rule.group
                L += [f"## {aktuelle}", ""]
            ort = f"`{f.path}:{f.line}`" if f.line else f"`{f.path}`"
            L += [f"### {ICON[f.rule.severity]} {f.rule.id} · {f.rule.title}", "",
                  f"{ort}", ""]
            if f.excerpt and f.line:
                L += ["```", f.excerpt[:200], "```", ""]
            L += [f"**Warum:** {f.rule.why}", "",
                  f"**Fix:** {f.rule.fix}", ""]
            if f.rule.audit_id:
                L += [f"_Entspricht im Live-Audit: `{f.rule.audit_id}`_", ""]
    else:
        L += ["Keine Regelverstöße gefunden.", ""]

    L += ["## Manuell zu bestätigen", "",
          "| ID | Regel | Beschreibung |", "|---|---|---|"]
    for rid, titel, sev, beschreibung in MANUAL_RULES:
        L.append(f"| {rid} | {titel} | {beschreibung} |")
    L.append("")
    return "\n".join(L)


def render_rules_markdown() -> str:
    """Regelkatalog als Markdown – Quelle für den Katalogteil von WEBSECURE.md."""
    L: list[str] = []
    for gruppe in groups():
        L += [f"### {gruppe}", ""]
        for rule in [r for r in RULES if r.group == gruppe]:
            L += [f"#### {rule.id} · {rule.title}",
                  "",
                  f"**Schwere:** {SEVERITY_LABEL[rule.severity]}"
                  + (f" · **Live-Audit:** `{rule.audit_id}`" if rule.audit_id else ""),
                  "",
                  f"**Warum:** {rule.why}", "",
                  f"**Fix:** {rule.fix}", ""]
            if rule.example_bad or rule.example_good:
                L.append("```")
                if rule.example_bad:
                    L.append(f"✗  {rule.example_bad}")
                if rule.example_good:
                    L.append(f"✓  {rule.example_good}")
                L += ["```", ""]
    return "\n".join(L)


# ------------------------------------------------------------------ Kommandos
def cmd_check(args) -> int:
    baseline = read_baseline(args.baseline) if args.baseline else set()
    rules = RULES
    if args.only:
        wanted = {r.strip().upper() for r in args.only.split(",")}
        rules = [r for r in RULES if r.id in wanted or r.group in wanted]
        if not rules:
            print(f"Keine Regel passt zu: {args.only}", file=sys.stderr)
            return 2
    if args.skip:
        unwanted = {r.strip().upper() for r in args.skip.split(",")}
        rules = [r for r in rules if r.id not in unwanted]

    try:
        report = scan(args.path, rules=rules, baseline=baseline,
                      extra_ignores=args.ignore)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    elif args.format == "md":
        print(render_markdown(report))
    else:
        print(render_text(report, verbose=args.verbose))

    if args.out:
        Path(args.out).write_text(
            render_markdown(report) if str(args.out).endswith(".md")
            else json.dumps(report.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8")

    if args.fail_on == "never":
        return 0
    schwelle = SEVERITY_ORDER[args.fail_on]
    if any(SEVERITY_ORDER[f.rule.severity] >= schwelle for f in report.findings):
        return 1
    return 0


def cmd_rules(args) -> int:
    if args.format == "md":
        print(render_rules_markdown())
        return 0
    if args.rule_id:
        rule = by_id(args.rule_id.upper())
        if not rule:
            print(f"Unbekannte Regel: {args.rule_id}", file=sys.stderr)
            return 2
        print()
        print(col(f"  {rule.id} · {rule.title}", "bold"))
        print(f"  Schwere:  {SEVERITY_LABEL[rule.severity]}")
        print(f"  Gruppe:   {rule.group}")
        print(f"  Dateien:  {', '.join(rule.globs)}")
        if rule.audit_id:
            print(f"  Live-Audit: {rule.audit_id}")
        print()
        print(f"  Warum:  {rule.why}")
        print()
        print(f"  Fix:    {rule.fix}")
        if rule.example_bad:
            print()
            print(col(f"  ✗ {rule.example_bad}", "critical"))
        if rule.example_good:
            print(col(f"  ✓ {rule.example_good}", "ok"))
        print()
        return 0

    print()
    for gruppe in groups():
        print(col(f"  {gruppe}", "bold"))
        for rule in [r for r in RULES if r.group == gruppe]:
            print(f"    {col(rule.id, rule.severity)}  "
                  f"{SEVERITY_LABEL[rule.severity]:<8} {rule.title}")
        print()
    print(col("  Manuell zu bestätigen", "bold"))
    for rid, titel, sev, _ in MANUAL_RULES:
        print(f"    {col(rid, sev)}  {SEVERITY_LABEL[sev]:<8} {titel}")
    print()
    return 0


def cmd_baseline(args) -> int:
    report = scan(args.path)
    n = write_baseline(report, args.out)
    print(f"{n} bestehende Funde als Baseline gespeichert: {args.out}")
    print("Neue Funde erscheinen ab sofort wieder. Baseline regelmäßig abbauen.")
    return 0


HOOK = """#!/usr/bin/env bash
# .git/hooks/pre-commit – von `websecure init` erzeugt
# Prüft nur die Dateien, die tatsächlich committet werden.
set -e
DATEIEN=$(git diff --cached --name-only --diff-filter=ACM)
[ -z "$DATEIEN" ] && exit 0
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
for f in $DATEIEN; do
  mkdir -p "$TMP/$(dirname "$f")"
  git show ":$f" > "$TMP/$f" 2>/dev/null || true
done
websecure check "$TMP" --fail-on high --format text || {
  echo ""
  echo "Commit gestoppt: Regelverstoß mit Schwere 'hoch' oder höher."
  echo "Bewusste Ausnahme: '// websecure:ignore WS-XXX Begründung' in die Zeile."
  exit 1
}
"""

ACTION = """name: websecure
on: [push, pull_request]
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.12' }
      - run: pip install ./tools/websecure    # oder aus dem internen Index
      - run: websecure check . --fail-on high --format md --out websecure.md
      - if: always()
        uses: actions/upload-artifact@v4
        with: { name: websecure-report, path: websecure.md }
"""


def cmd_init(args) -> int:
    root = Path(args.path)
    hook = root / ".git" / "hooks" / "pre-commit"
    if (root / ".git").exists():
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_text(HOOK, encoding="utf-8")
        hook.chmod(0o755)
        print(f"Pre-Commit-Hook geschrieben: {hook}")
    else:
        print("Kein .git-Verzeichnis gefunden – Hook übersprungen.")
    wf = root / ".github" / "workflows" / "websecure.yml"
    wf.parent.mkdir(parents=True, exist_ok=True)
    wf.write_text(ACTION, encoding="utf-8")
    print(f"GitHub-Action geschrieben: {wf}")
    ignore = root / ".websecureignore"
    if not ignore.exists():
        ignore.write_text(
            "# Pfade, die websecure nicht prüfen soll (glob je Zeile)\n"
            "dist\nbuild\n*.min.js\n", encoding="utf-8")
        print(f"Ignore-Datei angelegt: {ignore}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="websecure",
        description="Prüft einen Projektordner gegen die Entwicklerregeln aus "
                    "WEBSECURE.md.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Beispiele:
  websecure check .                        Statusbericht im Terminal
  websecure check . -v                     mit Begründung und Fix je Fund
  websecure check . --fail-on high         Exit 1 ab Schwere 'hoch' (CI)
  websecure check . --format md --out sicherheitsstatus.md
  websecure check . --only "Datenschutz"   nur eine Regelgruppe
  websecure rules                          alle Regeln auflisten
  websecure rules WS-201                   eine Regel erklären
  websecure baseline . -o .websecure-baseline.json
  websecure init .                         Pre-Commit-Hook und CI anlegen

Exit-Codes: 0 sauber (bzw. unter der Schwelle) · 1 Schwelle erreicht · 2 Fehler
""")
    p.add_argument("--version", action="version", version=f"websecure {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("check", help="Projekt prüfen")
    c.add_argument("path", nargs="?", default=".")
    c.add_argument("-v", "--verbose", action="store_true",
                   help="Begründung und Fix je Fund anzeigen")
    c.add_argument("--format", choices=["text", "json", "md"], default="text")
    c.add_argument("-o", "--out", help="Bericht zusätzlich in Datei schreiben")
    c.add_argument("--fail-on", choices=["never", "critical", "high", "medium", "low"],
                   default="never", help="Exit-Code 1 ab dieser Schwere")
    c.add_argument("--baseline", help="Baseline-Datei mit bekannten Funden")
    c.add_argument("--only", help="Nur diese Regel-IDs oder Gruppen (kommasepariert)")
    c.add_argument("--skip", help="Diese Regel-IDs auslassen (kommasepariert)")
    c.add_argument("--ignore", action="append", default=[],
                   metavar="GLOB", help="Zusätzliches Ignore-Muster")

    r = sub.add_parser("rules", help="Regelkatalog anzeigen")
    r.add_argument("rule_id", nargs="?", help="z.B. WS-201")
    r.add_argument("--format", choices=["text", "md"], default="text")

    b = sub.add_parser("baseline", help="Bestehende Funde als Baseline festhalten")
    b.add_argument("path", nargs="?", default=".")
    b.add_argument("-o", "--out", default=".websecure-baseline.json")

    i = sub.add_parser("init", help="Pre-Commit-Hook und CI-Workflow anlegen")
    i.add_argument("path", nargs="?", default=".")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return {"check": cmd_check, "rules": cmd_rules,
                "baseline": cmd_baseline, "init": cmd_init}[args.command](args)
    except KeyboardInterrupt:
        return 130
    except BrokenPipeError:      # z.B. `websecure rules | head`
        try:
            sys.stdout.close()
        finally:
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
