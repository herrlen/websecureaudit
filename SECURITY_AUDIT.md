# Krypto- & Sicherheits-Audit – websecureaudit.de

Stand: 06.11.2026 · Basis `origin/main` `4d9ccc5` · Branch `security/krypto-audit` · Modus: `fix` (von Len freigegeben)
Grundlage: OWASP ASVS 4/5, OWASP Cryptographic/Password Storage Cheat Sheets, BSI TR-02102, DSGVO Art. 32.

## Kurzfazit

Das Projekt war schon vor dem Audit sorgfältig gebaut: Sitzungs-, Link- und Codes nur als SHA-256-Hash, alle Tokens
aus `secrets`, CSRF per HMAC mit `compare_digest` und Sitzungsbindung, MFA mit Sperre und Replay-Schutz, PayPal-Webhooks
über die Verify-API und idempotente Gutschrift, Tokens aus dem Zugriffsprotokoll geschwärzt, HSTS und strenge CSP in
beiden Apps, keine Secrets im Repo.

Die Lücken lagen an drei Stellen:

1. **SMTP:** `starttls()` ohne SSL-Kontext prüft in Python **kein Zertifikat** – das Postfachpasswort war gegen einen
   Angreifer im Netz nicht geschützt (Hoch).
2. **Abhängigkeiten auf dem Hosting:** `cryptography` 44.0.0 (laut `mittwald-deploy.md`) und `pyopenssl` 25.1 haben
   bekannte Lücken (Hoch).
3. **Abweichungen vom Projektstandard:** Feldverschlüsselung mit Fernet (AES-128-CBC+HMAC) ohne Kontextbindung und
   ohne `v1:<keyId>:`-Format; Passwörter mit PBKDF2 statt Argon2id; Wiederherstellungscodes nur 48 Bit (Mittel/Niedrig).

Kein Finding ist „Kritisch“. Alle im Code lösbaren Findings sind auf diesem Branch behoben (siehe „Umsetzung“).

| Phase               | Ampel vorher → nachher | Kurz                                                                                         |
| ------------------- | ---------------------- | -------------------------------------------------------------------------------------------- |
| 1 Transport         | 🔴 → 🟢                | HSTS, Secure/HttpOnly/Lax-Cookies; SMTP jetzt mit Zertifikatsprüfung, DB-TLS zuschaltbar     |
| 2 Data at Rest      | 🟡 → 🟢                | K3 jetzt AES-256-GCM `v1:<keyId>:…` mit AAD; K2 (E-Mail, Berichte) bewusst Klartext (F-09)   |
| 3 Passwörter        | 🟡 → 🟢                | Argon2id mit Rehash-on-Login; Sperre nach 5 Fehlversuchen; Reset-Link 256 Bit, gehasht, 60 Min |
| 4 Tokens/Sessions   | 🟢 → 🟢                | CSPRNG, SHA-256, `compare_digest`, neue Sitzung je Login; Codes jetzt 128 Bit                |
| 5 Schlüssel/Secrets | 🟡 → 🟢                | gitleaks sauber (1 Fehlalarm); HKDF je Zweck, keyId, Rotation + Migrationsskript; Doku offen |
| 6 Verbotene Muster  | 🟢                     | keine Fundstelle im Dienstcode; `CERT_NONE` nur im Scanner für fremde Zertifikate (gewollt)  |
| 7 Bausteine         | 🟡 → 🟢                | zentrales Modul `geheimnis.py` mit der Standard-API                                          |
| 8 Basis-Checks      | 🔴 → 🟡                | Header vollständig; CVE-freie Mindestversionen gesetzt, Installation auf dem Server offen    |
| 9 DSGVO             | 🟢                     | TOM-Baustein unten                                                                           |

## Phase 0 – Inventar

- **Stack:** Python 3.13 (Server), zwei Apps auf mittwald: Verkaufsseite `app.py` (eigener `http.server`, Prüfstrecke,
  Cronjobs) und Portal `portal/portal.py` (Flask 3.1 + gunicorn). Prüfwerkzeug `webaudit/` (requests, bs4, jinja2).
  SQLAlchemy 2 + Alembic (`migrationen/`), `cryptography`, `webauthn<3`, `pyotp`, `qrcode`, `reportlab`.
- **Datenspeicher:** MySQL bei mittwald (`DB_*`), Dateiablage `DATEN_DIR` (Berichte als JSON, Alarmstand),
  keine externen Storage-Dienste, kein Redis.
- **Externe Verbindungen:** SMTP (mittwald, STARTTLS 587), PayPal REST + Webhooks, Google PageSpeed Insights,
  Matomo (Proxy), optional `ADMIN_WEBHOOK`, DNS (TXT-Nachweis), Prüfscans gegen Kundendomains.
- **Secrets:** nur Umgebung/`.env` außerhalb des Repos (`.env` in `.gitignore`, `.env.example` mit leeren Werten):
  `PORTAL_SECRET`, `CSRF_SECRET`, `ZUGANG_SCHLUESSEL`, `DB_PASSWORD`, `MAIL_PASSWORD`, `PAYPAL_SECRET`,
  `PAYPAL_WEBHOOK_ID`, `MATOMO_TOKEN`, `PSI_API_KEY`.

### Datenklassifizierung

| Objekt                                   | Klasse | Speicherung (nach dem Audit)                                    |
| ---------------------------------------- | ------ | --------------------------------------------------------------- |
| `zugang.geheim_chiffre` (Shopify-Token, WP-Passwort) | K3 | AES-256-GCM `v1:<keyId>:…`, AAD = Domain-Zeile; Altdaten Fernet |
| `mfa_faktor.geheim_chiffre` (TOTP)       | K3     | AES-256-GCM `v1`, AAD = Konto                                   |
| `konto.passwort_hash`, `anmeldelink.passwort_hash` | K3 | Argon2id (Altbestand PBKDF2, Rehash beim Login)          |
| `sitzung.token_hash`, `anmeldelink.token_hash`, `wiederherstellungscode.code_hash` | K3 | SHA-256 von CSPRNG-Werten |
| `mfa_faktor` Passkey (öffentlicher Schlüssel, credential_id) | K1 | Klartext (öffentlich, nicht geheim)              |
| `zahlung` (order_id, capture_id, Betrag) | K2     | Klartext; keine Kartendaten (PayPal hostet die Zahlung)         |
| `konto.email`, `benutzername`, Empfänger in `auftrag`/Formularanfragen | K2 | Klartext (Login-Schlüssel, Versand) – F-09 |
| `zugang.benutzer` (WP-Benutzername, Shopdomain) | K2 | Klartext (bewusst, Fehlersuche)                              |
| Berichte `DATEN_DIR/*.json`, `lauf`      | K2/K1  | Klartext-Dateien außerhalb des Webroots, Aufbewahrung 24 Monate |
| Logs (gunicorn, App)                     | K1     | Tokens/Passwörter geschwärzt; E-Mail jetzt maskiert             |
| Landingpage, Beispielbericht             | K0     | –                                                               |

## Findings

| ID   | Schwere  | Phase | Datei:Zeile (vor dem Fix)                                  | Problem | Fix | Aufwand |
| ---- | -------- | ----- | ---------------------------------------------------------- | ------- | --- | ------- |
| F-01 | Hoch     | 1     | `post.py:66-70`                                            | `server.starttls()` ohne Kontext = keine Zertifikatsprüfung; `MAIL_USE_TLS=false` schickte Login im Klartext | `ssl.create_default_context()`, SMTPS (465/`MAIL_USE_SSL`), Login ohne TLS nur an localhost | S |
| F-02 | Hoch     | 8     | `requirements.txt:20`, `mittwald-deploy.md:494`            | Hosting: `cryptography` 44.0.0 (PYSEC-2026-1284, GHSA-537c-gmf6-5ccf, PYSEC-2026-35/2141/3552/3553/3554), `pyopenssl` 25.1 (PYSEC-2026-2268/2269) | Mindestversionen `cryptography>=50`, `pyopenssl>=26`; Deploy-Schritte; **Installation auf dem Server durch Len** | S |
| F-03 | Mittel   | 2/4/5 | `geheimnis.py:9,57`, `zugaenge.py:132`, `portal/mfa.py:205` | K3 mit Fernet (AES-128-CBC+HMAC), kein `v1:<keyId>:`-Format, keine AAD – Chiffretexte zwischen Zeilen kopierbar; kein HKDF je Zweck | AES-256-GCM, Format v1, AAD Tabelle/Spalte/Zeile, HKDF aus `ZUGANG_SCHLUESSEL`, Altformat lesbar, Migrationsskript | M |
| F-04 | Mittel   | 3     | `portal/anmeldung.py:63`                                   | PBKDF2-SHA256 (600k) statt Argon2id | Argon2id (m=19456, t=2, p=1) + Rehash-on-Login | S |
| F-05 | Niedrig  | 4     | `portal/mfa.py:155`                                        | Wiederherstellungscodes 48 Bit, ungesalzener SHA-256 → offline aus Dump knackbar | 128 Bit (4×8 Hex) | S |
| F-06 | Niedrig  | 2     | `app.py:891`                                               | Empfänger-E-Mail im Klartext im Fehlerlog | Maskierung `l***@domain` | S |
| F-07 | Niedrig  | 1     | `datenbank.py:43,426`                                      | MySQL ohne TLS (internes mittwald-Netz) | `DB_TLS=true` mit Zertifikatsprüfung zuschaltbar | S |
| F-08 | Niedrig  | 1     | `portal/portal.py:195,481`                                 | Sitzungs-Cookie ohne `__Host-`-Präfix (ist aber host-only, Secure, HttpOnly, Lax, Path=/) | offen: Umbenennen meldet alle ab und ändert die Cookie-Namen in Datenschutzerklärung (`app.py:2844`, `rechtstexte.py:916`) | S |
| F-09 | Prüfen   | 2     | `datenbank.py` (`konto.email`, Empfänger), `speicher.py`   | K2 (E-Mail, Berichtsinhalte) im Klartext in DB/Dateien und damit in Hoster-Backups | offen, begründet: E-Mail ist Login-Schlüssel (bräuchte Blind Index + Umbau aller Abfragen), Berichte beschreiben öffentlich erreichbare Websites; Risiko gering, Aufbewahrung begrenzt | L |
| F-10 | Prüfen   | 5/8   | mStudio / Betrieb                                          | Nicht aus dem Repo prüfbar: 2FA aller mStudio-Zugänge, SSH nur per Key, eigener DB-User mit minimalen Rechten, getrennte `ZUGANG_SCHLUESSEL` je Umgebung, Notfall-Backup des Schlüssels | Len prüft/dokumentiert | S |

Git-Historie: `gitleaks git` über 130 Commits → **1 Fund, Fehlalarm** (`portal/portal.py:206` in `5f51d094`, Regel
`generic-api-key` auf den Variablennamen `sitzungstoken` in `set_cookie(...)`, kein Geheimnis). Keine Rotation nötig.

### Bestätigte Positiva (keine Aktion)

- Alle Zufallswerte aus `secrets` (Sitzung, Links: `token_urlsafe(32)` = 256 Bit); kein `random`, `md5`, `uniqid`.
- Sitzungen, Links, Codes nur als SHA-256-Hash; Link einmalig, 60 Min (Reset) bzw. 24 h (Bestätigung); jeder eingelöste
  Link entwertet die übrigen; Passwortwechsel beendet andere Sitzungen.
- Neue Sitzung je Anmeldung; Logout löscht serverseitig; 2FA-Sitzung erst nach `mfa_offen=False` gültig.
- Fehlversuche: 5 → 15 Min Sperre (Passwort und zweiter Faktor, je Sitzung und Konto, Mail an Inhaber); Blindhash
  gegen Zeitmessung; keine Kontoauskunft.
- TOTP mit `hmac.compare_digest` und Replay-Schutz (`totp_letzter_schritt`); WebAuthn über `webauthn`, Challenge an die
  Sitzung gebunden und einmalig, `sign_count` geprüft.
- CSRF: HMAC-SHA256 über Zeitfenster + Sitzungshash, `compare_digest`, Sec-Fetch-Site/Origin-Prüfung.
- PayPal-Webhook über `verify-webhook-signature`, ohne `PAYPAL_WEBHOOK_ID` verworfen; Gutschrift idempotent mit
  Betragsprüfung.
- Header beider Apps: CSP mit `frame-ancestors 'none'`, nosniff, X-Frame-Options DENY, Referrer-, Permissions-Policy,
  COOP/CORP, HSTS `max-age=31536000; includeSubDomains`.
- `zugriffsprotokoll.py` schwärzt Tokens und Passwortparameter im gunicorn-Log.
- Ausgehend nur `https://` über `urllib`/`requests` mit Standardprüfung; Scanner mit SSRF-Schutz.
- Phase 6 Fundstellen ohne Handlungsbedarf: `webaudit/webaudit/checks/tls.py:38,57-58` (`CERT_NONE`, um *fremde*
  Zertifikate zu analysieren – es werden keine Daten gesendet), `webaudit/websecure/scanner.py:43` (SHA-1 als
  Befund-Fingerabdruck, kein Sicherheitskontext).

## Priorisierte Fix-Reihenfolge

1. **F-01** SMTP-Zertifikatsprüfung – Quick Win, Hoch.
2. **F-02** `cryptography`/`pyopenssl` auf dem Server aktualisieren – Quick Win, Hoch (braucht den Server).
3. **F-03** Feldverschlüsselung v1 + Migration.
4. **F-04** Argon2id – Quick Win.
5. **F-05**, **F-06**, **F-07** – Quick Wins.
6. **F-08**, **F-09**, **F-10** – Entscheidung/Betrieb.

## TOM-Textbaustein „Technische Maßnahmen Verschlüsselung“ (Art. 32 DSGVO)

> **Transport.** Alle Verbindungen zu websecureaudit.de und zum Kundenportal laufen ausschließlich über HTTPS (TLS,
> Zertifikate von Let's Encrypt über den Hoster mittwald); HTTP Strict Transport Security ist für ein Jahr inklusive
> Subdomains gesetzt. Sitzungs-Cookies sind auf HTTPS beschränkt (`Secure`), für Skripte nicht lesbar (`HttpOnly`) und
> werden nicht an fremde Seiten mitgesendet (`SameSite=Lax`). Der Mailversand nutzt STARTTLS bzw. SMTPS mit Prüfung des
> Serverzertifikats; Verbindungen zu Zahlungs- und Analysediensten laufen über TLS mit Zertifikatsprüfung.
>
> **Speicherung.** Besonders schutzbedürftige Daten – von Kunden hinterlegte Backend-Zugänge und Geheimnisse der
> Zwei-Faktor-Anmeldung – werden vor dem Speichern in der Anwendung mit AES-256-GCM verschlüsselt; jeder Datensatz
> erhält einen eigenen Zufallswert (Nonce) und ist kryptografisch an seinen Speicherort gebunden. Die Schlüssel liegen
> getrennt von der Datenbank in der Server-Umgebung, sodass Datenbanksicherungen die Klartexte nicht enthalten.
>
> **Passwörter und Zugangscodes.** Passwörter werden ausschließlich als Argon2id-Hash gespeichert, Einmal-Links,
> Sitzungskennungen und Wiederherstellungscodes nur als SHA-256-Prüfwert zufälliger Werte mit mindestens 128 Bit.
> Anmeldung und zweiter Faktor sind gegen Durchprobieren durch Sperren nach wiederholten Fehlversuchen geschützt.
>
> **Schlüsselverwaltung.** Schlüssel und Zugangsdaten werden nicht im Quellcode oder Versionsverwaltungssystem
> gespeichert, sondern als Umgebungsvariablen auf dem Server. Je Verwendungszweck werden eigene Schlüssel per HKDF
> abgeleitet; ein Schlüsselwechsel ist über eine Schlüsselkennung ohne Datenverlust möglich.

## Umsetzung

| Finding | Status | Commit |
| ------- | ------ | ------ |
| F-01 SMTP mit Zertifikatsprüfung | gefixt, Tests `tests/test_post_tls.py` | `270fbbe` |
| F-02 Mindestversionen `cryptography>=50`, `pyopenssl>=26` | im Repo gefixt; **auf dem Server installieren (Len)** | `565b7b9` |
| F-03 AES-256-GCM `v1:<keyId>:…` mit AAD, HKDF, Rotation, `migration_v1_felder.py` | gefixt; **Migration nicht ausgeführt** | `97138d2` |
| F-04 Argon2id + Rehash-on-Login | gefixt; `argon2-cffi` auf dem Server installieren. Übergang: Konten mit PBKDF2-Hash antworten bei falschem Passwort messbar langsamer als unbekannte Adressen, bis sie sich einmal angemeldet haben | `57615f1` |
| F-05 Wiederherstellungscodes 128 Bit | gefixt (alte Codes gelten bis zur Neuerzeugung) | `c162b74` |
| F-06 E-Mail im Log maskiert | gefixt | `ddb1826` |
| F-07 DB-TLS zuschaltbar (`DB_TLS`) | gefixt (Standard aus) | `c96041a` |
| F-08 `__Host-`-Cookie | offen – bewusste Entscheidung (Datenschutztext, Abmeldung aller) | – |
| F-09 K2 im Klartext | offen – begründet (s. o.) | – |
| F-10 mStudio/Betrieb | offen – nur Len | – |

Tests (lokal, Windows, Python 3.13, cryptography 50.0.2, argon2-cffi 25.1): Portal `pytest tests/` **536 passed**.
`webaudit/` (unverändert): 678 passed, 4 failed – vorbestehend und Windows-bedingt (Dateirechte `run.sh`, Zeilenenden
in `test_belege`/`WS-103`), auf `origin/main` identisch. Kein Lint/Typecheck im Projekt konfiguriert; `ruff --select F,E9`
über die geänderten Dateien ohne neue Funde. `pip-audit` mit den neuen Mindestversionen: keine bekannten Lücken.
Ausrollen: **beide Apps gleichzeitig** (die Verkaufsseite muss das Format v1 lesen können), vorher auf dem Server
`cryptography>=50`, `pyopenssl>=26` und `argon2-cffi` installieren (`mittwald-deploy.md`, Abschnitt 7c).
