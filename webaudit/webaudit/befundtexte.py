"""Die englischen Fassungen der Befundtexte.

**Der deutsche Text bleibt, wo er ist** – in den Prüfmodulen, direkt beim
Befund. Hier steht nur die Übersetzung. Das ist Absicht: Wer eine Prüfung
ändert, sieht den zugehörigen Satz vor sich und muss nicht in eine zweite
Datei springen. Und der deutsche Bericht kann sich durch diese Datei nicht
verändern – sie wird nur gelesen, wenn eine andere Sprache verlangt ist.

Der Schlüssel ist die Befund-ID, die es ohnehin schon gibt und die stabil
ist. Fehlt eine ID hier, kommt der deutsche Text. Ein Bericht ist damit nie
lückenhaft, sondern höchstens teilweise deutsch – und `fehlende()` sagt,
welche Befunde noch offen sind.

**Platzhalter.** Viele Titel entstehen im Prüfmodul aus einem f-String
(„3 Formularfelder ohne Beschriftung"). Aus dem fertigen Satz lässt sich
die Zahl nicht mehr herauslösen, deshalb gibt der Befund sie zusätzlich in
`werte` mit. Die englische Fassung greift sie über denselben Namen ab.
"""
from __future__ import annotations

# id -> feld -> sprache -> text
TEXTE: dict[str, dict[str, dict[str, str]]] = {}

# --- E-Mail-Zustellbarkeit (checks/mail.py) --------------------------------
TEXTE.update({
    "mail.spf.missing": {
        "title": {"en": "No SPF record"},
        "summary": {"en": "Without SPF there is no statement about which "
                          "servers may send mail in this domain's name. "
                          "Recipients therefore have no criterion for "
                          "spotting forged senders."},
        "recommendation": {"en": "Create a TXT record listing your own "
                                 "sending routes and ending in -all, for "
                                 "example \"v=spf1 include:_spf.example.net "
                                 "-all\"."},
        "manual_check": {"en": "Before switching it on, check which services "
                               "actually send mail (host, newsletter, shop, "
                               "CRM) – too narrow an SPF discards your own "
                               "mail."},
    },
    "mail.spf.mehrfach": {
        "title": {"en": "{anzahl} SPF records – SPF is thereby ineffective"},
        "summary": {"en": "More than one v=spf1 record is a permerror under "
                          "RFC 7208. Evaluating servers then discard the "
                          "entire SPF check and the protection falls away."},
        "recommendation": {"en": "Merge the records into a single one; take "
                                 "in several sending services via include:."},
    },
    "mail.spf.offen": {
        "title": {"en": "SPF does not end in -all or ~all"},
        "summary": {"en": {
            "fehlt": "Without a closing -all (reject) or ~all (mark as "
                     "suspicious), the record effectively permits every "
                     "sender. It looks like protection and is none.",
            "plus": "+all expressly allows any server to send in this "
                    "domain's name."}},
        "recommendation": {"en": "Close the record with -all, after a "
                                 "transitional period with ~all and evaluated "
                                 "DMARC reports."},
    },
    "mail.spf.ok": {
        "title": {"en": "SPF present and ending in {zeichen}all"},
        "summary": {"en": "The permitted sending routes are named."},
    },
    "mail.spf.lookups": {
        "title": {"en": "SPF exceeds the DNS lookup limit ({anzahl} of 10)"},
        "summary": {"en": "RFC 7208 allows at most ten lookups. Above that, "
                          "recipients discard the check as a permerror – the "
                          "record is there but no longer has any effect."},
        "recommendation": {"en": "Remove include: entries no longer in use, "
                                 "bundle several services into one shared "
                                 "record, or switch to fixed ip4:/ip6:."},
    },
    "mail.dmarc.missing": {
        "title": {"en": "No DMARC record"},
        "summary": {"en": "DMARC tells the recipient what should happen to "
                          "mail that fails SPF and DKIM. Without the record "
                          "the decision is left to each provider – as a rule: "
                          "deliver. That lets anyone send invoices and "
                          "password mails in your name."},
        "recommendation": {"en": "Start with \"v=DMARC1; p=none; "
                                 "rua=mailto:…\", evaluate the reports for a "
                                 "few weeks and then move up to p=quarantine "
                                 "and p=reject."},
        "manual_check": {"en": "The route to p=reject runs through evaluating "
                               "the rua reports. Jumping straight to reject "
                               "can cut off your own mail paths."},
    },
    "mail.dmarc": {
        "title": {"en": {
            "reject": "DMARC active with p=reject",
            "quarantine": "DMARC active, but only with p=quarantine",
            "none": "DMARC is set to p=none – it only observes"}},
        "summary": {"en": {
            "reject": "Forged mail is rejected.",
            "quarantine": "Forged mail lands in the spam folder but is "
                          "delivered. The step to p=reject is still missing.",
            "none": "p=none rejects nothing and sorts out nothing. The record "
                    "only collects reports – right as an interim step, "
                    "ineffective as a permanent state."}},
        "recommendation": {"en": {
            "quarantine": "After evaluating the reports, move to the next "
                          "level: none → quarantine → reject.",
            "none": "After evaluating the reports, move to the next level: "
                    "none → quarantine → reject."}},
    },
    "mail.dmarc.rua": {
        "title": {"en": "DMARC without a reporting address (rua)"},
        "summary": {"en": "Without rua no evaluations arrive. That makes it "
                          "impossible to establish who sends in the domain's "
                          "name – and the route to p=reject is flying blind."},
        "recommendation": {"en": "Add rua=mailto:dmarc@… and evaluate the "
                                 "reports."},
    },
    "mail.dkim.ok": {
        "title": {"en": "DKIM key found"},
        "summary": {"en": "Outgoing mail is signed; recipients can verify its "
                          "origin."},
    },
    "mail.dkim.unbekannt": {
        "title": {"en": "DKIM cannot be determined"},
        "summary": {"en": "No key was found under the common selectors. That "
                          "is no proof of missing DKIM: selectors are freely "
                          "chosen and cannot be listed in DNS."},
        "recommendation": {"en": "Check with the mail host whether DKIM is "
                                 "active and note the selector."},
        "manual_check": {"en": "Ask the mail provider for the selector and "
                               "verify the TXT record against it."},
    },
    "mail.dns.fehlt": {
        "title": {"en": "Email check skipped"},
        "summary": {"en": "SPF, DKIM and DMARC need DNS access (dnspython is "
                          "not installed)."},
    },
    "mail.mx.fehlt": {
        "title": {"en": "No MX record – the domain receives no mail"},
        "summary": {"en": "That is fine if no mailboxes are meant to be here. "
                          "SPF and DMARC remain necessary nonetheless: they "
                          "stop anyone from *sending* in the domain's name."},
    },
})

# --- TLS und Zertifikat (checks/tls.py) -------------------------------------
TEXTE.update({
    "sec.tls.verification_off": {
        "title": {"en": "Certificate validation disabled for this scan"},
        "summary": {"en": "The scan ran with --insecure. Statements about the "
                          "validity of the certificate chain are therefore "
                          "not dependable."},
    },
    "sec.tls.invalid_cert": {
        "title": {"en": "TLS certificate is invalid"},
        "summary": {"en": "Browsers show a security warning – a killer for "
                          "trust and conversion, business-critical for "
                          "shops."},
        "recommendation": {"en": "Check the certificate chain and host name, "
                                 "reissue the certificate (Let's Encrypt with "
                                 "auto-renewal, for instance)."},
    },
    "sec.tls.unreachable": {
        "title": {"en": "TLS check not possible"},
        "summary": {"en": "Connection to {host}:{port} failed."},
    },
    "sec.tls.expiry": {
        "title": {"en": {
            "abgelaufen": "TLS certificate has expired",
            "kuerze": "TLS certificate expires very soon",
            "bald": "TLS certificate expires soon",
            "ok": "TLS certificate valid"}},
        "summary": {"en": "Remaining validity: {tage} days (valid until "
                          "{bis})."},
        "recommendation": {"en": {
            "abgelaufen": "Set up automatic renewal (certbot/ACME) and "
                          "monitoring for remaining validity below 21 days.",
            "kuerze": "Set up automatic renewal (certbot/ACME) and monitoring "
                      "for remaining validity below 21 days.",
            "bald": "Set up automatic renewal (certbot/ACME) and monitoring "
                    "for remaining validity below 21 days."}},
    },
    "sec.tls.weak_protocol": {
        "title": {"en": "Outdated TLS protocol ({protokoll})"},
        "summary": {"en": "Old TLS versions are considered insecure and are "
                          "no longer accepted under PCI DSS."},
        "recommendation": {"en": "Allow only TLS 1.2 and 1.3."},
    },
    "sec.tls.protocol": {
        "title": {"en": "TLS protocol up to date ({protokoll})"},
        "summary": {"en": "Cipher: {cipher} ({bits} bit)"},
    },
    "sec.tls.legacy_enabled": {
        "title": {"en": "Outdated TLS versions are still enabled"},
        "summary": {"en": "The server accepts {versionen} – downgrade attacks "
                          "and a compliance breach (PCI DSS)."},
        "recommendation": {"en": "In nginx/Apache allow only `TLSv1.2 "
                                 "TLSv1.3`."},
    },
})

# --- Offen erreichbare Pfade (checks/exposure.py) ---------------------------
# Die Titel kommen aus den Tabellen im Modul; eine ID trifft dabei zwei Faelle
# (vorhanden ist bei security.txt gut, sonst schlecht) - deshalb Varianten.
def _offen(titel_en: str) -> dict:
    """Ein Pfad, der nicht offen sein sollte. Immer derselbe Aufbau."""
    return {
        "title": {"en": {"offen": titel_en}},
        "summary": {"en": {"offen": "`{pfad}` returns HTTP 200 with the "
                                    "expected content."}},
    }


TEXTE.update({
    "expo.git": _offen("Git repository publicly reachable"),
    "expo.env": _offen(".env file publicly reachable"),
    "expo.svn": _offen("SVN metadata public"),
    "expo.dsstore": _offen(".DS_Store public"),
    "expo.composer": _offen("composer.json publicly readable"),
    "expo.packagejson": _offen("package.json publicly readable"),
    "expo.phpinfo": _offen("phpinfo() publicly reachable"),
    "expo.serverstatus": _offen("Apache server-status public"),
    "expo.wpconfig.bak": _offen("Backup of wp-config.php reachable"),
    "expo.wpconfig.tilde": _offen("wp-config.php~ reachable"),
    "expo.wpconfig.txt": _offen("wp-config.txt reachable"),
    "expo.debuglog": _offen("WordPress debug.log public"),
    "expo.uploads_listing": _offen("Directory listing in /uploads/"),
    "expo.wp_users": _offen("User list through the WP REST API"),
    "expo.xmlrpc": _offen("XML-RPC active"),
    "expo.wp_readme": _offen("WordPress readme.html (reveals the version)"),
    "expo.wp_install": _offen("install.php reachable"),
    "expo.securitytxt": {
        "title": {"en": {"ok": "security.txt present"}},
        "summary": {"en": {"ok": "Good evidence of sound practice."}},
    },
    "expo.securitytxt.missing": {
        "title": {"en": "security.txt missing"},
        "summary": {"en": "Without /.well-known/security.txt, security "
                          "researchers have no defined route for reporting."},
        "recommendation": {"en": "Create `/.well-known/security.txt` with "
                                 "Contact, Policy and Expires fields "
                                 "(RFC 9116)."},
    },
    "expo.backup_archive": {
        "title": {"en": "Backup archive publicly downloadable"},
        "summary": {"en": "A publicly reachable backup typically contains "
                          "database credentials, customer data and the "
                          "complete source code."},
        "recommendation": {"en": "Remove the archive immediately, rotate "
                                 "credentials, check access logs for "
                                 "downloads."},
    },
})

# Die Empfehlungen zu den offenen Pfaden. Im Modul stehen sie in REMEDIATION;
# was dort fehlt, bekommt den allgemeinen Satz.
_EXPO_EMPFEHLUNG = {
    "expo.git": "Remove the `.git` directory from the web root or block it "
                "server-side (`location ~ /\\.git {{ deny all; }}`) and "
                "rotate every secret contained in the repository.",
    "expo.env": "Move `.env` out of the web root, block access to it and "
                "rotate **every** credential it contains immediately.",
    "expo.wp_users": "Block the REST API user endpoint for signed-out users "
                     "(`rest_endpoints` filter) – it makes targeted password "
                     "guessing harder.",
    "expo.xmlrpc": "Block xmlrpc.php unless it is needed for Jetpack or an "
                   "app.",
    "expo.debuglog": "Disable `WP_DEBUG_LOG` or place the log file outside "
                     "the web root, and delete the old file.",
    "expo.uploads_listing": "Switch off directory listing (`autoindex off;` / "
                            "`Options -Indexes`).",
}
for _id, _text in _EXPO_EMPFEHLUNG.items():
    TEXTE[_id]["recommendation"] = {"en": {"offen": _text}}
for _id in ("expo.svn", "expo.dsstore", "expo.composer", "expo.packagejson",
            "expo.phpinfo", "expo.serverstatus", "expo.wpconfig.bak",
            "expo.wpconfig.tilde", "expo.wpconfig.txt", "expo.wp_readme",
            "expo.wp_install"):
    TEXTE[_id]["recommendation"] = {"en": {
        "offen": "Block access to `{pfad}` server-side or remove the file."}}

# --- Barrierefreiheit (checks/accessibility.py) -----------------------------
TEXTE.update({
    "a11y.labels": {
        "title": {"en": "{anzahl} form fields without a label"},
        "summary": {"en": "Screen reader users are not told what to enter. On "
                          "checkout forms that is a conversion and compliance "
                          "problem (German Accessibility Act)."},
        "recommendation": {"en": "`<label for>` or `aria-label` for every "
                                 "input field."},
    },
    "a11y.landmarks": {
        "title": {"en": "No semantic landmarks"},
        "summary": {"en": "Without <main>, <nav>, <header>, <footer> there is "
                          "no quick navigation by screen reader."},
        "recommendation": {"en": "Use semantic HTML5 elements instead of "
                                 "generic <div>."},
    },
    "a11y.skiplink": {
        "title": {"en": "No skip link to the main content"},
        "summary": {"en": "Keyboard users have to work through the entire "
                          "navigation on every page view."},
        "recommendation": {"en": "Add a skip link to `#main` as the first "
                                 "focusable element."},
    },
    "a11y.heading_order": {
        "title": {"en": "Heading hierarchy with jumps"},
        "summary": {"en": "Skipped levels make orientation by screen reader "
                          "harder and also confuse AI parsers."},
        "recommendation": {"en": "Use levels without gaps; handle appearance "
                                 "in CSS."},
    },
    "a11y.tabindex": {
        "title": {"en": "{anzahl} elements with a positive tabindex"},
        "summary": {"en": "Positive tabindex values destroy the natural tab "
                          "order."},
        "recommendation": {"en": "Use only `tabindex=\"0\"` or `-1`."},
    },
    "a11y.statement": {
        "title": {"en": "No accessibility statement found"},
        "summary": {"en": "B2C online shops in Germany have been subject to "
                          "the Accessibility Strengthening Act (BFSG) since "
                          "28 June 2025 and need, among other things, an "
                          "accessibility statement."},
        "recommendation": {"en": "Publish an accessibility statement with its "
                                 "date, level of conformance, known "
                                 "limitations and a feedback mechanism, and "
                                 "link it in the footer."},
    },
})

# --- Datenschutz (checks/privacy.py) ----------------------------------------
TEXTE.update({
    "privacy.no_consent": {
        "title": {"en": "Tracking services without a recognisable consent "
                        "management tool"},
        "summary": {"en": "Services requiring consent are loaded without any "
                          "recognisable consent tool. Under § 25 TDDDG and "
                          "the GDPR that is actionable in Germany."},
        "recommendation": {"en": "Use a consent management platform and load "
                                 "scripts only after consent has been given "
                                 "(Consent Mode v2 or blocking tag "
                                 "management)."},
    },
    "privacy.consent_present": {
        "title": {"en": "Consent tool detected – please check pre-loading "
                        "manually"},
        "summary": {"en": "A consent tool is embedded. Whether trackers "
                          "really load only after consent can be established "
                          "reliably only in the browser with a network "
                          "trace."},
        "recommendation": {"en": "Check in a private window with the network "
                                 "panel open which requests happen before "
                                 "consent."},
    },
    "privacy.google_fonts": {
        "title": {"en": "Google Fonts are loaded externally"},
        "summary": {"en": "Embedding them externally transmits visitors' IP "
                          "addresses to Google – the subject of numerous "
                          "warning letters in Germany (Munich Regional Court "
                          "I, 3 O 17493/20)."},
        "recommendation": {"en": "Host the fonts locally (self-hosted WOFF2) "
                                 "and remove the external references."},
    },
    "privacy.youtube": {
        "title": {"en": "YouTube embed without privacy-enhanced mode"},
        "summary": {"en": "youtube.com/embed sets cookies before any "
                          "interaction."},
        "recommendation": {"en": "Use `youtube-nocookie.com` or a two-click "
                                 "solution."},
    },
    "privacy.transfer.undocumented": {
        "title": {"en": {
            "dokumentiert": "Third-country transfers documented",
            "ungeklaert": "Possible third-country transfers – scope "
                          "unresolved",
            "ohne_nachweis": "Possible third-country transfers without "
                             "evidence on file ({anzahl} providers)"}},
        "summary": {"en": "Services are embedded whose providers are "
                          "typically seated outside the EEA. Whether a "
                          "transfer actually takes place, and whether it is "
                          "covered by an adequacy decision or by standard "
                          "contractual clauses plus a transfer impact "
                          "assessment, cannot be derived from a request."},
        "recommendation": {"en": "Clarify the transfer basis per provider, "
                                 "conclude SCCs, carry out a TIA and state it "
                                 "in the privacy policy. Alternatively switch "
                                 "to EU hosting or local embedding."},
        "manual_check": {"en": "Check the contractual position per provider: "
                               "adequacy decision, SCC module, "
                               "sub-processors, supplementary measures."},
    },
    "privacy.dpia.trigger": {
        "title": {"en": {
            "vorhanden": "Indicators for a data protection impact assessment "
                         "– DPIA on file",
            "fehlt": "Indicators for a data protection impact assessment – no "
                     "DPIA on file"}},
        "summary": {"en": "Where processing is likely to result in a high "
                          "risk to the rights and freedoms of natural "
                          "persons, a DPIA under Art. 35 GDPR must be carried "
                          "out before processing. The following indicators "
                          "were detected – the threshold decision itself is a "
                          "matter of professional judgement."},
        "recommendation": {"en": "Document the threshold analysis; where "
                                 "required, complete the DPIA before "
                                 "processing."},
        "manual_check": {"en": "Threshold analysis by the data protection "
                               "function; consult the supervisory authority "
                               "if a high residual risk remains."},
    },
})

FELDER = ("title", "summary", "recommendation", "manual_check")


def text(befund, feld: str, sprache: str = "de") -> str:
    """Der Text eines Befundfelds in der gewünschten Sprache.

    Ohne Eintrag kommt der deutsche Text zurück. Lieber ein deutscher Satz
    im englischen Bericht als eine Lücke – und `fehlende()` findet ihn.
    """
    deutsch = getattr(befund, feld, "") or ""
    if sprache != "en":
        return deutsch
    eintrag = TEXTE.get(befund.id, {}).get(feld, {}).get("en")
    werte = getattr(befund, "werte", None) or {}
    # Manche Befunde haben je nach Lage einen anderen Text – mail.dmarc etwa
    # sagt bei p=reject etwas anderes als bei p=none. Das ist keine
    # Platzhalterfrage, sondern eine Variantenfrage: Der Eintrag ist dann
    # ein Woerterbuch, und `werte["variante"]` waehlt aus. Eine eigene ID je
    # Variante waere die Alternative gewesen, haette aber den Vergleich
    # zweier Laeufe gebrochen, der auf stabilen IDs beruht.
    if isinstance(eintrag, dict):
        eintrag = eintrag.get(str(werte.get("variante", "")))
    if not eintrag:
        return deutsch
    try:
        return eintrag.format(**werte) if "{" in eintrag else eintrag
    except (KeyError, IndexError):
        # Ein Platzhalter ohne Wert waere schlimmer als der deutsche Satz:
        # Er stuende roh im Bericht. Das faellt beim Testen auf.
        return deutsch


def fehlende(befunde) -> list[str]:
    """Welche Befund-IDs noch keine englische Fassung haben.

    Damit laesst sich pruefen, ob ein Bericht vollstaendig uebersetzt ist,
    ohne ihn zu lesen.
    """
    offen = []
    for b in befunde:
        eintrag = TEXTE.get(b.id, {})
        werte = getattr(b, "werte", None) or {}
        for feld in FELDER:
            if not getattr(b, feld, ""):
                continue
            englisch = eintrag.get(feld, {}).get("en")
            if isinstance(englisch, dict):
                englisch = englisch.get(str(werte.get("variante", "")))
            if not englisch:
                offen.append(f"{b.id}.{feld}")
    return offen
