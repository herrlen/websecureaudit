# webaudit

Go-Live-Audit für Webanwendungen (Deutschland/EU). Ein Befehl, ein Report,
eine belastbare Freigabeentscheidung – und ein Arbeitspaket, mit dem Claude
die gefundenen Mängel weitgehend automatisiert behebt.

```
webaudit init-scope > scope.yml     # Fragebogen ausfüllen
webaudit scan meinshop.de --scope scope.yml --gate
```

## Die Freigabeentscheidung

Es gibt keinen einzelnen gesetzlichen „Go-Live-Test“. Die Freigabefähigkeit
ergibt sich aus Datenschutzrecht, Endgeräte-Datenschutz, Informationspflichten,
IT-Sicherheit, ggf. Plattformrecht, NIS2, Barrierefreiheit und – sobald KI im
Spiel ist – dem AI Act. Das Tool liefert deshalb kein binäres
„compliant / nicht compliant“, sondern:

```
GO-LIVE = PASS
  nur wenn
    keine BLOCKER offen
    UND alle Pflicht-Scope-Fragen beantwortet
    UND alle HIGH-Findings behoben oder formal akzeptiert
    UND erforderliche Nachweise vorhanden
```

| Ergebnis | Bedeutung | Exit-Code mit `--gate` |
|---|---|---|
| `PASS` | Go-Live freigegeben | 0 |
| `REVIEW_REQUIRED` | Freigabe erst nach manueller Entscheidung | 5 |
| `BLOCKED` | Produktionsfreigabe verhindern | 4 |

**Fehlender Scope ist kein „nein“.** Unbeantwortete Fragen führen zu
`REVIEW_REQUIRED`, nie stillschweigend zu „nicht anwendbar“.

**Beobachtung ≠ Rechtsfolge.** Jeder Befund trägt getrennt aus, wie sicher die
*Beobachtung* ist (`confidence`) und wie schwer der Befund wiegt (`severity`).
Ein Scanner sieht, dass ein Request vor der Einwilligung erfolgt – ob er im
Einzelfall erforderlich war, entscheidet ein Mensch. Heuristiken unter 75 %
Beobachtungssicherheit eskalieren deshalb nie zum Blocker, sondern werden als
„wird zum Blocker, sobald bestätigt“ ausgewiesen.

**Evidenzstufen.** `OBSERVED` = technisch reproduzierbar beobachtet ·
`EVIDENCED` = zusätzlich durch ein Dokument belegt · `VERIFIED` =
automatisierte Prüfung plus abgeschlossene manuelle Review.

## Was geprüft wird

| # | Frage | Was geprüft wird |
|---|---|---|
| 1 | Hat die Anwendung ein Sicherheitsproblem? | TLS/Zertifikat, Security-Header, CSP-Qualität, Cookies, CORS, Formulare & CSRF, Mixed Content, offen liegende Dateien (`.env`, `.git`, Backups, `debug.log`) |
| 2 | Ist sie auf dem neuesten Entwicklungsstand? | WordPress-/WooCommerce-Version, Plugin- und Theme-Versionen, PHP- und Server-Support-Ende, JS-Bibliotheken gegen die Schwachstellendatenbank OSV |
| 3 | Ist sie SEO- und GEO-optimiert entwickelt? | Klassisches SEO (Titles, Descriptions, Canonicals, Sitemap, Duplicate Content, Broken Links) · **GEO/KI-Sichtbarkeit** (llms.txt, KI-Crawler-Zugriff, strukturierte Daten, Zitierfähigkeit, JS-Rendering) · **Geo-Targeting** (hreflang, LocalBusiness/NAP, Währung, Content-Language) |
| 4 | Recht, Datenschutz, Compliance | Consent & § 25 TDDDG (Tracking vor Einwilligung, Ablehnpfad, Widerruf, Nachweis) · DSGVO (Rechtsgrundlagen, Empfänger-Abgleich, Drittlandtransfers, DPIA-Trigger, Betroffenenrechte) · § 5 DDG Impressum · BFSG · DSA-Scope · NIS2/§ 30 BSIG |
| 5 | KI | AI-Act-Rolle und Klassifizierung, Transparenzpflicht, Modell-Provenienz/AI-BOM · KI-Sicherheit: Schlüssel im Client, Prompt-Injection-Resistenz, Tool-Rechte agentischer Systeme, Output-Handling, datensparsames Logging, Lieferantenrisiko |
| 6 | Nachweise | 20 dokumentarische Kontrollen (RoPA, DPIA, LIA, AVV, SCC/TIA, Consent-Log, Löschkonzept, ISMS, AI-Inventar, Red-Team-Bericht …) |
| 7 | Was fehlt noch? | Phasenplan mit Aufwandsspannen und Kostenindikation je Maßnahme – Phase G (Freigabe) vor Phase 0 bis 3 |
| 8 | Wie wird das automatisiert behoben? | Fertige Arbeitsaufträge für Claude Code inkl. Konnektor-Konfiguration, Freigabe-Gates und Verifikationsschritt |

### Rechtsstand (16.08.2026)

- Die **ePrivacy-Verordnung** (Vorschlag 2017/0003/COD) wurde zurückgezogen –
  maßgeblich sind ePrivacy-Richtlinie und **§ 25 TDDDG**.
- **NIS2** ist in Deutschland seit dem 06.12.2025 über das BSIG umgesetzt;
  § 30 BSIG nennt MFA bzw. kontinuierliche Authentifizierung ausdrücklich.
- Der **AI Omnibus (VO 2026/1744)** hat die High-Risk-Fristen verschoben:
  Annex III auf 02.12.2027, Annex-I-Produkte auf 02.08.2028. Verbote gelten
  seit 02.02.2025, GPAI seit 02.08.2025, Transparenzpflichten seit 02.08.2026.
- Eine **pauschale 2FA-Pflicht** für Kundenkonten existiert nicht. Für
  NIS2-pflichtige Einrichtungen ist MFA dagegen Teil des Maßnahmenkatalogs;
  für privilegierte Zugänge behandelt das Tool sie als Sicherheitsbaseline.
- Der **DSA** gilt nicht für jeden Unternehmensauftritt – er läuft deshalb
  durch ein eigenes Scope-Gate statt pauschal angewendet zu werden.

Geprüfte Normen und Standards im Report: DSGVO, TDDDG, DDG, BSIG/NIS2, DSA,
AI Act + Omnibus, BFSG, OWASP ASVS 5.0, OWASP Top 10:2025, OWASP AISVS 1.0,
OWASP GenAI LLM Top 10:2026, OWASP Agentic 2026, ISO/IEC 27001/27002,
ISO/IEC 42001/23894/42005, RFC 9700/6238/6797, WebAuthn.

---

## Installation

```bash
git clone <repo> && cd webaudit
pip install -e .
```

Benötigt Python 3.10+. Abhängigkeiten: `requests`, `beautifulsoup4`,
`jinja2`, `pyyaml`.

## Verwendung

```bash
# Standard-Scan
webaudit scan meinshop.de

# Größerer Scan mit eigenem Ausgabeverzeichnis
webaudit scan meinshop.de --max-pages 25 --out ./audit-2026-08

# Mit WordPress-Backend-Zugang (deutlich genauere Ergebnisse bei Punkt 2)
webaudit scan meinshop.de --auth wordpress --user redakteur --password '…'

# Bei aktiver Zwei-Faktor-Authentifizierung: Session-Cookie aus dem Browser
webaudit scan meinshop.de --auth cookie --cookie 'wordpress_logged_in_x=…'

# Shopify mit Admin-API-Token
webaudit scan meinshop.de --auth shopify \
  --shopify-shop meinshop.myshopify.com --shopify-token shpat_…

# Offline / ohne externe Abfragen
webaudit scan meinshop.de --no-intel

# Zwei Läufe vergleichen
webaudit compare audit-alt/report.json audit-neu/report.json

# Konfigurationsvorlage und Scope-Fragebogen
webaudit init-config > webaudit.yml
webaudit init-scope  > scope.yml

# Mit Scope: erst dann ist eine Freigabe überhaupt möglich
webaudit scan meinshop.de --scope scope.yml --gate
```

### Scope-Fragebogen

`scope.yml` beantwortet 25 Fragen, die eine Website nicht preisgibt: Zielgruppe,
Unternehmensgröße, Datenarten, NIS2-Status, DSA-Rolle, KI-Einsatz,
Drittlandtransfers. Dazu kommen zwei Abschnitte:

```yaml
evidence:            # Pfad, URL, true/false oder "vorhanden"
  ropa: docs/verarbeitungsverzeichnis.xlsx
  dpia: null
  ai_redteam: https://intranet.example/redteam-2026-08.pdf

accepted_risks:      # formal akzeptierte Restrisiken, Schlüssel = Befund-ID
  sec.csp: "Report-Only bis 2026-10-01, Freigabe: A. Muster (CISO)"
```

Ein akzeptiertes Restrisiko blockiert die Freigabe nicht mehr, bleibt aber im
Report sichtbar. Pfadangaben werden geprüft: zeigt `evidence.ropa` auf eine
nicht existierende Datei, gilt der Nachweis als fehlend.

### Ausgabe

```bash
webaudit scan meinshop.de --pdf --email \
  --report-url https://audit.example/2026-08 --absender "Meine Agentur"
```

```
webaudit-meinshop.de/
├── report.html          ← der Report (eine Datei, offline lesbar, hell/dunkel)
├── report.pdf           ← derselbe Report gedruckt (Chromium oder weasyprint)
├── email.html           ← versandfertige Zusammenfassung für den Kunden
├── email.txt            ← Nur-Text-Alternative
├── report.md            ← dieselben Inhalte für Tickets und Repos
├── report.json          ← maschinenlesbar, Basis für compare/CI
└── claude-fixes/
    ├── PROJEKTPLAN.md   ← Punkt 5: Rollen, Gates, Ablauf, Wirtschaftlichkeit
    ├── CLAUDE.md        ← Projektkontext, den Claude Code beim Start liest
    ├── tasks.json       ← Aufgabenliste, sortiert nach Phase und Schwere
    ├── prompts/         ← ein vollständiger Arbeitsauftrag je Befund
    ├── .mcp.json        ← vorkonfigurierte Konnektoren
    └── run.sh           ← Runner, der die Aufgaben der Reihe nach abarbeitet
```

---

## Punkt 5 im Detail: automatisierte Behebung

Für jeden automatisierbar eingestuften Befund entsteht ein Arbeitsauftrag, der
Problem, Belege, Empfehlung, Auftrag, verbindliche Arbeitsweise und
Verifikationsbefehl enthält. Der Runner arbeitet sie ab:

```bash
cd webaudit-meinshop.de/claude-fixes
DRY_RUN=1 ./run.sh      # erst ansehen, was passieren würde
./run.sh                # dann ausführen
```

Ablauf je Aufgabe:

```
Branch anlegen → Änderung auf Staging → Kernflow-Tests →
Verifikationsscan → Pull Request → [Freigabe-Gate] → Merge
```

**Freigabe-Gates** sind fest verdrahtet. Kern-Updates, PHP-Migrationen,
Zugangsdaten-Rotation, CSP-Aktivierung, Benutzerkonten und alle kritischen
Befunde laufen nie ohne menschliche Bestätigung durch.

### webaudit als MCP-Server

Damit Claude nach jeder Änderung selbst nachprüfen kann:

```bash
webaudit mcp        # stdio-MCP-Server
```

```json
{ "mcpServers": { "webaudit": { "command": "webaudit", "args": ["mcp"] } } }
```

Werkzeuge: `scan_website`, `verify_finding`, `list_findings`.

### CI-Einbindung

```bash
webaudit scan meinshop.de --scope scope.yml --gate     # 4 = BLOCKED, 5 = REVIEW
webaudit scan meinshop.de --fail-on blocker            # Exit 1 ab Blocker
webaudit scan meinshop.de --expect-resolved sec.hsts   # Exit 3, falls nicht behoben
```

Exit-Codes: `0` ok · `1` Schwelle `--fail-on` erreicht · `2` Fehler ·
`3` `--expect-resolved` nicht erfüllt · `4` Go-Live BLOCKED ·
`5` REVIEW_REQUIRED.

---

## Kostenindikation anpassen

Die Stundensätze stehen in der Konfiguration und gehen direkt in Punkt 4 ein:

```yaml
rates:
  currency: EUR
  dev_backend: 110
  dev_frontend: 100
  devops: 125
  seo: 95
  pm: 115
  automation_discount: 0.55   # Anteil, den die Automatisierung einspart
  contingency: 0.15           # Risikozuschlag
```

```bash
webaudit scan meinshop.de --config webaudit.yml
webaudit scan meinshop.de --rate 95            # einheitlicher Satz
```

Die Aufwände sind Erfahrungswerte je Befundtyp, keine Angebotskalkulation.

---

## Grenzen der Automatisierung

Das Tool trennt bewusst, was es beobachten kann, von dem, was es nicht kann:

- Es führt **kein JavaScript aus**. Der Consent-Check sieht serverseitig
  gesetzte Cookies und im HTML aktiv eingebundene Drittressourcen; was ein
  Consent-Tool später nachlädt, gehört in die Browser-Gegenprüfung. Genau
  das steht als `manual_check` an jedem betroffenen Befund.
- Es kann feststellen, **dass** ein Drittanbieter kontaktiert wird – nicht, ob
  dafür ein Auftragsverarbeitungsvertrag existiert. Solche Kontrollen laufen
  über den Nachweis-Mechanismus.
- Es rät **keine Zugangsdaten** und löst keine Sperren aus. Session-Rotation,
  Logout-Invalidierung und Rate-Limiting brauchen ein Testkonto und sind als
  manuelle Prüfschritte ausgewiesen.
- Ein Cookie-Name ist **keine Rechtsentscheidung**. Ob ein Zugriff „unbedingt
  erforderlich“ im Sinne von § 25 TDDDG ist, entscheidet die Fachfunktion.

## Wie geprüft wird

Alle Prüfungen sind **passiv**: lesende HTTP-Requests auf öffentlich
erreichbare Adressen, ein TLS-Handshake und – wenn konfiguriert – ein Login mit
den bereitgestellten Zugangsdaten. Es werden keine Payloads gesendet, keine
Passwörter geraten und keine Schwachstellen ausgenutzt. Zwischen Requests liegt
standardmäßig eine Pause, `robots.txt` wird beim Crawlen respektiert.

Trotzdem gilt: **Nur Systeme scannen, für die eine Berechtigung vorliegt.**

Externe Datenquellen (abschaltbar mit `--no-intel`):
`api.wordpress.org` · `api.osv.dev` · `endoflife.date` ·
optional PageSpeed Insights (`PSI_API_KEY`).

## Zugangsdaten

Passwörter gehören nicht in die Kommandozeile. Unterstützt werden:

```bash
export WEBAUDIT_USER=redakteur
export WEBAUDIT_PASS='…'
export SHOPIFY_ADMIN_TOKEN='shpat_…'
```

Zugangsdaten landen nie im Report – gespeichert wird nur der Auth-Modus.

## Zweites Werkzeug: websecure (Quellcode statt Live-Seite)

`webaudit` prüft die laufende Seite, `websecure` prüft den Quellcode – dieselben
Prinzipien, nur früher im Prozess.

```bash
websecure check .                  # Statusbericht im Terminal
websecure check . -v               # mit Begründung und Fix je Fund
websecure check . --fail-on high   # Exit 1 ab Schwere "hoch" (CI, Pre-Commit)
websecure rules WS-201             # eine Regel nachschlagen
websecure init .                   # Pre-Commit-Hook und GitHub-Action anlegen
websecure baseline . -o .websecure-baseline.json   # Bestandscode einfrieren
```

33 maschinell prüfbare Regeln (Geheimnisse, PHP/WordPress, Shopify/Liquid,
Frontend, Datenschutz, Abhängigkeiten, Konfiguration) plus 8 manuelle
Kontrollen. Das Regelwerk steht in `WEBSECURE.md`; ein Test schlägt fehl,
sobald Dokument und Code auseinanderlaufen.

## Design und Anpassung

Drei fertige Prompts liegen unter `prompts/`:

| Datei | Wofür |
|---|---|
| `report-design.md` | Report-Layout an die eigene Marke anpassen – mit den Regeln, die nicht gebrochen werden dürfen (eine Datei, Farbe trägt nie allein die Bedeutung, Druckformatierung bleibt funktionsfähig) |
| `email-design.md` | Die Versand-Mail überarbeiten – inklusive der Regeln, die E-Mail-Clients erzwingen (Tabellen-Layout, Inline-Stile, kein `<style>`-Block) |
| `vscode-anpassung.md` | webaudit in VS Code weiterentwickeln – Kontext-Prompt plus Aufgaben-Prompts für neue Prüfungen, Fehlalarm-Korrekturen und Kostenmodell |

## Erweitern

Ein neues Prüfmodul ist eine Datei unter `webaudit/checks/` mit einer Funktion
`run(ctx) -> list[Finding]`, eingetragen in `CHECKS` in `scanner.py`. Jedes
`Finding` mit `claude_fixable=True` und einem `fix_prompt` erscheint
automatisch in Phasenplan, Kostenrechnung und den Claude-Arbeitsaufträgen.

## Tests

```bash
pip install -e ".[dev]"
pytest -q          # 198 Tests, u.a. gegen einen Mock-Server mit bekannten Mängeln
```

## Haftungsausschluss

Die Aufwands- und Kostenangaben sind Schätzungen zur Budgetplanung und
ersetzen kein Angebot. Die rechtlichen Einordnungen sind technische Indikatoren
und ersetzen keine Rechtsberatung. Die Freigabeentscheidung ist eine
Audit-Priorisierung, keine behördliche Feststellung – „Blocker“ heißt, dass das
Audit die Freigabe verweigert, nicht dass ein Gesetz einen technischen
Deployment-Stopp definiert. Ein bestandener Scan ist kein Nachweis von
Sicherheit oder Rechtskonformität; er bedeutet, dass die hier geprüften Punkte
in Ordnung sind und die erforderlichen Nachweise vorliegen.
