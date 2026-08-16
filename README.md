# websecureaudit

Einfaches Python-Launchpad für die Website von websecureaudit.de mit:

- Domain-Eingabefeld
- E-Mail-Eingabefeld
- Beispiel-Audit-Inhalt
- PayPal-Spendenbutton
- Mail-Versand mit SMTP-Umgebungsvariablen
- Vorschau unter /preview

## Lokal starten

```bash
python3 app.py
```

Dann im Browser:

```text
http://localhost:8000
```

## Umweltvariablen

Kopieren Sie `.env.example` nach `.env` und passen Sie die Werte an:

```bash
cp .env.example .env
```

Beispiel:

```bash
MAIL_HOST=smtp.example.de
MAIL_PORT=587
MAIL_USER=info@websecureaudit.de
MAIL_PASSWORD=your-password
MAIL_FROM=info@websecureaudit.de
MAIL_USE_TLS=true
PORT=8000
```

## Mittwald Deployment

1. GitHub-Repo anlegen oder bereits vorhandenes Repo mit diesem Ordner verbinden.
2. In Mittwald den Python- oder Web-Server für die Domain websecureaudit.de einrichten.
3. Startkommando auf `python3 app.py` setzen oder mit Gunicorn hinterlegen.
4. Die `MAIL_*` Variablen in der Server-Umgebung hinterlegen.
5. PayPal-Adresse: `Len.Messerschmidt@outlook.com`

## GitHub

Das Repo ist bereits auf GitHub unter:

```text
https://github.com/herrlen/websecureaudit
```

mit dem Remote `origin` vorbereitet.
