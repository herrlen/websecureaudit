# Prompt: Phasen, Umsetzung und Kosten auf der Landingpage zeigen

Für VS Code (Claude Code) oder Cowork mit Zugriff auf den Projektordner der
Landingpage. Kopiere alles unterhalb der Linie. Passe nur die mit `→`
markierten Zeilen an.

---

Du arbeitest an der Landingpage für **webaudit**, ein Go-Live-Audit für
Webanwendungen. Heute fehlt der Landingpage das, wonach Interessenten
tatsächlich fragen: *Was passiert eigentlich in den Phasen, wie läuft die
Umsetzung ab, und was kostet das?* Genau das baust du ein — und zwar so, dass
es schon in der Headline mitschwingt und nicht erst nach dreimal Scrollen
auftaucht.

→ **Datei(en):** [z.B. `index.html` / `src/pages/index.astro` /
`app/page.tsx` — oder „such die Landingpage im Projekt"]

→ **Marke:** [Primärfarbe, Akzent, Schrift — oder „bestehende Gestaltung der
Seite übernehmen, nichts Neues erfinden"]

→ **Der Beispiel-Report** liegt unter `beispiel-report.html` und ist über den
Button „Beispiel-Report ansehen" verlinkt. Er ist der Beweis für alles, was
die Seite behauptet. Verlinke ihn aus jedem neuen Abschnitt, in dem du eine
Zahl nennst.

## 1 · Die Headline muss die drei Größen tragen

Heute verspricht die Headline eine Prüfung. Ab jetzt verspricht sie ein
Ergebnis mit Preisschild. Die Kombination lautet:

**Befund → Phase → Aufwand.** Wer die Headline und die Zeile darunter liest,
weiß, dass er nicht nur eine Mängelliste bekommt, sondern einen terminierten
Plan mit Kostenrahmen.

Bau dafür in den Hero-Bereich:

1. **Headline**, die den Übergang benennt — nicht „Wir prüfen Ihre Website",
   sondern die Zusage, dass aus dem Befund ein Plan wird. Formuliere drei
   Varianten und begründe deine Empfehlung in je einem Satz.
2. **Subline** mit einem Satz zur Mechanik: passive Prüfung, Freigabe­urteil,
   Phasenplan mit Kostenindikation, Aufgabenpakete für Claude.
3. **Eine Kennzahlenzeile direkt unter der Headline** — drei bis vier Felder,
   groß gesetzt, direkt aus dem Beispiel-Report belegt:
   - Phasen bis zum Go-Live: **5**
   - Befunde im Beispiel: **65 offene Punkte in 17 Prüfbereichen**
   - Aufwand im Beispiel: **234–1.072 h**
   - davon automatisierbar: **98 %**

   Jede dieser Zahlen bekommt einen Link auf die passende Stelle im
   Beispiel-Report. Keine Zahl ohne Beleg.
4. **Zwei Buttons**, klar unterschieden: „Beispiel-Report ansehen" (primär,
   führt zum Beweis) und „Audit anfragen" (sekundär).

Kein Zähler, der hochläuft, keine automatische Bildrotation. Die Zahlen sind
das Argument, nicht die Animation.

## 2 · Der Phasenabschnitt — der eigentliche neue Block

Fünf Phasen, in dieser Reihenfolge, mit exakt diesen Fenstern und Zielen.
Sie stammen aus `webaudit/roadmap.py`; schreib sie nicht um.

| Phase | Fenster | Ziel |
|---|---|---|
| **G – Go-Live-Freigabe** | sofort, vor dem Produktivgang | Alles, was die Produktionsfreigabe verhindert: Blocker schließen, offene Scope- und Nachweisfragen klären. |
| **0 – Sofortmaßnahmen** | 0–2 Wochen | Akute Risiken schließen, bevor sie ausgenutzt werden. Gefahr im Verzug. |
| **1 – Absicherung & Aktualität** | 2–6 Wochen | Technische Basis auf einen wartbaren Stand bringen, Angriffsfläche dauerhaft verkleinern. |
| **2 – Sichtbarkeit & Performance** | 6–14 Wochen | Auffindbarkeit in klassischer Suche und in KI-Systemen herstellen, Ladezeiten und Conversion verbessern. |
| **3 – Ausbau & Betrieb** | 3–6 Monate | Feinschliff, Barrierefreiheit, Monitoring und ein Prozess, der den Stand hält. |

Jede Phase bekommt eine Karte mit vier Dingen — und mit allen vieren, weil
sonst genau die Frage offenbleibt, wegen der wir den Abschnitt bauen:

1. **Was drin ist.** Zwei bis vier konkrete Beispielmaßnahmen aus dem
   Beispiel-Report, mit ihrer echten Befund-Bezeichnung. Für Phase G etwa
   „Einwilligungspflichtige Dienste laden vor der Einwilligung", „AI-Act-
   Klassifizierung je KI-Funktion", „§ 30 BSIG: Maßnahmenfamilien ohne
   Nachweis".
2. **Wie umgesetzt wird.** Drei Zeilen: *Claude übernimmt* (Aufgabenpaket mit
   Prompt, Dateiliste, Verifikationsbefehl), *Mensch entscheidet* (Freigabe,
   fachliche Prüfung, alles Rechtliche), *Verifikation* (erneuter Scan mit
   `--expect-resolved`, der die Behebung technisch bestätigt).
3. **Aufwand und Kosten als Spanne**, aus dem Beispiel-Report:
   Phase G 100–476 h · 11.160–53.400 € · Phase 0 0,5–2,5 h · 56–298 € ·
   Phase 1 72–318 h · 8.108–35.828 € · Phase 2 61–274 h · 6.140–27.740 € ·
   Phase 3 0,5–2 h · 50–200 €.
   Immer als Spanne, nie als eine Zahl.
4. **Was den Preis bewegt.** Ein Satz pro Phase, welcher Faktor die Spanne
   nach oben oder unten treibt (Zahl der Plugins, Individualisierungsgrad des
   Themes, ob Nachweise schon existieren, ob KI im Einsatz ist).

Darunter eine Zeile zur Rechenweise, weil sonst niemand die Zahlen glaubt:
Aufwand × Stundensatz je Gewerk (Backend 110 €, Frontend 100 €, DevOps 125 €,
SEO 95 €, PM 115 €), zuzüglich Projektmanagement und 15 % Risikozuschlag.
Dazu der Satz: **Indikation für die Budgetplanung, kein Angebot.**

## 3 · Umsetzung sichtbar machen

Ein kurzer Abschnitt „So läuft die Behebung" mit vier Schritten:
Scan → Report mit Freigabeurteil → Aufgabenpakete für Claude (`claude-fixes/`
mit Projektplan, Prompts, `run.sh`) → Verifikationslauf, der prüft, ob der
Befund wirklich weg ist.

Der ehrliche Teil gehört dazu, nicht ins Kleingedruckte: **Automatisierbar
heißt „Claude erstellt den Entwurf", nicht „läuft ohne Aufsicht durch".**
Rechtliche Einordnungen, Nachweise und Freigaben bleiben beim Menschen. Diese
Ehrlichkeit verkauft besser als eine Vollautomatik-Behauptung, die beim ersten
Termin zerfällt.

## Nicht verhandelbar

1. **Keine erfundenen Zahlen.** Jede Zahl auf der Seite stammt aus dem
   Beispiel-Report oder aus `webaudit/roadmap.py`. Wenn du eine Zahl brauchst,
   die es nicht gibt, frag mich — schätz sie nicht.
2. **Preise immer als Spanne** und immer mit dem Zusatz, dass es eine
   Indikation ist. Ein Festpreis auf einer Landingpage, den das Werkzeug nicht
   deckt, ist ein Versprechen, das jemand einlösen muss.
3. **Keine Angst-Rhetorik.** Keine Bußgeldsummen als Schlagzeile, keine
   Countdown-Elemente, keine „99 % aller Websites sind unsicher"-Behauptungen.
   Die Blocker-Liste ist ernst genug, sie braucht keine Verstärkung.
4. **Rechtsstand nennen.** Auf der Seite steht sichtbar, auf welchen Stand
   sich die geprüften Normen beziehen (aktuell 2026-08-16), und dass rechtliche
   Einordnungen technische Indikatoren sind und keine Rechtsberatung ersetzen.
5. **Barrierefrei, weil wir sie prüfen.** Kontrast ≥ 4.5:1 im Fließtext,
   Fokus sichtbar, Überschriftenhierarchie ohne Sprünge, alle interaktiven
   Elemente per Tastatur erreichbar, `prefers-reduced-motion` respektiert.
   Eine Landingpage für ein Barrierefreiheits-Audit, die selbst durchfällt,
   erledigt sich von allein.
6. **Bestehende Gestaltung fortschreiben.** Nutze die vorhandenen Tokens,
   Abstände und Komponenten der Seite. Kein zweites Designsystem daneben.

## Fertig ist es, wenn

- Headline, Subline und Kennzahlenzeile zusammen Befund, Phase und Aufwand
  transportieren — nachweisbar, indem ich nur den Hero lese und danach weiß,
  was ich bekomme und in welcher Größenordnung.
- Alle fünf Phasen mit Inhalt, Umsetzung, Spanne und Preistreiber stehen.
- Jede Zahl auf einen Beleg im Beispiel-Report verlinkt.
- Die Seite mit 320 px Breite, mit 100 % Zoom und mit 200 % Zoom benutzbar ist.
- Ein Kontrast- und Tastaturdurchgang gemacht und dokumentiert ist.
- Du mir am Ende in fünf Zeilen sagst, was du geändert hast und welche
  Formulierung du für erklärungsbedürftig hältst.

Fang mit einem Vorschlag für Headline, Subline und Kennzahlenzeile an und
zeig ihn mir, bevor du den Rest baust.
