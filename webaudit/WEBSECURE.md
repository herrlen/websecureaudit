# WEBSECURE.md

**Entwicklerregeln für Web-Projekte – prüfbar, wiederholbar, kurz.**

Dieses Dokument ist kein Sicherheitshandbuch. Es ist die Liste der Regeln, die
im Alltag tatsächlich eingehalten werden können und die den größten Teil der
Schäden verhindern. Jede Regel hier ist entweder maschinell prüfbar
(`websecure check`) oder steht bewusst in der manuellen Checkliste.

```bash
websecure check .              # Statusbericht
websecure check . -v           # mit Begründung und Fix je Fund
websecure rules WS-201         # eine Regel nachschlagen
```

Der Regelkatalog in diesem Dokument und der Code des Prüfwerkzeugs stammen aus
derselben Quelle – ein Test schlägt fehl, sobald beide auseinanderlaufen.

---

## Die sechs Regeln, die am meisten verhindern

Wenn nur zehn Minuten Zeit sind, dann diese:

| # | Regel | Warum ausgerechnet die |
|---|---|---|
| 1 | **Keine Geheimnisse im Repository** (WS-101, WS-102, WS-103) | Ein Schlüssel im Code ist ein Schlüssel in jedem Klon, Backup und CI-Log. Der häufigste Totalschaden mit dem geringsten Aufwand zur Vermeidung. |
| 2 | **Jede Ausgabe escapen, jede Eingabe bereinigen** (WS-202, WS-203, WS-301, WS-302, WS-401) | XSS ist die Schwachstelle, die in Shops zu Kreditkarten-Skimming führt. Zwei Funktionsaufrufe verhindern sie. |
| 3 | **SQL nur mit Platzhaltern** (WS-201) | Ein `prepare()` steht zwischen einem Suchfeld und der kompletten Kundendatenbank. |
| 4 | **Kein Tracking vor der Einwilligung** (WS-501, WS-502) | Der teuerste Fehler ohne Angreifer: § 25 TDDDG ist abmahnfähig, und niemand merkt es, bis die Post kommt. |
| 5 | **Rechte prüfen, bevor gehandelt wird** (WS-204, WS-205) | Ohne Nonce und Capability-Prüfung genügt ein Abonnenten-Konto zur Rechteausweitung. |
| 6 | **MFA und getestetes Backup** (WS-M01, WS-M02) | Die beiden Maßnahmen, die auch dann noch helfen, wenn alles andere schiefgegangen ist. |

---

## Arbeitsrhythmus

Sicherheit scheitert nicht am Wissen, sondern daran, dass die Prüfung nicht
stattfindet. Deshalb drei feste Zeitpunkte statt guter Vorsätze.

### Bei jedem Commit (automatisch, ~2 Sekunden)

```bash
websecure check . --fail-on high
```

Als Pre-Commit-Hook einrichten: `websecure init .`. Der Hook prüft nur die
Dateien, die tatsächlich committet werden, und stoppt bei Schwere „hoch“.

- [ ] Keine Geheimnisse, keine Debug-Ausgaben, keine `TODO`-Reste im Diff
- [ ] Jede neue Ausgabe escaped, jede neue Eingabe bereinigt
- [ ] Neue Abhängigkeit? Version gepinnt und Lockfile aktualisiert

### Vor jedem Release (10 Minuten)

```bash
websecure check . --fail-on medium --format md --out sicherheitsstatus.md
webaudit scan https://staging.meinshop.de --scope scope.yml --gate
```

- [ ] `websecure` ohne Funde ab Schwere „mittel“
- [ ] Live-Audit auf Staging ohne Go-Live-Blocker
- [ ] Abhängigkeiten aktualisiert (`npm audit`, `composer audit`, Plugin-Updates)
- [ ] Auf Staging getestet: Startseite, Kategorie, Produkt, Warenkorb,
      Checkout bis Zahlungsauswahl, Kontaktformular, Login
- [ ] Backup vor dem Deployment vorhanden, Rollback-Weg schriftlich festgelegt
- [ ] Neue Drittanbieter? In Datenschutzerklärung, Verarbeitungsverzeichnis und
      Consent-Tool eingetragen

### Jedes Quartal (halber Tag)

- [ ] Baseline abbauen: `websecure check . --baseline .websecure-baseline.json`
      – jeder Eintrag wird behoben oder begründet verlängert
- [ ] Zugänge durchsehen: Wer hat noch Zugriff und braucht ihn wirklich? (WS-M05)
- [ ] Wiederherstellung aus dem Backup einmal wirklich durchführen (WS-M02)
- [ ] Vollständiges Live-Audit inkl. Recht, Datenschutz und KI
- [ ] Manuelle Checkliste WS-M01 bis WS-M08 durchgehen und abzeichnen

---

## Wie eine Regel gelesen wird

Jede Regel hat eine **ID** (stabil, in Commit-Nachrichten zitierfähig), eine
**Schwere**, eine **Begründung** (was im Schadensfall passiert) und einen
**Fix** (was stattdessen zu tun ist). Wo es hilft, steht ein Gegensatzpaar:
`✗` das Muster, das der Scanner findet, `✓` die Fassung, die durchgeht.

Die Schwere steuert, wann gestoppt wird:

| Schwere | Bedeutung | Konsequenz |
|---|---|---|
| **Kritisch** | Unmittelbarer Schaden möglich: Übernahme, Datenabfluss, Geheimnis offen | Commit stoppen, sofort beheben, Zugangsdaten rotieren |
| **Hoch** | Ausnutzbar oder rechtlich angreifbar | Vor dem Release beheben |
| **Mittel** | Erhöht die Angriffsfläche oder verletzt gute Praxis | Im nächsten Sprint |
| **Niedrig** | Hygiene, macht spätere Härtung möglich | Sammeln und gebündelt beheben |

---

## Regelkatalog

| ID | Regel | Schwere | Gilt für |
|---|---|---|---|
| **WS-101** | Zugangsdaten oder API-Schlüssel im Quellcode | Kritisch | `.blade.php, .cjs, .css, .env* …` |
| **WS-102** | Passwort oder Datenbank-Zugangsdaten fest im Code | Kritisch | `.blade.php, .cjs, .css, .env* …` |
| **WS-103** | Geheimnisdatei im Repository | Kritisch | `.dump, .env, .env.*, .key …` |
| **WS-201** | SQL-Abfrage ohne prepare() | Kritisch | `.inc, .module, .php, .theme` |
| **WS-202** | Ausgabe ohne Escaping | Hoch | `.inc, .module, .php, .theme` |
| **WS-203** | Superglobal ohne Bereinigung verwendet | Hoch | `.inc, .module, .php, .theme` |
| **WS-204** | Formular- oder AJAX-Verarbeitung ohne Nonce-Prüfung | Hoch | `.inc, .module, .php, .theme` |
| **WS-205** | Privilegierte Aktion ohne Rechteprüfung | Hoch | `.inc, .module, .php, .theme` |
| **WS-206** | Code-Ausführung aus Daten | Kritisch | `.cjs, .inc, .js, .jsx …` |
| **WS-207** | Systembefehl aus der Anwendung heraus | Hoch | `.inc, .module, .php, .theme` |
| **WS-208** | Datei-Einbindung oder -Zugriff mit Variable | Hoch | `.inc, .module, .php, .theme` |
| **WS-209** | TLS-Prüfung abgeschaltet | Hoch | `.cjs, .inc, .js, .jsx …` |
| **WS-210** | Debug-Modus im ausgelieferten Code aktiviert | Mittel | `.env*, .json, .php, .py …` |
| **WS-301** | Liquid-Variable in JavaScript ohne | json | Hoch | `.liquid` |
| **WS-302** | Nutzereingabe in Liquid ohne escape | Hoch | `.liquid` |
| **WS-303** | Admin-API oder Storefront-Token im Theme | Kritisch | `.cjs, .js, .json, .jsx …` |
| **WS-304** | Externes Skript ohne Integritätsprüfung | Mittel | `.blade.php, .htm, .html, .jsx …` |
| **WS-401** | HTML aus Variablen in das DOM geschrieben | Hoch | `.blade.php, .cjs, .htm, .html …` |
| **WS-402** | Zugangsdaten im Browser-Speicher | Hoch | `.cjs, .js, .jsx, .mjs …` |
| **WS-403** | Externer Link ohne rel=noopener | Niedrig | `.blade.php, .htm, .html, .jsx …` |
| **WS-404** | Unverschlüsselt eingebundene Ressource | Mittel | `.blade.php, .cjs, .css, .htm …` |
| **WS-405** | Inline-Event-Handler im Markup | Niedrig | `.blade.php, .htm, .html, .jsx …` |
| **WS-406** | Personenbezogene Daten in der Konsole | Mittel | `.cjs, .js, .jsx, .mjs …` |
| **WS-501** | Tracking-Skript ohne Consent-Steuerung | Hoch | `.blade.php, .cjs, .htm, .html …` |
| **WS-502** | Google Fonts extern eingebunden | Mittel | `.blade.php, .css, .htm, .html …` |
| **WS-503** | YouTube-Einbettung ohne Datenschutzmodus | Niedrig | `.blade.php, .cjs, .htm, .html …` |
| **WS-601** | Unpräzise Versionsangabe in den Abhängigkeiten | Mittel | `composer.json, package.json` |
| **WS-602** | Veraltete oder unmaintainte Frontend-Bibliothek | Mittel | `.blade.php, .cjs, .htm, .html …` |
| **WS-603** | Abhängigkeiten ohne Lockfile | Mittel | `package.json` |
| **WS-701** | Directory-Listing aktiviert | Mittel | `.conf, .htaccess, .nginx, httpd.conf …` |
| **WS-702** | CORS-Wildcard mit Credentials | Hoch | `.conf, .htaccess, .js, .json …` |
| **WS-703** | Sicherheits-Header nicht konfiguriert | Hoch | `.htaccess, .nginx, _headers, httpd.conf …` |
| **WS-704** | Entwicklungsartefakt im Auslieferungsstand | Niedrig | `.blade.php, .cjs, .htm, .html …` |

### Geheimnisse

#### WS-101 · Zugangsdaten oder API-Schlüssel im Quellcode

**Schwere:** Kritisch · **Live-Audit:** `ai.key_exposed`

**Warum:** Ein Schlüssel im Repository ist ein Schlüssel in jedem Klon, jedem Backup und jeder CI-Log-Zeile. Rotation ist danach Pflicht, nicht Option.

**Fix:** Schlüssel sofort beim Anbieter rotieren, aus der Historie entfernen (git filter-repo / BFG), künftig ausschließlich über Umgebungsvariablen oder einen Secret-Store laden.

```
✗  const key = "sk-proj-abc123…";
✓  const key = process.env.OPENAI_API_KEY;
```

#### WS-102 · Passwort oder Datenbank-Zugangsdaten fest im Code

**Schwere:** Kritisch · **Live-Audit:** `expo.env`

**Warum:** Statische Zugangsdaten im Code landen in Backups, Kopien und Repository-Historien und werden praktisch nie rotiert.

**Fix:** Über Umgebungsvariablen laden. In WordPress gehören DB-Daten ausschließlich in die wp-config.php außerhalb der Versionskontrolle.

```
✗  define('DB_PASSWORD', 'Sommer2026!');
✓  define('DB_PASSWORD', getenv('WP_DB_PASSWORD'));
```

#### WS-103 · Geheimnisdatei im Repository

**Schwere:** Kritisch · **Live-Audit:** `expo.env`

**Warum:** Diese Dateien enthalten regelmäßig produktive Zugangsdaten oder vollständige Kundendaten. Im Webroot sind sie zusätzlich abrufbar.

**Fix:** Datei aus dem Repository und dem Webroot entfernen, in .gitignore aufnehmen, enthaltene Zugangsdaten rotieren. Beispieldateien nur als *.example bzw. *.sample führen.

### PHP / WordPress

#### WS-201 · SQL-Abfrage ohne prepare()

**Schwere:** Kritisch · **Live-Audit:** `sec.injection`

**Warum:** SQL-Injection ist der direkte Weg zu Kundendaten, Passwort-Hashes und zur Übernahme des Systems.

**Fix:** Immer `$wpdb->prepare()` mit Platzhaltern verwenden; Tabellennamen aus einer Allowlist, niemals aus Nutzereingaben.

```
✗  $wpdb->get_results("SELECT * FROM t WHERE id = $_GET[id]");
✓  $wpdb->get_results($wpdb->prepare("SELECT * FROM t WHERE id = %d", $id));
```

#### WS-202 · Ausgabe ohne Escaping

**Schwere:** Hoch · **Live-Audit:** `sec.csp`

**Warum:** Ungefiltert ausgegebene Variablen sind der Standardweg für Cross-Site-Scripting – im Checkout gleichbedeutend mit Kreditkarten-Skimming.

**Fix:** Kontextgerecht escapen: `esc_html()` im Text, `esc_attr()` im Attribut, `esc_url()` in Links, `wp_kses_post()` für erlaubtes HTML.

```
✗  echo $produkt->name;
✓  echo esc_html( $produkt->name );
```

#### WS-203 · Superglobal ohne Bereinigung verwendet

**Schwere:** Hoch · **Live-Audit:** `sec.injection`

**Warum:** Rohe Eingaben führen zu XSS, SQL-Injection und Pfad-Traversal. WordPress fügt zusätzlich Slashes hinzu, die entfernt werden müssen.

**Fix:** `wp_unslash()` plus passende `sanitize_*()`-Funktion, danach typisieren (`absint`, `sanitize_text_field`, `sanitize_email`).

```
✗  $suche = $_GET['q'];
✓  $suche = sanitize_text_field( wp_unslash( $_GET['q'] ?? '' ) );
```

#### WS-204 · Formular- oder AJAX-Verarbeitung ohne Nonce-Prüfung

**Schwere:** Hoch · **Live-Audit:** `sec.form.csrf`

**Warum:** Ohne Nonce kann eine fremde Seite Aktionen im Namen eingeloggter Nutzer auslösen (CSRF) – bis hin zu Einstellungsänderungen.

**Fix:** Im Handler `check_ajax_referer()` bzw. `check_admin_referer()` aufrufen und im Formular `wp_nonce_field()` ausgeben.

```
✗  add_action('wp_ajax_save', 'my_save');  // ohne Nonce-Prüfung
✓  check_ajax_referer('my_save', '_wpnonce');
```

#### WS-205 · Privilegierte Aktion ohne Rechteprüfung

**Schwere:** Hoch · **Live-Audit:** `sec.authz`

**Warum:** Ohne Fähigkeitsprüfung darf jeder angemeldete Nutzer – auch ein Abonnent – die Aktion auslösen. Häufigster Weg zur Rechteausweitung.

**Fix:** Vor der Aktion `current_user_can()` mit der passenden Capability prüfen (z.B. `manage_options`, `edit_posts`).

```
✗  update_option('meine_einstellung', $wert);
✓  if ( current_user_can('manage_options') ) { update_option(…); }
```

#### WS-206 · Code-Ausführung aus Daten

**Schwere:** Kritisch · **Live-Audit:** `sec.injection`

**Warum:** Aus Daten erzeugter Code bedeutet vollständige Übernahme, sobald ein Angreifer die Daten beeinflusst. `unserialize()` auf Nutzereingaben ist PHP-Object-Injection.

**Fix:** `json_decode()`/`JSON.parse()` statt `unserialize`/`eval`; Funktionsreferenzen statt Strings an `setTimeout`.

```
✗  $daten = unserialize($_POST['payload']);
✓  $daten = json_decode( wp_unslash( $_POST['payload'] ), true );
```

#### WS-207 · Systembefehl aus der Anwendung heraus

**Schwere:** Hoch · **Live-Audit:** `sec.injection`

**Warum:** Command Injection macht aus einer Eingabe einen Shell-Befehl auf dem Server.

**Fix:** Vermeiden. Wenn unverzichtbar: feste Kommandoliste, Argumente über `escapeshellarg()`, niemals Nutzereingaben im Kommandostring.

```
✗  shell_exec('convert ' . $_FILES['bild']['tmp_name']);
✓  // Bildkonvertierung über eine PHP-Bibliothek statt Shell
```

#### WS-208 · Datei-Einbindung oder -Zugriff mit Variable

**Schwere:** Hoch · **Live-Audit:** `expo.lfi`

**Warum:** Pfad-Traversal und Local File Inclusion: `../../wp-config.php` genügt, um die Datenbank-Zugangsdaten auszulesen.

**Fix:** Allowlist erlaubter Dateien; niemals Nutzereingaben in Pfaden. Bei Uploads `wp_check_filetype_and_ext()` und Speicherung außerhalb des Webroots.

```
✗  include $_GET['seite'] . '.php';
✓  $erlaubt = ['home','kontakt']; if (in_array($s, $erlaubt, true)) include "views/$s.php";
```

#### WS-209 · TLS-Prüfung abgeschaltet

**Schwere:** Hoch · **Live-Audit:** `sec.tls.weak_protocol`

**Warum:** Ohne Zertifikatsprüfung ist die Verbindung gegen Man-in-the-Middle wehrlos – der Aufwand der Verschlüsselung ist dann verschenkt.

**Fix:** Zertifikatsprüfung aktiviert lassen. Bei internen Zertifikaten das CA-Zertifikat hinterlegen statt die Prüfung abzuschalten.

```
✗  wp_remote_get($url, ['sslverify' => false]);
✓  wp_remote_get($url);  // Prüfung aktiv
```

#### WS-210 · Debug-Modus im ausgelieferten Code aktiviert

**Schwere:** Mittel · **Live-Audit:** `backend.wp.debug_on`

**Warum:** Debug-Ausgaben verraten Pfade, Datenbankfehler und Konfigurationsdetails an jeden Besucher.

**Fix:** Im Produktivsystem abschalten; Logging in eine Datei außerhalb des Webroots umleiten.

```
✗  define('WP_DEBUG', true);
✓  define('WP_DEBUG', false);  // Logging via WP_DEBUG_LOG auf Staging
```

### Shopify / Liquid

#### WS-301 · Liquid-Variable in JavaScript ohne | json

**Schwere:** Hoch · **Live-Audit:** `sec.csp`

**Warum:** Liquid escaped nicht automatisch. Eine Variable direkt in einem <script>-Block erlaubt es, aus einem Produkttitel oder einer Kundeneingabe auszubrechen und eigenes JavaScript auszuführen.

**Fix:** Im Skriptkontext immer `{{ variable | json }}` verwenden – das liefert gültiges, escaptes JSON.

```
✗  <script>var t = '{{ product.title }}';</script>
✓  <script>var t = {{ product.title | json }};</script>
```

#### WS-302 · Nutzereingabe in Liquid ohne escape

**Schwere:** Hoch · **Live-Audit:** `sec.csp`

**Warum:** Kommentare, Kundennamen, Warenkorbnotizen und Suchbegriffe sind fremde Eingaben. Ohne `escape` wird daraus HTML im Shop.

**Fix:** `{{ wert | escape }}` im Markup, `{{ wert | json }}` im Skript.

```
✗  <p>{{ comment.content }}</p>
✓  <p>{{ comment.content | escape }}</p>
```

#### WS-303 · Admin-API oder Storefront-Token im Theme

**Schwere:** Kritisch · **Live-Audit:** `ai.key_exposed`

**Warum:** Die Admin-API gehört niemals in den Storefront. Ein dort sichtbarer Token erlaubt Zugriff auf Bestellungen und Kundendaten.

**Fix:** Adminzugriffe ausschließlich serverseitig über eine eigene App bzw. Proxy-Route; im Theme nur die Storefront-API mit eingeschränktem Scope.

```
✗  fetch('/admin/api/2026-01/orders.json', {headers:{'X-Shopify-Access-Token': t}})
✓  fetch('/apps/mein-proxy/orders')  // App-Proxy, Token bleibt serverseitig
```

#### WS-304 · Externes Skript ohne Integritätsprüfung

**Schwere:** Mittel · **Live-Audit:** `perf.third_party`

**Warum:** Ein kompromittiertes Fremdskript führt im Kontext deiner Seite aus – der klassische Magecart-Weg in den Checkout.

**Fix:** `integrity`- und `crossorigin`-Attribut setzen (SRI) oder das Skript selbst hosten und versionieren.

```
✗  <script src="https://cdn.fremd.example/w.js"></script>
✓  <script src="https://cdn.fremd.example/w.js" integrity="sha384-…" crossorigin="anonymous"></script>
```

### Frontend / JS

#### WS-401 · HTML aus Variablen in das DOM geschrieben

**Schwere:** Hoch · **Live-Audit:** `sec.csp`

**Warum:** Der direkte Weg zu DOM-basiertem XSS. Bei einem Shop heißt das im Zweifel: Skimmer im Checkout.

**Fix:** `textContent` statt `innerHTML`; wenn HTML nötig ist, serverseitig escapen oder mit DOMPurify sanitisieren.

```
✗  el.innerHTML = antwort.nachricht;
✓  el.textContent = antwort.nachricht;
```

#### WS-402 · Zugangsdaten im Browser-Speicher

**Schwere:** Hoch · **Live-Audit:** `sec.cookie.httponly`

**Warum:** Alles in localStorage ist per JavaScript lesbar. Ein einziges XSS genügt, um Sitzungen zu übernehmen.

**Fix:** Sitzungen über HttpOnly-Secure-Cookies führen; im Browser nur unkritische Anzeigezustände speichern.

```
✗  localStorage.setItem('authToken', t);
✓  // Token bleibt im HttpOnly-Cookie, gesetzt vom Server
```

#### WS-403 · Externer Link ohne rel=noopener

**Schwere:** Niedrig · **Live-Audit:** `sec.referrer`

**Warum:** Die Zielseite erhält über `window.opener` Zugriff und kann die Ursprungsseite umleiten (Tabnabbing).

**Fix:** `rel="noopener noreferrer"` ergänzen.

```
✗  <a href="https://partner.example" target="_blank">Partner</a>
✓  <a href="https://partner.example" target="_blank" rel="noopener noreferrer">Partner</a>
```

#### WS-404 · Unverschlüsselt eingebundene Ressource

**Schwere:** Mittel · **Live-Audit:** `sec.mixed_content`

**Warum:** Gemischte Inhalte werden blockiert oder als unsicher markiert und sind unterwegs manipulierbar.

**Fix:** Alle Ressourcen über https:// laden; in der CSP zusätzlich `upgrade-insecure-requests` setzen.

```
✗  <script src="http://cdn.example/lib.js"></script>
✓  <script src="https://cdn.example/lib.js"></script>
```

#### WS-405 · Inline-Event-Handler im Markup

**Schwere:** Niedrig · **Live-Audit:** `sec.csp.weak`

**Warum:** Inline-Handler zwingen jede Content-Security-Policy zu `unsafe-inline` – damit ist der wichtigste XSS-Schutz ausgehebelt.

**Fix:** Event-Listener in ausgelagertem JavaScript registrieren.

```
✗  <button onclick="kaufen()">Kaufen</button>
✓  <button data-action="kaufen">Kaufen</button>
```

#### WS-406 · Personenbezogene Daten in der Konsole

**Schwere:** Mittel · **Live-Audit:** `privacy.no_consent`

**Warum:** Konsolenausgaben landen in Fehler-Trackern, Support-Screenshots und Session-Recordings – und damit personenbezogene Daten an Stellen, die niemand im Verarbeitungsverzeichnis stehen hat.

**Fix:** Debug-Ausgaben vor dem Release entfernen; im Fehler-Tracking Felder maskieren.

```
✗  console.log('Kunde', kunde.email, token);
✓  // keine personenbezogenen Daten in der Konsole
```

### Datenschutz

#### WS-501 · Tracking-Skript ohne Consent-Steuerung

**Schwere:** Hoch · **Live-Audit:** `consent.pre_consent_tracking`

**Warum:** § 25 TDDDG verlangt die Einwilligung vor dem Zugriff auf das Endgerät. Ein fest eingebundenes Tag lädt immer – auch bei Ablehnung.

**Fix:** Tag über das Consent-Tool ausspielen: `type="text/plain"` plus Consent-Attribut oder Auslieferung erst nach Einwilligung (Consent Mode v2 mit Default `denied`).

```
✗  <script src="https://www.googletagmanager.com/gtag/js?id=G-X"></script>
✓  <script type="text/plain" data-cookieconsent="statistics" src="…"></script>
```

#### WS-502 · Google Fonts extern eingebunden

**Schwere:** Mittel · **Live-Audit:** `privacy.google_fonts`

**Warum:** Beim externen Laden wird die IP-Adresse jedes Besuchers an Google übertragen – in Deutschland Gegenstand zahlreicher Abmahnungen.

**Fix:** Schriften lokal hosten (WOFF2), `@font-face` selbst deklarieren, `font-display: swap` setzen.

```
✗  <link href="https://fonts.googleapis.com/css2?family=Inter" rel="stylesheet">
✓  @font-face { font-family: Inter; src: url(/fonts/inter.woff2); }
```

#### WS-503 · YouTube-Einbettung ohne Datenschutzmodus

**Schwere:** Niedrig · **Live-Audit:** `privacy.youtube`

**Warum:** youtube.com setzt Cookies vor jeder Interaktion.

**Fix:** `youtube-nocookie.com` verwenden oder Zwei-Klick-Lösung mit Vorschaubild.

```
✗  <iframe src="https://www.youtube.com/embed/xyz">
✓  <iframe src="https://www.youtube-nocookie.com/embed/xyz">
```

### Abhängigkeiten

#### WS-601 · Unpräzise Versionsangabe in den Abhängigkeiten

**Schwere:** Mittel · **Live-Audit:** `cur.lib.old`

**Warum:** Ohne feste Versionen kann ein kompromittiertes Update automatisch in den Build gelangen (Supply-Chain-Angriff).

**Fix:** Versionen pinnen bzw. auf Caret-Ranges begrenzen und ein Lockfile einchecken.

```
✗  "swiper": "*"
✓  "swiper": "11.2.4"
```

#### WS-602 · Veraltete oder unmaintainte Frontend-Bibliothek

**Schwere:** Mittel · **Live-Audit:** `cur.lib.vuln`

**Warum:** Nicht mehr gepflegte Bibliotheken erhalten keine Sicherheitsfixes. jQuery < 3.5 hat bekannte XSS-Lücken.

**Fix:** Auf aktuelle Versionen heben oder ersetzen: moment → Day.js/date-fns, slick → Splide/Swiper, jQuery möglichst entfernen.

```
✗  "jquery": "^1.12.4"
✓  "jquery": "^3.7.1"   // oder ganz ohne jQuery
```

#### WS-603 · Abhängigkeiten ohne Lockfile

**Schwere:** Mittel · **Live-Audit:** `cur.lib.old`

**Warum:** Ohne Lockfile installiert jeder Build andere Versionen – Fehler und Schadcode werden unreproduzierbar.

**Fix:** `package-lock.json` bzw. `composer.lock` einchecken und im Deployment `npm ci` statt `npm install` verwenden.

### Konfiguration

#### WS-701 · Directory-Listing aktiviert

**Schwere:** Mittel · **Live-Audit:** `expo.uploads_listing`

**Warum:** Offene Verzeichnisse legen Uploads, Backups und interne Dateien offen.

**Fix:** `autoindex off;` bzw. `Options -Indexes` setzen.

```
✗  autoindex on;
✓  autoindex off;
```

#### WS-702 · CORS-Wildcard mit Credentials

**Schwere:** Hoch · **Live-Audit:** `sec.cors.wildcard_creds`

**Warum:** In Kombination mit Credentials darf jede fremde Seite authentifizierte Antworten auslesen.

**Fix:** Explizite Origin-Allowlist statt Wildcard; Credentials nur für freigegebene Origins.

```
✗  header('Access-Control-Allow-Origin: *');
✓  $erlaubt = ['https://shop.example']; if (in_array($origin, $erlaubt, true)) …
```

#### WS-703 · Sicherheits-Header nicht konfiguriert

**Schwere:** Hoch · **Live-Audit:** `sec.hsts`

**Warum:** HSTS, CSP, nosniff und Clickjacking-Schutz sind die billigste Sicherheitsmaßnahme überhaupt – wenige Zeilen Konfiguration.

**Fix:** Header setzen: HSTS mit `max-age=31536000; includeSubDomains`, CSP (erst Report-Only), `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: SAMEORIGIN`.

```
✓  add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
```

#### WS-704 · Entwicklungsartefakt im Auslieferungsstand

**Schwere:** Niedrig · **Live-Audit:** `cur.todo_markers`

**Warum:** Debug-Aufrufe und Kommentare verraten Struktur, Pfade und Absichten – und phpinfo() gleich die halbe Serverkonfiguration.

**Fix:** Vor dem Release entfernen; Build-Prozess mit Minifizierung und Kommentar-Stripping einrichten.

```
✗  var_dump($bestellung);
✓  // Debug-Ausgabe entfernt
```

---

## Manuell zu bestätigen

Diese Punkte kann kein Scanner sehen. Sie stehen trotzdem hier, weil sie in der
Praxis mehr Schäden verhindern als jede Codezeile. Vor jedem Release
abzeichnen – mit Datum und Namen, nicht im Kopf.

| ID | Regel | Was konkret bestätigt wird |
|---|---|---|
| **WS-M01** | Zugänge mit MFA | Hosting, Domainverwaltung, Git, CI, Shop-Backend und Zahlungsanbieter sind mit phishingresistenter MFA (Passkey) geschützt; kein geteiltes Admin-Konto. |
| **WS-M02** | Getestetes Backup | Dateien und Datenbank werden automatisch gesichert, liegen getrennt vom Produktivsystem – und die Wiederherstellung wurde mindestens einmal tatsächlich durchgeführt. |
| **WS-M03** | Staging vor Produktion | Kein Update und kein Deployment geht ohne vorherigen Test auf einer produktionsähnlichen Umgebung live. |
| **WS-M04** | Update-Zyklus | Fester Termin pro Monat für Core-, Plugin-, Theme- und Paket-Updates; Sicherheitsupdates innerhalb von 72 Stunden. |
| **WS-M05** | Least Privilege | Jeder Zugang hat die kleinstmögliche Rolle. Ausgeschiedene Konten werden am Austrittstag entzogen, nicht „demnächst“. |
| **WS-M06** | Rollback-Plan | Für jedes Release ist vorher schriftlich festgelegt, wie es zurückgenommen wird und wer das entscheidet. |
| **WS-M07** | Auftragsverarbeitung | Für jeden eingebundenen Dienst existiert ein AV-Vertrag; die Liste ist mit der Datenschutzerklärung identisch. |
| **WS-M08** | Meldeprozess | Wer wird bei einem Vorfall wann informiert? Die 72-Stunden-Frist der DSGVO ist eingeplant, Kontaktwege sind dokumentiert. |

---

## Ausnahmen

Eine Regel zu brechen ist erlaubt – aber nur sichtbar und begründet.

```php
// websecure:ignore WS-202 Wert stammt aus wp_kses_post() zwei Zeilen darüber
echo $inhalt;
```

```js
el.innerHTML = html; // websecure:ignore WS-401 html kommt aus DOMPurify.sanitize
```

Regeln für Ausnahmen:

1. **Immer mit Regel-ID.** `// websecure:ignore` ohne ID unterdrückt alles in
   der Zeile – das ist fast nie gemeint.
2. **Immer mit Begründung** im selben Kommentar. „Weiß ich noch“ zählt nicht.
3. **Nie bei kritischen Regeln.** Ein Geheimnis im Code wird entfernt und
   rotiert, nicht unterdrückt.
4. Die Ausnahme steht in der Zeile selbst oder direkt darüber.

### Bestandscode: Baseline statt Selbstbetrug

Ein gewachsenes Projekt hat beim ersten Lauf dreistellige Fundzahlen. Die
Versuchung, das Werkzeug dann wegzulegen, ist genau der Grund für die Baseline:

```bash
websecure baseline . -o .websecure-baseline.json   # einmalig: Ist-Stand einfrieren
websecure check . --baseline .websecure-baseline.json --fail-on high
```

Ab sofort meldet das Werkzeug nur noch **neue** Funde – der Bestand wird
sichtbar, blockiert aber nicht. Die Baseline ist eine Schuldenliste, kein
Freibrief: sie gehört ins Repository und wird jedes Quartal kleiner. Kritische
Funde gehören nie in die Baseline.

---

## Spickzettel WordPress / WooCommerce

```php
// Eingabe: immer unslash + sanitize, dann typisieren
$suche = sanitize_text_field( wp_unslash( $_GET['q'] ?? '' ) );
$id    = absint( $_GET['id'] ?? 0 );
$mail  = sanitize_email( wp_unslash( $_POST['email'] ?? '' ) );

// Ausgabe: nach Kontext escapen
echo esc_html( $name );                       // Text
printf( '<a href="%s">%s</a>',
        esc_url( $link ), esc_html( $titel ) ); // Attribut + Text
echo wp_kses_post( $redaktioneller_inhalt );   // erlaubtes HTML
wp_send_json_success( $daten );                // JSON, nie manuell bauen

// Datenbank: nur mit Platzhaltern
$wpdb->get_results( $wpdb->prepare(
    "SELECT * FROM {$wpdb->prefix}bestellungen WHERE kunde = %d AND status = %s",
    $kunde_id, $status
) );

// Aktion: erst Nonce, dann Capability, dann handeln
add_action( 'wp_ajax_meine_aktion', function () {
    check_ajax_referer( 'meine_aktion', '_wpnonce' );
    if ( ! current_user_can( 'edit_shop_orders' ) ) {
        wp_send_json_error( 'keine Berechtigung', 403 );
    }
    // …
} );
```

In `wp-config.php` gehören außerdem:

```php
define( 'DISALLOW_FILE_EDIT', true );   // kein Theme-Editor im Backend
define( 'WP_DEBUG', false );            // im Produktivsystem
define( 'WP_AUTO_UPDATE_CORE', 'minor' );
```

Und: `wp-config.php` gehört **nicht** ins Repository (WS-103). Zugangsdaten
kommen aus Umgebungsvariablen.

---

## Spickzettel Shopify / Liquid

Liquid escaped **nicht** automatisch. Das ist der wichtigste Unterschied zu
vielen Template-Sprachen und die Ursache der meisten Theme-Lücken.

```liquid
{%- comment -%} Markup: fremde Eingaben escapen {%- endcomment -%}
<p>{{ comment.content | escape }}</p>
<p>{{ customer.first_name | escape }}</p>

{%- comment -%} JavaScript: immer | json, nie Anführungszeichen selbst setzen {%- endcomment -%}
<script>
  var produkt = {{ product | json }};
  var titel   = {{ product.title | json }};
</script>

{%- comment -%} URLs und Bilder über die vorgesehenen Filter {%- endcomment -%}
<img src="{{ product.featured_image | image_url: width: 800 }}"
     alt="{{ product.featured_image.alt | escape }}" width="800" height="600" loading="lazy">
```

Weiter gilt:

- Die **Admin-API gehört nie in den Storefront** (WS-303). Adminzugriffe laufen
  über eine App bzw. einen App-Proxy, der Token bleibt serverseitig.
- Theme-Anpassungen in Git versionieren – sonst ist jedes Theme-Update ein
  Blindflug und Rollback unmöglich (WS-M06).
- Fremdskripte mit `integrity` einbinden oder selbst hosten (WS-304); jedes
  App-Skript, das nach der Deinstallation zurückbleibt, ist Ballast und Risiko.
- Checkout-relevante Skripte sind besonders sensibel: dort setzen Skimmer an.

---

## Verbindung zum Live-Audit

`websecure` prüft den **Quellcode**, `webaudit` prüft die **laufende Seite**.
Viele Regeln haben auf beiden Seiten ein Gegenstück – der Code-Fund erscheint
früher, der Live-Fund beweist die Wirkung:

| Code-Regel | Live-Befund | Bedeutung |
|---|---|---|
| WS-101, WS-303 | `ai.key_exposed` | Schlüssel im ausgelieferten Client |
| WS-103, WS-102 | `expo.env` | Geheimnisdatei öffentlich erreichbar |
| WS-202, WS-301, WS-401 | `sec.csp` | Fehlende Ausgabefilterung, XSS-Fläche |
| WS-404 | `sec.mixed_content` | Unverschlüsselte Ressourcen |
| WS-501 | `consent.pre_consent_tracking` | Tracking vor der Einwilligung |
| WS-502 | `privacy.google_fonts` | IP-Übermittlung an Google |
| WS-602 | `cur.lib.vuln` | Bibliothek mit bekannter Schwachstelle |
| WS-703 | `sec.hsts`, `sec.csp` | Sicherheits-Header nicht gesetzt |
| WS-M01 | `auth.admin.no_mfa` | Fehlende Mehr-Faktor-Authentifizierung |

Faustregel: `websecure` im Editor und im Commit, `webaudit` vor dem Go-Live und
danach wöchentlich gegen die Produktion.

---

## Grenzen dieses Dokuments

Damit klar ist, worauf man sich **nicht** verlassen darf:

- Ein sauberer `websecure`-Lauf bedeutet: die hier geprüften Muster kommen im
  Code nicht vor. Er bedeutet **nicht**, dass die Anwendung sicher ist. Logik-
  fehler, Berechtigungsmodelle und Geschäftsprozesse prüft kein Textmuster.
- Der Scanner liest Quellcode, er führt ihn nicht aus. Was zur Laufzeit
  zusammengesetzt wird, sieht er nicht.
- Fremdcode (`node_modules`, `vendor`, WordPress-Core) wird bewusst
  übersprungen. Dafür sind `npm audit`, `composer audit` und der Update-Zyklus
  zuständig.
- Rechtliche Einordnungen sind technische Indikatoren, keine Rechtsberatung.
- Regeln veralten. Der Katalog gehört einmal im Quartal auf den Prüfstand –
  neue Angriffsmuster hinein, Regeln mit vielen Fehlalarmen heraus.

Eine Regel, die ständig Fehlalarme produziert, wird ignoriert – und macht damit
auch alle anderen Regeln wertlos. Im Zweifel lieber eine Regel entfernen als
das Vertrauen in das Werkzeug verlieren.
