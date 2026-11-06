# Sicherheit & Krypto-Policy – websecureaudit

## Sicherheitslücke melden

Bitte nicht öffentlich als Issue. Mail an **info@websecureaudit.de** mit Betreff „Security“, gern mit
Reproduktionsschritten. Wir antworten in der Regel innerhalb von drei Werktagen.

## Algorithmen (verbindlich)

| Zweck                        | Baustein                                                                 | Ort                         |
| ---------------------------- | ------------------------------------------------------------------------ | --------------------------- |
| Feldverschlüsselung (K3)     | AES-256-GCM (`cryptography`), 96-Bit-Nonce je Datensatz, AAD = Kontext   | `geheimnis.verschluesseln`  |
| Schlüsselableitung           | HKDF-SHA256 je Zweck (`felder`, `blind-index`) aus dem Hauptschlüssel    | `geheimnis._ableiten`       |
| Passwörter                   | Argon2id (`argon2-cffi`), m=19456 KiB, t=2, p=1; Rehash beim Login       | `geheimnis.passwort_hashen` |
| Sitzungen, Links, Codes      | `secrets` (≥ 128 Bit), gespeichert nur als SHA-256                       | `geheimnis.zufallstoken`, `token_hash` |
| Blind Index                  | HMAC-SHA256 über den normalisierten Wert                                 | `geheimnis.blind_index`     |
| CSRF                         | HMAC-SHA256 über Zeitfenster + Sitzungshash                              | `portal/portal.py`, `app.py`|
| Vergleich                    | `hmac.compare_digest`                                                    | `geheimnis.gleich`          |
| Transport                    | TLS mit Zertifikatsprüfung (HTTPS, SMTP STARTTLS/SMTPS, optional MySQL) | `post.py`, `datenbank.py`   |

Verboten: MD5/SHA-1 im Sicherheitskontext, `random`, ECB/CBC ohne MAC, feste IVs, eigene Krypto,
`verify=False`/`CERT_NONE` außerhalb der Zertifikatsanalyse des Scanners (`webaudit/webaudit/checks/tls.py`).

## Ciphertext-Format

```
v1:<keyId>:<base64url(nonce || chiffretext || tag)>
```

`keyId` = erste 8 Hex-Zeichen von HMAC-SHA256(Hauptschlüssel, „key-id“) – ein Fingerabdruck, kein Geheimnis.
Kontext (AAD) = `<tabelle>.<spalte>:<datensatz>`, z. B. `zugang.geheim_chiffre:domain=12`,
`mfa_faktor.geheim_chiffre:konto=7`. Datensätze ohne `v1:` sind Fernet-Altdaten und werden nur gelesen.

## Schlüssel & Secrets

- Alle Secrets nur in der Umgebung bzw. `.env` außerhalb des Repos (mittwald-App-Verzeichnis, Rechte `600`).
  `.env.example` enthält nur Platzhalter.
- `ZUGANG_SCHLUESSEL`: Hauptschlüssel (32 Byte, base64url; `python geheimnis.py`), in **beiden** Apps identisch,
  je Umgebung (lokal/Produktion) verschieden, nie projektübergreifend.
- `PORTAL_SECRET`, `CSRF_SECRET`: je 32+ Byte Zufall, fest gesetzt (sonst würfelt jeder gunicorn-Arbeiter eigene).
- `DB_PASSWORD`, `MAIL_PASSWORD`, `PAYPAL_SECRET`, `PAYPAL_WEBHOOK_ID`, `MATOMO_TOKEN`, `PSI_API_KEY`: nur Umgebung.
- Backup des Hauptschlüssels: gehört in den Passwortmanager von Len, getrennt von DB-Dumps; Zugriff nur Len
  (Ablage noch zu bestätigen, `SECURITY_AUDIT.md` F-10). Ohne den Schlüssel sind die Kundenzugänge und
  TOTP-Geheimnisse verloren.

## Rotation

1. Neuen Schlüssel erzeugen: `python geheimnis.py`.
2. In beiden Apps als **ersten** Eintrag setzen: `ZUGANG_SCHLUESSEL=<neu>,<alt>` und neu starten.
3. DB-Dump ziehen, dann `python migration_v1_felder.py --dry-run` und `--backup-vorhanden`.
4. Erst wenn der Lauf „nicht lesbar: 0“ meldet, den alten Schlüssel entfernen.

Ein kompromittiertes `PORTAL_SECRET`/`CSRF_SECRET` wird einfach ersetzt (alle offenen Formulare laufen ab).
Passwort-Hashes brauchen keine Rotation; geänderte Argon2-Parameter greifen beim nächsten Login.

## Prüfung

Krypto-Audit nach dem einheitlichen Standard: `SECURITY_AUDIT.md`. Secret-Scan: `gitleaks git .`;
Abhängigkeiten: `pip-audit -r requirements.txt` und auf dem Server `pip-audit`.
