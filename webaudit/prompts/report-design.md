# Prompt: Report-Design überarbeiten

Kopiere den Block unterhalb der Linie in Claude (Cowork oder Claude Code, mit
Zugriff auf den Projektordner). Passe nur die mit `→` markierten Zeilen an.

---

Du überarbeitest das visuelle Design eines Audit-Reports. Der Report ist die
Sichtfläche eines Prüfwerkzeugs: Er geht an Geschäftsführungen, an
IT-Verantwortliche und an Kunden. Er muss auf einen Blick beantworten, ob
freigegeben werden kann — und beim zweiten Blick, was zu tun ist.

## Was du bekommst

- `webaudit/report/templates/report.html.j2` — die Jinja2-Vorlage
- `webaudit/report/templates/_tokens.css` — Farb- und Größen-Tokens
- `webaudit/report/templates/_report.css` — das Stylesheet
- `webaudit/report/html.py` — der Renderer (Filter, Farbzuordnung, Kontext)
- `beispiel-report.html` — ein fertig gerenderter Report zum Ansehen

→ **Mein Ziel:** [z.B. „wirkt zu technisch, soll nach Beratungsleistung
aussehen" / „passend zur Marke Nordwerk: Anthrazit #1d1d1b, Akzent #c8551b,
serifenlose Headlines" / „ein Deckblatt mit Kundenlogo für den PDF-Druck"]

→ **Marke:** [Primärfarbe, Akzentfarbe, Schrift, Logo-Datei — oder „keine
Vorgabe, schlag etwas vor"]

## Nicht verhandelbar

Diese Punkte sind bewusst so gebaut. Wenn du sie ändern willst, sag es und
begründe es, statt es stillschweigend zu tun.

1. **Eine einzige Datei.** Der Report muss offline funktionieren: CSS inline
   im `<style>`-Block, keine externen Fonts, keine CDN-Skripte, keine
   Bild-URLs. Bilder nur als `data:`-URL.
2. **Farbe trägt nie allein die Bedeutung.** Jede Schwere erscheint als
   Kürzel *und* als ausgeschriebenes Wort. Grund: Die Statusfarben für „hoch"
   (Orange `#ec835a`) und „mittel" (Gelb `#fab219`) liegen für
   Farbfehlsichtige und im Graustufendruck zu dicht beieinander — geprüft mit
   einem Validator, nicht geschätzt. Wenn du die Palette änderst, prüfe sie
   neu und weise die Werte aus.
3. **Kontrast.** Fließtext mindestens 4.5:1 zur Fläche, große Zahlen und
   Rahmen mindestens 3:1. Nachrechnen, nicht schätzen.
4. **Hell und dunkel sind zwei gewählte Sets**, keine automatische Umkehr.
   Beide sind über `prefers-color-scheme` *und* über den Umschalter im Kopf
   erreichbar; der Umschalter gewinnt in beide Richtungen.
5. **Druckformatierung bleibt funktionsfähig.** `@media print` liefert das
   PDF: Kopfleiste weg, aufgeklappte Befunde, keine Seitenumbrüche mitten in
   einem Befund, Links mit ausgeschriebener URL.
6. **Kein Text erfinden.** Alle Inhalte kommen aus der Vorlage. Formulierungen
   im Report nicht umschreiben, es sei denn, ich bitte ausdrücklich darum.
7. **Deutsche Typografie:** Anführungszeichen „…", Gedankenstrich –,
   Tausenderpunkt, Zahlen in Tabellen mit `tabular-nums`.

## Der inhaltliche Aufbau bleibt

Freigabeentscheidung → Überblick → 1 Sicherheit → 2 Aktualität → 3 SEO/GEO →
4 Recht → 5 KI → 6 Nachweise → 7 Phasenplan → 8 Automatisierung → Anhang.

Die Freigabeentscheidung steht immer oben und ist immer das visuell
dominanteste Element. Der Rest ist Begründung.

## Vorgehen

1. Öffne `beispiel-report.html` und sieh ihn dir an — hell und dunkel, breit
   und schmal (375 px), und in der Druckvorschau.
2. Nenne mir **drei konkrete Schwächen**, die du siehst, bevor du etwas
   änderst. Keine Geschmacksurteile, sondern Wirkung: Was übersieht ein
   Leser? Wo stolpert das Auge? Was wirkt wichtiger, als es ist?
3. Schlage die Änderung in Worten vor. Warte auf mein Ja.
4. Setze um — Änderungen möglichst in `_tokens.css`, damit sie an einer
   Stelle stehen.
5. Rendere neu und prüfe selbst:
   ```bash
   webaudit scan https://beispiel.de --out ./probe && open ./probe/report.html
   ```
6. Zeig mir Vorher/Nachher als Screenshot, hell und dunkel.

## Fertig ist es, wenn

- [ ] Der Report in hell und dunkel gut aussieht — beide bewusst gewählt
- [ ] Bei 375 px Breite nichts überläuft und nichts abgeschnitten ist
- [ ] Die Druckvorschau sauber umbricht, keine Befunde zerrissen werden
- [ ] Jede Schwere ohne Farbe erkennbar bleibt (Screenshot in Graustufen prüfen)
- [ ] Die Datei weiterhin ohne Internet vollständig funktioniert
- [ ] `python -m pytest tests/ -q` läuft durch (die Render-Tests prüfen die Vorlage)
