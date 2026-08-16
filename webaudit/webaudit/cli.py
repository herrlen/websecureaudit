"""Kommandozeile für webaudit."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .config import Config
from .models import Severity
from .report import (PDFNichtVerfuegbar, html_zu_pdf, render_email_html,
                     render_pdf,
                     render_email_text, render_html, render_markdown)
from .roadmap import build as build_roadmap
from .roadmap import to_dict as roadmap_to_dict
from .scope import Scope, template_yaml
from . import claudeplan, scoring
from .scanner import scan

BANNER = r"""
                __                     __ _ __
 _      _____  / /_  ____ ___  ______/ /(_) /_
| | /| / / _ \/ __ \/ __ `/ / / / __  / / / __/
| |/ |/ /  __/ /_/ / /_/ / /_/ / /_/ / / / /_
|__/|__/\___/_.___/\__,_/\__,_/\__,_/_/_/\__/   {version}
"""

COLORS = {"blocker": "\033[1;91m", "critical": "\033[91m", "high": "\033[93m",
          "medium": "\033[33m", "low": "\033[94m", "conditional": "\033[95m",
          "info": "\033[90m", "ok": "\033[92m",
          "reset": "\033[0m", "bold": "\033[1m", "dim": "\033[2m"}

VERDICT_STYLE = {"PASS": ("ok", "✓"), "REVIEW_REQUIRED": ("medium", "⚠"),
                 "BLOCKED": ("blocker", "⛔")}


def c(text: str, color: str, enable: bool = True) -> str:
    if not enable or not sys.stdout.isatty():
        return text
    return f"{COLORS.get(color, '')}{text}{COLORS['reset']}"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="webaudit",
        description="Audit für Webanwendungen: Sicherheit, Aktualität, SEO/GEO, "
                    "Phasenplan mit Kosten und automatisierter Behebungsplan für Claude.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Beispiele:
  webaudit scan example.de
  webaudit scan shop.de --max-pages 25 --out ./audit-shop
  webaudit scan shop.de --auth wordpress --user admin --password '…'
  webaudit scan shop.de --auth shopify --shopify-shop x.myshopify.com \\
                        --shopify-token shpat_…
  webaudit scan shop.de --expect-resolved sec.hsts    # für CI/Verifikation
  webaudit init-scope > scope.yml          # Fragebogen ausfuellen
  webaudit scan shop.de --scope scope.yml --gate   # Freigabe-Gate erzwingen
  webaudit compare alt.json neu.json

Exit-Codes: 0 ok · 1 Schwelle --fail-on erreicht · 2 Fehler ·
3 --expect-resolved nicht erfuellt · 4 Go-Live BLOCKED · 5 REVIEW_REQUIRED
""")
    p.add_argument("--version", action="version", version=f"webaudit {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("scan", help="Webanwendung prüfen")
    s.add_argument("target", help="URL oder Domain")
    s.add_argument("-o", "--out", default=None,
                   help="Ausgabeverzeichnis (Standard: ./webaudit-<domain>)")
    s.add_argument("-c", "--config", default=None, help="YAML-Konfigurationsdatei")
    s.add_argument("-s", "--scope", default=None, metavar="DATEI",
                   help="Scope-Fragebogen (siehe `webaudit init-scope`). Ohne "
                        "diese Angaben kann keine Freigabe erteilt werden.")
    s.add_argument("-n", "--max-pages", type=int, default=None,
                   help="Maximale Anzahl geprüfter Seiten (Standard 12)")
    s.add_argument("--delay", type=float, default=None,
                   help="Pause zwischen Requests in Sekunden (Standard 0.3)")
    s.add_argument("--timeout", type=float, default=None)
    s.add_argument("--no-intel", action="store_true",
                   help="Keine externen Versionsabfragen (offline-tauglich)")
    s.add_argument("--no-exposed-paths", action="store_true",
                   help="Keine Prüfung auf offen liegende Dateien")
    s.add_argument("--no-link-check", action="store_true")
    s.add_argument("--no-robots", action="store_true",
                   help="robots.txt beim Crawlen ignorieren (nur eigene Seiten!)")
    s.add_argument("--insecure", action="store_true",
                   help="TLS-Zertifikatsfehler ignorieren")
    s.add_argument("--ignore", action="append", default=[],
                   metavar="ID", help="Befund-ID ignorieren (mehrfach möglich)")

    a = s.add_argument_group("Backend-Zugang")
    a.add_argument("--auth", choices=["none", "wordpress", "shopify", "cookie", "basic"],
                   default=None)
    a.add_argument("--user", dest="username")
    a.add_argument("--password")
    a.add_argument("--cookie", help="Roher Cookie-Header einer gültigen Session")
    a.add_argument("--login-url")
    a.add_argument("--shopify-shop", help="beispiel.myshopify.com")
    a.add_argument("--shopify-token", help="Admin-API Access Token (shpat_…)")

    r = s.add_argument_group("Kostenindikation")
    r.add_argument("--rate", type=float, default=None,
                   help="Einheitlicher Stundensatz für alle Gewerke")
    r.add_argument("--currency", default=None, help="Währung (Standard EUR)")

    o = s.add_argument_group("Ausgabe")
    o.add_argument("--format", choices=["all", "html", "md", "json"], default="all")
    o.add_argument("--pdf", action="store_true",
                   help="Report zusätzlich als PDF ausgeben (nutzt Chromium "
                        "bzw. weasyprint)")
    o.add_argument("--email", action="store_true",
                   help="Versandfertige Zusammenfassung als email.html und "
                        "email.txt erzeugen")
    o.add_argument("--report-url",
                   help="Link zum vollständigen Report für die E-Mail")
    o.add_argument("--absender", help="Signaturzeile der E-Mail")
    o.add_argument("--open", action="store_true", help="Report danach öffnen")
    o.add_argument("-q", "--quiet", action="store_true")
    o.add_argument("--expect-resolved", metavar="ID",
                   help="Exit-Code 3, wenn dieser Befund noch existiert "
                        "(für Verifikationsläufe)")
    o.add_argument("--fail-on", choices=["never", "blocker", "critical", "high",
                                        "medium"],
                   default="never", help="Exit-Code 1 ab diesem Schweregrad (CI)")
    o.add_argument("--gate", action="store_true",
                   help="Go-Live-Gate erzwingen: Exit-Code 4 bei BLOCKED, "
                        "5 bei REVIEW_REQUIRED")

    cmp_ = sub.add_parser("compare", help="Zwei JSON-Reports vergleichen")
    cmp_.add_argument("old")
    cmp_.add_argument("new")

    sub.add_parser("init-config", help="Beispielkonfiguration ausgeben")
    sub.add_parser("init-scope",
                   help="Scope-Fragebogen für das Go-Live-Audit ausgeben")
    sub.add_parser("mcp", help="Als MCP-Server starten (stdio) – für Claude Code")
    return p


def _config_from_args(args) -> Config:
    cfg = Config.load(args.config)
    if args.max_pages:
        cfg.max_pages = args.max_pages
    if args.delay is not None:
        cfg.delay = args.delay
    if args.timeout is not None:
        cfg.timeout = args.timeout
    if args.no_intel:
        cfg.check_external_intel = False
    if args.no_exposed_paths:
        cfg.check_exposed_paths = False
    if args.no_link_check:
        cfg.check_broken_links = False
    if args.no_robots:
        cfg.follow_robots = False
    if args.insecure:
        cfg.verify_tls = False
    cfg.ignore = list(cfg.ignore) + list(args.ignore or [])

    if args.auth:
        cfg.auth.mode = args.auth
    for field in ("username", "password", "cookie", "login_url"):
        value = getattr(args, field, None)
        if value:
            setattr(cfg.auth, field, value)
    if args.shopify_shop:
        cfg.auth.shopify_shop = args.shopify_shop
    if args.shopify_token:
        cfg.auth.shopify_token = args.shopify_token
    if cfg.auth.mode == "none" and (cfg.auth.username or cfg.auth.cookie
                                    or cfg.auth.shopify_token):
        cfg.auth.mode = ("shopify" if cfg.auth.shopify_token
                         else "cookie" if cfg.auth.cookie else "wordpress")

    if args.rate:
        for field in ("dev_backend", "dev_frontend", "devops", "seo", "pm", "default"):
            setattr(cfg.rates, field, args.rate)
    if args.currency:
        cfg.rates.currency = args.currency
    return cfg


def cmd_scan(args) -> int:
    cfg = _config_from_args(args)
    quiet = args.quiet or bool(args.expect_resolved)

    if not quiet:
        print(c(BANNER.format(version=__version__), "dim"))

    def say(msg: str) -> None:
        if not quiet:
            print(f"  {c('›', 'dim')} {msg}")

    scope = Scope.load(args.scope)
    result = scan(args.target, cfg, progress=say, scope=scope)
    if result.errors and not result.findings:
        print(c(f"Fehler: {'; '.join(result.errors)}", "critical"), file=sys.stderr)
        return 2

    # Verifikationsmodus
    if args.expect_resolved:
        still = [f for f in result.issues if f.id == args.expect_resolved]
        if still:
            print(c(f"✗ Befund {args.expect_resolved} besteht weiterhin: "
                    f"{still[0].title}", "critical"))
            return 3
        print(c(f"✓ Befund {args.expect_resolved} nicht mehr nachweisbar", "ok"))
        return 0

    summary = scoring.summarize(result)
    plan = build_roadmap(result, cfg.rates)

    domain = result.target.split("//")[-1].split("/")[0].replace(":", "_")
    out_dir = Path(args.out or f"webaudit-{domain}")
    out_dir.mkdir(parents=True, exist_ok=True)

    claude = claudeplan.generate(result, plan, out_dir)

    written: list[Path] = []
    if args.format in ("all", "json"):
        path = out_dir / "report.json"
        path.write_text(json.dumps({
            "result": result.to_dict(),
            "summary": summary,
            "roadmap": roadmap_to_dict(plan),
            "claude_plan": {k: v for k, v in claude.items() if k != "connectors"},
        }, indent=2, ensure_ascii=False), encoding="utf-8")
        written.append(path)
    if args.format in ("all", "md"):
        path = out_dir / "report.md"
        path.write_text(render_markdown(result, summary, plan, claude),
                        encoding="utf-8")
        written.append(path)
    if args.format in ("all", "html"):
        path = out_dir / "report.html"
        path.write_text(render_html(result, summary, plan, claude, __version__),
                        encoding="utf-8")
        written.append(path)

    if args.pdf:
        pfad = out_dir / "report.pdf"
        try:
            written.append(html_zu_pdf(out_dir / "report.html", pfad))
        except (PDFNichtVerfuegbar, FileNotFoundError):
            # Ohne Browser: eigenes Satzlayout statt gar keiner Datei.
            pfad.write_bytes(render_pdf(result, summary, plan, claude, __version__))
            written.append(pfad)
            print(c("\n  PDF ohne Browser gesetzt – eigenes Layout, nicht "
                    "die Druckansicht des HTML-Reports.", "medium"))

    if args.email:
        html_mail = out_dir / "email.html"
        html_mail.write_text(
            render_email_html(result, summary, plan, claude,
                              report_url=args.report_url or "",
                              absender=args.absender or ""),
            encoding="utf-8")
        text_mail = out_dir / "email.txt"
        text_mail.write_text(
            render_email_text(result, summary, plan, claude,
                              report_url=args.report_url or ""),
            encoding="utf-8")
        written += [html_mail, text_mail]

    _print_summary(result, summary, plan, claude, written, quiet)

    if args.open and (out_dir / "report.html").exists():
        import webbrowser
        webbrowser.open((out_dir / "report.html").resolve().as_uri())

    if args.gate and result.gate is not None:
        if result.gate.verdict == "BLOCKED":
            return 4
        if result.gate.verdict == "REVIEW_REQUIRED":
            return 5

    threshold = {"never": None, "blocker": Severity.BLOCKER,
                 "critical": Severity.CRITICAL, "high": Severity.HIGH,
                 "medium": Severity.MEDIUM}[args.fail_on]
    if threshold and any(f.severity.weight >= threshold.weight
                         for f in result.issues):
        return 1
    return 0


def _print_summary(result, summary, plan, claude, written, quiet) -> None:
    if quiet:
        return
    counts = summary["counts"]
    gate = result.gate
    print()
    print(c("─" * 66, "dim"))
    if gate is not None:
        color, icon = VERDICT_STYLE.get(gate.verdict, ("info", "•"))
        print(f"  {c(icon + '  GO-LIVE: ' + gate.verdict, color)}  –  {gate.label}")
        for reason in gate.reasons:
            print(f"     {c('·', 'dim')} {reason}")
        print(c("─" * 66, "dim"))
    print(f"  {c('Gesamtnote', 'bold')}  {summary['overall']}/100  "
          f"({summary['grade']} – {summary['grade_label']})")
    print(c("─" * 66, "dim"))
    for key in summary["categories_present"]:
        score = summary["scores"][key]
        bar = "█" * (score // 5) + "░" * (20 - score // 5)
        color = ("ok" if score >= 80 else "medium" if score >= 60
                 else "high" if score >= 40 else "critical")
        print(f"  {summary['score_labels'][key]:<38} {c(bar, color)} {score:>3}")
    print()
    print(f"  {c('⛔ ' + str(counts['blocker']) + ' Blocker', 'blocker')}   "
          f"{c('🔴 ' + str(counts['critical']) + ' kritisch', 'critical')}   "
          f"{c('🟠 ' + str(counts['high']) + ' hoch', 'high')}   "
          f"{c('🟡 ' + str(counts['medium']) + ' mittel', 'medium')}   "
          f"{c('🔵 ' + str(counts['low']) + ' niedrig', 'low')}   "
          f"{c('❔ ' + str(counts['conditional']) + ' Klärung', 'conditional')}")
    print()
    top = sorted(result.issues, key=lambda f: -f.severity.weight)[:6]
    if top:
        print(f"  {c('Wichtigste Befunde:', 'bold')}")
        for f in top:
            print(f"    {c('•', f.severity.key)} {f.title}")
        print()
    cost = plan["cost"]
    cur = plan["currency"]
    print(f"  {c('Maßnahmenplan', 'bold')}  "
          f"{plan['hours']['min']:.0f}–{plan['hours']['max']:.0f} h  ·  "
          f"{cost['total_min']:,.0f}–{cost['total_max']:,.0f} {cur}"
          .replace(",", "."))
    print(f"  {c('Automatisierbar', 'bold')}  {claude['task_count']} Aufgaben "
          f"({plan['automation']['share']} %)  ·  Einsparung bis "
          f"{plan['automation']['savings_max']:,.0f} {cur}".replace(",", "."))
    print()
    print(f"  {c('Dateien:', 'bold')}")
    for path in written:
        print(f"    {path}")
    print(f"    {claude['dir']}/  (PROJEKTPLAN.md, tasks.json, prompts/, .mcp.json, run.sh)")
    print()


def cmd_compare(args) -> int:
    old = json.loads(Path(args.old).read_text(encoding="utf-8"))
    new = json.loads(Path(args.new).read_text(encoding="utf-8"))

    def index(data):
        return {f["id"]: f for f in data["result"]["findings"]
                if f["severity"] not in ("ok", "info")}

    a, b = index(old), index(new)
    fixed = sorted(set(a) - set(b))
    added = sorted(set(b) - set(a))

    print(f"\nVergleich  {old['result']['target']}")
    print(f"  Gesamtnote  {old['summary']['overall']} → {new['summary']['overall']} "
          f"({new['summary']['overall'] - old['summary']['overall']:+d})\n")
    if fixed:
        print(c(f"  Behoben ({len(fixed)}):", "ok"))
        for fid in fixed:
            print(f"    ✓ {a[fid]['title']}")
    if added:
        print(c(f"\n  Neu ({len(added)}):", "critical"))
        for fid in added:
            print(f"    ✗ [{b[fid]['severity']}] {b[fid]['title']}")
    if not fixed and not added:
        print("  Keine Veränderung bei den Befunden.")
    print()
    return 0


EXAMPLE_CONFIG = """# webaudit-Konfiguration
max_pages: 20
delay: 0.3               # Sekunden zwischen Requests
timeout: 20
check_external_intel: true   # Versions-/CVE-Abfragen bei wordpress.org, OSV, endoflife.date
check_exposed_paths: true
check_broken_links: true
follow_robots: true
psi_api_key: null        # optional: PageSpeed-Insights-API-Key für Core Web Vitals

ignore: []               # Befund-IDs, die nicht gemeldet werden sollen

auth:
  mode: none             # none | wordpress | shopify | cookie | basic
  username: null
  password: null         # besser: Umgebungsvariable WEBAUDIT_PASS
  cookie: null           # roher Cookie-Header, z.B. bei aktiver 2FA
  shopify_shop: null     # beispiel.myshopify.com
  shopify_token: null    # besser: Umgebungsvariable SHOPIFY_ADMIN_TOKEN

rates:                   # Stundensätze für die Kostenindikation
  currency: EUR
  dev_backend: 110
  dev_frontend: 100
  devops: 125
  seo: 95
  pm: 115
  default: 105
  automation_discount: 0.55   # Anteil, den die Claude-Automatisierung einspart
  contingency: 0.15           # Risikozuschlag
"""


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "scan":
            return cmd_scan(args)
        if args.command == "compare":
            return cmd_compare(args)
        if args.command == "init-config":
            print(EXAMPLE_CONFIG)
            return 0
        if args.command == "init-scope":
            print(template_yaml())
            return 0
        if args.command == "mcp":
            from .mcp_server import serve
            return serve()
    except KeyboardInterrupt:
        print("\nAbgebrochen.", file=sys.stderr)
        return 130
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
