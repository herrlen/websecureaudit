# Prompt: webaudit in VS Code anpassen

Für Claude Code im VS-Code-Terminal, die Claude-Erweiterung oder GitHub
Copilot Chat im Agent-Modus. Erst der Einrichtungsteil, dann die
Aufgaben-Prompts.

---

## Einmalig: Projekt in VS Code einrichten

```bash
git clone <dein-repo> webaudit && cd webaudit
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q                      # muss grün sein, bevor du etwas änderst
code .
```

Empfohlene Erweiterungen: Python, Pylance, Ruff, Jinja (für `.j2`),
Even Better TOML.

Lege `.vscode/settings.json` an:

```json
{
  "python.defaultInterpreterPath": ".venv/bin/python",
  "python.testing.pytestEnabled": true,
  "python.testing.pytestArgs": ["tests"],
  "files.associations": { "*.j2": "jinja-html" },
  "editor.rulers": [79],
  "[python]": { "editor.formatOnSave": false }
}
```

Und `.vscode/tasks.json`, damit ein Scan ein Tastenkürzel ist:

```json
{
  "version": "2.0.0",
  "tasks": [
    { "label": "Audit: Demo-Scan", "type": "shell",
      "command": "webaudit scan ${input:ziel} --out ./probe --pdf --email && open ./probe/report.html" },
    { "label": "Audit: Tests", "type": "shell", "command": "pytest -q" },
    { "label": "Code: websecure", "type": "shell", "command": "websecure check . -v" }
  ],
  "inputs": [
    { "id": "ziel", "type": "promptString", "description": "Welche URL?",
      "default": "https://beispiel.de" }
  ]
}
```

---

## Der Kontext-Prompt

Diesen Block als erste Nachricht in die Sitzung geben — er ersetzt zehn
Rückfragen.

```
Du arbeitest an "webaudit", einem Go-Live-Audit für Webanwendungen (Python 3.10+,
deutschsprachige Oberfläche und Kommentare).

Architektur, kurz:
  webaudit/scanner.py     Orchestrierung: crawlen, prüfen, ableiten, bewerten
  webaudit/checks/*.py    je Modul eine Prüfdimension, Einstieg `run(ctx) -> list[Finding]`
  webaudit/models.py      Finding, Severity, Category, ScanResult
  webaudit/controls.py    Normzuordnung und Blocker-Regeln (datengetrieben)
  webaudit/golive.py      Freigabeentscheidung PASS / REVIEW_REQUIRED / BLOCKED
  webaudit/infer.py       leitet Scope-Angaben aus dem Crawl ab
  webaudit/scope.py       Fragebogen, Nachweise, akzeptierte Restrisiken
  webaudit/roadmap.py     Phasenplan und Kostenrechnung
  webaudit/claudeplan.py  erzeugt die Arbeitsaufträge zur Automatisierung
  webaudit/report/        HTML, Markdown, E-Mail, PDF
  websecure/              zweites Werkzeug: prüft Quellcode statt Live-Seite

Regeln für Änderungen:
1. Jede neue Prüfung ist ein Finding mit stabiler ID (`bereich.thema.detail`),
   Begründung (was passiert im Schadensfall), Empfehlung, Aufwandsspanne
   und – wenn automatisierbar – einem fix_prompt.
2. `confidence` (wie sicher ist die Beobachtung) und `severity` (wie schwer
   wiegt sie) sind getrennt. Heuristiken bekommen niedrige confidence und
   einen `manual_check`, statt lauter zu werden.
3. Fehlender Scope ist nie "nicht anwendbar". Unbekannt heißt CONDITIONAL.
4. Blocker nur gegen bestätigte Scope-Angaben, nie gegen abgeleitete.
5. Kein Fehlalarm-Risiko ohne Gegentest: zu jeder neuen Regel gehört ein Test,
   der sie auslöst, UND einer, der zeigt, dass die korrekte Variante still bleibt.
6. Alle Prüfungen bleiben passiv: lesende Requests, keine Payloads, kein Raten
   von Zugangsdaten.
7. Deutsch in Oberfläche, Kommentaren und Report. Code-Bezeichner englisch,
   wo etabliert.

Vor jeder Änderung: `pytest -q` muss grün sein. Nach jeder Änderung auch.
```

---

## Aufgaben-Prompts

### Eine neue Prüfung ergänzen

```
Ergänze eine Prüfung: → [z.B. "erkennt, ob ein Shop Preise ohne Grundpreisangabe
nach PAngV ausweist"].

Vorgehen:
1. Sag mir zuerst, in welches checks/-Modul das gehört und warum – oder ob es
   ein neues braucht.
2. Formuliere Befund-ID, Titel, Schwere, Begründung, Empfehlung, Normbezug
   und Aufwandsspanne, bevor du Code schreibst.
3. Schreib die Prüfung, ergänze den Normbezug in controls.py.
4. Schreib zwei Tests: einer löst den Befund aus, einer beweist, dass die
   korrekte Umsetzung still bleibt.
5. Ergänze das verwundbare Muster im Mock-Server tests/mocksite.py, damit der
   Integrationstest es abdeckt.
6. pytest -q, dann zeig mir den Befund im gerenderten Report.
```

### Regel entschärfen, die Fehlalarme produziert

```
Die Regel → [ID] meldet bei → [Situation] fälschlich.

1. Zeig mir die Stelle im Code und erklär, warum das Muster greift.
2. Schlag zwei Wege vor: Muster verengen oder Ausnahme ergänzen – mit dem
   Preis, den jeder Weg hat (was übersehen wir dann?).
3. Setz den von mir gewählten Weg um.
4. Ergänze den Fall in den Fehlalarm-Tests, damit er nicht zurückkommt.
```

### Kostenmodell an meine Sätze anpassen

```
Passe die Kostenindikation an: → [Stundensätze, Währung, Risikozuschlag,
Automatisierungsrabatt].

Ändere die Vorgabewerte in webaudit/config.py (RateCard) und die
Beispielkonfiguration in examples/. Prüf danach im Report, dass die
Gesamtsumme rechnerisch zur Summe der Phasen passt – dafür gibt es bereits
einen Test, führ ihn aus.
```

### Report um einen Abschnitt erweitern

```
Ergänze im Report einen Abschnitt → [z.B. "Vergleich zum letzten Scan"].

Die Daten kommen aus → [Quelle]. Halte dich an die Vorlagenstruktur:
Abschnitt in report.html.j2, Stile nur über die Tokens in _tokens.css,
Kontextdaten in report/html.py ergänzen. Der Report bleibt eine einzige
offline lauffähige Datei. Danach: Screenshot hell und dunkel, Druckvorschau
prüfen.
```

### Eigene Regel in websecure aufnehmen

```
Ergänze in websecure eine Regel: → [was soll gefunden werden].

1. Neuer Eintrag in websecure/rules.py mit ID (nächste freie Nummer in der
   passenden Gruppe), Schwere, Dateizuordnung, Muster, Begründung, Fix und
   einem Gegensatzpaar (example_bad / example_good).
2. Trag das verwundbare Muster in tests/fixtures/unsicher/ ein und die
   korrekte Fassung in tests/fixtures/sauber/.
3. Nimm die ID in die ERWARTET-Liste in tests/test_websecure.py auf.
4. Regeneriere WEBSECURE.md, damit Dokument und Katalog übereinstimmen –
   ein Test prüft das.
5. pytest -q
```

### Fehler eingrenzen

```
→ [Beschreibung, was schiefgeht] bei → [URL oder Datei].

Geh so vor: reproduzieren, dann die kleinste Stelle finden, an der das
Verhalten kippt, dann erst reparieren. Zeig mir die Ursache in einem Satz,
bevor du etwas änderst. Schreib den Regressionstest vor der Korrektur.
```

---

## Wenn Claude Änderungen vorschlägt, prüfe drei Dinge

1. **Wurde ein Test ergänzt?** Ohne Test ist eine neue Regel eine Behauptung.
2. **Ist die Fehlalarm-Seite geprüft?** Jede Regel, die nur den Fehlerfall
   testet, wird irgendwann laut und dann ignoriert.
3. **Stimmen Zuversicht und Schwere?** Eine Vermutung mit hoher Schwere ist
   der schnellste Weg, das Vertrauen in das Werkzeug zu verlieren.
