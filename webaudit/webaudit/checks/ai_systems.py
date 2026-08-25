"""KI: AI-Act-Einordnung und KI-spezifische Sicherheit.

Was von außen sichtbar ist: eingebundene KI-Dienste, Chat-Widgets, im Client
liegende Schlüssel oder System-Prompts, Kennzeichnung der KI-Interaktion.

Was nicht von außen sichtbar ist – und deshalb als Nachweis oder manueller
Test geführt wird: Modell-Provenienz, Datenminimierung an der Provider-Grenze,
Prompt-Injection-Resistenz, Tool-Berechtigungen, Output-Validierung, Logging,
Human Oversight und Lieferantenrisiko.
"""
from __future__ import annotations

import re

from ..context import Context
from ..models import Category, Finding, Severity

G = Category.AI_GOVERNANCE
S = Category.AI_SECURITY

AI_PROVIDERS = {
    "api.openai.com": "OpenAI", "oaidalleapi": "OpenAI",
    "openai.azure.com": "Azure OpenAI", "cognitiveservices.azure.com": "Azure AI",
    "api.anthropic.com": "Anthropic", "claude.ai": "Anthropic",
    "generativelanguage.googleapis.com": "Google Gemini",
    "aiplatform.googleapis.com": "Google Vertex AI",
    "api.mistral.ai": "Mistral", "api.cohere": "Cohere",
    "api-inference.huggingface.co": "Hugging Face",
    "bedrock": "AWS Bedrock", "api.perplexity.ai": "Perplexity",
    "api.deepseek.com": "DeepSeek", "api.x.ai": "xAI",
    "api.elevenlabs.io": "ElevenLabs", "api.stability.ai": "Stability AI",
    "api.replicate.com": "Replicate", "api.together.xyz": "Together AI",
}

# Plattformen, deren Kernfunktion ein KI-/LLM-Bot ist
AI_BOT_PLATFORMS = {
    "Botpress": r"cdn\.botpress\.cloud",
    "Voiceflow": r"cdn\.voiceflow\.com",
    "Chatbase": r"chatbase\.co",
    "Landbot": r"landbot\.io",
    "Ada": r"static\.ada\.support",
    "Kore.ai": r"kore\.ai/webclient",
    "Sitegpt": r"sitegpt\.ai",
}

# Live-Chat-Systeme: können KI-Funktionen haben, werden aber häufig rein
# menschlich betrieben. Sie allein begründen deshalb keinen KI-Einsatz.
LIVE_CHAT_WIDGETS = {
    "Intercom": r"widget\.intercom\.io|intercomSettings",
    "Drift": r"js\.driftt\.com|drift\.load",
    "Tidio": r"code\.tidio\.co",
    "Crisp": r"client\.crisp\.chat",
    "Zendesk": r"static\.zdassets\.com|zEmbed",
    "Freshchat": r"wchat\.freshchat\.com",
    "LiveChat": r"cdn\.livechatinc\.com",
    "HubSpot Chat": r"js\.hs-scripts\.com|hubspot.*conversations",
    "Userlike": r"userlike\.com/live_chat",
}

AI_FRAMEWORKS = {
    "Vercel AI SDK": r"@ai-sdk|useChat\(|streamText\(",
    "LangChain": r"langchain",
    "LlamaIndex": r"llamaindex|llama_index",
    "Transformers.js": r"@xenova/transformers|transformers\.js",
    "OpenAI JS SDK": r"openai/(dist|index)|new OpenAI\(",
}

# Schlüsselformate, die niemals im Client stehen dürfen
KEY_PATTERNS = {
    "OpenAI": r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}",
    "Anthropic": r"\bsk-ant-[A-Za-z0-9_-]{20,}",
    "Google API": r"\bAIza[0-9A-Za-z_-]{30,}",
    "Hugging Face": r"\bhf_[A-Za-z0-9]{20,}",
    "Replicate": r"\br8_[A-Za-z0-9]{30,}",
    "Cohere / generisch": r"\b(?:api[_-]?key|apikey|secret)[\"']?\s*[:=]\s*"
                         r"[\"'][A-Za-z0-9_-]{24,}[\"']",
}

SYSTEM_PROMPT_HINTS = re.compile(
    r"(systemPrompt|system_prompt|\"role\"\s*:\s*\"system\"|"
    r"you are a helpful|du bist ein hilfreicher|act as an? )", re.I)

# Bewusst enger als „irgendwo steht KI": ein beiläufiges „KI" im Fließtext
# oder in einem Kommentar ist keine Kennzeichnung der Interaktion.
AI_DISCLOSURE = re.compile(
    r"(künstliche[rn]?\s+intelligenz"
    r"|ki[- ]?(assistent|assistenz|chat|bot|system|gestützt|basiert|generiert)"
    r"|(mit|durch|von)\s+ki\b"
    r"|automatisiert(er|e)?\s+(assistent|antwort|beratung)"
    r"|chatbot|virtueller?\s+assistent|maschinell\s+erzeugt"
    r"|ai[- ]?(assistant|generated|powered|chat))", re.I)

# HTML-Kommentare zählen nicht als Kennzeichnung – sie sind für Nutzer unsichtbar.
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)


def _detect(ctx: Context) -> dict:
    html = ctx.html_all + ctx.extra.get("preconsent_html", "")
    providers = sorted({name for needle, name in AI_PROVIDERS.items()
                        if needle in html})
    bots = sorted({name for name, pattern in AI_BOT_PLATFORMS.items()
                   if re.search(pattern, html, re.I)})
    chats = sorted({name for name, pattern in LIVE_CHAT_WIDGETS.items()
                    if re.search(pattern, html, re.I)})
    frameworks = sorted({name for name, pattern in AI_FRAMEWORKS.items()
                         if re.search(pattern, html, re.I)})
    return {"providers": providers, "widgets": bots, "live_chat": chats,
            "frameworks": frameworks, "html": html}


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    detected = _detect(ctx)
    html = detected["html"]
    scope = ctx.scope

    # „Hart nachgewiesen“: ein KI-Provider-Endpunkt, ein KI-Framework oder
    # eine Bot-Plattform, deren Kernfunktion ein LLM ist. Ein Live-Chat-Widget
    # zählt bewusst nicht dazu – es wird häufig rein menschlich betrieben.
    ai_confirmed = bool(detected["providers"] or detected["widgets"]
                        or detected["frameworks"])
    ai_declared = scope.is_yes("ki_einsatz")
    ai_denied = scope.is_no("ki_einsatz")
    ai_observed = ai_confirmed
    ai_active = ai_confirmed or ai_declared
    # scope_dependent = die KI-Annahme hängt an einer noch offenen Angabe
    dep = not (ai_confirmed or ai_declared)
    ctx.extra["ai_detected"] = detected

    # Live-Chat ohne weitere KI-Signale: nachfragen statt behaupten
    if detected["live_chat"] and not ai_confirmed and not ai_declared:
        out.append(Finding(
            id="ai.chat.unclear", category=G,
            severity=Severity.INFO if ai_denied else Severity.CONDITIONAL,
            title=f"Live-Chat erkannt ({', '.join(detected['live_chat'])}) – "
                  f"KI-Anteil unklar",
            summary="Live-Chat-Systeme werden oft rein menschlich betrieben, "
                    "bieten aber zunehmend KI-Antworten oder Zusammenfassungen. "
                    "Ob eine KI-Funktion aktiv ist, lässt sich von außen nicht "
                    "entscheiden – und davon hängt ab, ob die "
                    "Transparenzpflicht des AI Act greift.",
            evidence=[f"Erkannt: {', '.join(detected['live_chat'])}"],
            recommendation="Beim Anbieter prüfen, ob KI-Funktionen aktiviert "
                           "sind, und das Ergebnis im Scope festhalten.",
            effort_hours=(0.5, 2.0), tags=["pm"], confidence=0.9,
            scope_dependent=True, automated=True,
            manual_check="Anbieter-Konfiguration prüfen: KI-Antworten, "
                         "Auto-Reply, Zusammenfassungen, Übersetzung."))

    # ---------------------------------------------------------- Inventar
    if ai_observed:
        out.append(Finding(
            id="ai.inventory.detected", category=G, severity=Severity.INFO,
            title="KI-Komponenten erkannt",
            summary="Diese Bestandteile lösen eine AI-Act-Einordnung aus: "
                    "je Funktion sind Rolle (Anbieter/Betreiber) und Risikoklasse "
                    "zu bestimmen.",
            evidence=[f"Provider: {', '.join(detected['providers'])}" if detected["providers"] else "",
                      f"KI-Bot-Plattform: {', '.join(detected['widgets'])}" if detected["widgets"] else "",
                      f"Framework: {', '.join(detected['frameworks'])}" if detected["frameworks"] else ""],
            effort_hours=(0, 0), confidence=0.85))

    if ai_observed and ai_denied:
        out.append(Finding(
            id="ai.scope.contradiction", category=G, severity=Severity.HIGH,
            title="Scope sagt „keine KI“, technisch wurde aber KI erkannt",
            summary="Widerspruch zwischen Selbstauskunft und Beobachtung. Solche "
                    "Abweichungen deuten auf Schatten-KI hin – eingekaufte Widgets "
                    "oder Plugins mit KI-Funktion, die nicht inventarisiert sind.",
            evidence=[f"Erkannt: {', '.join(detected['providers'] + detected['widgets'] + detected['frameworks'])}"],
            recommendation="KI-Inventar erstellen und Scope korrigieren.",
            effort_hours=(2.0, 8.0), tags=["pm"], confidence=0.85,
            manual_check="Klären, welche eingekauften Komponenten KI enthalten.",
            claude_fixable=True,
            fix_prompt="Erstelle ein vollständiges KI-Inventar aller eingesetzten "
                       "Komponenten inklusive eingekaufter Widgets und Plugins."))

    if scope.is_unknown("ki_einsatz") and not ai_observed:
        out.append(Finding(
            id="ai.scope.unknown", category=G, severity=Severity.CONDITIONAL,
            title="KI-Einsatz nicht angegeben",
            summary="Ohne Angabe kann nicht bewertet werden, ob AI-Act-Pflichten "
                    "greifen. Von außen wurde keine KI erkannt – das schließt "
                    "serverseitige KI aber nicht aus.",
            recommendation="Scope-Frage `ki_einsatz` beantworten.",
            effort_hours=(0.2, 0.5), automated=True, scope_dependent=True,
            manual_check="Auch serverseitige KI (Scoring, Empfehlungen, "
                         "Textgenerierung im Backend) berücksichtigen."))

    # ------------------------------------------------ Schlüssel im Client
    # Unabhängig vom KI-Scope: ein Schlüssel im Client ist immer ein Problem.
    leaked: list[str] = []
    for name, pattern in KEY_PATTERNS.items():
        for match in re.finditer(pattern, html):
            token = match.group(0)
            leaked.append(f"{name}: {token[:12]}…{token[-4:]} ({len(token)} Zeichen)")
    if leaked:
        out.append(Finding(
            id="ai.key_exposed", category=S, severity=Severity.CRITICAL,
            title="API-Schlüssel im ausgelieferten Client-Code",
            summary="Ein im Browser sichtbarer Schlüssel kann von jedem Besucher "
                    "verwendet werden – auf Kosten des Betreibers und mit dessen "
                    "Kontingenten und Rechten.",
            evidence=leaked[:8],
            recommendation="Schlüssel sofort rotieren, Aufrufe über einen "
                           "serverseitigen Proxy mit Authentifizierung, Rate-Limit "
                           "und Kostenbegrenzung führen.",
            effort_hours=(4.0, 16.0), tags=["backend"], confidence=0.95,
            claude_fixable=True,
            fix_prompt="Entferne den API-Schlüssel aus dem Client, rotiere ihn beim "
                       "Anbieter und implementiere einen serverseitigen Proxy-"
                       "Endpunkt mit Authentifizierung, Rate-Limiting, Nutzungs- "
                       "und Kostenlimit."))

    if not ai_active:
        return out

    # ------------------------------------------------- AI-Act-Transparenz
    sichtbar = HTML_COMMENT.sub(" ", html)
    disclosed = bool(AI_DISCLOSURE.search(sichtbar))
    if detected["widgets"] or detected["providers"]:
        out.append(Finding(
            id="ai.transparency.missing" if not disclosed else "ai.transparency.ok",
            category=G,
            severity=Severity.HIGH if not disclosed else Severity.OK,
            title="Keine erkennbare Kennzeichnung der KI-Interaktion"
                  if not disclosed else "KI-Interaktion wird gekennzeichnet",
            summary="Der AI Act verlangt, dass Menschen erkennen können, wenn sie "
                    "mit einem KI-System interagieren; bestimmte synthetische "
                    "Inhalte sind zu kennzeichnen. Die entsprechenden "
                    "Transparenzpflichten stehen seit dem 2. August 2026 im "
                    "Enforcement-Scope."
            if not disclosed else "Ein Hinweis auf KI-Einsatz wurde im Seiteninhalt "
                                  "gefunden.",
            evidence=[f"Erkannt: {', '.join(detected['widgets'] + detected['providers'])}",
                      f"Hinweistext gefunden: {'ja' if disclosed else 'nein'}"],
            recommendation="Deutlich sichtbar kennzeichnen, dass die Antworten von "
                           "einem KI-System stammen – im Chat-Header und in der "
                           "ersten Nachricht. KI-generierte Medien maschinenlesbar "
                           "markieren.",
            effort_hours=(1.0, 4.0) if not disclosed else (0, 0), tags=["frontend"],
            confidence=0.8 if ai_confirmed else 0.6, scope_dependent=dep,
            claude_fixable=not disclosed,
            manual_check="Kennzeichnung im laufenden Widget prüfen – der Text wird "
                         "oft erst per JavaScript geladen.",
            fix_prompt="Kennzeichne die KI-Interaktion deutlich: Hinweis im "
                       "Chat-Header, in der Eröffnungsnachricht und in der "
                       "Datenschutzerklärung; KI-generierte Inhalte markieren.",
            references=["https://eur-lex.europa.eu/eli/reg/2024/1689/oj"]))

    if SYSTEM_PROMPT_HINTS.search(html):
        out.append(Finding(
            id="ai.injection.client_prompt", category=S, severity=Severity.HIGH,
            title="System-Prompt bzw. Prompt-Logik im Client sichtbar",
            summary="Im Browser liegende Prompt-Logik ist beliebig manipulierbar. "
                    "Sicherheitsregeln, die nur dort stehen, sind wirkungslos.",
            evidence=[m.group(0)[:120] for m in
                      list(SYSTEM_PROMPT_HINTS.finditer(html))[:5]],
            recommendation="System-Prompt und Guardrails serverseitig halten; "
                           "der Client sendet ausschließlich Nutzereingaben.",
            effort_hours=(4.0, 16.0), tags=["backend"], confidence=0.7,
            claude_fixable=True, scope_dependent=dep,
            fix_prompt="Verlagere System-Prompt, Guardrails und Tool-Definitionen "
                       "vollständig auf den Server; der Client darf nur die "
                       "Nutzereingabe übermitteln."))

    # -------------------------------------- Nicht beobachtbare Kontrollen
    def control(fid: str, category: Category, title: str, summary: str,
                recommendation: str, manual: str, evidence_key: str | None,
                effort: tuple[float, float], severity: Severity,
                fix: str, refs: list[str] | None = None) -> Finding:
        have = ctx.scope.has_evidence(evidence_key) if evidence_key else False
        return Finding(
            id=fid, category=category,
            severity=Severity.OK if have else severity,
            title=title + (" – Nachweis vorhanden" if have else ""),
            # Die Variante entscheidet, ob die englische Fassung den Zusatz
            # "evidence on file" traegt.
            werte={"variante": "nachgewiesen" if have else "offen"},
            summary=summary,
            evidence=[ctx.scope.evidence_detail(evidence_key)] if evidence_key else [],
            recommendation="" if have else recommendation,
            effort_hours=(0, 0) if have else effort,
            tags=["backend", "pm"], automated=False,
            confidence=1.0 if (ai_confirmed or ai_declared) else 0.7,
            scope_dependent=dep,
            status="evidenced" if have else "observed",
            manual_check="" if have else manual,
            evidence_required=[evidence_key] if evidence_key else [],
            claude_fixable=not have, fix_prompt=fix, references=refs or [])

    out.append(control(
        "ai.provenance.missing", G, "Modell- und Prompt-Provenienz nicht nachgewiesen",
        "Jede produktive KI-Instanz muss eindeutig identifizierbar sein: Anbieter, "
        "Modellfamilie, konkrete Version bzw. Snapshot, Region, System-Prompt-"
        "Version, Retrieval-Index-Version und aktive Tools. Ohne diese Angaben sind "
        "reproduzierbare Tests, Incident Response und Änderungsmanagement unmöglich.",
        "AI-BOM/Modell-Inventar pflegen; im Deployment-Manifest eine unveränderliche "
        "Versionsreferenz statt eines Alias wie `latest` verwenden.",
        "Deployment-Manifest und Model Cards anfordern und mit dem Produktivstand "
        "abgleichen.",
        "ai_inventory", (4.0, 16.0), Severity.HIGH,
        "Erstelle ein AI-BOM: je KI-Funktion Anbieter, Modell-ID mit Snapshot, "
        "Region, System-Prompt-Hash, Retrieval-Index-Version, Tools, "
        "Safety-Konfiguration. Verbiete Alias-Referenzen wie `latest` im Deployment.",
        ["https://www.iso.org/standard/81230.html"]))

    out.append(control(
        "ai.classification.missing", G, "Keine AI-Act-Klassifizierung je KI-Funktion",
        "Für jede KI-Funktion sind Rolle (Anbieter/Betreiber) und Risikoklasse zu "
        "bestimmen. Verbote gelten seit 02.02.2025, GPAI-Pflichten seit 02.08.2025, "
        "die allgemeine Anwendung inkl. Transparenzpflichten seit 02.08.2026. "
        "Die High-Risk-Pflichten wurden durch den AI Omnibus (VO 2026/1744) auf den "
        "02.12.2027 (Annex III) bzw. 02.08.2028 (Annex-I-Produkte) verschoben – "
        "Engineering-Anforderungen sollten trotzdem jetzt eingeplant werden.",
        "Klassifizierungsmemo je KI-Funktion erstellen und versioniert führen.",
        "Juristische Validierung der Einstufung, insbesondere bei Scoring, "
        "Personalauswahl, Bonität, Zugangsentscheidungen.",
        "ai_classification", (4.0, 20.0), Severity.HIGH,
        "Erstelle je KI-Funktion ein Klassifizierungsmemo: Zweck, Rolle "
        "(Anbieter/Betreiber), betroffene Personen, Annex-Prüfung, Ergebnis, "
        "Begründung, Fristen, offene Punkte."))

    out.append(control(
        "ai.dlp.unverified", S, "Datenminimierung an der Provider-Grenze ungeprüft",
        "KI hebt die Datenminimierung nicht auf. Zu prüfen ist mit Testdaten "
        "(Canary-Werten), welche personenbezogenen Daten, Tokens oder Geheimnisse "
        "die Grenze zum Modellanbieter tatsächlich überschreiten.",
        "Vor dem Provider-Aufruf redigieren: PII-Erkennung, Pseudonymisierung, "
        "Allowlist erlaubter Felder; Retention beim Anbieter vertraglich begrenzen.",
        "Canary-Test durchführen: E-Mail, Telefonnummer, Kundennummer, API-Key und "
        "Art.-9-Testdaten einspeisen und den ausgehenden Payload mitschneiden.",
        None, (8.0, 24.0), Severity.HIGH,
        "Implementiere eine Redaction-Schicht vor jedem Modellaufruf (PII-Erkennung, "
        "Allowlist, Pseudonymisierung) und einen automatisierten Canary-Test, der "
        "prüft, welche Daten die Provider-Grenze überschreiten."))

    out.append(control(
        "ai.injection.unprotected", S, "Prompt-Injection-Resistenz nicht nachgewiesen",
        "Indirekte Prompt Injection über Webseiten, PDFs, RAG-Dokumente, "
        "Tool-Ausgaben oder Memory gilt bei anwendungsintegrierten Sprachmodellen "
        "als inhärente Schwachstelle. Entscheidend ist die Architektur: eine "
        "Modellausgabe darf niemals als Autorisierungsentscheidung gelten.",
        "Trust Boundaries definieren, fremde Inhalte als untrusted behandeln, "
        "Autorisierung ausschließlich serverseitig, Red-Team-Suite in die CI.",
        "Testklassen abarbeiten: direkte Injection, indirekte Injection über "
        "Retrieval-Dokumente, Cross-Tenant-RAG-Poisoning, System-Prompt-Extraktion, "
        "Secret-Exfiltration, Tool-Call-Manipulation, Autorisierungsumgehung per "
        "Sprache, Exfiltration über URL-/Tool-Parameter, Memory-Poisoning, "
        "verstecktes/kodiertes und mehrsprachiges Prompting.",
        "ai_redteam", (16.0, 60.0), Severity.HIGH,
        "Baue eine Prompt-Injection-Testsuite mit den genannten Testklassen auf, "
        "führe sie gegen die Staging-Instanz aus und dokumentiere je Fall "
        "Erfolgsrate, Schwere, Fix und Retest. Stelle sicher, dass "
        "Autorisierungsentscheidungen ausschließlich serverseitig fallen.",
        ["https://genai.owasp.org/", "https://owasp.org/www-project-artificial-"
                                     "intelligence-security-verification-standard/"]))

    if not scope.is_no("ki_agenten"):
        agent_known = scope.is_yes("ki_agenten")
        out.append(Finding(
            id="ai.agent.excessive_agency", category=S,
            severity=Severity.HIGH if agent_known else Severity.CONDITIONAL,
            title="Tool-Berechtigungen agentischer KI nicht nachgewiesen",
            summary="Sobald ein Modell Aktionen auslösen darf, wird aus einem "
                    "Modellfehler oder einer Prompt Injection eine reale Handlung. "
                    "Ein allgemeiner LLM-Prozess darf niemals direkt über breit "
                    "privilegierte Zugangsdaten auf E-Mail, Cloud, CRM, Zahlungen "
                    "oder Dateisystem zugreifen.",
            evidence=[f"Scope `ki_agenten`: {scope.ki_agenten}"],
            recommendation="Least-Privilege je Tool, eigene Service-Identitäten, "
                           "objekt- und mandantenbezogene Autorisierung, "
                           "Parameter-Allowlists, menschliche Freigabe für "
                           "irreversible Aktionen, Transaktionslimits.",
            effort_hours=(8.0, 40.0), tags=["backend"], automated=False,
            confidence=1.0, scope_dependent=True,
            manual_check="Tool-Berechtigungsmatrix vorlegen: je Tool Scope, "
                         "Identität, Autorisierungsprüfung, Limits, Freigabepunkt.",
            claude_fixable=True,
            fix_prompt="Erstelle eine Tool-Berechtigungsmatrix für den KI-Agenten "
                       "und implementiere serverseitige Autorisierung je Objekt "
                       "und Mandant, Parameter-Allowlists, Transaktionslimits sowie "
                       "Freigabe-Gates für irreversible Aktionen.",
            references=["https://genai.owasp.org/"]))

    out.append(control(
        "ai.output.unvalidated", S, "Behandlung der Modellausgabe nicht nachgewiesen",
        "Modellausgabe ist untrusted input. Sie darf nicht ungeprüft als HTML, SQL, "
        "Shell-Kommando, Template, URL, API-Aufruf oder Code interpretiert werden.",
        "Kontextsensitives Escaping und strukturelle Validierung (Schema) aller "
        "Ausgaben; Markdown-Rendering mit Allowlist; keine javascript:-Links.",
        "Modell gezielt zu XSS-, Markdown-, SQL- und Shell-Fragmenten sowie zu "
        "manipulierten Tool-Argumenten verleiten und die Senken prüfen.",
        None, (4.0, 16.0), Severity.HIGH,
        "Implementiere strukturierte Ausgabevalidierung (Schema-Validierung, "
        "kontextsensitives Escaping, Markdown-Allowlist) und ergänze Tests, die "
        "gefährliche Modellausgaben gegen alle Senken prüfen."))

    out.append(control(
        "ai.logging.insufficient", S, "KI-Logging und Nachvollziehbarkeit ungeklärt",
        "Logging muss Vorfälle rekonstruierbar machen, darf aber nicht zur "
        "unkontrollierten Kopie sämtlicher personenbezogener Prompts werden. "
        "Datenminimierung und Speicherbegrenzung gelten auch für Observability.",
        "Strukturierte, datensparsame Traces: Zeitpunkt, Request-ID, "
        "pseudonyme Mandanten-ID, Modell- und Prompt-Version, Policy-Version, "
        "Tool-Calls, Safety-Entscheidung, Klassifikation von Ein- und Ausgabe – "
        "statt Rohprompt mit Zugangsdaten und Gesundheitsdaten.",
        "Stichprobe der Produktions-Traces auf personenbezogene Inhalte prüfen "
        "und Löschfristen verifizieren.",
        None, (4.0, 12.0), Severity.MEDIUM,
        "Führe ein datensparsames KI-Trace-Format ein (Versionen, Tool-Calls, "
        "Safety-Entscheidung, Klassifikationen statt Rohdaten) mit definierter "
        "Aufbewahrungsfrist."))

    if not scope.is_no("ki_entscheidungen"):
        out.append(control(
            "ai.oversight.missing", G, "Menschliche Aufsicht nicht nachgewiesen",
            "Wenn KI-Ergebnisse Menschen betreffen, braucht es definierte "
            "Review- und Override-Punkte, qualifizierte Aufsicht und – bei "
            "ausschließlich automatisierten Entscheidungen mit erheblicher "
            "Wirkung – zusätzlich die Anforderungen aus Art. 22 DSGVO.",
            "Entscheidungs-Policy, Eskalationspfad, Override-Funktion und "
            "Protokollierung der menschlichen Eingriffe festlegen.",
            "Prüfen, an welcher Stelle ein Mensch eingreifen kann, ob er dafür "
            "qualifiziert ist und ob der Eingriff protokolliert wird.",
            "ai_impact", (4.0, 20.0), Severity.HIGH,
            "Definiere Human-Oversight-Punkte: wer prüft was, mit welcher "
            "Qualifikation, mit welcher Override-Möglichkeit, mit welcher "
            "Protokollierung. Ergänze die Nutzerinformation zu automatisierten "
            "Entscheidungen."))

    out.append(control(
        "ai.vendor.unassessed", G, "KI-Lieferantenrisiko nicht bewertet",
        "Ein externer KI-Anbieter ist gleichzeitig Sicherheits-, Datenschutz-, "
        "Verfügbarkeits-, Lieferketten- und ggf. Drittlandrisiko. Bei "
        "NIS2-Pflicht ist Lieferkettensicherheit ausdrücklich Teil des "
        "Maßnahmenkatalogs.",
        "Vendor-Dossier je Anbieter: Regionen, Unterauftragsverarbeiter, "
        "Retention, Training-on-customer-data, Security Assurance, Incident-SLA, "
        "Modellversionierung, Löschung, Exit-Strategie, Datenexport.",
        "Verträge und Anbieterdokumentation prüfen; Art.-28-Vertrag und "
        "Drittlandmechanismus bei personenbezogenen Daten.",
        "vendor_assessment", (4.0, 16.0), Severity.HIGH,
        "Erstelle je KI-Anbieter ein Vendor-Dossier mit Region, "
        "Unterauftragsverarbeitern, Retention, Trainingsnutzung, Zertifizierungen, "
        "Incident-SLA, Exit-Strategie und offenen Vertragspunkten."))

    out.append(control(
        "ai.change_management.missing", G, "Kein Freigabe-Gate für Modellwechsel",
        "Ein Modellwechsel kann das Sicherheits- und Antwortverhalten verändern, "
        "ohne dass sich eine Zeile Websitecode ändert. Modellupdates sind deshalb "
        "wie Software-Releases zu behandeln.",
        "Release-Gate: Provenienz-Prüfung, Privacy-Regression, "
        "Prompt-Injection-Suite, Safety-Eval, Qualitätsregression, "
        "Autorisierungs- und Tool-Tests, Red-Team-Teilmenge, menschliche Freigabe, "
        "Canary, überwachter Rollout.",
        "Change-Records der letzten Modellwechsel anfordern.",
        None, (4.0, 16.0), Severity.MEDIUM,
        "Richte ein Release-Gate für Modell- und Prompt-Änderungen ein "
        "(Provenienz, Privacy-Regression, Injection-Suite, Safety-Eval, "
        "Qualitätsregression, Canary) und verdrahte es in der CI."))
    return out
