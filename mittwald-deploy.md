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
rsync -av -e "ssh -i ~/.ssh/mittwald_vouchmi -l len.messerschmidt@gmail.com@p-apz27n" \
  app.py start.sh requirements.txt README.md \
  ssh.schmalge.project.host:/home/p-apz27n/html/websecureaudit-y4irc/
```

**The platform does not restart the app when files change** — you have to restart
it yourself, otherwise the old process keeps serving the old code and the old
`.env`:

```bash
ssh -l len.messerschmidt@gmail.com@a-pe8dwc -i ~/.ssh/mittwald_vouchmi \
  ssh.schmalge.project.host 'pkill -f "app.py"'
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

The app entry is [app.py](app.py) — no external dependencies, all HTML is inline.

- Landing page: `/`
- Preview: `/preview`
- PayPal donation link is fixed to Len.Messerschmidt@outlook.com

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
