# Projektplan websecureaudit

Stand: 2026-08-21 (AP 1 bis 9, bis auf Filter, Risikoakzeptanz und AP 8 Betrieb) · Wird bei jedem abgeschlossenen Arbeitspaket fortgeschrieben.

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
| Beispiel-Report unter `/website-audit`, aus der Vorlage erzeugt | live |
| Sicherheits-Header, CSRF, SSRF-Schutz, Rate-Limit | live |
| robots.txt, sitemap.xml, llms.txt, security.txt, Favicon | live |
| Portal auf app.websecureaudit.de mit Registrierung und Passwort-Anmeldung | steht, noch nicht ausgerollt |
| Rechtstexte: Datenschutz, Nutzungsbedingungen, Auftragsverarbeitung | live |
| Lighthouse und Core Web Vitals über PageSpeed Insights | live |
| Cookiefreie Reichweitenmessung mit Matomo über die eigene Domain | live |
| Kontingent 1/24 h, Guthaben je Domain, Widerrufsbelehrung | live |
| Zweiter Faktor: Passkeys, Authenticator-App, Notfallcodes | live |
| Bezahlung über PayPal | im Code, wartet auf Zugangsdaten |
| Ladezeit-Auswertung mit Torten in Bericht, PDF, Mail und Portal | live |

Selbstmessung zuletzt (2026-08-22, nach vier behobenen Fehlalarmen):
**94/100, Note A** – offen sind die Nachweisdokumente und die Scope-Angaben,
beides keine Codearbeit. Felddaten aus echtem Nutzerverkehr liefert Google für
die eigene Domain nicht: zu wenig Verkehr für den Chrome UX Report.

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
3. ~~**Anmeldung ohne Passwort**, per Einmal-Link.~~ **Umgekehrt am
   2026-08-19** auf Registrierung und Anmeldung mit **E-Mail und Passwort**.
   Die Adresse bleibt der eindeutige Schlüssel, der Benutzername ist nur
   Anzeigename. Der Einmal-Link ist damit nicht weg, sondern trägt jetzt zwei
   andere Zwecke: die Bestätigung der Adresse und das Zurücksetzen des
   Passworts. Was dazukam und vorher bewusst vermieden war: PBKDF2-Hashing,
   ein Zurücksetzen-Flow und eine Sperre nach Fehlversuchen.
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
| `konto` | E-Mail, Benutzername, Passwort-Hash, bestätigt am, Fehlversuche, Status, angelegt am, letzte Anmeldung |
| `anmeldelink` | Token-Hash, Zweck (Bestätigung/Passwort), Ablauf, verbraucht am |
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

- [x] ~~Anmeldung über Einmal-Link~~ – am 2026-08-19 auf Passwort umgestellt
- [x] Registrierung mit Benutzername, E-Mail, Domain und Passwort; die Domain
      landet gleich als erste im Konto, mit Nachweisstatus „offen"
- [x] Bestätigung der Adresse per Einmal-Link, 24 Stunden gültig, genau einmal
- [x] Anmeldung mit E-Mail und Passwort; „Passwort vergessen" mit Link,
      60 Minuten gültig, danach fallen alle offenen Sitzungen weg
- [x] Passwort ändern im Konto, das bisherige muss stimmen
- [x] Passwortpflicht (2026-10-16): Ein Konto ohne Passwort, das über eine
      alte Sitzung oder einen Link hereinkommt, wird serverseitig auf
      `/konto/passwort-festlegen` geführt, bis eins steht. Passwort ändern
      beendet alle anderen Sitzungen; „Passwort zurücksetzen" im Konto schickt
      den Link an die eigene Adresse
- [x] Passwort als PBKDF2-Hash (600 000 Runden), nie im Klartext, nicht im
      Datenexport – es ist kein Datum über die Person, sondern ein Zugangsmittel
- [x] Mindestens 10 Zeichen, Länge statt erzwungener Zeichenklassen; abgewiesen
      werden die üblichen Verdächtigen und alles, was den Namen enthält
- [x] Keine Auskunft darüber, wer ein Konto hat: Registrierung auf eine
      vergebene Adresse, „Passwort vergessen" ins Leere und ein falsches
      Passwort antworten alle gleich. Wer schon ein Konto hat, erfährt es
      im eigenen Postfach, nicht auf der Seite
- [x] Sperre von 15 Minuten nach fünf Fehlversuchen
- [x] Nur der Hash von Link- und Sitzungstoken wird gespeichert
- [x] Höchstens drei Mails pro Stunde und Adresse
- [x] Menü zeigt angemeldet und abgemeldet das Passende – einmal im
      Grundgerüst statt achtmal in den Vorlagen
- [x] Die Verkaufsseite verweist aufs Portal: „Anmelden" als Knopf in der
      Kopfleiste, „Portal" im Fuß. Vorher führte von websecureaudit.de kein
      einziger Verweis dorthin – wer sich anmelden wollte, musste die
      Adresse der Subdomain kennen
- [x] 54 Tests: Ablauf der Anmeldung und die Routen über den HTTP-Weg
- [x] Sitzung als Cookie: `HttpOnly`, `Secure`, `SameSite=Lax`, serverseitig
      hinterlegt, 30 Tage gültig
- [x] Abmelden – einzeln und auf allen Geräten
- [x] Sitzungsübersicht im Konto
- [x] Konto löschen samt Domains und Anmeldungen (Art. 17 DSGVO)
- [x] Datenexport als JSON (Art. 20 DSGVO)
- [x] Läufe einem Konto zuordnen – über den Domain-Nachweis aus AP 5

### AP 5 – Domains und Nachweis · 6–12 h

- [x] Domain hinzufügen, mit Normalisierung (`https://`, Pfad, `www.` fallen weg)
      und Sperre für Ziele im privaten Netz
- [x] Nachweis per DNS-TXT unter `_websecureaudit.<domain>` oder per Datei
      unter `/.well-known/websecureaudit.txt`
- [x] Prüfung nennt, was gefunden wurde und was erwartet wird – „nicht
      bestätigt" ohne Begründung ist bei DNS die schlechteste Antwort
- [x] Bestätigter Nachweis ordnet alle vorhandenen Läufe der Domain dem Konto zu
- [x] Domain entfernen; die Berichte bleiben, verlieren nur die Zuordnung
- [x] Höchstens 25 Domains je Konto
- [x] Ende zu Ende geprüft: echter TXT-Eintrag für websecureaudit.de gesetzt,
      Nachweis bestätigt, drei vorhandene Läufe zugeordnet
- [ ] Wiederholte Läufe aus dem Portal starten – kommt mit AP 6

### AP 6 – Aufträge, Wiederholung, Cron · 10–18 h

- [x] Auftragstabelle statt Warteschlange im Speicher; das Formular reiht
      dort ein, die Warteschlange bleibt nur Rückfallweg ohne Datenbank
- [x] Ein Auftrag wird beansprucht, bevor er läuft – zwei gleichzeitige
      Cron-Läufe führen ihn nicht zweimal aus
- [x] Hängengebliebene Aufträge werden nach 20 Minuten wieder aufgenommen,
      höchstens drei Versuche
- [x] Doppelte Aufträge derselben Domain werden zusammengefasst
- [x] Prüfung aus dem Portal starten – nur für nachgewiesene Domains
- [x] Wiederholung je Domain: aus, wöchentlich, monatlich
- [x] Bei geplanten Läufen geht nur dann eine Mail raus, wenn sich etwas
      geändert hat
- [x] Drei Cronjobs: abarbeiten (jede Minute), planen (stündlich),
      bereinigen (täglich 3:23 Uhr)
- [x] Neue Läufe hängen sich selbst ans Konto, wenn die Domain nachgewiesen ist
- [x] Kontingent: **eine kostenlose Prüfung in 24 Stunden** – je Konto, und
      über das Formular je Domain. Am 2026-08-22 von drei auf eine gesenkt;
      wer mehr braucht, kauft fünf weitere für 4,90 €. Das Guthaben hängt
      ebenfalls an der Domain, verfällt nicht und lässt sich beliebig oft
      nachkaufen. Ausgenommen von der Tagesgrenze ist die eigene Seite über
      `UNBEGRENZTE_DOMAINS=websecureaudit.de`. **An der Domain und nicht an
      einer Adresse:** Über das Formular kommt die Anfrage von `info@…`, aus
      dem Portal unter der Konto-Adresse – eine Ausnahme an der Adresse deckt
      immer nur einen der beiden Wege ab. `UNBEGRENZTE_MAILS` gibt es
      weiterhin, greift aber nur für den Formularweg

### AP 7 – Explorer und Verlauf · 20–40 h

**Der eigentliche Grund, warum jemand wiederkommt.**

- [x] Baum: Domain → Lauf → Kategorie → Befund, Befunde aufklappbar mit
      Beleg, Maßnahme, Aufwand und Quelle
- [x] Vergleich zweier Läufe: neu, behoben, unverändert – verglichen über die
      Befund-ID, nicht über den Titel
- [x] Notenverlauf als Grafik, ohne fremde Bibliothek
- [x] Bericht als HTML und PDF aus dem gespeicherten Ergebnis, nicht aus einer
      abgelegten Datei
- [x] Eigene CSP für die Berichtsansicht: Skript- und Stilblöcke werden
      gehasht, statt `unsafe-inline` freizugeben
- [x] Zweispaltige Explorer-Ansicht: links der Baum, rechts der Inhalt.
      Die Auswahl steht in der Adresse, nicht in JavaScript – jeder Zustand
      ist verlinkbar und der Zurück-Knopf tut, was er soll
- [x] Filter nach Schwere zusätzlich zur Kategorie – im Portal als eigene
      Sicht quer über die Bereiche (`?schwere=`), im Bericht selbst als
      klickbare Chips. Der Bericht filtert im Browser, weil er auch offline
      und aus dem Mailanhang heraus funktionieren muss
- [ ] Einzelnen Befund als „akzeptiertes Restrisiko" markieren – braucht eine
      eigene Tabelle und wirkt auf die Bewertung, deshalb als Nächstes

### AP 9 – Mehr Prüfungen · 20–36 h

Beauftragt am 2026-08-20. Die Performance-Prüfung gehört in jeden Lauf, die
CMS-Prüfung nur zu hinterlegtem Zugang.

**In der normalen Prüfung, ohne Zugang:**

- [x] Core Web Vitals aus echtem Nutzerverkehr (CrUX) – der Wert, nach dem
      Google rankt. Lighthouse misst im Labor, das hier misst die Besucher
      der letzten 28 Tage
- [x] Lighthouse mobil ausgebaut: Einzelmaßnahmen nach Zeitgewinn sortiert
      statt nur einer Gesamtzahl
- [x] Ohne `PSI_API_KEY` sagt der Bericht das, statt zu schweigen – vorher
      fehlte die ganze Messung stillschweigend
- [x] Neue Kategorie **Mobile Nutzbarkeit** (Gewicht 0,04): unterdrückter
      Zoom (WCAG 1.4.4 und damit BFSG), feste Pixelbreiten, falsche
      Tastaturen auf Eingabefeldern, zu kleine Grundschrift
- [x] **E-Mail-Zustellbarkeit**: SPF, DKIM, DMARC. Ohne DMARC kann jeder in
      fremdem Namen Rechnungen verschicken
- [x] Tote Links getrennt nach innen und außen – ein 404 in der eigenen
      Navigation wiegt schwerer als ein toter Verweis nach draußen –, dazu
      Weiterleitungsketten und interne `http://`-Links
- [x] Keine stillen Grenzen: Wenn das Prüfbudget für Links nicht reicht,
      steht das im Bericht

**Nur mit hinterlegtem Zugang (AP 9b):**

- [x] `zugang`-Tabelle, ein Zugang je Domain, nur für nachgewiesene Domains
- [x] Verschlüsselt mit Fernet; der Schlüssel steht in der Umgebung, nicht
      in der Datenbank. Schlüsselwechsel ohne Ausfall möglich
- [x] Das Geheimnis kommt nie wieder heraus – auch nicht ins Formular, auch
      nicht in den DSGVO-Export
- [x] WordPress über **Anwendungspasswort** (empfohlen: einzeln widerrufbar,
      öffnet nur die REST-Schnittstelle, verträgt Zwei-Faktor) mit
      Plugin- und Theme-Bestand, Versionsabgleich gegen wordpress.org,
      Benutzerrollen
- [x] WordPress über echtes Admin-Passwort bleibt für Installationen vor 5.6
- [x] Shopify über Admin-API-Token
- [x] Der letzte Anmeldeversuch steht auf der Domainseite – sonst wundert
      sich der Kunde, warum der Bericht plötzlich weniger enthält
- [x] Zugang verschwindet mit der Domain und mit dem Konto. Ausdrücklich als
      ORM-Beziehung, nicht nur als Fremdschlüssel: Ob ein lebender
      Zugangsschlüssel verschwindet, darf nicht davon abhängen, ob der
      Treiber Kaskaden durchsetzt
- [x] `ZUGANG_SCHLUESSEL` steht am 2026-08-21 in beiden `.env`, identisch in
      Portal und Verkaufsseite. Nachgewiesen: im Portal verschlüsselt, auf der
      Verkaufsseite entschlüsselt, gleicher Klartext zurück
- [x] `PSI_API_KEY` am 2026-08-21 in der Verkaufsseite gesetzt und
      nachgewiesen: Lighthouse 13.4.1, Performance 100/100. Zwei Fehler kamen
      dabei heraus – `app.py` baute `Config(...)` statt `Config.load(...)` und
      hätte den Schlüssel nie gelesen, und ein Fehlschlag nannte den Grund
      nicht. Beides behoben in webaudit 1.12.0
- [x] Schlüssel auf IP beschränkt. **Der Server geht über IPv6 raus**
      (`2a03:2a01:30:84::3:7287`), nicht über IPv4 – wer nur die v4-Adresse
      einträgt, bekommt HTTP 403. Beide Adressen gehören in die Beschränkung

### AP 8 – Recht und Betrieb · 8–16 h

Mit Konten verarbeitest du dauerhaft personenbezogene Daten. Ab dann gilt für
uns genau die Checkliste, die der Report ausgibt.

- [x] Datenschutzerklärung erweitert: Konto, Speicherdauern, Löschung, Export,
      hinterlegte Zugänge, Sitzungscookie. Sie behauptete zwei Dinge, die mit
      dem Portal nicht mehr stimmten – „keine Cookies“ (das Portal setzt
      `wsa_sitzung`) und die Zwecktabelle ohne Konto
- [x] **Erledigt (war dringend seit AP 9b):** Die hinterlegten Backend-Zugänge
      stehen jetzt in Abschnitt 5 der Datenschutzerklärung, in V5 des
      Verarbeitungsverzeichnisses und in Abschnitt 5 der Nutzungsbedingungen.
      Die Haftungsfrage ist über den AV-Vertrag geregelt: Bei den Daten aus
      der fremden Installation ist der Kunde Verantwortlicher und wir sind
      sein Auftragsverarbeiter
- [x] Nutzungsbedingungen unter `/nutzungsbedingungen`
- [x] [Verzeichnis von Verarbeitungstätigkeiten](verarbeitungsverzeichnis.md) –
      internes Dokument, sechs Verarbeitungen V1 bis V6
- [x] [Lösch- und Aufbewahrungskonzept](loeschkonzept.md) – Berichte 24 Monate,
      jede Frist mit der Stelle im Code, die sie durchsetzt
- [x] AV-Vertrag für Kunden, die einen Zugang hinterlegen, unter
      `/auftragsverarbeitung`; Zustimmung hängt an der Zugangs-Bestätigung
- [x] **AV-Vertrag mit mittwald** abgeschlossen (bestätigt am 2026-08-21).
      Abschnitt 11 der Datenschutzerklärung stimmt damit
- [x] **Zweiter Faktor** (2026-08-23): Passkeys als Hauptweg, TOTP als
      Rückfall, Wiederherstellungscodes beim ersten Faktor automatisch dazu.
      Der Faktor hängt an der **Sitzung**, nicht am Anmeldeweg – sonst wäre
      „Passwort vergessen" ein Weg an ihm vorbei. `webauthn` muss unter 3.0
      bleiben, siehe mittwald-deploy.md 7c
- [ ] Protokollierung ohne personenbezogene Daten, Überwachung, Alarm bei Fehlern

### Offene Entscheidungen

Diese Punkte kann nur der Betreiber festlegen:

1. Kostenlos versus zahlend – und wenn zahlend, ab wann.
2. Kontingent je Konto: wie viele Läufe pro Monat, wie viele Domains.
   Vorerst gilt weiter die allgemeine Grenze von drei Läufen pro Stunde.
3. ~~Aufbewahrung~~ – entschieden am 2026-08-17: 24 Monate, danach automatisch löschen.
4. Preis für das System-Audit mit Zugang.

### Summe

**96–174 h** über alle Arbeitspakete (mit AP 9). Die Reihenfolge ist bindend: AP 2 und 3
tragen alles Weitere, AP 7 ist ohne AP 1 nicht sinnvoll baubar.

---

## Danach

- Fehlende Nachweisdokumente erstellen (RoPA, Löschkonzept, Incident-Runbook …)
- Scope-Angaben hinterlegen, damit BFSG, NIS2 und AI Act bewertbar werden
- `og:image` als 1200×630-Bild
- Über-uns-Seite als Entität für KI-Systeme
- Backend-Prüfmodule über WordPress und Shopify hinaus

---

## Stand am 2026-08-19 und wie es weitergeht

**Alles läuft.** Verkaufsseite, Beispiel-Report, Portal, beide Prozesse aktiv,
`app.websecureaudit.de/gesundheit` meldet Anwendung, Datenbank und Ablage in
Ordnung.

**Neu und noch nicht ausgerollt:** Registrierung und Anmeldung mit Passwort
statt Einmal-Link (siehe AP 4). Vor dem nächsten Start des Portals muss die
Migration `a1b2c3d4e5f6` laufen, sonst sucht der frische Prozess Spalten, die
es noch nicht gibt.

**Für das Bestandskonto `len.messerschmidt@gmail.com`:** Es hat kein Passwort
und kann sich nach dem Ausrollen zunächst nicht anmelden. Der Weg hinein führt
einmalig über „Passwort vergessen" auf `/passwort-vergessen`. Die Migration
setzt `bestaetigt_am` auf das Anlagedatum – die Adresse gilt als bestätigt, sie
war es über den alten Einmal-Link ja bereits.

**Als Nächstes steht AP 8 – Recht und Betrieb** an. Mit Konten verarbeiten wir
dauerhaft personenbezogene Daten; ab jetzt gilt für uns die Checkliste, die der
Report ausgibt. Die Datenschutzerklärung braucht jetzt zusätzlich einen Satz
zum Passwort. Dazu die zwei Reste aus AP 7: Filter in der Befundliste und die
Risikoakzeptanz.

Im Konto `len.messerschmidt@gmail.com` ist `websecureaudit.de` per DNS
nachgewiesen, die drei vorhandenen Läufe hängen daran. Der TXT-Eintrag
`_websecureaudit.websecureaudit.de` bleibt bestehen – er ist der Nachweis.

### Was von dir gebraucht wird

Nichts davon blockiert AP 5, aber es sammelt sich an:

| Thema | Offen |
|---|---|
| Impressum | Umsatzsteuer-ID oder Hinweis auf § 19 UStG, Telefonnummer, gewerblich oder freiberuflich |
| Datenschutz | ~~AV-Vertrag mit mittwald~~ – abgeschlossen am 2026-08-21 |
| Sicherung | Schließt die tägliche Projektsicherung um 4:24 Uhr die neue Portal-Datenbank ein? |
| Preise | Was kostet das System-Audit mit Zugang? Steht auf der Seite noch als „nach Absprache" |
| PayPal | Client-ID, Secret und Webhook-ID aus developer.paypal.com – ohne sie bleibt der Kaufknopf weg |
| Umsatzsteuer | Die Nutzungsbedingungen weisen jetzt § 19 UStG aus. Stimmt das, oder muss die USt erscheinen? |
| Kontingent | ~~Wie viele Läufe pro Konto?~~ – am 2026-08-22 entschieden: eine kostenlose Prüfung je Domain und 24 Stunden, 5 weitere für 4,90 € |
| Startseite | ~~Kennzahlen aus dem alten Beispiel-Report~~ – am 2026-08-21 angeglichen. Der Report entsteht jetzt reproduzierbar über `beispielreport_erzeugen.py`: 117 Befunde, 4 Seiten, Note E (16/100), 94 % automatisierbar |

### Wo was liegt

| | |
|---|---|
| Verkaufsseite | App `a-pe8dwc`, `/home/p-apz27n/html/websecureaudit-y4irc`, `python app.py` |
| Portal | App `a-rwmq68`, `/home/p-apz27n/html/websecureaudit-jgns3`, gunicorn über `start.sh` |
| Ergebnisdateien | `/home/p-apz27n/files/daten/scans/<domain>/` |
| Datenbank | `mysql_dz7l7u`, Zugangsdaten in beiden `.env` |
| Deploy und Neustart | siehe [mittwald-deploy.md](mittwald-deploy.md), Abschnitte 2 und 7 |
| Cronjobs | jede Minute abarbeiten, stündlich planen, täglich 3:23 Uhr bereinigen |
| Portal-Tests | `tests/` – brauchen Python ≥ 3.10, weil die Modelle `str \| None` schreiben |

Beide Anwendungen starten **nicht** von selbst neu, wenn Dateien sich ändern –
das gilt für jede Änderung, auch für die `.env`.
