# Changelog

## Rechtstexte – 2026-10-18: Datenschutzerklärung und Nutzungsbedingungen auf den Stand nach dem Sicherheitsrelease

- **Anlass:** Abschnitt 3 der Datenschutzerklärung sagte, die Domain werde „nur für die Dauer der Prüfung verarbeitet und nicht dauerhaft gespeichert“, Abschnitt 2 „wird nichts dauerhaft gespeichert“, Abschnitt 13 „Bericht zugeschickt und danach verworfen“. Tatsächlich legt jeder Formularlauf einen `Lauf` mit Domain, Ergebnis, Ergebnisdatei und Empfängeradresse ab (`speicher.ablegen`), gelöscht nach 24 Monaten (`speicher.bereinigen`).
- **Abschnitt 3 (Formular):** eigene Zeilen für die Anfrage (`Auftrag`: Domain, Adresse, Optionen, Prüfwert des Links) und für Prüflauf und Ergebnisdatei samt Zweck und Grundlage. Nie bestätigte Anfragen: 48 h (`auftraege.unbestaetigte_entfernen`). Für bestätigte Anfragen gibt es keine Löschfrist im Code – das steht jetzt ehrlich so da, mit Löschung auf Anfrage. Double-Opt-in (Link 24 h, einmal), keine Endungen und Freemail-Domains als Ziel, fünf Anfragen je Empfänger in 24 h plus Tagesobergrenze, drei pro Stunde je IP und je Empfänger, IP vom eigenen Proxy, Formular-Läufe nie mit hinterlegtem Zugang.
- **Abschnitt 4 (Portal):** zweiter Faktor (Passkey nur öffentlicher Schlüssel, TOTP-Geheimnis verschlüsselt, Code einmal gültig, Wiederherstellungscodes als Prüfwert), Fehlversuchszähler je Sitzung und Konto, 15 Minuten Sperre mit Mail. Domain-Nachweis: nach 30 Tagen erneut belegt, sonst entfällt er und die Wiederholung pausiert; Übernahme früherer Formularläufe an die Kontoadresse.
- **Abschnitt 5 (Zugänge):** nur für Läufe des Kontos, dem der Zugang gehört; nur an Schema, Host und Port der nachgewiesenen Seite, Shopify nur an `myshopify.com`.
- **Abschnitt 6, 8, 13, 14:** Fristen für Anfragen, Bestätigungslink und Nachweis; Matomo-Proxy mit fester Liste; Bericht bleibt nach Abschnitt 6; zweiter Faktor in der Datensicherheit.
- **Nutzungsbedingungen 3 und 6:** Double-Opt-in, keine Endungen und Freemail-Domains über das Formular, Nachweis wird regelmäßig erneut geprüft, fünf Anfragen je Empfänger.
- **Stand 18. Oktober 2026** (englisch „18 October 2026“). Die Konstante gilt auch für den AV-Vertrag; dessen Inhalt ist unverändert.
- Deutsch in `app.py`, Englisch in `rechtstexte.py`. Keine Migration. Tests: `tests/test_datenschutz_formular.py`.

## Sicherheit – 2026-10-17: Alle Befunde der Sicherheitsprüfung behoben (webaudit 1.20.2)

Anlass: Sicherheitsprüfung aller Projekte vom 17.10.2026, Abschnitt websecureaudit (1 kritisch, 3 hoch, 4 mittel, mehrere niedrig). Jeder Befund wurde vor der Behebung im Code nachvollzogen; zu jedem gibt es Regressionstests.

- **Kritisch – Kundenzugänge gingen an fremde Hosts** (`webaudit/http.py`, `auth.py`): Anwendungspasswort, Basic-Auth, Cookie, eigene Header und Shopify-Token hingen an der requests-Session und gingen an externe Links, Fremd-Assets, Formularziele und PageSpeed. Jetzt setzt der Client sie je Request und je Weiterleitungsschritt nur bei exakt passendem Origin (Schema, Host, Port); das Shopify-Token nur an `https://<shop>.myshopify.com/admin/`, der Shop muss auf `.myshopify.com` enden. Fremde Origins laufen über eine eigene Session ohne die Anmelde-Cookies; ein Formularrumpf geht nie an einen anderen Origin weiter. Tests: `webaudit/tests/test_zugang_origin.py`.
- **Hoch – Zugang galt für jeden Lauf der Domain** (`zugaenge.fuer_scan`): nur noch für Läufe des Kontos, dem die nachgewiesene Domainzeile mit dem Zugang gehört; Formular-Läufe (ohne Konto) nie.
- **Hoch – SSRF über Weiterleitung und DNS-Rebinding**: Weiterleitungen folgt der Client selbst (höchstens 5) und prüft jeden Schritt; der Name wird je Schritt einmal aufgelöst, jede Adresse geprüft (privat, Loopback, Link-Local/Metadaten, CGNAT, Multicast, reserviert, IPv4-mapped, NAT64, 6to4, Teredo) und die Verbindung an die geprüfte IP gepinnt (SNI und Host bleiben der Name). Nur http/https auf 80/443, kein Proxy/.netrc aus der Umgebung. TLS-Prüfung und Nachweisdatei laufen über dieselbe Prüfung. `requests >= 2.32.3`. Tests: `webaudit/tests/test_ssrf.py`.
- **Hoch – TOTP ohne Versuchsbegrenzung** (`portal/mfa.py`): Nach fünf Fehlversuchen in einer Sitzung endet sie; nach fünf am Konto (über alle Sitzungen) ist der zweite Faktor 15 Minuten gesperrt, der Inhaber bekommt eine Mail. Jeder TOTP-Code gilt einmal (Zeitscheibe am Faktor). Migration `a3b4c5d6e7f8`.
- **Mittel – Vorab-Registrierung fremder Adressen** (`portal/anmeldung.py`): Die Registrierung setzt kein Passwort mehr am unbestätigten Konto, entwertet ältere Bestätigungslinks, und der Link löst erst per POST mit dem Passwort der Registrierung ein (GET zeigt nur das Formular). Wer sich nicht selbst registriert hat, kommt über „Passwort vergessen“ zu einem eigenen Passwort.
- **Mittel – CSRF-Token nicht an die Sitzung gebunden**: Mit Sitzung geht der SHA-256 des Sitzungstokens in den HMAC ein. Ohne Sitzung bleibt es beim Zeitfenster (kein drittes Cookie, die Datenschutzerklärung nennt zwei). Portal und Verkaufsseite weisen POSTs mit `Sec-Fetch-Site: cross-site` oder fremdem `Origin` ab.
- **Mittel – Domain-Nachweis für immer, alte Läufe an den nächsten Nachweiser**: Ein Nachweis älter als `NACHWEIS_GUELTIG_TAGE` (30) wird vor geplanten Läufen und vor dem Einsatz eines Zugangs neu belegt; scheitert das, verliert die Domain den Nachweis und die Wiederholung pausiert. `domains.pruefen` übernimmt nur noch Läufe ohne Konto, deren Empfänger die Adresse des nachweisenden Kontos ist (Entscheidung: konservativ; Berichte eines früheren Besitzers oder an andere Adressen wandern nicht mehr). Neues Modul `nachweis.py`.
- **Mittel – Formular erlaubte Fremdscans**: Double-Opt-in – geprüft wird erst nach Klick auf den Link in der Mail an den Empfänger (Migration `b4c5d6e7f8a9`, nie bestätigte Anfragen löscht `auftraege.py bereinigen` nach 48 h). Reine Endungen (`de`, `co.uk`, `github.io` …) und Freemail-Domains (`gmail.com`, `gmx.de` …) sind keine Ziele (`formularschutz.py`, eigene kleine Liste statt PSL-Abhängigkeit). Grenzen in der Datenbank: `FORMULAR_JE_EMPFAENGER` (5), `FORMULAR_PRO_TAG` (200) je 24 h. Client-IP aus dem Wert, den der eigene Proxy in `X-Forwarded-For` anhängt (`PROXY_STUFEN`, 1). Datenschutzerklärung Abschnitt 3 (de/en) ergänzt.
- **Niedrig**: Werte in Portaltexten mit Auszeichnung werden maskiert (`portaltexte.t_html`); Faktor entfernen und neue Wiederherstellungscodes verlangen das Passwort; Matomo-Proxy reicht nur eine Positivliste weiter (ohne `cid`, Ortsangaben, `ua`, `cdt` …), mit Größen- und Ratengrenze; `/gesundheit` ohne Fehlerklassen und Variablennamen; www-Weiterleitung aus `SITE_URL` statt aus dem Host-Header; Kontingentprüfung serialisiert (Sperre auf Konto- bzw. Guthabenzeile); `Cross-Origin-Resource-Policy` für Seite und Portal, `X-Frame-Options: DENY` auf der Seite.
- **Deploy:** neue Dateien `formularschutz.py` und `nachweis.py` in beide rsync-Listen, `portal/vorlagen/bestaetigen.html`, zwei Migrationen, Prüfwerkzeug 1.20.2 neu installieren – Schritte in `mittwald-deploy.md`, Abschnitt „Sicherheitsrelease 2026-10-17“.

## Portal – 2026-10-17: Ein Lauf gehört dem Konto, das ihn gestartet hat

- **Anlass:** Haben zwei Konten dieselbe Domain nachgewiesen, hing jeder Lauf am Konto mit dem ältesten Nachweis (`speicher._in_index`, `order_by(nachweis_bestaetigt_am).first()`). Startete Konto B eine Prüfung im Portal, landete der Bericht bei A; B sah ihn nicht. Dazu fasste `einreihen` wartende Aufträge je Domain zusammen – lief schon ein Auftrag von A, bekam B dessen ID zurück und nie einen eigenen Bericht.
- **Zuordnung (`speicher._besitzer`):** Portal-Start und wiederkehrende Prüfung tragen `konto_id` über `Auftrag` → `auftraege.abarbeiten` → `app._run_audit` → `speicher.ablegen`. Der Lauf gehört genau diesem Konto, sofern es die Domain nachgewiesen hat; sonst keinem. Formular der Startseite (ohne Konto): das Konto, dessen Adresse der Empfänger ist, wenn es die Domain nachgewiesen hat – sonst keinem. Läufe ohne Konto ordnet wie bisher der nächste bestätigte Nachweis zu (`portal/domains.py`).
- **Zusammenlegen nur je Auftraggeber:** Ein wartender Auftrag schluckt nur Aufträge desselben Kontos (bzw. ohne Konto nur solche ohne Konto).
- **Guthaben unverändert** (hängt an der Domain). Das Tageskontingent je Konto zählt jetzt die eigenen Läufe; vorher wurden Läufe von B bei A gezählt.
- Keine Migration nötig. 8 neue Tests in `tests/test_lauf_zuordnung.py`.

## Portal und Rechtstexte – 2026-10-17: Secure für alle Cookies, Datenschutzerklärung nachgezogen

- **Anlass:** Der Verdacht, `wsa_sprache` gehe hinter dem TLS-Proxy von mittwald ohne Secure raus, weil das Portal `request.is_secure` fragt und kein `ProxyFix` hat. Live geprüft: Das Sprachcookie trägt Secure – gunicorn sieht die Anfrage dort derzeit als https. Ohne Secure ging aber die **Löschanweisung** für `wsa_sitzung` beim Abmelden und Kontolöschen raus (`wsa_sitzung=; Max-Age=0; Path=/`, auch ohne HttpOnly und SameSite). Und dass das Sprachcookie stimmt, hing an einer Eigenschaft des Hosters, nicht am Code.
- **Secure aus `PORTAL_URL`:** Steht dort `https://` (Standard), tragen alle Cookies des Portals Secure, HttpOnly und SameSite=Lax – Sitzung, Sprache, Löschanweisungen; `SESSION_COOKIE_SECURE` folgt demselben Wert. Lokal ohne TLS schaltet `PORTAL_URL=http://localhost:…` Secure ab. Das Löschen läuft über eine Stelle (`_sitzung_loeschen`).
- **Optional `PORTAL_PROXY_STUFEN=1`:** werkzeugs `ProxyFix` (`x_proto`, `x_host`) für genau einen Proxy davor; Standard aus. Für die Cookies nicht nötig, beschrieben in `mittwald-deploy.md`, Abschnitt 7.
- **Datenschutzerklärung (Stand 17. Oktober 2026, englisch „17 October 2026“):** Abschnitt 8a nennt jetzt beide Cookies des Portals, `wsa_sitzung` und `wsa_sprache`, mit ihren tatsächlichen Merkmalen; vorher hieß es „genau ein Cookie“, obwohl `wsa_sprache` seit dem 2026-08-24 gesetzt wird. Abschnitt 4 nennt die Sprache am Konto und den Link zum Festlegen eines Passworts, der von selbst an Konten ohne Passwort geht, samt „Passwort zurücksetzen“ und der Grenze von drei Mails pro Stunde. Abschnitt 14 nennt das geschwärzte Zugriffsprotokoll und die Passwortpflicht. Die englische Übersetzung zieht mit und trägt das Datum jetzt auf Englisch (auch Nutzungsbedingungen und AV-Vertrag). Verarbeitungsverzeichnis V2 und TOM fortgeschrieben, offener Punkt zur Aufbewahrung der Container-Logs.
- Keine Migration nötig. 18 neue Tests in `tests/test_cookies_secure.py` und `tests/test_datenschutz_cookies.py`; die Proxy-Tests stellen die Lage hinter mittwald nach (Anfrage als http, `X-Forwarded-Proto: https`).

## Portal – 2026-10-17: Fehlgeschlagene Anmeldung sichtbar, Link für Konten ohne Passwort

- **Anlass:** In der Schwester-App hat ein Konto ohne Passwort die Anmeldung mit Passwort versucht; die Fehlermeldung sah aus wie Fließtext, es wirkte, als lade die Seite nur neu. Die Regel gilt jetzt für alle Apps.
- **Eine Meldung für alle Fehlschläge:** Falsches Passwort, unbekannte Adresse und Konto ohne Passwort (Bestandskonten mit `passwort_hash = NULL`) antworten gleich: „E-Mail-Adresse oder Passwort stimmt nicht. Falls dein Konto noch kein Passwort hat, haben wir dir gerade einen Link geschickt, mit dem du eins festlegst." Die Meldung hat jetzt einen Schlüssel (`m.anmeldung_falsch`) – auf englischen Seiten stand sie bisher deutsch.
- **Link von selbst:** Gehört die Adresse zu einem Konto ohne Passwort, geht der Link zum Festlegen an sie – derselbe `/passwort-neu/<token>`-Link wie bei „Passwort vergessen", dieselbe Grenze von drei Mails pro Stunde, eigene Mail auf Deutsch und Englisch („Passwort für websecureaudit festlegen"). Unbekannte Adresse, Konto mit Passwort oder gesperrtes Konto: keine Mail. Link anlegen und Versand laufen in einem Hintergrund-Thread, die Anfrage tut für jede Adresse dieselbe Arbeit – an der Antwortzeit ist nichts abzulesen.
- **Sichtbar:** Die Meldung steht im roten Fehlerkasten mit `role="alert"` und bekommt den Fokus. Direkt darunter: „Passwort vergessen oder noch keins festgelegt?" mit dem Knopf **„Link zum Neusetzen senden"** (POST an `/passwort-vergessen`, Adresse übernommen). Ab dem zweiten Fehlversuch zeigt der Kasten „2. Fehlversuch", „3. Fehlversuch" …, damit jede Falscheingabe sichtbar etwas ändert; gezählt wird im Formular, nicht am Konto.
- **Nie per GET:** Alle Passwortformulare senden per POST (Test über alle Vorlagen). Kommt ein Passwortfeld (`passwort`, `alt`, `neu` …) trotzdem per GET an, wertet das Portal es nicht aus und lädt die Seite ohne Parameter neu; das Zugriffsprotokoll schwärzt solche Parameter.
- Keine Migration nötig. 20 neue Tests in `tests/test_anmeldung_fehlversuch.py`.

## Portal – 2026-10-16: Jedes Konto hat E-Mail und Passwort

- **Bestand:** Registrierung verlangt E-Mail und Passwort, der Bestätigungslink übernimmt das Passwort der Registrierung, „Passwort vergessen" setzt ein neues. Ein Konto hat genau einen Nutzer – Einladungen oder weitere Nutzer je Konto gibt es nicht. Ohne Passwort blieben nur Bestandskonten aus der Zeit der Einmal-Links (mit noch offener Sitzung) und ein Bestätigungslink ohne hinterlegtes Passwort.
- **Passwortpflicht serverseitig:** Wer ohne Passwort angemeldet ist, landet bei jeder Seite und jedem Formular auf `/konto/passwort-festlegen` (Neues Passwort + Wiederholung, dieselben Regeln wie bei der Registrierung). Erreichbar bleiben nur Abmelden, Sprachwahl und die Links zum Neusetzen. Danach enden alle anderen Sitzungen des Kontos.
- **Kontoeinstellungen:** „Passwort ändern" (bisheriges + neues) beendet jetzt alle anderen Sitzungen und entwertet offene Links; die eigene Sitzung bleibt. Neu ist der Knopf **„Passwort zurücksetzen / Reset password"**: Er schickt den Link zum Neusetzen an die Adresse des Kontos – dieselbe Mail und Grenze wie „Passwort vergessen" (drei Mails pro Stunde), CSRF-geschützt wie alle Formulare. Das Neusetzen über den Link beendet alle Sitzungen.
- **Tokens nicht im Protokoll:** gunicorn schrieb die Pfade `/bestaetigen/<token>` und `/passwort-neu/<token>` samt Referer ins Zugriffsprotokoll. `portal/zugriffsprotokoll.py` schwärzt sie, `start.sh` bindet den Logger ein. In der Datenbank steht wie bisher nur der SHA-256.
- Keine Migration nötig. Texte auf Deutsch und Englisch. 19 neue Tests in `tests/test_passwortpflicht.py`.

## Website und Portal – 2026-10-16: Sprachumschalter „DE | EN"

- **Kopfleiste:** Verkaufsseite und Portal tragen einen sichtbaren Umschalter „DE | EN" statt des einzelnen, ungestalteten Verweises „English"/„Deutsch". Die aktive Sprache ist markiert (`aria-current`) und kein Verweis; die andere führt auf dieselbe Seite (`/x` ↔ `/en/x`). Bedienbar per Tastatur mit sichtbarem Fokus, für Vorleser mit vollem Sprachnamen. Gemeinsame Bausteine: `sprachen.umschalter()` und `sprachen.UMSCHALTER_CSS`.
- **Portal, angemeldet:** Der Umschalter schreibt per POST ans Konto (`/konto/sprache`, mit Rücksprung auf die aktuelle Seite) und setzt das Cookie. Vorher führte er auf `?sprache=en` – das Konto (Standard „de") schlug die Adresse, der Klick blieb wirkungslos. Abgemeldet bleibt es bei `?sprache=` plus Cookie; die übrigen Parameter der Adresse bleiben jetzt erhalten.
- **Verweise folgen der Sprache:** Von der englischen Verkaufsseite führen „Sign in", „Create account" und der Portal-Verweis ins englische Portal (`?sprache=en`); vom englischen Portal führen Logo, „To the website" und Fußzeile auf `/en`.
- **Restliches Deutsch auf englischen Seiten übersetzt:** Fußzeile der Unterseiten („Back to the home page", „Legal status as of"), die Meldungen rund um den Kauf weiterer Prüfungen (`/kaufen`, `/bezahlt`) und die Meldung bei zu großer Anfrage. PayPal kehrt nach englischem Kauf auf `/en/bezahlt` zurück.
- **Unverändert deutsch:** der Report selbst und der Beispiel-Report (Befundtexte im Prüfwerkzeug), Meldungen ohne Schlüssel aus dem Prüfwerkzeug. Die englischen Rechtstexte bleiben Gefälligkeitsübersetzungen mit Hinweis, dass die deutsche Fassung verbindlich ist.

## webaudit 1.20.1 – 2026-10-10

- **Lighthouse 13:** Der LCP-Befund liest das Element aus den neuen Insights (`lcp-breakdown-insight`, `lcp-discovery-insight`).
  - Die Ursache folgt aus den Zeitanteilen: render-blockierende Dateien (mit Namen), Bildgröße mit geschätzter Einsparung oder Serverzeit.
  - Schon umgesetzte Maßnahmen wie fetchpriority oder „nicht lazy“ werden nicht noch einmal empfohlen.
  - Bei proximaham ist das größte Element ein Textabsatz, kein Bild.
- **Einzelmaßnahmen:** kommen auch aus Insights und werden mit Dezimalkomma ausgegeben.
- **Admin-Alarm und Gesundheitsprüfung:** nennen Googles Meldung statt rohem JSON.
- **Golden-Tests:** nutzen echte PSI-Antworten vom 10.10.2026 (proximaham 74 / LCP 5,9 s, charcoal24 61 / LCP 9,5 s).

## webaudit 1.20.0 – 2026-10-09

Anlass waren zwei Kundentests am 09.10.2026: proximaham.com (WordPress, B2B-Großhandel) und charcoal24.com (WooCommerce). Die Erkennung war gut. Gewichtung, Zusammenführung, Scope-Logik und Kosten waren falsch. Beide Seiten bekamen die Note D und Kostenrahmen von 20.000 bis 104.000 €, obwohl sie realistisch in ein bis drei Arbeitstagen in Ordnung zu bringen sind.

Beide Domains sind seitdem mitgeschnitten und laufen als Golden-Tests offline durch den ganzen Produktivweg bis zum PDF (`webaudit/tests/golden.py`, `fixtures/golden/`).

### Vorher/Nachher

Gleicher Mitschnitt, Szenario „PSI-Schlüssel abgelaufen“ wie in den Kundenberichten.

| | proximaham vorher | proximaham nachher | charcoal24 vorher | charcoal24 nachher |
|---|---|---|---|---|
| Note | 55 (D) | 70 (C) | 51 (D) | 66 (C) |
| Freigabe | blockiert | Prüfung nötig | blockiert | blockiert (GTM ohne Einwilligung – berechtigt) |
| Blocker | 2 | 0 | 2 | 1 |
| Kritisch | 0 | 0 | 0 | 0 |
| Hoch | 19 | 6 | 20 | 6 |
| Mittel | 15 | 10 | 21 | 11 |
| Niedrig | 14 | 12 | 11 | 10 |
| Klärung nötig | 5 | 2 | 6 | 2 |
| Bedingt | – | 0 | – | 1 |
| Checkliste (ohne Schweregrad) | – | 12 | – | 12 |
| Kosten | 20.070–93.911 € | **1.440–3.119 €** (13–28 h) | 22.329–103.734 € | **1.927–4.142 €** (18–37 h) |
| Dokumentationspaket (optional) | – | 850–2.550 € | – | 850–2.550 € |
| Abhängig von Klärungen (informativ) | – | – | – | 85–170 € |

Vor 1.20 enthielt der eine Kostenrahmen auch Nachweise, Klärungen und doppelt gezählte Befunde. Nach 1.20 ist „Kosten“ die technische Umsetzung inklusive 12–15 % PM/QA und 15 % Risikozuschlag. Die Zahlen stehen in `webaudit/tests/fixtures/golden/vorher.json` und `nachher.json`.

### A – Pipeline

- **PSI-Fehler:**
  - Fehler werden eingeordnet: Konfiguration, Zielseite oder Zeitüberschreitung.
  - Bei Fehlern auf unserer Seite liest der Kunde nur „Ladezeitmessung wird nachgereicht“. Ein Admin-Alarm geht an `ADMIN_MAIL` bzw. `ADMIN_WEBHOOK`, gedrosselt.
  - `PSI_BEI_KONFIGFEHLER=zurueckhalten` hält den Bericht stattdessen an.
  - Der Schlüssel wird beim Start und vor jedem Auftragsstapel geprüft.
  - Der PSI-Schlüssel stand bisher in jeder Ergebnisdatei. Das ist behoben.
- **Neuer Befund `perf.lcp`:** benennt das LCP-Element mobil und empfiehlt nur, was fehlt.
- **Versionen:**
  - Je Komponente gibt es genau eine Version, aus der besten Quelle (Generator, eigene Assets, Bundle-Suffix, readme.txt).
  - `2.7.0-wc.11.1.1` ist WooCommerce 11.1.1. Die WordPress-Standardversion an Plugin-Assets wird verworfen.
  - WooCommerce steht nicht zusätzlich in der Plugin-Liste.
- **Listen:** Prüfungen kürzen nie. Der Bericht zeigt Sicherheits- und Update-Listen vollständig, sonst fünf Zeilen plus „und X weitere“ und den Anhang.
- **Mail:**
  - Absendername, Message-ID und Date auf der eigenen Domain, Envelope-From `MAIL_FROM`.
  - `List-Unsubscribe` bei wiederkehrenden Prüfungen.
  - Neuer Testbefehl `python auftraege.py testmail <adresse>`.
  - DNS-Checkliste in `mittwald-deploy.md`.
- **HTTP-Client:** bietet Brotli nur an, wenn es entpackt werden kann. Vorher sah der Scan hinter LiteSpeed Binärdaten statt HTML.

### B – Bündeln nach Ursache

- `vendors.py`: Herstellerdatenbank mit Kategorie, Sitz, Einwilligungspflicht und DPF-Status.
- `ursachen.py`: `root_cause` und `related_ids`, ein Hauptbefund je Ursache mit stabiler ID, Aufwand einmal je Bündel.
- Sind Google Fonts der einzige einwilligungsrelevante Dienst, lautet die Maßnahme „Schriften lokal hosten“, ohne Blocker und ohne CMP.
- GTM/GA ohne Einwilligung bleibt Blocker, mit der Maßnahme CMP plus Consent Mode v2.
- DMARC und jQuery Migrate erscheinen je einmal. „p=none ohne rua“ heißt „weder Schutz noch Berichte“.

### C – Scope

- `scope_resolver.py`: Je Rechtsgebiet (BFSG, DSA, NIS2, AI Act, DPIA) gilt yes/no aus Angaben, likely_yes/likely_no aus dem Crawl mit Begründung, sonst unknown.
- Abhängige Befunde entfallen, werden „bedingt“ (nicht in Note und Kosten) oder bleiben. Es gibt genau eine Klärung je Gebiet.
- Nachweise sind nie zugleich „Mangel“ und „nicht erforderlich“.
- Neues Scope-Feld `rolle`. DSA wird nur bei Plattformsoftware oder sichtbaren Plattformfunktionen angenommen.
- Die Zielgruppe zählt Seiten statt Wörter, ohne Navigation. „Großhandel“ heißt B2B.
- Neue Befundklassen `befund`, `klaerung`, `bedingt` und `manual_check`. Die Checkliste steht in einem eigenen Abschnitt.

### D – Fehlalarme

- Pflichtseiten werden aktiv gesucht und unter „Analysierte Seiten“ geführt. „Warenhandelsges. mbH“ wird jetzt als Firma erkannt.
- Kontaktdaten liest ein gemeinsames Modul für Impressum und NAP. Ein Kontaktformular erfüllt den zweiten Kontaktweg.
- Den Datenschutzbeauftragten verlangt die Prüfung nur, wenn einer benannt ist.
- Drittanbieter zählen nur, wenn sie wirklich laden (kein gmpg.org).
- CSRF-Allowlist für öffentliche Formulare (Warenkorb, Suche, Newsletter, Kontakt).
- Feste Breiten werden per CSS-Parser geprüft: keine Media-Query-Bedingungen mehr, keine Container-Breiten.
- Teilen-Knöpfe gelten nicht als tote Links.
- readme.html „verrät die Version“ nur mit Beleg.
- FAQPage nur bei echten FAQ.
- DPIA wird nie aus Fließtext ausgelöst.
- Die Open-Graph-Maßnahme nennt nur fehlende Tags.

### E – Einstufung

- install.php ist NIEDRIG, wenn sie „bereits installiert“ meldet.
- HSTS ohne Pflicht zu `preload`.
- Shop-Texte erscheinen nur bei Shops.
- Bei DPF-zertifizierten Anbietern lautet die Maßnahme „DPF prüfen und nennen“ statt SCC/TIA.
- WordPress-Zweig: Sicherheitsupdate im eigenen Zweig und Zweigwechsel stehen getrennt (WordPress.org stable-check). Major sind die ersten zwei Stellen.
- Neuer Befund `cur.wp.default_content` für Beispielinhalte; solche Seiten fallen aus SEO und GEO.

### F – Darstellung

- Entities im Seitennamen werden aufgelöst.
- `plural()` für alle Zähltitel, mit Wächter-Test.
- Plattformnamen erscheinen in korrekter Schreibweise.
- Zwei Teilnoten „KI-Governance“ und „KI-Sichtbarkeit (GEO)“ aus einer Quelle.
- Anmelde-URLs erscheinen dedupliziert.
- „Offene Fragen“ in der Freigabe sind die Klärungen.

### G – Kosten

- `aufwand.py`: Matrix je Befund und Plattform, teils je betroffener Seite.
- Security-Header als ein Paket mit 1–2 h.
- Ein Stundensatz, Standard 85 €/h (`WEBAUDIT_STUNDENSATZ`). Rollen-Sätze sind optional. Alte Archive behalten ihre Sätze.
- Drei Kostenblöcke, die Formel steht im Bericht, dazu eine Plausibilitätswarnung im Log.

### H – Neue Prüfungen

- Crawler-Zugang für Such- und KI-Crawler aus robots.txt mit Gruppen, meta robots und X-Robots-Tag. GEO-Empfehlungen entfallen, wenn alle KI-Suchcrawler gesperrt sind.
- Soft-404 nennt die Ursache.
- Neuer Befund für doppelte Meta-Descriptions.

### I – Modi und Umfang

- Neue Berichtsmodi „Profi“ und „Einsteiger“: Im Einsteiger-Modus bekommt jeder Befund „Was heißt das?“, „Warum ist das wichtig?“, „So gehst du vor“ und einen Prompt für ChatGPT/Claude, dazu ein Glossar.
- Module und Scope-Fragen sind im Formular der Startseite und des Portals wählbar.
- Die Auswahl reist über `Auftrag.optionen` (Migration `f2a3b4c5d6e7`) bis zum Cronjob.

### J – Vermarktung

- CTA nach dem Kostenrahmen und am Berichtsende, Fußzeile mit Marke.
- Texte, Pakete und Links kommen aus `WEBAUDIT_VERMARKTUNG` (JSON) bzw. einzelnen Umgebungsvariablen. Ohne Konfiguration erscheinen keine Preise.

### Nicht umgesetzt

- Lighthouse „Agentisches Browsing“ (optional): Ohne gültigen PSI-Schlüssel ließ sich nicht prüfen, ob die API es liefert.
- Englische Plurale in den Befundtexten (`befundtexte.py`) bleiben wie bisher.
- Nachreichen der Ladezeitmessung nach einem Konfigurationsfehler: Der Admin-Alarm nennt den Auftrag, das erneute Einreihen geht von Hand.
