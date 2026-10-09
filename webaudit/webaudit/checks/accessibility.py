"""Barrierefreiheit – statische Prüfungen (Teilmenge von WCAG 2.1 AA).

Hinweis: Kontrastwerte und Tastaturbedienung lassen sich ohne Rendering nicht
prüfen. Seit dem Barrierefreiheitsstärkungsgesetz (BFSG, gültig ab 28.06.2025)
sind B2C-Onlineshops in Deutschland verpflichtet – die hier gefundenen Punkte
sind der maschinell prüfbare Teil.
"""
from __future__ import annotations

import re

from ..context import Context
from ..sprachhilfen import plural
from ..seitentyp import ist_shop
from ..models import Category, Finding, Severity

C = Category.ACCESSIBILITY


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    soup = ctx.soup(ctx.home)

    # Formularlabels
    unlabeled = []
    for inp in soup.find_all(["input", "select", "textarea"]):
        itype = (inp.get("type") or "text").lower()
        if itype in ("hidden", "submit", "button", "image"):
            continue
        has_label = bool(
            inp.get("aria-label") or inp.get("aria-labelledby") or inp.get("title"))
        if not has_label and inp.get("id"):
            has_label = bool(soup.find("label", attrs={"for": inp.get("id")}))
        if not has_label and inp.find_parent("label"):
            has_label = True
        if not has_label:
            unlabeled.append(f"<{inp.name} type={itype} name={inp.get('name', '?')}>")
    if unlabeled:
        out.append(Finding(
            id="a11y.labels", category=C, severity=Severity.MEDIUM,
            title=f"{plural(len(unlabeled), "Formularfeld ohne Beschriftung", "Formularfelder ohne Beschriftung")}",
            werte={"anzahl": len(unlabeled),
                   "variante": "shop" if ist_shop(ctx) else "allgemein"},
            summary="Screenreader-Nutzer erfahren nicht, was einzugeben ist."
                    + (" Bei Checkout-Formularen ist das ein Conversion- und "
                       "Compliance-Problem (BFSG)." if ist_shop(ctx) else ""),
            evidence=unlabeled,
            recommendation="`<label for>` oder `aria-label` für jedes Eingabefeld.",
            effort_hours=(2.0, 8.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Ergänze für alle Formularfelder korrekte Labels "
                       "(<label for> bevorzugt, sonst aria-label)."))

    # Landmarks / Skip-Link
    if not soup.find(["main", "nav"]) and not soup.find(attrs={"role": "main"}):
        out.append(Finding(
            id="a11y.landmarks", category=C, severity=Severity.LOW,
            title="Keine semantischen Landmarks",
            summary="Ohne <main>, <nav>, <header>, <footer> ist keine schnelle "
                    "Navigation per Screenreader möglich.",
            recommendation="Semantische HTML5-Elemente statt generischer <div> "
                           "verwenden.",
            effort_hours=(2.0, 8.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Ersetze die generische Layout-Struktur durch semantische "
                       "Landmarks (header, nav, main, aside, footer)."))
    if not re.search(r"(skip[- ]?(to|link)|zum inhalt springen|skiplink)",
                     ctx.home.html, re.I):
        out.append(Finding(
            id="a11y.skiplink", category=C, severity=Severity.LOW,
            title="Kein Skip-Link zum Hauptinhalt",
            summary="Tastaturnutzer müssen sich bei jedem Seitenaufruf durch "
                    "die komplette Navigation arbeiten.",
            recommendation="Als erstes fokussierbares Element einen Skip-Link "
                           "auf `#main` einbauen.",
            effort_hours=(0.5, 2.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Baue einen sichtbar fokussierbaren Skip-Link zum "
                       "Hauptinhalt als erstes Element im <body> ein."))

    # Überschriftenhierarchie
    levels = [int(h.name[1]) for h in soup.find_all(re.compile("^h[1-6]$"))]
    jumps = [f"h{a}→h{b}" for a, b in zip(levels, levels[1:]) if b - a > 1]
    if jumps:
        out.append(Finding(
            id="a11y.heading_order", category=C, severity=Severity.LOW,
            title="Überschriftenhierarchie mit Sprüngen",
            summary="Übersprungene Ebenen erschweren die Orientierung per "
                    "Screenreader und verwirren auch KI-Parser.",
            evidence=jumps,
            recommendation="Ebenen lückenlos verwenden; Optik über CSS lösen.",
            effort_hours=(1.0, 4.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Korrigiere die Überschriftenhierarchie ohne "
                       "Ebenensprünge und trenne Optik von Semantik."))

    # positive tabindex
    bad_tabindex = [t for t in soup.find_all(attrs={"tabindex": True})
                    if str(t.get("tabindex", "0")).lstrip("-").isdigit()
                    and int(t["tabindex"]) > 0]
    if bad_tabindex:
        out.append(Finding(
            id="a11y.tabindex", category=C, severity=Severity.LOW,
            title=f"{plural(len(bad_tabindex), "Element mit positivem tabindex", "Elemente mit positivem tabindex")}",
            werte={"anzahl": len(bad_tabindex)},
            summary="Positive tabindex-Werte zerstören die natürliche "
                    "Tab-Reihenfolge.",
            recommendation="Nur `tabindex=\"0\"` oder `-1` verwenden.",
            effort_hours=(0.5, 3.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Entferne positive tabindex-Werte und stelle die "
                       "Fokusreihenfolge über die DOM-Reihenfolge her."))

    # Barrierefreiheitserklärung (BFSG)
    if ctx.stack.ecommerce and not re.search(
            r"(barrierefreiheit|accessibility)", ctx.html_all, re.I):
        out.append(Finding(
            id="a11y.statement", category=C, severity=Severity.MEDIUM,
            title="Keine Barrierefreiheitserklärung gefunden",
            summary="B2C-Onlineshops unterliegen in Deutschland seit dem "
                    "28.06.2025 dem BFSG und benötigen u.a. eine "
                    "Erklärung zur Barrierefreiheit.",
            recommendation="Erklärung zur Barrierefreiheit mit Stand, "
                           "Konformitätsgrad, bekannten Einschränkungen und "
                           "Feedback-Mechanismus veröffentlichen und im "
                           "Footer verlinken.",
            effort_hours=(2.0, 6.0), tags=["pm"], claude_fixable=True,
            fix_prompt="Erstelle einen Entwurf der Erklärung zur Barrierefreiheit "
                       "nach BFSG/EAA inkl. Feedback-Mechanismus und "
                       "Kontaktmöglichkeit."))
    return out
