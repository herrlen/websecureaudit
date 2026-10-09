"""Pflichtangaben und Informationspflichten: DDG § 5, DSGVO Art. 12–14.

Automatisiert prüfbar sind Erreichbarkeit, Struktur und Vollständigkeits-
Indikatoren. Ob eine Angabe inhaltlich korrekt ist – etwa die Registernummer
oder die Vertretungsberechtigung – muss gegen Register- und Vertragsdaten
geprüft werden und bleibt manuell.
"""
from __future__ import annotations

import re
import urllib.parse as urlparse

from .. import kontakt as kontakt_mod
from .. import vendors as vendor_db
from ..context import Context
from ..sprachhilfen import plural
from ..models import Category, Finding, Severity

L = Category.LEGAL
P = Category.PRIVACY

IMPRINT_PATTERNS = r"(impressum|imprint|legal[-_ ]?notice|anbieterkennzeichnung)"
PRIVACY_PATTERNS = r"(datenschutz|privacy|dsgvo|gdpr)"
TERMS_PATTERNS = r"(agb|allgemeine[- ]geschäftsbedingungen|terms|nutzungsbedingungen)"
WITHDRAWAL_PATTERNS = r"(widerruf|widerrufsbelehrung|rückgabe|cancellation)"

# § 5 DDG – Pflichtangaben und ihre Erkennungsmuster
IMPRINT_FIELDS = {
    # „Warenhandelsges. mbH“ (proximaham): mbH steht nicht immer hinter einem G
    "Name / Firma": r"(gmbh|\bmbh\b|gesellschaft|\bges\.|ag\b|ug\b|kg\b|ohg|"
                    r"e\.?k\.?|e\.?v\.?|gbr|ltd|inhaber|einzelunternehm|firma)",
    "Anschrift": r"\b\d{5}\s+[A-ZÄÖÜ][\wäöüß-]+|straße|strasse|str\.\s*\d|"
                 r"platz\s*\d|weg\s*\d",
    "E-Mail oder Kontaktformular": r"(mailto:|[\w.+-]+@[\w-]+\.[a-z]{2,}|kontaktformular)",
    "Telefon oder zweiter Kontaktweg": r"(tel:|telefon|fon:|\+49|\(0\d)",
    "Vertretungsberechtigte": r"(vertreten\s+durch|geschäftsführ|vorstand|inhaber)",
    "Registereintrag": r"(handelsregister|hrb|hra|amtsgericht|vereinsregister|"
                       r"registernummer)",
    "Umsatzsteuer-ID": r"(umsatzsteuer|ust[-\s]?idnr|ust[-\s]?id|vat[-\s]?id|DE\d{9})",
}

# Art. 13 DSGVO – Pflichtinhalte der Datenschutzerklärung
POLICY_SECTIONS = {
    "Verantwortlicher": r"(verantwortlich|controller|verantwortliche stelle)",
    "Verarbeitungszwecke": r"(zweck|purpose|wofür|verwenden wir)",
    "Rechtsgrundlagen": r"(rechtsgrundlage|art\.?\s*6|artikel\s*6|legal basis|"
                        r"berechtigtes interesse|einwilligung)",
    "Empfänger / Dienstleister": r"(empfänger|weitergabe|dienstleister|"
                                 r"auftragsverarbeit|dritte)",
    "Drittlandübermittlung": r"(drittland|drittstaat|usa|außerhalb der eu|"
                             r"standardvertragsklausel|angemessenheitsbeschluss)",
    "Speicherdauer": r"(speicherdauer|löschfrist|aufbewahrung|solange|"
                     r"gespeichert werden|retention)",
    "Betroffenenrechte": r"(auskunft|berichtigung|löschung|einschränkung|"
                         r"datenübertragbarkeit|widerspruch)",
    "Beschwerderecht": r"(beschwerde|aufsichtsbehörde|supervisory authority)",
    "Widerrufsrecht": r"(widerruf|widerrufen)",
    "Automatisierte Entscheidungen": r"(automatisiert|profiling|scoring|"
                                     r"automated decision)",
}


def _find_link(ctx: Context, pattern: str) -> str | None:
    for page in ctx.pages:
        for a in ctx.soup(page).find_all("a", href=True):
            haystack = f"{a['href']} {a.get_text(' ', strip=True)}"
            if re.search(pattern, haystack, re.I):
                return urlparse.urljoin(page.final_url or page.url, a["href"])
    return None


def _fetch_text(ctx: Context, url: str) -> tuple[str, int]:
    page = ctx.client.get(url)
    if not page.ok:
        return "", page.status
    return ctx.nur_text(
        page, ("script", "style", "nav", "header", "footer")), page.status


def _pflichtseite(ctx: Context, art: str) -> str | None:
    if not ctx.pflichtseiten and not ctx.extra.get("pflichtseiten_gesucht"):
        # Ohne Scanner (Einzelaufruf): selbst suchen, einmal
        from ..crawl import pflichtseiten
        ctx.pflichtseiten = pflichtseiten(ctx.client, ctx.base, ctx.pages)
        ctx.extra["pflichtseiten_gesucht"] = True
    page = ctx.pflichtseiten.get(art)
    return (page.final_url or page.url) if page else None


def _imprint(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    url = _pflichtseite(ctx, "impressum")
    if not url:
        out.append(Finding(
            id="legal.imprint.missing", category=L, severity=Severity.HIGH,
            title="Impressum nicht gefunden",
            summary="§ 5 DDG verlangt für geschäftsmäßige digitale Dienste "
                    "Anbieterinformationen, die leicht erkennbar, unmittelbar "
                    "erreichbar und ständig verfügbar sind.",
            recommendation="Impressum anlegen und im Footer jeder Seite verlinken.",
            effort_hours=(1.0, 3.0), tags=["pm"], claude_fixable=True,
            confidence=0.9,
            manual_check="Bei rein privaten, nicht geschäftsmäßigen Angeboten "
                         "kann die Pflicht entfallen – Scope klären.",
            fix_prompt="Lege eine Impressumsseite mit allen Pflichtangaben nach "
                       "§ 5 DDG an und verlinke sie im globalen Footer.",
            references=["https://www.gesetze-im-internet.de/ddg/__5.html"]))
        return out

    text, status = _fetch_text(ctx, url)
    missing = [name for name, pattern in IMPRINT_FIELDS.items()
               if not re.search(pattern, text, re.I)]
    # Zweiter Kontaktweg: Telefon im Impressum oder ein Kontaktformular auf
    # der Website – dieselbe Ermittlung wie für die NAP-Prüfung
    kontakt = kontakt_mod.ermitteln(ctx)
    if "Telefon oder zweiter Kontaktweg" in missing and kontakt.zweiter_weg:
        missing.remove("Telefon oder zweiter Kontaktweg")
    # Register/USt-ID sind rechtsformabhängig – nur als Hinweis führen
    hard_missing = [m for m in missing
                    if m not in ("Registereintrag", "Umsatzsteuer-ID")]

    if hard_missing:
        out.append(Finding(
            id="legal.imprint.incomplete", category=L, severity=Severity.HIGH,
            title=f"Impressum unvollständig ({plural(len(hard_missing), 'Pflichtangabe fehlt', 'Pflichtangaben fehlen')})",
            werte={"anzahl": len(hard_missing)},
            summary="Im Impressum wurden nicht alle nach § 5 DDG erwarteten "
                    "Angaben gefunden.",
            evidence=[f"Nicht gefunden: {m}" for m in hard_missing]
                     + [f"Rechtsformabhängig, nicht gefunden: {m}"
                        for m in missing if m not in hard_missing],
            url=url,
            recommendation="Fehlende Pflichtangaben ergänzen; bei "
                           "eingetragenen Unternehmen zusätzlich Register und "
                           "Registernummer sowie ggf. USt-IdNr.",
            effort_hours=(0.5, 2.0), tags=["pm"], claude_fixable=True,
            confidence=0.7,
            manual_check="Angaben gegen Handelsregister-/Gewerbedaten prüfen; "
                         "Textmuster können bei ungewöhnlicher Formatierung fehlschlagen.",
            fix_prompt="Ergänze die fehlenden Impressumsangaben nach § 5 DDG "
                       "und prüfe sie gegen die Registerdaten des Unternehmens."))
    else:
        out.append(Finding(
            id="legal.imprint.ok", category=L, severity=Severity.OK,
            title="Impressum vorhanden und formal vollständig",
            werte={"status": status},
            summary=f"Alle geprüften Pflichtangaben gefunden (HTTP {status}).",
            url=url, effort_hours=(0, 0), confidence=0.7,
            manual_check="Inhaltliche Richtigkeit gegen Registerdaten prüfen."))

    # Erreichbarkeit: maximal zwei Klicks
    if not any(re.search(IMPRINT_PATTERNS, str(a.get("href", "")) + a.get_text(), re.I)
               for a in ctx.soup(ctx.home).find_all("a", href=True)):
        out.append(Finding(
            id="legal.imprint.not_linked_home", category=L, severity=Severity.MEDIUM,
            title="Impressum nicht von der Startseite verlinkt",
            summary="„Unmittelbar erreichbar“ bedeutet in der Praxis: von jeder "
                    "Seite mit höchstens zwei Klicks erreichbar.",
            url=url, recommendation="Footer-Link auf allen Seiten ausspielen.",
            effort_hours=(0.3, 1.0), tags=["frontend"], claude_fixable=True,
            fix_prompt="Ergänze den Impressumslink im globalen Footer-Template."))
    return out


def _privacy_policy(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    url = _pflichtseite(ctx, "datenschutz")
    if not url:
        out.append(Finding(
            id="legal.privacy_policy.missing", category=P, severity=Severity.HIGH,
            title="Keine Datenschutzerklärung gefunden",
            summary="Ohne Datenschutzerklärung sind die Informationspflichten "
                    "nach Art. 13 DSGVO nicht erfüllt – schon das Ausliefern der "
                    "Seite verarbeitet personenbezogene Daten (IP-Adresse).",
            recommendation="Datenschutzerklärung erstellen und auf jeder Seite "
                           "verlinken.",
            effort_hours=(4.0, 12.0), tags=["pm"], claude_fixable=True,
            confidence=0.9,
            fix_prompt="Erstelle eine Datenschutzerklärung, die alle Pflichtinhalte "
                       "nach Art. 13 DSGVO abdeckt und die tatsächlich eingesetzten "
                       "Dienste benennt. Leite die Dienstliste aus dem Scan ab."))
        return out

    text, _ = _fetch_text(ctx, url)
    ctx.extra["privacy_policy_url"] = url
    ctx.extra["privacy_policy_text"] = text

    missing = [name for name, pattern in POLICY_SECTIONS.items()
               if not re.search(pattern, text, re.I)]
    # Den Datenschutzbeauftragten verlangt Art. 13 nur, wenn einer benannt
    # ist – in Deutschland meist erst ab 20 Personen (§ 38 BDSG). Fehlt er,
    # ist das kein Mangel, sondern eine Frage an den Betreiber.
    dsb_genannt = re.search(r"(datenschutzbeauftragt|data protection officer|"
                            r"\bdsb\b)", text, re.I)
    if not dsb_genannt and ctx.scope.is_yes("dpo"):
        missing.append("Datenschutzbeauftragter (laut Angabe benannt)")
    if missing:
        sev = Severity.HIGH if len(missing) >= 4 else Severity.MEDIUM
        out.append(Finding(
            id="legal.privacy_policy.incomplete", category=P, severity=sev,
            title=f"Datenschutzerklärung unvollständig ({plural(len(missing), 'Pflichtinhalt', 'Pflichtinhalte')})",
            werte={"anzahl": len(missing)},
            summary="Nicht alle nach Art. 13 DSGVO erforderlichen Angaben wurden "
                    "gefunden.",
            evidence=[f"Nicht gefunden: {m}" for m in missing], url=url,
            recommendation="Fehlende Abschnitte ergänzen: Verantwortlicher, Zwecke, "
                           "Rechtsgrundlagen, Empfänger, Drittlandtransfers, "
                           "Speicherdauer, Betroffenenrechte, Beschwerderecht.",
            effort_hours=(3.0, 10.0), tags=["pm"], claude_fixable=True,
            confidence=0.7,
            manual_check="Verständlichkeit und inhaltliche Richtigkeit juristisch "
                         "prüfen lassen; die Textsuche erkennt nur Stichworte.",
            fix_prompt="Ergänze in der Datenschutzerklärung die fehlenden "
                       "Pflichtinhalte nach Art. 13 DSGVO und formuliere sie in "
                       "klarer, einfacher Sprache."))
    else:
        out.append(Finding(
            id="legal.privacy_policy.ok", category=P, severity=Severity.OK,
            title="Datenschutzerklärung deckt die Pflichtinhalte formal ab",
            summary="Alle geprüften Abschnitte nach Art. 13 DSGVO wurden gefunden.",
            url=url, effort_hours=(0, 0), confidence=0.6,
            manual_check="Inhaltliche Richtigkeit und Aktualität prüfen."))

    # --- Beobachtete vs. genannte Dienstleister
    disclosed = text.lower()
    observed = ctx.extra.get("third_party", {})
    undisclosed = []
    for domain in observed:
        core = re.sub(r"^(www|cdn|static|js|api|assets|c|s)\d*\.", "", domain)
        brand = core.split(".")[0]
        if len(brand) < 4:
            continue
        vendor = vendor_db.finde(domain)
        namen = [vendor.name.lower()] if vendor else []
        if brand not in disclosed and core not in disclosed and \
                not any(n in disclosed for n in namen):
            undisclosed.append(domain)
    if undisclosed:
        out.append(Finding(
            id="legal.vendor_disclosure_gap", category=P,
            severity=Severity.HIGH if len(undisclosed) > 3 else Severity.MEDIUM,
            werte={"anzahl": len(undisclosed)},
            title=f"{plural(len(undisclosed), "eingebundener Dienst nicht in der ", "eingebundene Dienste nicht in der ")}"
                  f"Datenschutzerklärung genannt",
            summary="Diese Drittanbieter werden technisch eingebunden, tauchen im "
                    "Text der Datenschutzerklärung aber nicht auf. Jeder Empfänger "
                    "personenbezogener Daten muss dort abgebildet sein.",
            evidence=[f"{d} ({n}× eingebunden)" for d, n in
                      list(observed.items()) if d in undisclosed],
            url=url,
            recommendation="Datenschutzerklärung und Verarbeitungsverzeichnis um "
                           "die tatsächlich eingesetzten Dienste ergänzen – oder "
                           "die Dienste entfernen.",
            effort_hours=(2.0, 8.0), tags=["pm"], claude_fixable=True,
            confidence=0.75,
            manual_check="Prüfen, ob der Dienst personenbezogene Daten erhält und "
                         "unter welchem Namen er in der Erklärung geführt wird "
                         "(Markenname kann abweichen).",
            evidence_required=["ropa", "dpa"],
            fix_prompt="Gleiche die Liste der technisch eingebundenen Drittanbieter "
                       "mit der Datenschutzerklärung ab: ergänze fehlende Empfänger "
                       "mit Zweck, Rechtsgrundlage und Drittlandhinweis oder "
                       "entferne nicht benötigte Dienste."))

    # --- Kontaktweg für Betroffenenrechte
    if not re.search(r"(mailto:|[\w.+-]+@[\w-]+\.[a-z]{2,}|kontaktformular|"
                     r"betroffenenrechte|auskunftsersuchen)", text, re.I):
        out.append(Finding(
            id="privacy.dsar_contact", category=P, severity=Severity.MEDIUM,
            title="Kein Kontaktweg für Betroffenenrechte erkennbar",
            summary="Betroffene müssen ihre Rechte einfach ausüben können.",
            url=url,
            recommendation="Konkreten Kontaktweg (E-Mail oder Formular) für "
                           "Auskunft, Löschung und Widerspruch angeben.",
            effort_hours=(1.0, 3.0), tags=["pm"], claude_fixable=True,
            evidence_required=["dsar_prozess"],
            manual_check="Prozess hinter dem Kontaktweg testen: Fristen, "
                         "Identitätsprüfung, Export, Weitergabe an Downstream-Systeme.",
            fix_prompt="Ergänze einen klaren Kontaktweg für Betroffenenrechte und "
                       "dokumentiere den internen Bearbeitungsprozess."))
    return out


def _shop_duties(ctx: Context) -> list[Finding]:
    """B2C-Shop-Pflichten: AGB, Widerrufsbelehrung, Preisangaben."""
    out: list[Finding] = []
    if not ctx.stack.ecommerce and not ctx.scope.is_yes("zahlungsdaten"):
        return out
    if ctx.scope.is_no("zielgruppe") or str(ctx.scope.zielgruppe).lower() == "b2b":
        return out

    for pattern, fid, label in (
            (TERMS_PATTERNS, "legal.terms.missing", "AGB / Nutzungsbedingungen"),
            (WITHDRAWAL_PATTERNS, "legal.withdrawal.missing", "Widerrufsbelehrung")):
        if not _find_link(ctx, pattern):
            out.append(Finding(
                id=fid, category=L,
                severity=Severity.CONDITIONAL if ctx.scope.is_unknown("zielgruppe")
                else Severity.HIGH,
                title=f"{label} nicht verlinkt",
                summary=f"Für Verbrauchergeschäfte im elektronischen Geschäftsverkehr "
                        f"ist {label} regelmäßig erforderlich.",
                recommendation=f"{label} erstellen und im Footer sowie im "
                               f"Bestellprozess verlinken.",
                effort_hours=(2.0, 8.0), tags=["pm"], scope_dependent=True,
                confidence=0.8,
                manual_check="Zielgruppe (B2C/B2B) und Vertragsart klären; bei "
                             "reinem B2B gelten andere Anforderungen.",
                claude_fixable=False))
    return out


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for fn in (_imprint, _privacy_policy, _shop_duties):
        try:
            out.extend(fn(ctx))
        except Exception as exc:  # pragma: no cover
            out.append(Finding(id=f"legal.error.{fn.__name__}", category=L,
                               severity=Severity.INFO,
                               title=f"Prüfung {fn.__name__} fehlgeschlagen",
                               summary=str(exc), effort_hours=(0, 0)))
    return out
