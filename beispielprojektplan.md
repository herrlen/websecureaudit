# Projektplan: automatisierte Behebung – http://127.0.0.1:8099/

Erstellt aus dem webaudit-Scan vom 2026-08-16.

## Zielbild

Die im Audit gefundenen Mängel werden nicht per Ticket-Ping-Pong abgearbeitet, sondern als Kette aus vorbereiteten Arbeitsaufträgen, die Claude Code über die unten genannten Konnektoren weitgehend selbstständig umsetzt. Der Mensch entscheidet, prüft und gibt frei – die Ausführung, Dokumentation und Verifikation laufen automatisiert.

## Rollen

| Rolle | Verantwortung |
|---|---|
| Auftraggeber (Marketing) | Priorisierung, Freigabe von Gates, Abnahme |
| Technischer Ansprechpartner | Staging-Zugang, Deployment-Freigabe, Rollback |
| Claude Code (Agent) | Umsetzung, Tests, PR-Erstellung, Verifikationsscan |
| Reviewer | Code-Review der PRs, Vier-Augen-Prinzip bei kritischen Änderungen |

## Voraussetzungen (Woche 0)

1. Staging-Umgebung, die der Produktion entspricht (Daten anonymisiert).
2. Git-Repository für Theme/Plugins/Custom-Code – ohne Versionierung keine sichere Automatisierung.
3. Backup- und Rollback-Verfahren dokumentiert und **einmal getestet**.
4. Zugangsdaten in einem Secret-Store, nicht in Dateien.
5. Konnektoren eingerichtet (siehe unten) und mit einem Testlauf geprüft.

## Benötigte Konnektoren

| Konnektor | Typ | Zweck | Status |
|---|---|---|---|
| `filesystem` | MCP (offiziell) | Zugriff auf das ausgecheckte Theme-/Plugin-Repository, damit Claude Code Änderungen direkt im Quellcode vornimmt. | **erforderlich** |
| `github` | MCP (offiziell) | Branch je Maßnahme, Pull Request, Review, CI-Status. Sorgt dafür, dass keine Änderung ungeprüft live geht. | **erforderlich** |
| `wp-cli-bridge` | Eigenentwicklung (klein) | WP-CLI auf dem Staging-System ausführen (Updates, Datenbank-Suchen/Ersetzen, Cache-Flush, Site-Health). Als schlanker eigener MCP-Server oder abgesicherter SSH-Wrapper mit Kommando-Allowlist umsetzen. | **erforderlich** |
| `webaudit` | In diesem Paket enthalten | Dieses Audit-Tool selbst als Konnektor: nach jeder Maßnahme erneut scannen und prüfen, ob der Befund verschwunden ist. `webaudit mcp` startet den mitgelieferten MCP-Server. | **erforderlich** |
| `playwright` | MCP (offiziell) | Automatisierte Regressionstests der Kernflows (Startseite, Produktseite, Warenkorb, Checkout) nach jeder Änderung. | optional |
| `sentry` | MCP (offiziell) | Fehler nach dem Deployment sofort erkennen – wichtigstes Abbruchkriterium für automatische Rollouts. | optional |
| `slack` | MCP (offiziell) | Statusmeldungen und Freigabe-Anfragen in den Projektkanal. | optional |

Die fertige Konfiguration liegt in `.mcp.json`. Platzhalter `${...}` vor dem ersten Lauf mit echten Werten aus dem Secret-Store belegen.

## Ablauf je Aufgabe

```
  Aufgabe aus tasks.json
        │
        ├─ Branch anlegen (fix/<befund-id>)
        ├─ Änderung auf Staging umsetzen
        ├─ Kernflow-Tests (Playwright)
        ├─ Verifikationsscan: webaudit --expect-resolved <id>
        │        └─ rot? → zurück zur Umsetzung (max. 2 Versuche, dann Eskalation)
        ├─ Pull Request mit Vorher/Nachher-Beleg
        ├─ [Gate] menschliche Freigabe, falls markiert
        └─ Merge & Deployment → Nachkontrolle nach 24 h
```

## Phasen

### Phase G – Go-Live-Freigabe (sofort, vor dem Produktivgang)

Alles, was die Produktionsfreigabe verhindert: Blocker schließen und offene Scope-/Nachweisfragen klären.

**Aufwand gesamt:** 35–122 h · **Kostenindikation:** 3.804–13.452 EUR

| # | Aufgabe | Schwere | Aufwand | Freigabe nötig |
|---|---|---|---|---|
| 1 | Seite wird nicht über HTTPS ausgeliefert | blocker | 2.0–8.0 h | ja – Kritischer Befund – Vier-Augen-Prinzip |
| 2 | Passwortübertragung über HTTP | blocker | 0.5–2.0 h | ja – Kritischer Befund – Vier-Augen-Prinzip |
| 3 | .env-Datei öffentlich erreichbar | blocker | 0.3–2.0 h | ja – Zugangsdaten-Rotation und Löschungen nur nach Rücksprache |
| 4 | Einwilligungspflichtige Dienste laden vor der Einwilligung | blocker | 8.0–24.0 h | ja – Consent-Änderungen betreffen Rechtspflichten – Freigabe durch Datenschutz |
| 5 | Einwilligungspflichtige Dienste ohne Einwilligungsabfrage | blocker | 8.0–24.0 h | ja – Consent-Änderungen betreffen Rechtspflichten – Freigabe durch Datenschutz |
| 6 | Kein Impressum verlinkt | blocker | 1.0–3.0 h | ja – Rechtstexte nur nach juristischer Prüfung veröffentlichen |
| 7 | Keine Datenschutzerklärung gefunden | blocker | 4.0–12.0 h | ja – Rechtstexte nur nach juristischer Prüfung veröffentlichen |
| 8 | Mögliche Drittlandtransfers – Scope ungeklärt | conditional | 4.0–20.0 h | ja – Rechtliche Bewertung erforderlich |

**Manuell zu erledigen (nicht automatisierbar):**

- AGB / Nutzungsbedingungen nicht verlinkt
- Widerrufsbelehrung nicht verlinkt
- NIS2-/BSIG-Einstufung nicht geklärt
- DSA-Rolle nicht geklärt
- BFSG-Anwendbarkeit nicht geklärt
- KI-Einsatz nicht angegeben

### Phase 0 – Sofortmaßnahmen (0–2 Wochen)

Akute Risiken schließen, bevor sie ausgenutzt werden. Alles hier ist Gefahr im Verzug.

**Aufwand gesamt:** 10–50 h · **Kostenindikation:** 1.276–6.178 EUR

| # | Aufgabe | Schwere | Aufwand | Freigabe nötig |
|---|---|---|---|---|
| 1 | WordPress veraltet (5.9.3 → 6.8.2) | critical | 2.0–8.0 h | ja – Kern-/Shop-Update: Staging-Test und Freigabe zwingend |
| 2 | PHP 7.4.3 erhält keine Sicherheitsupdates mehr | critical | 8.0–40.0 h | ja – PHP-Migration: Infrastruktur-Änderung mit Ausfallrisiko |
| 3 | robots.txt sperrt die komplette Seite | critical | 0.2–0.5 h | ja – Kritischer Befund – Vier-Augen-Prinzip |
| 4 | WordPress debug.log öffentlich | high | 0.3–2.0 h | ja – Zugangsdaten-Rotation und Löschungen nur nach Rücksprache |

### Phase 1 – Absicherung & Aktualität (2–6 Wochen)

Technische Basis auf einen wartbaren, aktuellen Stand bringen und die Angriffsfläche dauerhaft verkleinern.

**Aufwand gesamt:** 64–316 h · **Kostenindikation:** 7.055–35.322 EUR

| # | Aufgabe | Schwere | Aufwand | Freigabe nötig |
|---|---|---|---|---|
| 1 | HSTS-Header fehlt | high | 0.5–1.5 h | nein |
| 2 | Content-Security-Policy fehlt | high | 4.0–16.0 h | ja – CSP kann Funktionen brechen – erst Report-Only, dann scharf |
| 3 | Session-Cookies ohne HttpOnly | high | 0.5–2.0 h | nein |
| 4 | WooCommerce veraltet (6.1.0 → 9.9.0) | high | 3.0–12.0 h | ja – Kern-/Shop-Update: Staging-Test und Freigabe zwingend |
| 5 | jquery veraltet (1.12.4 → 3.7.1) | high | 0.5–4.0 h | nein |
| 6 | Kein Nachweis über erteilte Einwilligungen | high | 4.0–12.0 h | ja – Consent-Änderungen betreffen Rechtspflichten – Freigabe durch Datenschutz |
| 7 | Tracking-Dienste ohne erkennbares Consent-Management | high | 8.0–24.0 h | ja – Rechtliche Bewertung erforderlich |
| 8 | Nachweis fehlt: Verzeichnis von Verarbeitungstätigkeiten (RoPA) | high | 4.0–24.0 h | ja – Nachweise sind Dokumente der Organisation – Entwurf ja, Freigabe durch die Fachfunktion |
| 9 | Nachweis fehlt: Interessenabwägung (Legitimate Interest Assessment) | high | 4.0–24.0 h | ja – Nachweise sind Dokumente der Organisation – Entwurf ja, Freigabe durch die Fachfunktion |
| 10 | Nachweis fehlt: Auftragsverarbeitungsverträge aller Dienstleister | high | 4.0–24.0 h | ja – Nachweise sind Dokumente der Organisation – Entwurf ja, Freigabe durch die Fachfunktion |
| 11 | Nachweis fehlt: Standardvertragsklauseln und Transfer Impact Assessment | high | 4.0–24.0 h | ja – Nachweise sind Dokumente der Organisation – Entwurf ja, Freigabe durch die Fachfunktion |
| 12 | Nachweis fehlt: Lösch- und Aufbewahrungskonzept | high | 4.0–24.0 h | ja – Nachweise sind Dokumente der Organisation – Entwurf ja, Freigabe durch die Fachfunktion |
| 13 | Nachweis fehlt: Prozess für Betroffenenrechte (getestet) | high | 4.0–24.0 h | ja – Nachweise sind Dokumente der Organisation – Entwurf ja, Freigabe durch die Fachfunktion |
| 14 | Nachweis fehlt: Incident-Response- und Meldeprozess (72 Stunden) | high | 4.0–24.0 h | ja – Nachweise sind Dokumente der Organisation – Entwurf ja, Freigabe durch die Fachfunktion |
| 15 | Nachweis fehlt: Lieferanten-/Vendor-Risikobewertung | high | 4.0–24.0 h | ja – Nachweise sind Dokumente der Organisation – Entwurf ja, Freigabe durch die Fachfunktion |
| 16 | Nachweis fehlt: Getestetes Backup- und Wiederherstellungsverfahren | high | 4.0–24.0 h | ja – Nachweise sind Dokumente der Organisation – Entwurf ja, Freigabe durch die Fachfunktion |
| 17 | X-Content-Type-Options fehlt | medium | 0.2–0.5 h | nein |
| 18 | Kein Clickjacking-Schutz | medium | 0.2–0.5 h | nein |
| 19 | Cookies ohne Secure-Flag | medium | 0.5–2.0 h | nein |
| 20 | Mixed Content (HTTP-Ressourcen auf HTTPS-Seite) | medium | 1.0–4.0 h | nein |
| 21 | POST-Formulare ohne erkennbaren CSRF-Token | medium | 2.0–8.0 h | nein |
| 22 | XML-RPC aktiv | medium | 0.3–2.0 h | ja – Zugangsdaten-Rotation und Löschungen nur nach Rücksprache |
| 23 | Universal Analytics (UA) noch eingebunden | medium | 1.0–3.0 h | nein |
| 24 | Google Fonts werden extern geladen | medium | 1.0–4.0 h | ja – Rechtliche Bewertung erforderlich |

**Manuell zu erledigen (nicht automatisierbar):**

- 2 Plugins nicht im offiziellen Verzeichnis

### Phase 2 – Sichtbarkeit & Performance (6–14 Wochen)

Auffindbarkeit in klassischer Suche und KI-Systemen herstellen, Ladezeiten und Conversion verbessern.

**Aufwand gesamt:** 62–262 h · **Kostenindikation:** 6.151–26.080 EUR

| # | Aufgabe | Schwere | Aufwand | Freigabe nötig |
|---|---|---|---|---|
| 1 | Viewport-Meta fehlt | high | 0.3–1.0 h | nein |
| 2 | 2 KI-Crawler werden per robots.txt ausgesperrt | high | 0.5–2.0 h | nein |
| 3 | Keine strukturierten Daten (JSON-LD) | high | 6.0–24.0 h | nein |
| 4 | Seiten ohne Meta-Description | medium | 2.0–8.0 h | nein |
| 5 | Canonical-Tag fehlt | medium | 1.0–4.0 h | nein |
| 6 | `<html lang>` fehlt | medium | 0.3–1.0 h | nein |
| 7 | 2 von 2 Bildern ohne alt-Attribut | medium | 2.0–10.0 h | nein |
| 8 | Sehr wenig Textinhalt | medium | 8.0–40.0 h | nein |
| 9 | Keine XML-Sitemap gefunden | medium | 1.0–4.0 h | nein |
| 10 | llms.txt fehlt | medium | 2.0–6.0 h | nein |
| 11 | Inhalte sind schlecht zitierfähig aufbereitet | medium | 8.0–32.0 h | nein |
| 12 | Sprachattribut im <html>-Tag fehlt | medium | 0.2–0.5 h | nein |
| 13 | Standortdaten nicht maschinenlesbar ausgezeichnet | medium | 3.0–10.0 h | nein |
| 14 | Keine Kompression aktiv | medium | 0.5–2.0 h | nein |
| 15 | Statische Assets ohne Browser-Caching | medium | 1.0–4.0 h | nein |
| 16 | 2 Bilder ohne width/height | medium | 2.0–8.0 h | nein |
| 17 | Keine modernen Bildformate (WebP/AVIF) | medium | 3.0–12.0 h | nein |
| 18 | 2 Formularfelder ohne Beschriftung | medium | 2.0–8.0 h | nein |
| 19 | Keine Barrierefreiheitserklärung gefunden | medium | 2.0–6.0 h | nein |
| 20 | Nachweis fehlt: Penetrationstest oder Sicherheitsprüfung | medium | 4.0–24.0 h | ja – Nachweise sind Dokumente der Organisation – Entwurf ja, Freigabe durch die Fachfunktion |
| 21 | Referrer-Policy fehlt | low | 0.2–0.5 h | nein |
| 22 | Permissions-Policy fehlt | low | 0.3–1.0 h | nein |
| 23 | Software-Versionen werden preisgegeben | low | 0.3–1.0 h | nein |
| 24 | Cookies ohne SameSite-Attribut | low | 0.5–2.0 h | nein |
| 25 | WordPress readme.html (verrät Version) | low | 0.3–2.0 h | ja – Zugangsdaten-Rotation und Löschungen nur nach Rücksprache |
| 26 | security.txt fehlt | low | 0.3–1.0 h | ja – Zugangsdaten-Rotation und Löschungen nur nach Rücksprache |
| 27 | jquery-migrate wird nicht mehr weiterentwickelt | low | 2.0–12.0 h | nein |
| 28 | jQuery Migrate im Produktivbetrieb aktiv | low | 2.0–12.0 h | nein |
| 29 | Title-Länge außerhalb des Optimums | low | 1.0–4.0 h | nein |
| 30 | Mehrere H1-Überschriften | low | 1.0–3.0 h | nein |
| 31 | Kein Sitemap-Verweis in der robots.txt | low | 0.2–0.5 h | nein |
| 32 | Open-Graph-Daten unvollständig | low | 1.0–4.0 h | nein |
| 33 | Keine erkennbare Über-uns-/Entitätsseite | low | 4.0–12.0 h | nein |

### Phase 3 – Ausbau & Betrieb (3–6 Monate)

Feinschliff, Barrierefreiheit, Monitoring und ein Prozess, der den erreichten Stand hält.

**Aufwand gesamt:** 5–19 h · **Kostenindikation:** 488–1.925 EUR

| # | Aufgabe | Schwere | Aufwand | Freigabe nötig |
|---|---|---|---|---|
| 1 | Kein Content-Language-Signal | low | 0.3–1.0 h | nein |
| 2 | Währung nicht maschinenlesbar ausgezeichnet | low | 1.0–4.0 h | nein |
| 3 | Keine semantischen Landmarks | low | 2.0–8.0 h | nein |
| 4 | Kein Skip-Link zum Hauptinhalt | low | 0.5–2.0 h | nein |
| 5 | Überschriftenhierarchie mit Sprüngen | low | 1.0–4.0 h | nein |

## Wirtschaftlichkeit

- Automatisierbare Befunde: **74 von 81** (91 %)
- Darin gebundener Aufwand: bis zu **738 h**
- Erwartete Einsparung durch Automatisierung (≈55% der betroffenen Positionen): **bis 43.637 EUR**

Die Einsparung entsteht nicht dadurch, dass niemand mehr hinschaut, sondern dadurch, dass Recherche, Umsetzung, Dokumentation und Nachkontrolle nicht mehr manuell erfolgen. Review und Freigabe bleiben beim Menschen.

## Abbruchkriterien

Der automatisierte Lauf stoppt sofort, wenn:

- ein Kernflow-Test fehlschlägt,
- die Fehlerrate im Monitoring nach dem Deployment steigt,
- eine Änderung Zahlungs- oder Kundendaten berühren würde,
- zwei Korrekturversuche für denselben Befund erfolglos bleiben.

## Betrieb nach Projektende

- Wöchentlicher automatischer Scan mit Diff zum Vorlauf
- Monatlicher Update-Zyklus (Staging → Test → Produktion)
- Quartalsweiser Vollreport an die Geschäftsführung
