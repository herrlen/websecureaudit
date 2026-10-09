"""Orchestrierung des Scans."""
from __future__ import annotations

import datetime as dt
import time
from typing import Callable, Iterable

from . import (checkliste, crawl, fingerprint, golive, infer as infer_mod,
               scope_resolver, ursachen, wp_standard, aufwand)
from .auth import login
from .checks import (accessibility, ai_systems, authn, backend, consent,
                     currency, evidence, exposure, geo, legal, mail, mobile,
                     performance, privacy, scope_gates, security_headers,
                     seo, tls)
from .config import Config
from .context import Context
from .http import Client, normalize_url
from .intel import Intel
from .models import ScanResult
from .optionen import Optionen
from .scope import Scope

Reporter = Callable[[str], None]

# Der Scan läuft in zwei Phasen. Erst wird beobachtet – dabei entstehen die
# Signale, aus denen sich Scope-Angaben ableiten lassen (erkannte Logins,
# KI-Dienste, Consent-Tool, Impressumstext, Drittanbieter). Danach wird
# abgeleitet. Erst dann laufen die Prüfungen, deren Ergebnis vom Scope
# abhängt – sonst käme die Ableitung zu spät, um noch zu wirken.
BEOBACHTUNG: list[tuple[str, object]] = [
    ("Sicherheits-Header, Cookies, Formulare", security_headers),
    ("TLS/Zertifikat", tls),
    ("Öffentlich erreichbare Pfade", exposure),
    ("Authentifizierung, Session und Zugriff", authn),
    ("Aktualität von Core, Plugins, Bibliotheken", currency),
    ("SEO", seo),
    ("GEO (KI-Sichtbarkeit & Geo-Targeting)", geo),
    ("Performance", performance),
    ("Mobile Nutzbarkeit", mobile),
    ("E-Mail-Zustellbarkeit (SPF, DKIM, DMARC)", mail),
    ("Barrierefreiheit", accessibility),
    ("Consent und § 25 TDDDG", consent),
    ("Pflichtangaben und Informationspflichten", legal),
    ("KI: AI Act und KI-Sicherheit", ai_systems),
    ("Backend (authentifiziert)", backend),
]

# Diese Prüfungen lesen den Scope und erzeugen selbst keine Signale.
BEWERTUNG: list[tuple[str, object]] = [
    ("Datenschutz-Indikatoren", privacy),
    ("Scope-Gates: DSA, NIS2, BFSG", scope_gates),
    ("Dokumentarische Nachweise", evidence),
]

CHECKS: list[tuple[str, object]] = BEOBACHTUNG + BEWERTUNG


def scan(target: str, config: Config | None = None,
         progress: Reporter | None = None,
         scope: Scope | None = None,
         optionen: Optionen | None = None) -> ScanResult:
    config = config or Config()
    optionen = optionen or Optionen.standard()
    # Antworten aus dem Bestellformular sind Angaben des Verantwortlichen
    scope = scope or optionen.scope()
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
    if stack.platform == "wordpress" and stack.plugins:
        # Lückenfüller für Plugin-Versionen; braucht je Plugin einen Abruf
        fingerprint.readme_versionen(client, base, stack)

    # WordPress-Standardinhalte: als Befund melden, aber aus den
    # Inhaltsprüfungen (SEO, GEO) herausnehmen
    standard = (wp_standard.finden(client, base, pages)
                if stack.platform == "wordpress" else [])
    standard_seiten = {id(p) for _, _, p in standard}
    if standard and len(pages) > 1:
        pages = [p for p in pages if id(p) not in standard_seiten] or pages
    say(f"Plattform erkannt: {stack.platform}"
        + (f" / {stack.ecommerce}" if stack.ecommerce else ""))
    result.stack = stack

    ctx = Context(base=base, config=config, client=client, intel=intel,
                  pages=pages, stack=stack, scope=scope)
    ctx.extra["wp_standardinhalte"] = [(url, art) for url, art, _ in standard]
    ctx.pflichtseiten = crawl.pflichtseiten(client, base, pages)
    for page in ctx.pflichtseiten.values():
        url = page.final_url or page.url
        if url not in result.pages and url.rstrip("/") not in \
                [p.rstrip("/") for p in result.pages]:
            result.pages.append(url)
    result.meta["pflichtseiten"] = {art: p.final_url or p.url
                                    for art, p in ctx.pflichtseiten.items()}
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

    def pruefe(liste: Iterable[tuple[str, object]]) -> None:
        for label, module in liste:
            name = module.__name__.rsplit(".", 1)[-1]
            if not optionen.pruefung_aktiv(name):
                continue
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

    # 5a) Was sich allein aus dem Seiteninhalt ergibt, gilt schon für die
    #     erste Phase – etwa Zielgruppe, Zahlungen oder Zielmärkte.
    ableitungen = infer_mod.infer(ctx, scope, nur_seiteninhalt=True)

    # 5b) Beobachtende Prüfungen
    pruefe(BEOBACHTUNG)

    # 6) Zweiter Durchgang: Jetzt liegen Login-Pfade, erkannte KI-Dienste,
    #    das Consent-Tool und der Impressumstext vor. `infer` überschreibt
    #    nie eine bereits vorhandene Antwort, ergänzt also nur.
    ableitungen += infer_mod.infer(ctx, scope)
    if ableitungen:
        say(f"{len(ableitungen)} Scope-Angaben aus dem Crawl abgeleitet")
        result.meta["inferred_scope"] = [a.to_dict() for a in ableitungen]

    # 6a) Eine Wahrheit je Rechtsgebiet – alle abhängigen Regeln lesen sie
    status = scope_resolver.aufloesen(scope, ctx)
    ctx.extra["scope_status"] = status

    # 6b) Scope-abhängige Prüfungen – sie sehen die Ableitungen
    pruefe(BEWERTUNG)

    # 6c) Einordnen: abhängige Befunde nach Scope-Zustand (entfallen, bedingt,
    #     Befund), genau eine Klärung je offenem Gebiet; was von außen nicht
    #     prüfbar ist, wird Checkliste
    result.findings = scope_resolver.einordnen(result.findings, status)
    # Abgewählte Module: Was eine geteilte Prüfung dafür geliefert hat, fällt weg
    result.findings = [f for f in result.findings
                       if optionen.kategorie_aktiv(f.category)]
    checkliste.einordnen(result.findings)

    # 6d) Eine Ursache, ein Befund, ein Preis
    ursachen.zuordnen(result.findings, ctx.extra.get("third_party"),
                      cmp_vorhanden=bool(ctx.extra.get("cmp")))
    result.findings, aufgegangen = ursachen.buendeln(result.findings)
    result.meta["zusammengefuehrt"] = aufgegangen

    # 6e) Aufwand nach Plattform und Umfang, Header als ein Paket
    aufwand.anwenden(result.findings, stack)
    result.meta["scope_status"] = status.flach()
    result.meta["scope_begruendung"] = status.to_dict()

    # 7) Freigabe-Bewertung: Normbezüge, Blocker-Status, Risikoakzeptanz
    golive.annotate(result, scope)
    gate = golive.evaluate(result, scope)
    result.gate = gate
    result.meta["gate"] = gate.to_dict()
    result.meta["scope"] = scope.to_dict()
    say(f"Freigabe-Bewertung: {gate.verdict} – {gate.label}")

    result.meta.update({
        "site_name": fingerprint.site_name(pages),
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
        # Die PageSpeed-Zahlen selbst, nicht nur als Befundtext: Der Bericht
        # zeichnet daraus Diagramme, und die Ergebnisdatei behaelt sie, damit
        # ein spaeter neu gerendertes PDF dieselben Werte zeigt.
        "psi": ctx.extra.get("psi") or {"abgerufen": False,
                                        "schluessel_da": False, "grund": ""},
        "counts": golive.summary_counts(result),
        # Fehler auf unserer Seite (PSI-Schluessel, Kontingent): gehen an den
        # Betreiber, nie in den Kundenbericht.
        "admin_alarme": ctx.extra.get("admin_alarme", []),
        "crawler_zugang": ctx.extra.get("crawler_zugang", {}),
        "modus": optionen.modus,
        "module": list(optionen.module),
        "optionen": optionen.to_dict(),
    })
    result.finished_at = dt.datetime.now().isoformat(timespec="seconds")
    result.duration_s = time.monotonic() - started
    say(f"Fertig in {result.duration_s:.1f}s – {len(result.issues)} Befunde")
    return result
