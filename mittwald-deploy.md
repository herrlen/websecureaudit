# Mittwald deployment for websecureaudit.de

Status: **live** — https://websecureaudit.de/ and https://www.websecureaudit.de/

## 1) Hosting facts

| | |
|---|---|
| Project | `convorma` (`p-apz27n`, `c6589ab0-341d-44ab-b461-c9fb614994e7`) |
| App | Python 1.0.0 (Python 3.13.1), description `websecureaudit` |
| App ID | `1f8cce05-bf82-44f9-aacf-d2a4cf73c8e6` (short `a-pe8dwc`) |
| App directory | `/home/p-apz27n/html/websecureaudit-y4irc` |
| Entrypoint | `python app.py` (the platform injects `PORT`) |
| Virtual hosts | `websecureaudit.de` + `www.websecureaudit.de` → path `/` → this app |

The runtime only provides `python`, not `python3`, so the entrypoint calls
`python app.py` directly. [start.sh](start.sh) is a convenience wrapper for local use.

## 2) Deploy an update

```bash
REMOTE=ssh.schmalge.project.host:/home/p-apz27n/html/websecureaudit-y4irc
SSH_P="ssh -i ~/.ssh/mittwald_vouchmi -l len.messerschmidt@gmail.com@p-apz27n"

# Landingpage
# Die Textmodule gehoeren dazu: app.py importiert sie, ohne sie startet
# die Seite nicht. Am 2026-08-25 kamen sechs neue hinzu, mit 1.20 alarm.py
# und optionenformular.py. auftraege.py, datenbank.py, post.py und
# pdf_fallback.py laufen hier ebenfalls (Cronjobs, Mail, PDF) und standen
# bis 1.20 nicht in der Liste. bezahlung.py, matomo.py, zugaenge.py und
# geheimnis.py importiert app.py ebenfalls; sie fehlten bis 2026-10-17.
# Seit der Sicherheitsprüfung vom 2026-10-17 neu: formularschutz.py (app.py)
# und nachweis.py (auftraege.py, zugaenge.py, Cronjob planen).
rsync -av -e "$SSH_P" app.py start.sh requirements.txt README.md \
  sprachen.py landingtexte.py seitentexte.py rechtstexte.py \
  mailtexte.py meldungen.py portaltexte.py \
  alarm.py optionenformular.py auftraege.py datenbank.py post.py \
  pdf_fallback.py speicher.py umgebung.py beispielreport.pdf \
  bezahlung.py matomo.py zugaenge.py geheimnis.py \
  formularschutz.py nachweis.py \
  alembic.ini "$REMOTE/"
rsync -a --exclude __pycache__ -e "$SSH_P" migrationen/ "$REMOTE/migrationen/"

# Prüfwerkzeug (nur nötig, wenn sich webaudit/ geändert hat)
rsync -a --delete --exclude __pycache__ -e "$SSH_P" webaudit/ "$REMOTE/webaudit-src/"
```

After changing `webaudit/`, reinstall it inside the app container. Two traps:
Mittwald pins `pip` to a target directory via `PIP_TARGET`, so `--user` fails —
install without any location flag. And pip skips a reinstall when the version in
`pyproject.toml` is unchanged, so **bump the version** (or pass
`--force-reinstall`), otherwise the old code silently stays in place:

```bash
ssh -l len.messerschmidt@gmail.com@a-pe8dwc -i ~/.ssh/mittwald_vouchmi \
  ssh.schmalge.project.host \
  'cd /home/p-apz27n/html/websecureaudit-y4irc && python -m pip install --upgrade ./webaudit-src'
```

Zwei weitere Fallen, beide am 2026-08-20 aufgelaufen:

**`--force-reinstall` allein reicht bei `PIP_TARGET` nicht.** Ohne
`--upgrade` lässt pip vorhandene Dateien im Zielordner unangetastet – neue
Dateien landen, geänderte nicht. Der Import zieht dann stillschweigend die
alte Fassung. Immer beide Schalter zusammen:
`python -m pip install --upgrade --force-reinstall --no-deps ./webaudit-src`

**Alte `dist-info`-Verzeichnisse häufen sich an.** `PIP_TARGET` räumt sie
nicht weg; es lagen fünfzehn Stück von 1.3.0 bis 1.11.0 nebeneinander.
`importlib.metadata.version()` greift sich dann irgendeines davon, und der
Bericht weist eine falsche Werkzeugversion aus. Nach jeder Installation:

```bash
ZIEL=/files/.mwsoftware/python/pip
for d in "$ZIEL"/webaudit-*.dist-info; do
  case "$d" in *webaudit-<aktuelle-version>.dist-info) continue;; esac
  rm -rf "$d"
done
```

**The platform does not restart the app when files change** — you have to restart
it yourself, otherwise the old process keeps serving the old code and the old
`.env`. There is no `pkill` in the container, so kill the PID:

```bash
ssh -l len.messerschmidt@gmail.com@a-pe8dwc -i ~/.ssh/mittwald_vouchmi \
  ssh.schmalge.project.host \
  'for p in $(ps -eo pid,cmd | grep "python.bin app.py" | grep -v grep | awk "{print \$1}"); do kill $p; done'
```

The supervisor starts a fresh process within a few seconds. Note the two different
SSH users: `@p-apz27n` is the project shell (no Python), `@a-pe8dwc` is the app
container (Python 3.13.1, and this is where the app process lives).

Check what is running:

```bash
ssh -l len.messerschmidt@gmail.com@a-pe8dwc -i ~/.ssh/mittwald_vouchmi \
  ssh.schmalge.project.host 'ps -eo pid,lstart,cmd | grep "[a]pp.py"'
```

The `server.py` in the app directory is the Mittwald scaffold and is unused.

## 3) App entry point

The app entry is [app.py](app.py); all HTML of the page itself is inline.

- Landing page: `/`
- Preview: `/preview`
- PayPal donation link is fixed to Len.Messerschmidt@outlook.com

**The form runs a real audit.** On submit the domain goes into an in-process
queue; a single background worker scans it with `webaudit` (~25 s for a small
site) and mails the report as a **PDF attachment** (~47 KB / 14 pages for a small
site). The page answers immediately with "wird erstellt und in wenigen Minuten
gesendet" — nothing is computed inside the request.

The PDF is set directly from the scan data by
[webaudit/webaudit/report/pdf.py](webaudit/webaudit/report/pdf.py) using
ReportLab, not converted from the HTML report: WeasyPrint needs
`libgobject`/Cairo/Pango and Chromium is not available on this hosting, so
HTML→PDF conversion is not an option here. Same data source as the HTML report,
separate print layout.

Guard rails, all in [app.py](app.py):

| | |
|---|---|
| `AUDIT_MAX_PAGES` | pages crawled per scan (default 8) |
| `AUDIT_MAX_PER_HOUR` | scans per IP and per recipient address (default 3) |
| `AUDIT_QUEUE_SIZE` | queued jobs before the form refuses (default 20) |
| `_assert_scannable` | rejects targets resolving to private/loopback/reserved IPs (SSRF) |

One worker on purpose: a scan puts load on someone else's site, several at once
would be neither polite nor necessary. If a scan fails, the requester gets a mail
saying why instead of silence.

## Sicherheitsrelease 2026-10-17 (webaudit 1.20.2)

Behebt alle Befunde der Sicherheitsprüfung vom 17.10.2026 (Einzelheiten im
CHANGELOG). Reihenfolge:

1. Beide rsync-Blöcke oben (Verkaufsseite **und** Portal) – neu sind
   `formularschutz.py` und `nachweis.py`, beide Apps brauchen beide; im
   Portal neu ist `portal/vorlagen/bestaetigen.html` (kommt mit `portal/`).
   Dazu `migrationen/` und `webaudit/` (Prüfwerkzeug, Version 1.20.2).
2. Prüfwerkzeug neu installieren (siehe oben, `--upgrade --force-reinstall
   --no-deps`). `requests` muss mindestens 2.32.3 sein – die gepinnte
   Verbindung braucht `HTTPAdapter.get_connection_with_tls_context`; mit
   älterem `requests` bricht der Scan bewusst ab, statt ungeschützt zu
   laufen: `python -c "import requests; print(requests.__version__)"`,
   sonst `python -m pip install --upgrade "requests>=2.32.3"`.
3. **Migration:** `python -m alembic upgrade head` (zwei neue Revisionen:
   `a3b4c5d6e7f8` MFA-Fehlversuche und Replay-Schutz, `b4c5d6e7f8a9`
   Double-Opt-in des Formulars). Erst migrieren, dann neu starten.
4. Beide Apps neu starten (Verkaufsseite `a-pe8dwc`, Portal `a-rwmq68`).
5. Neue, optionale Umgebungsvariablen (Standardwerte passen für mittwald):
   `PROXY_STUFEN=1`, `FORMULAR_JE_EMPFAENGER=5`, `FORMULAR_PRO_TAG=200`,
   `NACHWEIS_GUELTIG_TAGE=30` – siehe `.env.example`.
6. Danach prüfen: Formular absenden → Mail „Prüfung von … bestätigen“ kommt,
   der Bericht erst nach dem Klick; Registrierung → Link fragt nach dem
   Passwort; `curl -s https://app.websecureaudit.de/gesundheit`.

**Annahme zur Client-IP:** Der mittwald-Proxy hängt die Adresse des Clients
an `X-Forwarded-For` an (oder setzt sie allein). Die App nimmt den Wert ganz
rechts. Steht später ein weiterer Proxy (CDN) davor, `PROXY_STUFEN=2`.

## Release webaudit 1.20.0 (2026-10-09)

Reihenfolge – sonst läuft der Cronjob gegen eine Tabelle ohne `optionen`:

1. Dateien hochladen (Listen oben, Startseite **und** Portal).
2. `webaudit/` hochladen und im App-Container neu installieren. Die Version
   steht auf 1.20.0, damit greift pip ohne `--force-reinstall`.
3. Migration: `python -m alembic upgrade head` (Abschnitt Datenbank, neue
   Revision `f2a3b4c5d6e7` – Spalte `auftrag.optionen`).
4. `.env` ergänzen (siehe `.env.example`): `ADMIN_MAIL`, optional
   `ADMIN_WEBHOOK`, `PSI_BEI_KONFIGFEHLER`, `WEBAUDIT_STUNDENSATZ=85`,
   optional `WEBAUDIT_MODUS`, `WEBAUDIT_MODULE`, `WEBAUDIT_VERMARKTUNG`.
5. **Neuen PSI-Schlüssel** in der Google Cloud Console erzeugen und als
   `PSI_API_KEY` setzen – der alte ist abgelaufen.
6. App neu starten. Beim Start prüft sie den PSI-Schlüssel; ist er kaputt,
   kommt ein Admin-Alarm.
7. `python auftraege.py testmail <mail-tester-adresse>` (Abschnitt E-Mail).

## 4) E-mail

[app.py](app.py) reads a `.env` file next to itself on startup (real environment
variables win over the file). On the server it lives at
`/home/p-apz27n/html/websecureaudit-y4irc/.env`, mode `600`, and it is gitignored —
see [.env.example](.env.example) for the template.

Current server values:

```bash
MAIL_HOST=mail.agenturserver.de
MAIL_PORT=587            # STARTTLS; ports 25 and 465 are reachable as well
MAIL_USER=info@websecureaudit.de
MAIL_PASSWORD=<mailbox password>
MAIL_FROM=info@websecureaudit.de
MAIL_USE_TLS=true
```

Sending was verified end-to-end on 2026-08-16 (form submit on the live site →
mail delivered). If `MAIL_PASSWORD` is empty, the form deliberately falls back to
the demo message instead of running into a failing send. After changing `.env`,
restart the app (see section 2) — it is only read at startup.

Notes:

- `info@websecureaudit.de` is a real mailbox (sending enabled) **and** forwards to
  len.messerschmidt@gmail.com. The forward only affects incoming mail; the app
  authenticates against the mailbox to send.
- Mail DNS is complete: SPF (`v=spf1 include:agenturserver.de ~all`), DKIM
  (selectors `agenturserver` and `agenturserver2048`), MX (`mx1-4.agenturserver.de`)
  and DMARC. The DMARC zone `_dmarc.websecureaudit.de`
  (`f0099c24-8a06-4a2d-a7dd-99767aa7ab26`) was created on 2026-08-16 with:

  ```text
  v=DMARC1; p=none; rua=mailto:info@websecureaudit.de; fo=1; adkim=r; aspf=r
  ```

  `p=none` only monitors. Once the aggregate reports (which land in the Gmail
  forward) show nothing but legitimate mail, tighten it to `p=quarantine` and
  later `p=reject`.

### Zustellbarkeit der Audit-Mail (seit webaudit 1.20)

Am 09.10.2026 landeten Audit-Mails im Spam. Der DNS war dabei in Ordnung
(live geprüft): MX, SPF mit `include:agenturserver.de`, DKIM unter beiden
Selektoren, DMARC mit `rua`. Naheliegende Ursachen lagen deshalb in der Mail
selbst. Seit 1.20 sind sie behoben (`post.kopf_setzen`); ob das allein
reicht, zeigt erst der Testweg unten:

- **From mit Anzeigename** (`MAIL_SENDER_NAME`), vorher nackte Adresse.
- **Message-ID und Date** selbst gesetzt, mit `@websecureaudit.de`. Vorher
  ergänzte sie der Server, mit seinem eigenen Hostnamen.
- **Envelope-From/Return-Path = `MAIL_FROM`**: SPF und DKIM gelten
  für dieselbe Domain wie From, das DMARC-Alignment passt.
- **Text + HTML + PDF**: Die Mail besteht nie nur aus dem Anhang.
- **`List-Unsubscribe`** nur bei wiederkehrenden Prüfungen (Link aufs
  Portal plus mailto). Ein angeforderter Einzelbericht ist eine
  Transaktionsmail und bekommt den Kopf nicht.

**DNS-Checkliste** – Haken = am 09.10.2026 live vorhanden:

| Eintrag | Wert | Stand |
|---|---|---|
| MX | `mx1–4.agenturserver.de` | ✓ |
| SPF (TXT `@`) | `v=spf1 include:agenturserver.de ~all` | ✓ – auf `-all` stellen, sobald sicher ist, dass nur Mittwald für die Domain sendet (PayPal, Newsletter-Tools usw. prüfen) |
| DKIM | TXT `agenturserver._domainkey`, `agenturserver2048._domainkey` | ✓ – prüfen, dass ausgehende Mails tatsächlich mit `d=websecureaudit.de` signiert sind (siehe Testweg) |
| DMARC (TXT `_dmarc`) | `v=DMARC1; p=none; rua=mailto:info@websecureaudit.de; fo=1; adkim=r; aspf=r` | ✓ – nach 2–4 Wochen sauberer Berichte `p=quarantine`, später `p=reject` |
| Reverse DNS (PTR) | – | entfällt: Versand über Mittwalds Mailserver, deren PTR passt. Nur bei eigenem Mailserver: PTR auf den Hostnamen, A-Record zurück (FCrDNS) |
| Optional | MTA-STS, TLS-RPT | nicht nötig für die Zustellung |

**Testweg**

1. Auf [mail-tester.com](https://www.mail-tester.com) die angezeigte
   Testadresse kopieren.
2. Im App-Container denselben Versand auslösen wie bei einem echten Bericht
   (Text, HTML, Beispiel-PDF):

   ```bash
   cd /home/p-apz27n/html/websecureaudit-y4irc && python auftraege.py testmail <testadresse>
   ```

3. Auf mail-tester „Then check your score“: Ziel 9/10 oder besser. SPF, DKIM
   und DMARC müssen „pass“ zeigen, `DKIM-Signature` mit `d=websecureaudit.de`.
4. Gegenprobe mit einem Gmail-Postfach: Testmail an die eigene Adresse, dann
   „Original anzeigen“ → SPF, DKIM und DMARC jeweils `PASS`.
5. Optional die Domain in den Google Postmaster Tools anmelden, um die
   Reputation über die Zeit zu sehen.

## 6) Portal-Datenbank

| | |
|---|---|
| Datenbank | `websecureaudit-portal`, MySQL 8.4 |
| Name / Benutzer | `mysql_dz7l7u` / `dbu_dz7l7u` |
| Host (intern) | `mysql-dz7l7u.pg-s-r0ud3w.db.project.host` |
| Zugangsdaten | in der `.env` als `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` |

Die Zugangsdaten stehen als Einzelteile in der `.env`, nicht als fertige URL:
Das Passwort enthält Sonderzeichen, die in einer URL kodiert werden müssten.
`datenbank.py` setzt die Verbindung zusammen.

Migrationen laufen im App-Container, weil die Datenbank nur von dort erreichbar
ist:

```bash
ssh -l len.messerschmidt@gmail.com@a-pe8dwc -i ~/.ssh/mittwald_vouchmi \
  ssh.schmalge.project.host \
  'cd /home/p-apz27n/html/websecureaudit-y4irc && python -m alembic upgrade head'
```

Eine neue Migration nach Modelländerung:

```bash
python -m alembic revision --autogenerate -m "Was sich geändert hat"
```

Die erzeugte Datei danach nach `migrationen/versionen/` ins Repo zurückholen –
sie entsteht auf dem Server, gehört aber in die Versionsverwaltung.

Die Ergebnisdateien der Läufe liegen unter `daten/scans/<domain>/` und sind über
HTTP nicht erreichbar. Aufbewahrung 24 Monate, Bereinigung über
`speicher.bereinigen()`.

## 7) Portal-App auf app.websecureaudit.de

| | |
|---|---|
| App | Python, Beschreibung `websecureaudit-portal` |
| App-ID | `d2d86257-e589-4529-b08e-4554e471c6f5` (kurz `a-rwmq68`) |
| Verzeichnis | `/home/p-apz27n/html/websecureaudit-jgns3` |
| Entrypoint | `sh start.sh` → gunicorn mit zwei Arbeitern |
| Virtualhost | `app.websecureaudit.de` (`fb0a940b-098b-4599-8216-6f73f1211cea`) |

Beide App-Container sehen dasselbe Projektverzeichnis und teilen sich den
pip-Zielordner unter `/files/.mwsoftware/python/pip`. Ein Paket muss deshalb
nur einmal installiert werden. Die Ergebnisdateien liegen gemeinsam unter
`/home/p-apz27n/files/daten` (`DATEN_DIR` in beiden `.env`).

```bash
SSH_P="ssh -i ~/.ssh/mittwald_vouchmi -l len.messerschmidt@gmail.com@p-apz27n"
ZIEL=ssh.schmalge.project.host:/home/p-apz27n/html/websecureaudit-jgns3

rsync -a --exclude __pycache__ -e "$SSH_P" portal/ "$ZIEL/"
rsync -a -e "$SSH_P" datenbank.py speicher.py umgebung.py post.py auftraege.py \
  sprachen.py portaltexte.py mailtexte.py meldungen.py landingtexte.py \
  seitentexte.py rechtstexte.py bezahlung.py geheimnis.py zugaenge.py \
  matomo.py pdf_fallback.py app.py alarm.py optionenformular.py \
  formularschutz.py nachweis.py "$ZIEL/"
```

**`PORTAL_SECRET` und `CSRF_SECRET` müssen in der `.env` des Portals stehen.**
Das Portal läuft unter gunicorn mit zwei Arbeitern, und jeder liest die `.env`
für sich. Fehlen die beiden, würfelt sich jeder Arbeiter beim Start eigene
Geheimnisse aus – dann passt ein Formular, das Arbeiter A ausgeliefert hat,
nicht zu Arbeiter B, und rund jede zweite Absendung scheitert mit „Das Formular
ist abgelaufen". Gesetzt am 2026-08-19, nachdem genau das passiert war:

```bash
python -c 'import secrets; print(secrets.token_hex(32))'   # je einmal für beide
```

**Cookies und der TLS-Proxy.** mittwald beendet TLS vor dem Container;
gunicorn bekommt die Anfrage als HTTP. Ob `request.is_secure` dann stimmt,
hängt davon ab, ob gunicorn dem Proxy `X-Forwarded-Proto` glaubt
(`--forwarded-allow-ips`, Standard nur `127.0.0.1`) – eine Eigenschaft des
Hosters, die sich ohne Ankündigung ändern kann. Deshalb leitet das Portal das
`Secure`-Merkmal **aller** Cookies (`wsa_sitzung`, `wsa_sprache`, auch die
Löschanweisung beim Abmelden) aus `PORTAL_URL` ab: Steht dort `https://` –
der Standard –, ist jedes Cookie Secure, HttpOnly und SameSite=Lax. Nur für
die lokale Entwicklung ohne TLS `PORTAL_URL=http://localhost:8000` setzen.
Geprüft am 2026-10-17 mit
`curl -sSI 'https://app.websecureaudit.de/anmelden?sprache=en' | grep -i set-cookie`.

Optional `PORTAL_PROXY_STUFEN=1` in der `.env` des Portals: Dann schaltet das
Portal werkzeugs `ProxyFix` ein (`x_proto=1`, `x_host=1`) und nimmt Schema und
Host aus `X-Forwarded-Proto`/`X-Forwarded-Host` des **einen** Proxys davor.
Für die Cookies ist das nicht nötig; es zählt erst, wenn Code
`request.scheme` oder absolute Adressen aus der Anfrage braucht. Standard ist
`0` – ohne Proxy davor könnte sonst jeder Client die Kopfzeilen selbst setzen.

Die gemeinsamen Module am Ende gehören dazu: `post.py` verschickt die
Bestätigungs- und Passwortmails, `auftraege.py` reiht die Prüfungen ein. Ohne
sie startet das Portal nicht.

Nach einer Modelländerung erst die Migration fahren, dann neu starten – sonst
sucht der frische Prozess Spalten, die es noch nicht gibt.

**`ZUGANG_SCHLUESSEL` gehört in die `.env` beider Apps.** Er verschlüsselt die
hinterlegten Backend-Zugänge der Kunden. Das Portal speichert damit, die
Verkaufsseite entschlüsselt beim Prüflauf – stehen dort verschiedene Werte,
lässt sich der gespeicherte Zugang nicht mehr lesen. Erzeugen mit
`python geheimnis.py`. Ohne den Schlüssel bleibt die Zugangsverwaltung zu;
`/gesundheit` zeigt das als `zugangsverwaltung: aus`. Seit dem 2026-10-17 nennt
`/gesundheit` öffentlich nur Zustände (`ok`, `fehler`, `fehlen`, `aus`); welche
Variable fehlt oder welcher Fehler auftrat, steht im Protokoll des Portals.

**Seit dem Krypto-Audit 2026-11 schreibt `geheimnis.py` das Format
`v1:<keyId>:…` (AES-256-GCM, an Tabelle/Zeile gebunden).** Der Schlüssel
bleibt derselbe; alte Fernet-Datensätze bleiben lesbar. Beide Apps müssen
deshalb **zusammen** ausgerollt werden – eine Verkaufsseite mit altem Code
kann vom neuen Portal gespeicherte Zugänge nicht lesen. Danach, mit frischem
DB-Dump, optional die Altdaten heben (erst schauen, dann schreiben):

```bash
python migration_v1_felder.py --dry-run
python migration_v1_felder.py --backup-vorhanden
```

Schlüsselwechsel: neuen Schlüssel mit `python geheimnis.py` erzeugen, als
**ersten** Eintrag vor den alten in `ZUGANG_SCHLUESSEL` beider Apps setzen,
neu starten, `migration_v1_felder.py` laufen lassen, den alten erst danach
entfernen.

**`PSI_API_KEY` gehört in die `.env` der Verkaufsseite** – dort laufen die
Scans, und dort laufen auch alle drei Cronjobs. Ohne ihn fehlen Lighthouse-Wert
und Core Web Vitals.

**Fehlt der Schlüssel oder ist er abgelaufen, gesperrt oder erschöpft, geht
ein Admin-Alarm an `ADMIN_MAIL`** (Standard: `MAIL_FROM`), optional zusätzlich
an `ADMIN_WEBHOOK`. Der Kunde liest nur „Ladezeitmessung wird nachgereicht“ –
die technische Ursache steht nie im Bericht. Gleiche Alarme kommen höchstens
alle `ALARM_PAUSE_H` Stunden (Standard 6); jeder betroffene Auftrag steht im
Log (`ADMIN-ALARM`). Geprüft wird der Schlüssel beim Start der App und vor
jedem Stapel von Aufträgen (höchstens stündlich, ohne Lighthouse-Lauf).

`PSI_BEI_KONFIGFEHLER=zurueckhalten` hält betroffene Berichte an, statt sie
mit dem Nachreichen-Hinweis zu verschicken. Der Auftrag steht dann auf
`zurueckgehalten`; nach der Reparatur die Prüfung neu einreihen.

**Die IP-Beschränkung des Schlüssels muss die IPv6-Adresse enthalten.** Am
2026-08-21 aufgelaufen: Der Container erreicht `www.googleapis.com` über IPv6,
nicht über IPv4. Mit nur der v4-Adresse in der Google Cloud Console antwortet
die API mit HTTP 403, und der Schlüssel sieht aus, als wäre er falsch.

| | |
|---|---|
| IPv4 | `45.144.184.45` |
| IPv6 | `2a03:2a01:30:84::3:268b` (seit spätestens 2026-10-10; vorher `…::3:7287`) |

**Die IPv6 wechselt.** Am 2026-10-10 lief der Container über `…::3:268b`
statt `…::3:7287`, und Google lehnte den Schlüssel deshalb ab. Aktuellen
Stand im App-Container abfragen:
`python -c 'import urllib.request as u;print(u.urlopen("https://api6.ipify.org").read().decode())'`.
Robuster ist ein Präfix: In der Cloud Console lässt sich `2a03:2a01:30:84::/64`
eintragen.

Beide eintragen. Ausgehenden Weg nachsehen:

```bash
python -c 'import socket; print(socket.getaddrinfo("www.googleapis.com", 443)[0][0].name)'
```

**Die Portal-Tests laufen auf dem App-Container**, nicht lokal: Sie brauchen
Python ≥ 3.10, weil die Modelle `str | None` schreiben. Der Container hat
3.13.1, ein Mac mit Systempython oft nur 3.9.

```bash
rsync -a --exclude __pycache__ -e "$SSH_P" tests/ "$ZIEL/tests/"
ssh -l len.messerschmidt@gmail.com@a-rwmq68 -i ~/.ssh/mittwald_vouchmi \
  ssh.schmalge.project.host \
  'cd /home/p-apz27n/html/websecureaudit-jgns3 && python -m pytest tests -q'
```

Neustart des Portals – gunicorn beenden, der Supervisor startet neu:

```bash
ssh -l len.messerschmidt@gmail.com@a-rwmq68 -i ~/.ssh/mittwald_vouchmi \
  ssh.schmalge.project.host \
  'for p in $(ps -eo pid,cmd | grep gunicorn | grep -v grep | awk "{print \$1}"); do kill $p; done'
```

**Achtung, andere SSH-Kennung:** `@a-rwmq68` ist das Portal, `@a-pe8dwc` die
Verkaufsseite. Ein Neustart im falschen Container trifft die falsche Anwendung.

Wird eine frisch angelegte App nicht gestartet, weil beim Anlegen noch keine
`start.sh` vorhanden war, hilft ein Setzen des Entrypoints über die API – das
löst eine Rekonfiguration und damit den Start aus.

## 7b) Reichweitenmessung: Matomo über die eigene Domain

Matomo läuft **nicht** in diesem Projekt, sondern unter
`analytics.klatxt.de` im Projekt `ursalz` (`p-mdg6ae`). Ein Virtualhost
`analytics.websecureaudit.de` auf dieselbe App ist nicht möglich –
Virtualhosts sind bei mittwald projektgebunden.

Deshalb der Umweg über [matomo.py](matomo.py): Der Browser spricht nur mit
`/stat` und `/stat.js` auf websecureaudit.de, die Weitergabe passiert
serverseitig. Vorteil neben der Datenschutzfrage: Inhaltsblocker greifen
kaum, weil keine bekannte Zählerdomain im Spiel ist.

| | |
|---|---|
| Matomo | 5.12.0, `/home/p-mdg6ae/html/matomo`, Projekt `p-mdg6ae` |
| Site | `idsite 3`, websecureaudit.de. `idsite 2` ist klatxt.de |
| Zugang des Proxys | Matomo-Benutzer `wsa-proxy`, **kein** Superuser, Schreibrecht nur auf idsite 3 |
| Eigene IP ausgeschlossen | `45.144.184.45` steht in den excluded_ips der Site – eigene Scans zählen nicht mit |
| Aufbewahrung | 12 Monate, Cronjob `cron-wsa-bereinigen.sh` im Projekt `p-mdg6ae`, monatlich am 3. um 4:40 Uhr |

**Die Löschung läuft ausdrücklich nur über `--idsite=3`.** Matomos eingebaute
Löschung unter `[Deletelogs]` gilt global und würde auch klatxt.de treffen.
Die Zusage aus unserer Datenschutzerklärung soll die anderen Sites dieser
Installation nichts angehen.

**Die IP wird in `matomo.py` gekürzt, bevor sie den Webserver verlässt** –
nicht erst durch Matomos eigene Anonymisierung. Dadurch hängt die Zusage aus
Abschnitt 8 der Datenschutzerklärung am Code und nicht an einer Einstellung,
die jemand in der Oberfläche umstellen kann. Nachgewiesen am 2026-08-22: Eine
Testmessung von `94.134.x.x` landete als `94.134.0.0` in der Datenbank.

Nachsehen, ob Messungen ankommen:

```bash
ssh -l len.messerschmidt@gmail.com@p-mdg6ae -i ~/.ssh/mittwald_vouchmi \
  ssh.schmalge.project.host \
  'cd /home/p-mdg6ae/html/matomo && php console core:archive --force-idsites=3'
```

Matomo hat **keinen** Archivierungs-Cronjob; die Berichte entstehen beim
Aufruf im Browser. Für die bisherigen Datenmengen reicht das.

## 7c) Zweiter Faktor: zusätzliche Pakete

Das Portal braucht seit dem 2026-08-23 drei Pakete: `webauthn` für
Passkeys, `pyotp` für die Authenticator-App, `qrcode` für den QR-Code.

**`webauthn` bleibt vorerst unter 3.0.** Ab 3.0 verlangt es ein
`cryptography`, das ML-DSA kennt. Auf dem Hosting stand bis zum
Krypto-Audit 2026-11 `cryptography` 44.0.0 – mit bekannten Lücken
(statisch gelinktes OpenSSL, Zertifikatsprüfung). Es muss auf **50.0 oder
neuer** (und `pyopenssl` auf 26.0 oder neuer); `webauthn` 2.8 läuft damit,
die Tests sind damit grün. Seit demselben Audit kommt `argon2-cffi` für die
Passwort-Hashes dazu.

```bash
ZIEL=/home/p-apz27n/files/.mwsoftware/python/pip
rm -rf "$ZIEL"/webauthn "$ZIEL"/webauthn-*.dist-info   # sonst bleibt 3.x liegen
rm -rf "$ZIEL"/cryptography "$ZIEL"/cryptography-*.dist-info        "$ZIEL"/OpenSSL "$ZIEL"/pyOpenSSL-*.dist-info  # alte Fassungen weg
python -m pip install --upgrade "cryptography>=50.0" "pyopenssl>=26.0" argon2-cffi
python -m pip install --upgrade --force-reinstall --no-deps "webauthn<3"
python -m pip install pyotp qrcode
python -c 'import cryptography, argon2; print(cryptography.__version__)'
```

Das `rm -rf` ist nötig: `PIP_TARGET` räumt alte Dateien nicht weg, und ein
`pip install "webauthn<3"` über eine liegengebliebene 3.0 hinweg ändert
nichts – dieselbe Falle wie bei `webaudit`.

`MFA_RP_ID` in der Umgebung überschreibt die Domain, an die Passkeys
gebunden sind. Ohne die Variable wird sie aus `PORTAL_URL` abgeleitet, was
im Normalfall richtig ist. Wichtig: Ändert sich die Portal-Domain, werden
alle vorhandenen Passkeys ungültig – sie sind an die alte gebunden. Dann
brauchen die Konten ihre Wiederherstellungscodes.

## 8) Cronjobs

| Was | Intervall | Skript |
|---|---|---|
| Prüfaufträge abarbeiten | `* * * * *` | `cron-auftraege.sh` |
| Wiederholungen einreihen | `7 * * * *` | `cron-planen.sh` |
| Abgelaufene Berichte löschen | `23 3 * * *` | `cron-bereinigen.sh` |

Alle drei laufen in der App der Verkaufsseite (`a-pe8dwc`), weil dort `app.py`
mit der Prüfstrecke liegt.

**Wichtig:** Der Cron-Dienst führt genau **eine Datei** aus, keine Befehlszeile.
`cd … && python auftraege.py` scheitert mit Exit-Code 127 und der Meldung
`No such file or directory` – die ganze Zeile wird als Dateiname behandelt.
Deshalb die drei Startskripte; sie wechseln selbst ins Verzeichnis.

Fehlersuche:

```bash
ssh -l len.messerschmidt@gmail.com@a-pe8dwc -i ~/.ssh/mittwald_vouchmi \
  ssh.schmalge.project.host 'ls -t /var/log/cronjobs/*.stderr.log | head -3'
```
