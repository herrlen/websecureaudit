"""Orchestrierung des Scans."""
from __future__ import annotations

import datetime as dt
import time
from typing import Callable, Iterable

from . import crawl, fingerprint, golive, infer as infer_mod
from .auth import login
from .checks import (accessibility, ai_systems, authn, backend, consent,
                     currency, evidence, exposure, geo, legal, performance,
                     privacy, scope_gates, security_headers, seo, tls)
from .config import Config
from .context import Context
from .http import Client, normalize_url
from .intel import Intel
from .models import ScanResult
from .scope import Scope

Reporter = Callable[[str], None]

CHECKS: list[tuple[str, object]] = [
    ("Sicherheits-Header, Cookies, Formulare", security_headers),
    ("TLS/Zertifikat", tls),
    ("Öffentlich erreichbare Pfade", exposure),
    ("Authentifizierung, Session und Zugriff", authn),
    ("Aktualität von Core, Plugins, Bibliotheken", currency),
    ("SEO", seo),
    ("GEO (KI-Sichtbarkeit & Geo-Targeting)", geo),
    ("Performance", performance),
    ("Barrierefreiheit", accessibility),
    ("Consent und § 25 TDDDG", consent),
    ("Datenschutz-Indikatoren", privacy),
    ("Pflichtangaben und Informationspflichten", legal),
    ("Scope-Gates: DSA, NIS2, BFSG", scope_gates),
    ("KI: AI Act und KI-Sicherheit", ai_systems),
    ("Backend (authentifiziert)", backend),
    ("Dokumentarische Nachweise", evidence),
]


def scan(target: str, config: Config | None = None,
         progress: Reporter | None = None,
         scope: Scope | None = None) -> ScanResult:
    config = config or Config()
    scope = scope or Scope()
    base = normalize_url(target)
    config.target = base
    say = progress or (lambda msg: None)

    started = time.monotonic()
    result = ScanResult(target=base,
                        started_at=dt.datetime.now().isoformat(timespec="seconds"))

    client = Client(config)
    intel = Intel(client, enabled=config.check_external_intel)

    # 1) Erreichbarkeit
    say(f"Rufe {base} ab …")
    home = client.get(base)
    if not home.ok:
        result.errors.append(f"Zielsystem nicht erreichbar: {home.error or home.status}")
        result.finished_at = dt.datetime.now().isoformat(timespec="seconds")
        result.duration_s = time.monotonic() - started
        return result
    if home.final_url and home.final_url.rstrip("/") != base.rstrip("/"):
        say(f"Weiterleitung erkannt: {base} → {home.final_url}")
        base = normalize_url(home.final_url)
        config.target = base
        result.target = base
        home = client.get(base)

    # 2) Seiten ermitteln
    say("Ermittle zu prüfende Seiten …")
    urls = crawl.discover(client, base, config)
    pages = crawl.fetch_pages(client, urls)
    if not pages:
        pages = [home]
    result.pages = [p.final_url or p.url for p in pages]
    say(f"{len(pages)} Seite(n) werden analysiert")

    # 3) Stack erkennen
    stack = fingerprint.detect(pages)
    say(f"Plattform erkannt: {stack.platform}"
        + (f" / {stack.ecommerce}" if stack.ecommerce else ""))
    result.stack = stack

    ctx = Context(base=base, config=config, client=client, intel=intel,
                  pages=pages, stack=stack, scope=scope)
    ctx.robots = client.robots_txt(base)
    ctx.extra["sitemap_urls"] = crawl.sitemap_urls(client, base, limit=500)
    ctx.extra["third_party"] = fingerprint.third_party_domains(pages)

    # 4) Optional: Backend-Login
    if config.auth.mode != "none":
        say(f"Melde am Backend an ({config.auth.mode}) …")
        state = login(client, base, config)
        ctx.extra["auth_state"] = state
        say(("  ✓ " if state.ok else "  ✗ ") + state.detail)
        result.meta["auth"] = {"mode": state.mode, "ok": state.ok,
                               "detail": state.detail}

    # 5) Prüfungen
    for label, module in CHECKS:
        say(f"Prüfe: {label} …")
        try:
            findings = module.run(ctx)
        except Exception as exc:  # pragma: no cover
            result.errors.append(f"{label}: {exc}")
            continue
        for finding in findings:
            if finding.id in config.ignore:
                continue
            result.add(finding)

    # 6) Scope aus dem Crawl ergänzen – erspart die meisten Rückfragen
    ableitungen = infer_mod.infer(ctx, scope)
    if ableitungen:
        say(f"{len(ableitungen)} Scope-Angaben aus dem Crawl abgeleitet")
        result.meta["inferred_scope"] = [a.to_dict() for a in ableitungen]

    # 7) Go-Live-Bewertung: Normbezüge, Blocker-Status, Risikoakzeptanz
    golive.annotate(result, scope)
    gate = golive.evaluate(result, scope)
    result.gate = gate
    result.meta["gate"] = gate.to_dict()
    result.meta["scope"] = scope.to_dict()
    say(f"Go-Live-Bewertung: {gate.verdict} – {gate.label}")

    result.meta.update({
        "pages_scanned": len(pages),
        "requests": client.request_count,
        "sitemap_entries": len(ctx.extra["sitemap_urls"]),
        "third_party_domains": len(ctx.extra["third_party"]),
        "intel_notes": intel.notes(),
        "config": config.to_dict(),
        "cmp": ctx.extra.get("cmp", []),
        "ai_detected": {k: v for k, v in (ctx.extra.get("ai_detected") or {}).items()
                        if k != "html"},
        "login_urls": ctx.extra.get("login_urls", []),
        "counts": golive.summary_counts(result),
    })
    result.finished_at = dt.datetime.now().isoformat(timespec="seconds")
    result.duration_s = time.monotonic() - started
    say(f"Fertig in {result.duration_s:.1f}s – {len(result.issues)} Befunde")
    return result
