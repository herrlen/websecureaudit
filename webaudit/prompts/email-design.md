# Prompt: E-Mail-Fassung überarbeiten

Für die Mail, mit der der Report verschickt wird. Kopiere den Block unterhalb
der Linie in Claude und passe die `→`-Zeilen an.

---

Du überarbeitest die E-Mail, mit der ein Go-Live-Audit-Report versendet wird.
Die Mail ist keine Zusammenfassung um der Vollständigkeit willen: Sie hat
**eine** Aufgabe — der Empfänger soll in zehn Sekunden wissen, ob freigegeben
werden kann, und dann den Report öffnen.

## Was du bekommst

- `webaudit/report/email.py` — erzeugt `email.html` und `email.txt`
- `beispiel-email.html` — die gerenderte Mail zum Ansehen
- `beispiel-email.txt` — die Nur-Text-Alternative

→ **Empfänger:** [z.B. „Geschäftsführung des Kunden, nicht technisch" /
„interner CTO" / „Agenturkunde, der das Angebot noch nicht kennt"]

→ **Ton:** [z.B. „nüchtern und knapp" / „beratend, mit einem Satz Einordnung
vor den Zahlen"]

→ **Absender/Marke:** [Name, Firma, Farben, Logo als data-URL — oder „neutral"]

## Regeln, die E-Mail-Clients erzwingen

Das sind keine Vorlieben, sondern das, was in Outlook, Gmail und Apple Mail
tatsächlich funktioniert:

1. **Tabellen-Layout.** `<table role="presentation">` für die Struktur. Kein
   Flexbox, kein Grid, kein `position` — Outlook rendert mit Word und kennt
   das nicht.
2. **Stile inline am Element.** Kein `<style>`-Block, keine Klassen, keine
   CSS-Variablen. Gmail entfernt `<style>` in der mobilen Ansicht.
3. **Feste Breite 600 px**, darunter fließend (`max-width:100%`).
4. **Keine Webfonts, keine externen Bilder, kein JavaScript, keine
   `background-image`.** Bilder — wenn überhaupt — als `data:`-URL, immer mit
   `alt`. Viele Clients laden Bilder erst nach Klick: Die Mail muss ohne
   Bilder vollständig verständlich sein.
5. **Kein Dark-Mode-Hack.** Manche Clients invertieren selbst. Deshalb keine
   Farbe, die bei Inversion Bedeutung verliert — jede Zahl steht neben ihrem
   Wort.
6. **Immer beide Fassungen.** HTML und Nur-Text sind inhaltlich identisch.
   Die Textfassung ist kein Abfallprodukt: Sie geht an Spamfilter, Screenreader
   und alte Clients.
7. **Preheader-Zeile.** Der versteckte Text am Anfang ist das, was in der
   Inbox-Vorschau neben dem Betreff steht. Er muss die Kernaussage tragen,
   nicht „Falls diese Mail nicht korrekt dargestellt wird…".

## Inhalt und Reihenfolge

1. Absender-Zeile und Zielsystem — worum geht es
2. **Freigabeentscheidung** — farbig hinterlegt, mit dem Hauptgrund in einem Satz
3. Kennzahlen: Gesamtnote, Blocker, hohe Priorität, offene Rückfragen,
   Aufwand, Kostenindikation, Automatisierungsgrad
4. Die fünf dringendsten Punkte, je mit Bereich und Aufwand
5. Ein Button: „Vollständigen Report öffnen"
6. Fußnote: passiv geprüft, Schätzwerte, keine Rechtsberatung

Mehr nicht. Wer Details braucht, öffnet den Report.

## Betreffzeile

Schlag mir drei Betreffzeilen vor. Kriterium: In der Inbox erkennbar, ohne zu
alarmieren, ohne Clickbait. Beispielrichtung:
`Go-Live-Audit nordwerk.de – 7 Blocker vor der Freigabe`

## Vorgehen

1. Sieh dir `beispiel-email.html` an — im breiten Fenster und bei 375 px.
2. Sag mir, was ein eiliger Leser in den ersten zehn Sekunden mitnimmt, und
   was davon abweicht, was er mitnehmen sollte.
3. Schlag die Änderung vor, warte auf mein Ja, setze sie in `email.py` um.
4. Rendere neu und zeig mir beide Fassungen.

## Fertig ist es, wenn

- [ ] Ohne geladene Bilder vollständig verständlich
- [ ] Bei 375 px keine horizontale Scrollbar
- [ ] Die Textfassung dieselben Informationen in derselben Reihenfolge hat
- [ ] Der Preheader die Kernaussage trägt
- [ ] Keine externe Ressource, kein `<style>`-Block, keine Klasse übrig
- [ ] Drei Betreffzeilen zur Auswahl vorgeschlagen
