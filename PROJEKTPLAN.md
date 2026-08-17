# Projektplan websecureaudit

Stand: 2026-08-17 (AP 1 bis 4 erledigt) · Wird bei jedem abgeschlossenen Arbeitspaket fortgeschrieben.

Die Landingpage und das Prüfwerkzeug laufen. Der nächste große Schritt ist das
**Kundenportal**: Konten, Anmeldung, wiederholte Prüfungen, gespeicherte
Berichte und ein Verlauf, der zeigt, was sich zwischen zwei Läufen geändert hat.

Aufwände sind Spannen in Stunden, in derselben Logik wie im Report: Indikation
für die Planung, kein Festpreis.

---

## Was steht

| | |
|---|---|
| Landingpage, Rechtsseiten, Hilfe, System-Audit-Seite | live |
| Kostenlose Prüfung per Formular, Bericht als PDF per Mail | live |
| Beispiel-Report unter `/beispiel-report`, aus der Vorlage erzeugt | live |
| Sicherheits-Header, CSRF, SSRF-Schutz, Rate-Limit | live |
| robots.txt, sitemap.xml, llms.txt, security.txt, Favicon | live |
| Portal auf app.websecureaudit.de mit Anmeldung | live |

Selbstmessung zuletzt: **89/100, Note B** – offen sind die Nachweisdokumente
und die Scope-Angaben, beides keine Codearbeit.

---

## Backend-Projekt: Kundenportal

### Leitentscheidungen

Diese Punkte sind bewusst so gesetzt. Wer sie ändern will, sollte den Grund
kennen.

1. **Gespeichert wird das Ergebnis, nicht die gerenderte Datei.** Aus dem
   Ergebnis-JSON entstehen HTML, PDF und E-Mail. Design- und Textänderungen
   gelten damit rückwirkend für jeden Bericht. Ein abgelegtes PDF friert das
   Layout ein – genau daran ist der Beispiel-Report zweimal auseinandergelaufen.
2. **Der Stundensatz wird mitgespeichert.** Sonst ändern sich alte
   Kostenindikationen, sobald die Sätze angepasst werden.
3. **Anmeldung ohne Passwort**, per Einmal-Link an eine Adresse der Domain.
   Kein Passwort-Hashing, kein Zurücksetzen-Flow, nichts zu verlieren.
4. **Domain-Nachweis ist Pflicht**, bevor eine Domain wiederholt geprüft werden
   darf. E-Mail an die Domain reicht für einen Einmal-Bericht, nicht für ein
   Dauerrecht.
5. **Serverseitig gerendert.** Kein SPA. Ein Baum mit Filter und Vergleich
   braucht kein Framework im Browser.
6. **`webaudit` bleibt unabhängig vom Portal.** Es ist die Prüfbibliothek und
   weiß nichts von Konten, Sitzungen oder Datenbanken.

### Zielbild der Datenhaltung

| Tabelle | Inhalt |
|---|---|
| `konto` | E-Mail, Status, angelegt am, letzte Anmeldung |
| `anmeldelink` | Token-Hash, Ablauf, verbraucht am |
| `sitzung` | Token-Hash, Konto, Ablauf, letzter Zugriff |
| `domain` | Konto, Domainname, Nachweisverfahren, Nachweisstatus, geprüft am |
| `auftrag` | Domain, Status (wartend/läuft/fertig/fehlgeschlagen), Zeitpunkte |
| `lauf` | Domain, Zeitpunkt, Note, Urteil, Zählwerte, Pfad zum Ergebnis-JSON |

Die Ergebnis-JSONs liegen als Dateien, in der Datenbank steht der Verweis.
Grund: Ein Ergebnis ist 100–400 KB und wird nie gefiltert, sondern immer ganz
gelesen.

---

### AP 1 – Ergebnisse speichern und wieder laden · 8–14 h

**Das Fundament. Ohne diesen Schritt ist jeder Bericht ein Wegwerfprodukt.**

- [x] `Finding.from_dict`, `TechStack.from_dict`, `ScanResult.from_dict`
- [x] `Gate.from_dict` mit Wiederverknüpfung der Befunde über ihre IDs
- [x] `webaudit.archiv`: speichern und laden mit Formatversion und Stundensatz
- [x] Ablage im Dienst: Verzeichnis, ID-Vergabe, Index je Domain
- [x] Jeder Scan des Formulars wird abgelegt
- [x] Test: scannen → speichern → laden → rendern ergibt dasselbe Ergebnis

### AP 2 – Datenbank und Migrationen · 10–18 h

- [x] Eigene MySQL-Datenbank `websecureaudit-portal` (8.4) im Projekt angelegt
- [x] SQLAlchemy-Modelle für Konto, Anmeldelink, Sitzung, Domain, Auftrag, Lauf
- [x] Alembic eingerichtet, erste Migration erzeugt und eingespielt
- [x] Verlauf läuft über die Datenbank, die Dateifassung bleibt Rückfallweg
- [x] Bestehende Läufe aus der Dateiablage übernommen
- [x] Aufbewahrung 24 Monate, Bereinigung als `speicher.bereinigen()`
- [ ] Bereinigung als Cronjob einplanen (kommt mit AP 6)
- [ ] Prüfen, ob die tägliche Projektsicherung die neue Datenbank einschließt

### AP 3 – Eigene Portal-App auf app.websecureaudit.de · 12–20 h

Entschieden am 2026-08-17: Das Portal wird eine **eigene App**, nicht ein
zweiter Pfad. Grund ist die Ausfalltrennung – das Portal wird oft neu
gestartet, die Verkaufsseite soll davon nichts merken.

- [x] Zweite Python-App im Projekt (`a-rwmq68`, `/websecureaudit-jgns3`)
- [x] Virtualhost `app.websecureaudit.de` zeigt auf diese App
- [x] Flask mit gunicorn, zwei Arbeiter, Start über `start.sh`
- [x] Vorlagen, Stylesheet, Fehlerseiten 400/404/500
- [x] Sicherheits-Kopfzeilen als Middleware, strenger als auf der
      Verkaufsseite: `style-src` ohne `unsafe-inline`
- [x] CSRF für alle schreibenden Anfragen
- [x] `/gesundheit` prüft Anwendung, Datenbank und Ablage
- [x] Gemeinsame Ablage unter `/home/p-apz27n/files/daten`, beide Apps nutzen sie
- [x] Deploy-Weg in `mittwald-deploy.md`
- [x] Let's-Encrypt-Zertifikat für die Subdomain erteilt und geprüft
- [ ] Bestehende Seiten der Verkaufsseite auf Jinja umziehen – erst sinnvoll,
      wenn das Portal steht; die Landingpage läuft unverändert weiter

### AP 4 – Konten und Anmeldung · 12–20 h

- [x] Registrierung und Anmeldung über Einmal-Link, 30 Minuten gültig,
      genau einmal einlösbar
- [x] Nur der Hash von Anmelde- und Sitzungstoken wird gespeichert
- [x] Höchstens drei Links pro Stunde und Adresse
- [x] Sitzung als Cookie: `HttpOnly`, `Secure`, `SameSite=Lax`, serverseitig
      hinterlegt, 30 Tage gültig
- [x] Abmelden – einzeln und auf allen Geräten
- [x] Sitzungsübersicht im Konto
- [x] Konto löschen samt Domains und Anmeldungen (Art. 17 DSGVO)
- [x] Datenexport als JSON (Art. 20 DSGVO)
- [ ] Läufe einem Konto zuordnen – braucht den Domain-Nachweis aus AP 5

### AP 5 – Domains und Nachweis · 6–12 h

- [ ] Domain hinzufügen, Nachweis per DNS-TXT oder Datei unter `/.well-known/`
- [ ] Nachweis prüfen, Status speichern, erneut prüfen
- [ ] Ohne Nachweis keine wiederholten Läufe

### AP 6 – Aufträge, Wiederholung, Cron · 10–18 h

- [ ] Auftragstabelle statt Warteschlange im Speicher
- [ ] Worker zieht Aufträge; überlebt einen Neustart
- [ ] Kontingente je Konto (Läufe pro Monat, gleichzeitige Läufe)
- [ ] Wiederkehrende Prüfung per Cronjob, Benachrichtigung nur bei Änderung

### AP 7 – Explorer und Verlauf · 20–40 h

**Der eigentliche Grund, warum jemand wiederkommt.**

- [ ] Baum: Domain → Lauf → Kategorie → Befund
- [ ] Filter nach Schwere, Kategorie, Status
- [ ] Vergleich zweier Läufe: neu, behoben, unverändert
- [ ] Notenverlauf über die Zeit
- [ ] Bericht als HTML und PDF aus dem gespeicherten Ergebnis erzeugen
- [ ] Einzelnen Befund als „akzeptiertes Restrisiko" markieren, mit Begründung

### AP 8 – Recht und Betrieb · 8–16 h

Mit Konten verarbeitest du dauerhaft personenbezogene Daten. Ab dann gilt für
uns genau die Checkliste, die der Report ausgibt.

- [ ] Datenschutzerklärung um Konto, Speicherdauer, Löschung, Export erweitern
- [ ] Nutzungsbedingungen
- [ ] Verzeichnis von Verarbeitungstätigkeiten
- [ ] Lösch- und Aufbewahrungskonzept (Wie lange bleiben Berichte?)
- [ ] AV-Vertrag mit mittwald prüfen und ablegen
- [ ] Protokollierung ohne personenbezogene Daten, Überwachung, Alarm bei Fehlern

### Offene Entscheidungen

Diese Punkte kann nur der Betreiber festlegen:

1. Kostenlos versus zahlend – und wenn zahlend, ab wann.
2. Kontingent je Konto: wie viele Läufe pro Monat, wie viele Domains.
   Vorerst gilt weiter die allgemeine Grenze von drei Läufen pro Stunde.
3. ~~Aufbewahrung~~ – entschieden am 2026-08-17: 24 Monate, danach automatisch löschen.
4. Preis für das System-Audit mit Zugang.

### Summe

**76–138 h** über alle Arbeitspakete. Die Reihenfolge ist bindend: AP 2 und 3
tragen alles Weitere, AP 7 ist ohne AP 1 nicht sinnvoll baubar.

---

## Danach

- Fehlende Nachweisdokumente erstellen (RoPA, Löschkonzept, Incident-Runbook …)
- Scope-Angaben hinterlegen, damit BFSG, NIS2 und AI Act bewertbar werden
- `og:image` als 1200×630-Bild
- Über-uns-Seite als Entität für KI-Systeme
- Backend-Prüfmodule über WordPress und Shopify hinaus
