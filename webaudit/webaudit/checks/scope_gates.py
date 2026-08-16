"""Scope-Gates für DSA, NIS2/BSIG und BFSG.

Diese Regelwerke gelten nicht für jede Website. Das Audit prüft deshalb
zuerst die Anwendbarkeit und meldet bei fehlender Angabe CONDITIONAL –
niemals stillschweigend „nicht anwendbar".
"""
from __future__ import annotations

import re

from ..context import Context
from ..models import Category, Finding, Severity

DSA = Category.DSA
NIS = Category.NIS2
A11Y = Category.ACCESSIBILITY

# Signale für Hosting-/Plattformcharakter im Sinne des DSA
DSA_SIGNALS = {
    "Nutzer-Uploads": r'<input[^>]+type\s*=\s*["\']file',
    "Kommentarfunktion": r'(id|name|class)\s*=\s*["\'][^"\']*comment|kommentar',
    "Bewertungen / Rezensionen": r"(bewertung|rezension|review|sterne|rating)",
    "Marktplatz / Drittanbieter": r"(verkäufer|händlerprofil|marketplace|"
                                  r"drittanbieter|seller|shop-in-shop|"
                                  r"anbieter\s+dieses\s+angebots)",
    "Community / Forum": r"(forum|community|pinnwand|thread|beitrag\s+erstellen)",
    "Nutzerprofile": r"(profil\s+erstellen|mein\s+profil|user\s+profile)",
    "Inserate": r"(inserat|kleinanzeige|anzeige\s+aufgeben|listing)",
}

# § 30 BSIG – Maßnahmenfamilien
NIS2_MEASURES = [
    ("Risikoanalyse und Sicherheitskonzepte", "isms"),
    ("Bewältigung von Sicherheitsvorfällen", "incident_runbook"),
    ("Business Continuity, Backup, Krisenmanagement", "backup_restore"),
    ("Sicherheit der Lieferkette", "vendor_assessment"),
    ("Sicherheit bei Beschaffung, Entwicklung und Wartung", "pentest"),
    ("Bewertung der Wirksamkeit der Maßnahmen", "isms"),
    ("Cyberhygiene und Schulungen", None),
    ("Kryptografie und Verschlüsselung", None),
    ("Personalsicherheit, Zugriffskontrolle, Asset Management", None),
    ("Multi-Faktor- oder kontinuierliche Authentifizierung", None),
]


def _dsa(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    html = ctx.html_all
    signals = [name for name, pattern in DSA_SIGNALS.items()
               if re.search(pattern, html, re.I)]
    scope = ctx.scope

    if scope.is_no("dsa_rolle"):
        return out

    if scope.is_unknown("dsa_rolle"):
        out.append(Finding(
            id="dsa.scope.unknown", category=DSA, severity=Severity.CONDITIONAL,
            title="DSA-Rolle nicht geklärt",
            summary="Der Digital Services Act gilt nicht automatisch für jede "
                    "Unternehmenswebsite. Er adressiert Vermittlungs-, Hosting- "
                    "und Plattformdienste – etwa Marktplätze, soziale Netzwerke "
                    "oder Bewertungsplattformen. Ein reiner First-Party-Auftritt "
                    "fällt in der Regel nicht darunter."
                    + (" Auf dieser Seite wurden allerdings Plattform-Signale "
                       "gefunden." if signals else " Es wurden keine "
                       "Plattform-Signale gefunden."),
            evidence=[f"Signal: {s}" for s in signals] or
                     ["Keine Hosting-/Plattform-Signale erkannt"],
            recommendation="Scope-Frage `dsa_rolle` beantworten: Werden fremde "
                           "Inhalte gespeichert oder öffentlich verbreitet?",
            effort_hours=(0.5, 2.0), tags=["pm"], automated=True,
            confidence=0.7 if signals else 0.5, scope_dependent=True,
            manual_check="Dienstkategorie bestimmen: reine Vermittlung, Hosting, "
                         "Online-Plattform oder – ab 45 Mio. monatlichen "
                         "EU-Nutzern plus Benennung – VLOP/VLOSE."))
        return out

    # Ab hier: DSA-Rolle bejaht
    contact = bool(re.search(r"(meldung|melden|report|beschwerde|missbrauch|"
                             r"illegale\s+inhalte|notice)", html, re.I))
    kontaktstelle = bool(re.search(
        r"(kontaktstelle|point of contact|behördliche\s+anfragen)", html, re.I))
    if contact and kontaktstelle:
        out.append(Finding(
            id="dsa.elements.ok", category=DSA, severity=Severity.OK,
            title="Meldeweg und Kontaktstelle sind auf der Seite auffindbar",
            summary="Beide nach Art. 11 und Art. 16 DSA verlangten Einstiegs"
                    "punkte sind im Seiteninhalt erkennbar. Geprüft ist damit "
                    "die Auffindbarkeit, nicht die Qualität des dahinter "
                    "liegenden Verfahrens.",
            evidence=[f"Plattform-Signal: {s}" for s in signals] +
                     ["Meldeweg im Seiteninhalt verlinkt",
                      "Kontaktstelle im Seiteninhalt benannt"],
            effort_hours=(0, 0), automated=True, confidence=0.7,
            manual_check="Verfahren dahinter prüfen: Eingangsbestätigung, "
                         "Bearbeitungsfrist, begründete Entscheidung nach "
                         "Art. 17 DSA und Beschwerdemanagement nach Art. 20."))

    # Pflichten, die sich einer Außenprüfung entziehen – sie werden ausgewiesen,
    # statt sie durch Schweigen als erfüllt erscheinen zu lassen.
    out.append(Finding(
        id="dsa.transparency.manual", category=DSA, severity=Severity.INFO,
        title="DSA-Transparenzpflichten sind nur intern prüfbar",
        summary="Art. 14 verlangt verständliche AGB-Angaben zu Moderation und "
                "eingesetzten algorithmischen Verfahren, Art. 15 einen jährlichen "
                "Transparenzbericht, Art. 17 eine Begründung bei jeder "
                "Inhaltsbeschränkung. Ob diese Pflichten erfüllt sind, lässt "
                "sich von außen nicht feststellen.",
        recommendation="AGB-Abschnitt zur Moderation, Transparenzbericht und "
                       "Begründungsvorlagen bereitstellen und im Scope-File "
                       "unter `evidence.dsa_prozess` verlinken.",
        effort_hours=(4.0, 16.0), tags=["pm"], automated=False,
        evidence_required=["dsa_prozess"], scope_dependent=True,
        manual_check="Letzten Transparenzbericht und die AGB-Fassung "
                     "vorlegen lassen; Veröffentlichungsdatum prüfen."))

    if not contact:
        out.append(Finding(
            id="dsa.notice_action.missing", category=DSA, severity=Severity.HIGH,
            title="Kein Melde- und Abhilfeverfahren erkennbar",
            summary="Hosting-Dienste müssen ein leicht zugängliches Verfahren "
                    "anbieten, mit dem mutmaßlich illegale Inhalte gemeldet "
                    "werden können.",
            recommendation="Notice-and-Action-Formular einrichten, "
                           "Eingangsbestätigung und Bearbeitungsprozess "
                           "dokumentieren.",
            effort_hours=(8.0, 32.0), tags=["backend", "pm"],
            evidence_required=["dsa_prozess"], scope_dependent=True,
            claude_fixable=True,
            manual_check="Prozess hinter dem Formular prüfen: Fristen, "
                         "Entscheidungsdokumentation, Begründung gegenüber "
                         "dem Betroffenen.",
            fix_prompt="Implementiere ein Notice-and-Action-Verfahren: Formular, "
                       "Eingangsbestätigung, Bearbeitungsworkflow, Begründung der "
                       "Entscheidung, Beschwerdemöglichkeit."))

    if not kontaktstelle:
        out.append(Finding(
            id="dsa.contact_point.missing", category=DSA, severity=Severity.MEDIUM,
            title="Keine benannte Kontaktstelle für Behörden und Nutzer",
            summary="Der DSA verlangt von Vermittlungsdiensten benannte "
                    "Kontaktstellen und – bei Anbietern außerhalb der EU – "
                    "einen gesetzlichen Vertreter.",
            recommendation="Kontaktstellen benennen und veröffentlichen.",
            effort_hours=(1.0, 4.0), tags=["pm"], scope_dependent=True,
            claude_fixable=True,
            fix_prompt="Ergänze die DSA-Kontaktstellen für Behörden und Nutzer "
                       "inklusive Sprachen und elektronischer Erreichbarkeit."))

    if ctx.scope.is_yes("minderjaehrige") or ctx.scope.is_unknown("minderjaehrige"):
        out.append(Finding(
            id="dsa.minors.profiling", category=DSA,
            severity=Severity.HIGH if ctx.scope.is_yes("minderjaehrige")
            else Severity.CONDITIONAL,
            title="Werbung und Profiling gegenüber Minderjährigen",
            summary="Online-Plattformen dürfen gegenüber Minderjährigen keine "
                    "Werbung auf Basis von Profiling ausspielen; für sensible "
                    "Daten gelten weitere Einschränkungen. Auch Dark Patterns "
                    "sind untersagt.",
            recommendation="Profilbasierte Werbung für Minderjährige technisch "
                           "ausschließen und die Umsetzung dokumentieren.",
            effort_hours=(4.0, 20.0), tags=["frontend", "pm"], scope_dependent=True,
            manual_check="Alters-/Datenmodell prüfen: Wie wird Minderjährigkeit "
                         "erkannt und wie wirkt sie auf das Ad-Targeting?",
            claude_fixable=True,
            fix_prompt="Stelle sicher, dass profilbasierte Werbung für als "
                       "minderjährig erkannte Nutzer deaktiviert ist, und "
                       "dokumentiere die Umsetzung."))
    return out


def _nis2(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    scope = ctx.scope

    if scope.is_no("nis2_status") and scope.is_no("kritis"):
        return out

    if scope.is_unknown("nis2_status"):
        out.append(Finding(
            id="nis2.scope.unknown", category=NIS, severity=Severity.CONDITIONAL,
            title="NIS2-/BSIG-Einstufung nicht geklärt",
            summary="Das deutsche NIS2-Umsetzungsgesetz ist seit dem 06.12.2025 "
                    "in Kraft. Ob die Organisation als besonders wichtige oder "
                    "wichtige Einrichtung erfasst ist, hängt von Sektor, Größe "
                    "und Umsatz ab – und entscheidet, ob der Maßnahmenkatalog "
                    "des § 30 BSIG verbindlich ist (inklusive MFA, "
                    "Lieferkettensicherheit und Nachweispflicht).",
            recommendation="Einstufung anhand der Anlagen des BSIG prüfen und "
                           "dokumentieren; bei Erfassung Registrierung nicht "
                           "vergessen.",
            effort_hours=(2.0, 8.0), tags=["pm"], automated=False,
            scope_dependent=True,
            manual_check="Sektor, Beschäftigtenzahl und Umsatz gegen die "
                         "Schwellenwerte prüfen; auch mittelbare Erfassung über "
                         "die Lieferkette bewerten.",
            references=["https://www.gesetze-im-internet.de/bsig_2025/"]))
        return out

    missing, manual_only = [], []
    for measure, evidence_key in NIS2_MEASURES:
        if not evidence_key:
            manual_only.append(measure)
        elif not scope.has_evidence(evidence_key):
            missing.append(f"{measure} (Nachweis `{evidence_key}` fehlt)")

    out.append(Finding(
        id="nis2.measures.missing" if missing else "nis2.measures.ok",
        category=NIS, severity=Severity.HIGH if missing else Severity.MEDIUM,
        title=f"§ 30 BSIG: {len(missing)} von {len(NIS2_MEASURES)} "
              f"Maßnahmenfamilien ohne Nachweis" if missing
        else f"§ 30 BSIG: Nachweise vorhanden, {len(manual_only)} Familien "
             f"nur manuell prüfbar",
        summary="Für erfasste Einrichtungen verlangt § 30 BSIG geeignete, "
                "verhältnismäßige und wirksame Maßnahmen – und deren "
                "Dokumentation. Ohne Nachweis ist die Pflicht nicht erfüllbar, "
                "unabhängig davon, wie gut die Technik ist.",
        evidence=missing[:12] + [f"Nur manuell prüfbar: {m}" for m in manual_only],
        recommendation="Maßnahmenprogramm aufsetzen, Wirksamkeit regelmäßig "
                       "prüfen und die Umsetzung dokumentieren.",
        effort_hours=(40.0, 200.0) if missing else (8.0, 24.0), tags=["pm", "devops"],
        automated=False, confidence=1.0, scope_dependent=True,
        evidence_required=["isms", "incident_runbook", "backup_restore",
                           "vendor_assessment"],
        manual_check="Wirksamkeitsprüfung und Managementfreigabe nachweisen; "
                     "Registrierungspflicht und Meldewege prüfen.",
        claude_fixable=True,
        fix_prompt="Erstelle ein Maßnahmenprogramm nach § 30 BSIG: je "
                   "Maßnahmenfamilie Ist-Stand, Lücke, Maßnahme, "
                   "Verantwortlicher, Termin und Nachweisart."))
    return out


def _bfsg(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    scope = ctx.scope
    ecommerce = bool(ctx.stack.ecommerce) or scope.is_yes("zahlungsdaten")

    if scope.is_unknown("zielgruppe") or scope.is_unknown("mitarbeiterzahl"):
        out.append(Finding(
            id="a11y.bfsg.scope_unknown", category=A11Y, severity=Severity.CONDITIONAL,
            title="BFSG-Anwendbarkeit nicht geklärt",
            summary="Das Barrierefreiheitsstärkungsgesetz gilt seit dem "
                    "28.06.2025 unter anderem für Dienstleistungen im "
                    "elektronischen Geschäftsverkehr gegenüber Verbrauchern. "
                    "Dienstleistungs-Kleinstunternehmen sind ausgenommen. Ohne "
                    "Angaben zu Zielgruppe und Unternehmensgröße lässt sich die "
                    "Pflicht nicht bestimmen."
                    + (" Die Seite weist E-Commerce-Merkmale auf."
                       if ecommerce else ""),
            recommendation="Scope-Fragen `zielgruppe`, `mitarbeiterzahl` und "
                           "`jahresumsatz` beantworten.",
            effort_hours=(0.5, 1.0), tags=["pm"], automated=False,
            scope_dependent=True,
            manual_check="Kleinstunternehmen: weniger als 10 Beschäftigte und "
                         "höchstens 2 Mio. EUR Jahresumsatz bzw. -bilanzsumme."))
    return out


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for fn in (_dsa, _nis2, _bfsg):
        try:
            out.extend(fn(ctx))
        except Exception as exc:  # pragma: no cover
            out.append(Finding(id=f"scope.error.{fn.__name__}", category=DSA,
                               severity=Severity.INFO,
                               title=f"Prüfung {fn.__name__} fehlgeschlagen",
                               summary=str(exc), effort_hours=(0, 0)))
    return out
