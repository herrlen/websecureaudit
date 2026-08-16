"""Kontrollkatalog: Framework-Zuordnung, Blocker-Regeln, Standard-Referenzen.

Hier steht, welcher technische Befund auf welche Rechts- bzw. Standardnorm
einzahlt und unter welchen Bedingungen er die Produktionsfreigabe verhindert.
Die Zuordnung ist bewusst datengetrieben, damit sie ohne Codeänderung
gepflegt werden kann.
"""
from __future__ import annotations

import re
from typing import Callable

from .scope import Scope

# ---------------------------------------------------------------------------
# 1) Framework-Mapping: Präfix der Befund-ID -> Normbezüge
# ---------------------------------------------------------------------------
FRAMEWORKS: list[tuple[str, list[str]]] = [
    (r"^sec\.no_https|^sec\.tls", ["GDPR-Art-32", "RFC-9325", "OWASP-ASVS-5.0-V13"]),
    (r"^sec\.hsts", ["RFC-6797", "OWASP-ASVS-5.0-V13"]),
    (r"^sec\.csp|^sec\.clickjacking|^sec\.xcto|^sec\.referrer|^sec\.permissions|^sec\.coop",
     ["OWASP-Top10-2025-A02", "OWASP-ASVS-5.0-V14"]),
    (r"^sec\.cookie", ["OWASP-ASVS-5.0-V3", "GDPR-Art-32"]),
    (r"^sec\.form\.csrf", ["OWASP-ASVS-5.0-V4", "OWASP-Top10-2025-A01"]),
    (r"^sec\.form\.password_http|^sec\.form\.http_action",
     ["GDPR-Art-32", "OWASP-ASVS-5.0-V13"]),
    (r"^sec\.mixed_content", ["OWASP-ASVS-5.0-V13"]),
    (r"^sec\.cors", ["OWASP-Top10-2025-A02", "OWASP-ASVS-5.0-V14"]),
    (r"^sec\.info_leak", ["OWASP-Top10-2025-A02"]),
    (r"^expo\.", ["GDPR-Art-32", "OWASP-Top10-2025-A02", "NIS2-§30-BSIG"]),
    (r"^cur\.", ["GDPR-Art-32-1-b", "OWASP-Top10-2025-A03", "NIS2-§30-BSIG"]),
    (r"^auth\.mfa|^auth\.webauthn", ["NIS2-§30-BSIG-Nr-10", "OWASP-ASVS-5.0-V6",
                                     "BSI-Passkeys"]),
    (r"^auth\.totp", ["RFC-6238", "OWASP-ASVS-5.0-V6"]),
    (r"^auth\.oauth|^auth\.oidc", ["RFC-9700", "RFC-6749", "OWASP-ASVS-5.0-V7"]),
    (r"^auth\.session", ["OWASP-ASVS-5.0-V3", "OWASP-Top10-2025-A07"]),
    (r"^auth\.password|^auth\.reset|^auth\.ratelimit",
     ["OWASP-ASVS-5.0-V6", "OWASP-Top10-2025-A07"]),
    (r"^auth\.", ["OWASP-Top10-2025-A07", "GDPR-Art-32"]),
    (r"^consent\.", ["GDPR-Art-4-11", "GDPR-Art-7", "TDDDG-§25", "EDPB-05/2020"]),
    (r"^privacy\.policy|^privacy\.transparency",
     ["GDPR-Art-12", "GDPR-Art-13", "EDPB-Transparenz"]),
    (r"^privacy\.vendor|^privacy\.processor", ["GDPR-Art-28", "EDPB-07/2020"]),
    (r"^privacy\.transfer", ["GDPR-Kap-V", "SCC-2021/914", "EDPB-01/2020"]),
    (r"^privacy\.dsar|^privacy\.rights", ["GDPR-Art-15-22"]),
    (r"^privacy\.retention", ["GDPR-Art-5-1-e", "GDPR-Art-25"]),
    (r"^privacy\.dpia", ["GDPR-Art-35"]),
    (r"^privacy\.google_fonts|^privacy\.youtube",
     ["GDPR-Art-6", "TDDDG-§25", "LG-München-3-O-17493/20"]),
    (r"^privacy\.", ["GDPR-Art-5", "GDPR-Art-6"]),
    (r"^legal\.imprint", ["DDG-§5"]),
    (r"^legal\.privacy_policy", ["GDPR-Art-12", "GDPR-Art-13", "EDPB-Transparenz"]),
    (r"^legal\.(terms|withdrawal)", ["BGB-§312d", "EGBGB-Art-246a"]),
    (r"^legal\.", ["DDG-§5", "GDPR-Art-13"]),
    (r"^a11y\.", ["BFSG", "EN-301-549", "WCAG-2.1-AA"]),
    (r"^nis2\.", ["NIS2-§30-BSIG", "ISO-27001"]),
    (r"^dsa\.", ["DSA-VO-2022/2065"]),
    (r"^ai\.act|^ai\.transparency|^ai\.prohibited|^ai\.classification",
     ["AI-Act-VO-2024/1689", "AI-Omnibus-VO-2026/1744"]),
    (r"^ai\.provenance|^ai\.inventory", ["AI-Act-Art-11", "ISO-42001", "OWASP-AISVS-1.0"]),
    (r"^ai\.injection|^ai\.rag", ["OWASP-GenAI-2026-LLM01", "OWASP-AISVS-1.0", "BSI-LLM"]),
    (r"^ai\.output", ["OWASP-GenAI-2026-LLM05", "OWASP-AISVS-1.0"]),
    (r"^ai\.agent|^ai\.tools", ["OWASP-Agentic-2026", "OWASP-GenAI-2026-LLM06"]),
    (r"^ai\.dlp|^ai\.minimization", ["GDPR-Art-5-1-c", "CNIL-AI"]),
    (r"^ai\.logging", ["AI-Act-Art-12", "GDPR-Art-5"]),
    (r"^ai\.oversight", ["AI-Act-Art-14", "GDPR-Art-22"]),
    (r"^ai\.vendor|^ai\.supplychain", ["NIS2-§30-BSIG", "GDPR-Art-28", "ISO-42001"]),
    (r"^ai\.", ["AI-Act-VO-2024/1689", "OWASP-AISVS-1.0"]),
    (r"^evid\.", ["GDPR-Art-5-2", "GDPR-Art-24"]),
    (r"^perf\.", ["Core-Web-Vitals"]),
    (r"^seo\.|^geo\.", []),
]


def frameworks_for(finding_id: str) -> list[str]:
    for pattern, refs in FRAMEWORKS:
        if re.match(pattern, finding_id):
            return list(refs)
    return []


# ---------------------------------------------------------------------------
# 2) Blocker-Regeln
# ---------------------------------------------------------------------------
# Eine Bedingung sieht den Befund *und* den Scope. Der Befund trägt mit
# `scope_dependent` und `confidence`, wie belastbar die Beobachtung ist.
Condition = Callable[["Finding", Scope], bool]

# Unterhalb dieser Beobachtungssicherheit wird nie zum Blocker eskaliert –
# eine 50-%-Heuristik darf keine Produktionsfreigabe verhindern.
MIN_BLOCKER_CONFIDENCE = 0.75


def _always(_f, _s: Scope) -> bool:
    return True


def _confirmed(f, _s: Scope) -> bool:
    """Beobachtung steht für sich, hängt also an keinem offenen Scope-Merkmal."""
    return not f.scope_dependent


def _b2c_service_scope(scope: Scope) -> bool:
    """BFSG erfasst B2C-Dienstleistungen; Kleinstunternehmen sind ausgenommen."""
    if str(scope.zielgruppe).lower() not in ("b2c", "beides"):
        return False
    try:
        staff = int(re.sub(r"\D", "", str(scope.mitarbeiterzahl)) or 0)
    except ValueError:
        staff = 0
    return staff >= 10 or scope.is_unknown("mitarbeiterzahl")


def _b2c_service(_f, scope: Scope) -> bool:
    return _b2c_service_scope(scope)


def _nis2(_f, scope: Scope) -> bool:
    return scope.is_yes("nis2_status") or scope.is_yes("kritis")


def _ai(f, scope: Scope) -> bool:
    """Nur blockieren, wenn KI ausdrücklich angegeben oder hart nachgewiesen
    ist. Ein Live-Chat-Widget allein ist kein KI-System."""
    return scope.is_yes("ki_einsatz") or not f.scope_dependent


def _agents(_f, scope: Scope) -> bool:
    return scope.is_yes("ki_agenten")


def _admin_exposed(_f, scope: Scope) -> bool:
    return scope.is_yes("admin_zugang_oeffentlich")


def _dpia_needed(_f, scope: Scope) -> bool:
    return (scope.is_yes("art9_daten") or scope.is_yes("profiling")
            or scope.is_yes("ki_entscheidungen"))


# (Regex auf Befund-ID, Bedingung, Begründung)
BLOCKER_RULES: list[tuple[str, Condition, str]] = [
    # --- Transport & Geheimnisse
    (r"^sec\.no_https$", _always,
     "Ohne Transportverschlüsselung sind alle Eingaben mitlesbar."),
    (r"^sec\.tls\.invalid_cert$", _always,
     "Ungültiges Zertifikat – Browser warnen, Vertrauen und Conversion brechen ein."),
    (r"^sec\.tls\.expiry$", _always,
     "Abgelaufenes Zertifikat blockiert den Zugang faktisch."),
    (r"^sec\.form\.password_http$", _always,
     "Zugangsdaten werden unverschlüsselt übertragen."),
    (r"^expo\.(env|git|backup_archive|wpconfig)", _always,
     "Produktive Geheimnisse bzw. Quellcode sind öffentlich abrufbar; "
     "Zugangsdaten müssen rotiert werden."),

    # --- Consent / TDDDG
    (r"^consent\.pre_consent_tracking$", _always,
     "Einwilligungspflichtige Zugriffe auf das Endgerät erfolgen vor der "
     "Einwilligung (§ 25 TDDDG)."),
    (r"^consent\.preselected$", _confirmed,
     "Vorausgewählte Einwilligung ist keine wirksame Einwilligung."),
    (r"^consent\.no_reject$", _confirmed,
     "Ohne gleichwertige Ablehnmöglichkeit ist die Einwilligung nicht freiwillig."),
    (r"^consent\.missing_cmp$", _always,
     "Einwilligungspflichtige Dienste ohne jede Einwilligungsabfrage."),

    # --- Pflichtangaben
    (r"^legal\.imprint\.missing$", _always,
     "Anbieterkennzeichnung nach § 5 DDG fehlt bzw. ist nicht erreichbar."),
    (r"^legal\.privacy_policy\.missing$", _always,
     "Ohne Datenschutzerklärung sind die Informationspflichten nach "
     "Art. 13 DSGVO nicht erfüllt."),

    # --- Authentifizierung
    (r"^auth\.admin\.no_mfa$", _nis2,
     "§ 30 BSIG verlangt für erfasste Einrichtungen Multi-Faktor- oder "
     "kontinuierliche Authentifizierung."),
    (r"^auth\.admin\.exposed_no_protection$", _admin_exposed,
     "Öffentlich erreichbare Administration ohne zusätzlichen Schutz."),

    # --- KI
    (r"^ai\.transparency\.missing$", _ai,
     "Kennzeichnungspflicht für KI-Interaktion bzw. synthetische Inhalte "
     "(AI Act, Enforcement seit 2. August 2026)."),
    (r"^ai\.provenance\.missing$", _ai,
     "Ohne KI-Inventar und Modell-Provenienz ist weder Klassifizierung noch "
     "Incident Response möglich."),
    (r"^ai\.classification\.missing$", _ai,
     "Ohne AI-Act-Klassifizierung ist nicht bewertet, ob eine verbotene "
     "Praxis oder ein Hochrisiko-Anwendungsfall vorliegt."),
    (r"^ai\.agent\.excessive_agency$", _agents,
     "Agent mit weitreichenden Rechten ohne serverseitige Autorisierung."),
    (r"^ai\.key_exposed$", _always,
     "KI-API-Schlüssel im Client-Code – unmittelbarer Missbrauch möglich."),
    (r"^ai\.injection\.unprotected$", _ai,
     "Fremde Inhalte gelangen ungeprüft in privilegierte Prompts."),

    # --- NIS2 / Nachweise
    (r"^nis2\.measures\.missing$", _nis2,
     "Der Maßnahmenkatalog des § 30 BSIG ist nicht eingerichtet bzw. "
     "nicht dokumentiert."),
    (r"^evid\.dpia$", _dpia_needed,
     "Hochrisiko-Indikatoren vorhanden, aber keine Datenschutz-Folgenabschätzung."),
    (r"^evid\.ai_(inventory|classification|redteam)$", _ai,
     "Ohne diese Nachweise ist der KI-Einsatz nicht freigabefähig."),
    (r"^evid\.isms$", _nis2, "NIS2-Pflicht ohne ISMS-Nachweis."),

    # --- Barrierefreiheit
    (r"^a11y\.statement$", _b2c_service,
     "Erfasste B2C-Dienstleistung ohne Erklärung zur Barrierefreiheit (BFSG)."),
]


def blocker_reason(finding, scope: Scope) -> str | None:
    """Begründung, warum dieser Befund den Go-Live verhindert – sonst None.

    `finding` darf auch eine Befund-ID sein; dann wird eine belastbare
    Beobachtung unterstellt (nützlich für Tests und Regelprüfungen).
    """
    if isinstance(finding, str):
        from .models import Category, Finding, Severity
        finding = Finding(id=finding, title="", category=Category.SECURITY,
                          severity=Severity.HIGH)
    if finding.confidence < MIN_BLOCKER_CONFIDENCE:
        return None
    for pattern, condition, reason in BLOCKER_RULES:
        if re.match(pattern, finding.id) and condition(finding, scope):
            return reason
    return None


def would_block(finding, scope: Scope) -> str | None:
    """Wie `blocker_reason`, ignoriert aber die Konfidenzschwelle.

    Damit lässt sich ausweisen: „wird zum Blocker, sobald bestätigt“.
    """
    for pattern, condition, reason in BLOCKER_RULES:
        if re.match(pattern, finding.id) and condition(finding, scope):
            return reason
    return None


# ---------------------------------------------------------------------------
# 3) Standard-Referenzen für den Report
# ---------------------------------------------------------------------------
STANDARDS = [
    ("DSGVO (VO 2016/679)", "Rechtmäßigkeit, Transparenz, Betroffenenrechte, "
                            "Sicherheit der Verarbeitung, Rechenschaftspflicht"),
    ("TDDDG § 25", "Einwilligung für Speichern/Auslesen von Informationen auf "
                   "dem Endgerät – unabhängig vom Personenbezug"),
    ("DDG § 5", "Anbieterkennzeichnung: leicht erkennbar, unmittelbar "
                "erreichbar, ständig verfügbar"),
    ("BSIG § 30 (NIS2-Umsetzung, in Kraft seit 06.12.2025)",
     "Risikomanagement inkl. MFA/kontinuierlicher Authentifizierung, "
     "Lieferkettensicherheit, Schwachstellenmanagement, Nachweispflicht"),
    ("DSA (VO 2022/2065)", "Pflichten für Vermittler-, Hosting- und "
                           "Plattformdienste – nicht für reine Unternehmensauftritte"),
    ("AI Act (VO 2024/1689) i.d.F. AI Omnibus (VO 2026/1744)",
     "Verbote seit 02.02.2025, GPAI seit 02.08.2025, allgemeine Anwendung und "
     "Transparenzpflichten seit 02.08.2026; High-Risk nach Annex III "
     "verschoben auf 02.12.2027, Annex-I-Produkte auf 02.08.2028"),
    ("BFSG (seit 28.06.2025)", "Barrierefreiheit erfasster B2C-Dienstleistungen; "
                               "Ausnahme für Kleinstunternehmen"),
    ("OWASP ASVS 5.0", "technische Verifikationsbaseline für Webanwendungen"),
    ("OWASP Top 10:2025", "Risikoklassifikation, u.a. Broken Access Control, "
                          "Supply Chain Failures"),
    ("OWASP AISVS 1.0 (24.06.2026)", "verifizierbare KI-Sicherheitsanforderungen"),
    ("OWASP GenAI LLM Top 10:2026 (03.08.2026)", "aktuelle GenAI-Bedrohungstaxonomie"),
    ("OWASP Top 10 for Agentic Applications 2026", "Risiken autonomer KI-Systeme"),
    ("ISO/IEC 27001:2022 / 27002:2022", "ISMS-Rahmen und Control-Guidance"),
    ("ISO/IEC 42001:2023 / 23894:2023 / 42005:2025",
     "KI-Managementsystem, KI-Risikomanagement, AI Impact Assessment"),
    ("RFC 9700 / RFC 6238 / RFC 6797 / WebAuthn L2",
     "OAuth-2.0-Security-BCP, TOTP, HSTS, phishingresistente Authentifizierung"),
]

# Rechtsstand, gegen den geprüft wird – im Report ausgewiesen
LEGAL_BASELINE = {
    "stand": "2026-08-16",
    "hinweise": [
        "Die ePrivacy-Verordnung (Vorschlag 2017/0003/COD) wurde zurückgezogen – "
        "maßgeblich sind ePrivacy-Richtlinie und § 25 TDDDG.",
        "NIS2 ist in Deutschland seit dem 06.12.2025 über das BSIG umgesetzt.",
        "Der AI Omnibus (VO 2026/1744) hat die High-Risk-Fristen auf den "
        "02.12.2027 (Annex III) bzw. 02.08.2028 (Annex I) verschoben.",
        "Eine pauschale 2FA-Pflicht für Kundenkonten besteht nicht; für "
        "NIS2-pflichtige Einrichtungen ist MFA dagegen ausdrücklich Teil des "
        "Maßnahmenkatalogs.",
    ],
}
