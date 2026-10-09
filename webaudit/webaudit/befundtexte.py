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
            "none": "DMARC is set to p=none – it only observes",
            "none_ohne_rua": "DMARC is set to p=none without a reporting address"}},
        "summary": {"en": {
            "reject": "Forged mail is rejected.",
            "quarantine": "Forged mail lands in the spam folder but is "
                          "delivered. The step to p=reject is still missing.",
            "none": "p=none rejects nothing and sorts out nothing. The record "
                    "only collects reports – right as an interim step, "
                    "ineffective as a permanent state.",
            "none_ohne_rua": "p=none without rua: neither protection nor "
                             "reports. The record rejects no forged mail, and "
                             "with no reporting address no evaluations arrive "
                             "either. It is therefore ineffective."}},
        "recommendation": {"en": {
            "quarantine": "After evaluating the reports, move to the next "
                          "level: none → quarantine → reject.",
            "none": "After evaluating the reports, move to the next level: "
                    "none → quarantine → reject.",
            "none_ohne_rua": "Add rua=mailto:…, evaluate the reports for two "
                             "to four weeks, then move to p=quarantine and "
                             "p=reject."}},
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
    "expo.wp_readme": {
        "title": {"en": {"offen": "WordPress readme.html reveals the version ({version})",
                         "erkennbar": "WordPress recognisable (readme.html reachable)"}},
        "summary": {"en": {"offen": "`{pfad}` names the installed WordPress "
                                    "version. That makes targeted attacks on "
                                    "known flaws easier.",
                           "erkennbar": "`{pfad}` is reachable but names no "
                                        "version. It only shows that WordPress "
                                        "is in use – the paths of every page "
                                        "reveal that too."}},
    },
    "expo.wp_install": {
        "title": {"en": {
            "formular": "WordPress installation form publicly reachable",
            "installiert": "install.php reachable (shows “already installed”)"}},
        "summary": {"en": {
            "formular": "Anyone visiting the page can complete the installation "
                        "and take over the website with their own database and "
                        "administrator.",
            "installiert": "The file only reports that WordPress is already "
                           "installed. It is not an entry point; it merely "
                           "reveals that WordPress is running."}},
        "recommendation": {"en": {
            "formular": "Complete the installation immediately or block "
                        "`/wp-admin/install.php`; check whether the site has "
                        "already been taken over.",
            "installiert": "Optionally block `{pfad}` in the server "
                           "configuration."}},
    },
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
            "expo.wpconfig.tilde", "expo.wpconfig.txt"):
    TEXTE[_id]["recommendation"] = {"en": {
        "offen": "Block access to `{pfad}` server-side or remove the file."}}

# --- Barrierefreiheit (checks/accessibility.py) -----------------------------
TEXTE.update({
    "a11y.labels": {
        "title": {"en": "{anzahl} form fields without a label"},
        "summary": {"en": {
            "shop": "Screen reader users are not told what to enter. On "
                    "checkout forms that is a conversion and compliance "
                    "problem (German Accessibility Act).",
            "allgemein": "Screen reader users are not told what to enter."}},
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
        "recommendation": {"en": "{massnahme_en}"},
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

# --- Consent (checks/consent.py) --------------------------------------------
TEXTE.update({
    "consent.pre_consent_tracking": {
        "title": {"en": "Services requiring consent load before consent"},
        "summary": {"en": "On a call with a fresh session – that is, without "
                          "any consent – information is already stored on the "
                          "device or services requiring consent are embedded. "
                          "§ 25 TDDDG requires prior consent for this as a "
                          "rule; the exception applies only to strictly "
                          "necessary functions."},
        "recommendation": {"en": "Block all scripts and cookies that are not "
                                 "strictly necessary until consent is given – "
                                 "most reliably through a CMP with real "
                                 "up-front blocking, not merely deletion "
                                 "afterwards."},
        "manual_check": {"en": "Check per service whether it is strictly "
                               "necessary for the service expressly "
                               "requested. Additionally verify in the browser "
                               "with a network trace what is loaded after the "
                               "page is built."},
    },
    "consent.unclassified_cookies": {
        "title": {"en": "{anzahl} cookies without a recognisable "
                        "classification"},
        "summary": {"en": "These cookies are set before any consent and "
                          "cannot be classified from their name either as "
                          "technically necessary or as requiring consent."},
        "recommendation": {"en": "Document purpose, retention and necessity "
                                 "per cookie and list them in the cookie "
                                 "register."},
        "manual_check": {"en": "Settle purpose and necessity per cookie with "
                               "the department concerned – the name alone "
                               "carries no legal decision."},
    },
    "consent.matomo_cookielos": {
        "title": {"en": "Audience measurement without a consent requirement"},
        "summary": {"en": "Matomo was detected in cookie-free mode "
                          "(`disableCookies`), and no tracking cookie was set "
                          "on the first call. Nothing is therefore stored on "
                          "or read from the device – § 25 TDDDG does not "
                          "apply and no consent banner is required. The basis "
                          "for the processing remains Art. 6 (1) (f) GDPR, "
                          "and the measurement belongs in the privacy "
                          "policy."},
    },
    "consent.missing_cmp": {
        "title": {"en": "Services requiring consent without any consent "
                        "prompt"},
        "summary": {"en": "Services requiring consent were detected, but no "
                          "consent management. There can therefore be no "
                          "valid consent."},
        "recommendation": {"en": "Introduce a consent management platform "
                                 "with up-front blocking and log the "
                                 "consents."},
    },
    "consent.cmp_detected": {
        "title": {"en": "Consent tool detected: {tools}"},
        "summary": {"en": {
            "mit_blocking": "A consent management tool is embedded. {anzahl} "
                            "services are recognisably blocked up front.",
            "ohne_blocking": "A consent management tool is embedded."}},
        "manual_check": {"en": "Check in a private window with the network "
                               "tab open which requests actually happen "
                               "before consent, on rejection and after "
                               "agreement."},
    },
    "consent.no_reject": {
        "title": {"en": "No equivalent way to reject is recognisable"},
        "summary": {"en": "The banner as delivered offers agreement but no "
                          "equally prominent rejection. Consent is only "
                          "freely given if rejecting is as easy as "
                          "agreeing."},
        "recommendation": {"en": "“Reject all” on the first level, visually "
                                 "equivalent to the agree button."},
        "manual_check": {"en": "Look at the banner in the browser – many CMPs "
                               "render the buttons only via JavaScript. "
                               "Document the result."},
    },
    "consent.preselected": {
        "title": {"en": "Indication of pre-selected consent"},
        "summary": {"en": "There are indications that consent categories are "
                          "pre-set to agreement. Pre-selected agreement is "
                          "not valid consent."},
        "recommendation": {"en": "Disable all non-necessary categories by "
                                 "default; preset Consent Mode to 'denied'."},
        "manual_check": {"en": "Open the banner in the browser and check "
                               "whether any toggles are switched on in "
                               "advance."},
    },
    "consent.no_withdraw": {
        "title": {"en": "No permanent way to withdraw consent"},
        "summary": {"en": "Withdrawal must be as easy as giving consent. No "
                          "permanently reachable link (in the footer, for "
                          "instance) was found."},
        "recommendation": {"en": "A “cookie settings” link in the footer of "
                                 "every page that reopens the consent "
                                 "banner."},
    },
    "consent.no_proof": {
        "title": {"en": "No record of the consents given"},
        "summary": {"en": "The controller must be able to demonstrate that "
                          "consent was given. No consent log was placed on "
                          "file as evidence."},
        "recommendation": {"en": "Store consent receipts with time, purposes "
                                 "or categories, policy version and "
                                 "identifier in an audit-proof way, and keep "
                                 "them exportable."},
        "manual_check": {"en": "Request an export of a consent log and check "
                               "it by sampling."},
    },
})

# --- Pflichtangaben (checks/legal.py) ---------------------------------------
TEXTE.update({
    "legal.imprint.missing": {
        "title": {"en": "No legal notice linked"},
        "summary": {"en": "§ 5 DDG requires commercial digital services to "
                          "provide provider information that is easily "
                          "recognisable, directly accessible and constantly "
                          "available."},
        "recommendation": {"en": "Create a legal notice and link it in the "
                                 "footer of every page."},
        "manual_check": {"en": "For purely private, non-commercial offerings "
                               "the duty may not apply – clarify the scope."},
    },
    "legal.imprint.incomplete": {
        "title": {"en": "Legal notice incomplete ({anzahl} mandatory details "
                        "missing)"},
        "summary": {"en": "Not all the details expected under § 5 DDG were "
                          "found in the legal notice."},
        "recommendation": {"en": "Add the missing mandatory details; for "
                                 "registered companies also the register and "
                                 "registration number and, where applicable, "
                                 "the VAT ID."},
        "manual_check": {"en": "Check the details against commercial register "
                               "or trade data; the text patterns can fail "
                               "with unusual formatting."},
    },
    "legal.imprint.ok": {
        "title": {"en": "Legal notice present and formally complete"},
        "summary": {"en": "All mandatory details checked were found "
                          "(HTTP {status})."},
        "manual_check": {"en": "Check factual accuracy against register "
                               "data."},
    },
    "legal.imprint.not_linked_home": {
        "title": {"en": "Legal notice not linked from the home page"},
        "summary": {"en": "“Directly accessible” means in practice: reachable "
                          "from every page within at most two clicks."},
        "recommendation": {"en": "Output the footer link on all pages."},
    },
    "legal.privacy_policy.missing": {
        "title": {"en": "No privacy policy found"},
        "summary": {"en": "Without a privacy policy the information duties "
                          "under Art. 13 GDPR are not met – merely delivering "
                          "the page processes personal data (the IP "
                          "address)."},
        "recommendation": {"en": "Create a privacy policy and link it on "
                                 "every page."},
    },
    "legal.privacy_policy.incomplete": {
        "title": {"en": "Privacy policy incomplete ({anzahl} mandatory "
                        "contents)"},
        "summary": {"en": "Not all the information required under Art. 13 "
                          "GDPR was found."},
        "recommendation": {"en": "Add the missing sections: controller, "
                                 "purposes, legal bases, recipients, "
                                 "third-country transfers, retention, data "
                                 "subject rights, right to complain."},
        "manual_check": {"en": "Have intelligibility and factual accuracy "
                               "checked legally; the text search only "
                               "recognises keywords."},
    },
    "legal.privacy_policy.ok": {
        "title": {"en": "Privacy policy formally covers the mandatory "
                        "contents"},
        "summary": {"en": "All sections checked under Art. 13 GDPR were "
                          "found."},
        "manual_check": {"en": "Check factual accuracy and currency."},
    },
    "legal.vendor_disclosure_gap": {
        "title": {"en": "{anzahl} embedded services not named in the privacy "
                        "policy"},
        "summary": {"en": "These third-party providers are embedded "
                          "technically but do not appear in the text of the "
                          "privacy policy. Every recipient of personal data "
                          "must be reflected there."},
        "recommendation": {"en": "Add the services actually in use to the "
                                 "privacy policy and the record of processing "
                                 "activities – or remove the services."},
        "manual_check": {"en": "Check whether the service receives personal "
                               "data and under what name it is listed in the "
                               "policy (the brand name may differ)."},
    },
    "privacy.dsar_contact": {
        "title": {"en": "No route of contact for data subject rights "
                        "recognisable"},
        "summary": {"en": "Data subjects must be able to exercise their "
                          "rights easily."},
        "recommendation": {"en": "State a concrete route of contact (email or "
                                 "form) for access, erasure and objection."},
        "manual_check": {"en": "Test the process behind the contact route: "
                               "deadlines, identity check, export, forwarding "
                               "to downstream systems."},
    },
})

# --- Mobile Nutzbarkeit (checks/mobile.py) ----------------------------------
TEXTE.update({
    "mobile.viewport.breite": {
        "title": {"en": "Viewport without width=device-width"},
        "summary": {"en": "A fixed viewport width does not adapt to the "
                          "device width; on narrow devices this produces "
                          "horizontal scrolling."},
        "recommendation": {"en": "Set width=device-width."},
    },
    "mobile.viewport.zoom": {
        "title": {"en": "Zoom is suppressed ({grund})"},
        "summary": {"en": {
            "shop": "Anyone with poor eyesight cannot enlarge the page. WCAG "
                    "2.1 requires at least 200 % under 1.4.4 – since the German "
                    "Accessibility Act that is a legal duty for B2C shops, not "
                    "merely a recommendation. iOS now ignores the lock, "
                    "Android does not.",
            "allgemein": "Anyone with poor eyesight cannot enlarge the page. "
                         "WCAG 2.1 requires at least 200 % under 1.4.4. iOS "
                         "now ignores the lock, Android does not."}},
        "recommendation": {"en": "Delete user-scalable and maximum-scale "
                                 "entirely. If the layout breaks when zoomed, "
                                 "the layout is the problem, not the zoom."},
    },
    "mobile.feste_breite": {
        "title": {"en": "{anzahl} elements with a fixed width above "
                        "{breite} px"},
        "summary": {"en": "Fixed pixel widths do not adapt to narrow devices. "
                          "The consequence is horizontal scrolling – the "
                          "visitor pushes the page back and forth to finish "
                          "reading a sentence."},
        "recommendation": {"en": "max-width instead of width, percentage or "
                                 "rem values, and tables inside a container "
                                 "with overflow-x:auto."},
        "manual_check": {"en": "View the page at 320 px width and check "
                               "whether horizontal scrolling is needed."},
    },
    "mobile.tastatur": {
        "title": {"en": "{anzahl} input fields open the wrong keyboard"},
        "summary": {"en": "On a phone the field type determines the keyboard. "
                          "Typing a phone number on the letter keyboard costs "
                          "time and produces mistakes – in the checkout it "
                          "costs orders."},
        "recommendation": {"en": "Set type=\"email\", type=\"tel\", "
                                 "type=\"url\" or inputmode=\"numeric\" and "
                                 "add autocomplete."},
    },
    "mobile.schriftgroesse": {
        "title": {"en": "Base font size below 16 px"},
        "summary": {"en": "Below 16 px iOS zooms in automatically when an "
                          "input field is tapped and does not return – the "
                          "visitor is left in a shifted page. Body text below "
                          "16 px is also hard to read on small devices."},
        "recommendation": {"en": "Set the base font to 16 px (1 rem), smaller "
                                 "sizes only for secondary details."},
    },
    "mobile.ok": {
        "title": {"en": "No mobile shortcomings found in the markup"},
        "summary": {"en": "Viewport, widths and input fields are in order. "
                          "Tap targets and the actual layout cannot be "
                          "measured without a browser – the Lighthouse values "
                          "and the field data under Performance cover "
                          "those."},
    },
})

# --- KI-Systeme (checks/ai_systems.py) --------------------------------------
# Der Helfer `control` haengt bei vorhandenem Nachweis einen Zusatz an den
# Titel; deshalb tragen alle Titel hier zwei Varianten.
def _kontrolle(titel_en: str, summary_en: str, empfehlung_en: str,
               manuell_en: str) -> dict:
    return {
        "title": {"en": {"offen": titel_en,
                         "nachgewiesen": titel_en + " – evidence on file"}},
        "summary": {"en": summary_en},
        "recommendation": {"en": {"offen": empfehlung_en}},
        "manual_check": {"en": {"offen": manuell_en}},
    }


TEXTE.update({
    "ai.provenance.missing": _kontrolle(
        "Model and prompt provenance not demonstrated",
        "Every production AI instance must be uniquely identifiable: "
        "provider, model family, specific version or snapshot, region, "
        "system prompt version, retrieval index version and active tools. "
        "Without these details, reproducible tests, incident response and "
        "change management are impossible.",
        "Maintain an AI BOM or model inventory; in the deployment manifest "
        "use an immutable version reference instead of an alias such as "
        "`latest`.",
        "Confirm the version reference in the deployment manifest and check "
        "that it is not an alias."),
    "ai.classification.missing": _kontrolle(
        "No AI Act classification per AI function",
        "For every AI function, role (provider/deployer) and risk class must "
        "be determined. Prohibitions have applied since 2 February 2025, "
        "GPAI duties since 2 August 2025, and general application including "
        "transparency duties since 2 August 2026. The high-risk duties were "
        "postponed by the AI Omnibus (Regulation 2026/1744) to 2 December "
        "2027 (Annex III) and 2 August 2028 (Annex I products) – engineering "
        "requirements should nonetheless be planned for now.",
        "Draw up a classification memo per AI function and keep it under "
        "version control.",
        "Have the classification reviewed by the legal function."),
    "ai.dlp.unverified": _kontrolle(
        "Data minimisation at the provider boundary unverified",
        "AI does not suspend data minimisation. What must be checked with "
        "test data (canary values) is which personal data, tokens or secrets "
        "actually cross the boundary to the model provider.",
        "Redact before the provider call: PII detection, pseudonymisation, an "
        "allowlist of permitted fields; limit retention at the provider "
        "contractually.",
        "Run canary values through the system and check the provider logs."),
    "ai.injection.unprotected": _kontrolle(
        "Prompt injection resistance not demonstrated",
        "Indirect prompt injection through web pages, PDFs, RAG documents, "
        "tool output or memory is regarded as an inherent weakness of "
        "application-integrated language models. What matters is the "
        "architecture: a model output must never count as an authorisation "
        "decision.",
        "Define trust boundaries, treat foreign content as untrusted, keep "
        "authorisation strictly server-side, put a red-team suite in CI.",
        "Run an injection suite against the live system and document the "
        "result."),
    "ai.output.unvalidated": _kontrolle(
        "Handling of model output not demonstrated",
        "Model output is untrusted input. It must not be interpreted "
        "unchecked as HTML, SQL, a shell command, a template, a URL, an API "
        "call or code.",
        "Context-sensitive escaping and structural validation (schema) of all "
        "output; markdown rendering with an allowlist; no javascript: links.",
        "Check per output path how the value is interpreted."),
    "ai.logging.insufficient": _kontrolle(
        "AI logging and traceability unresolved",
        "Logging must make incidents reconstructable but must not become an "
        "uncontrolled copy of every personal prompt. Data minimisation and "
        "storage limitation apply to observability too.",
        "Structured, data-minimising traces: time, request ID, pseudonymous "
        "tenant ID, model and prompt version, policy version, tool calls, "
        "safety decision, classification of input and output – instead of the "
        "raw prompt with credentials and health data.",
        "Inspect a sample of the logs for personal data."),
    "ai.oversight.missing": _kontrolle(
        "Human oversight not demonstrated",
        "Where AI results affect people, defined review and override points, "
        "qualified oversight and – for solely automated decisions with "
        "significant effect – the additional requirements of Art. 22 GDPR are "
        "needed.",
        "Define a decision policy, an escalation path, an override function "
        "and logging of human interventions.",
        "Confirm the escalation path with the responsible team."),
    "ai.vendor.unassessed": _kontrolle(
        "AI supplier risk not assessed",
        "An external AI provider is at once a security, data protection, "
        "availability, supply chain and possibly third-country risk. Where "
        "NIS2 applies, supply chain security is expressly part of the set of "
        "measures.",
        "A vendor dossier per provider: regions, sub-processors, retention, "
        "training on customer data, security assurance, incident SLA, model "
        "versioning, deletion, exit strategy, data export.",
        "Request the dossier from the provider and check it for "
        "completeness."),
    "ai.change_management.missing": _kontrolle(
        "No release gate for model changes",
        "A model change can alter security and response behaviour without a "
        "single line of website code changing. Model updates are therefore to "
        "be treated like software releases.",
        "A release gate: provenance check, privacy regression, prompt "
        "injection suite, safety eval, quality regression, authorisation and "
        "tool tests, a red-team subset, human sign-off, canary, monitored "
        "rollout.",
        "Confirm that the gate is actually run before a model change."),
})

# --- Authentifizierung und Zugriff (checks/authn.py) ------------------------
TEXTE.update({
    "auth.login.not_found": {
        "title": {"en": "Scope says accounts exist, but no sign-in surface "
                        "was found"},
        "summary": {"en": "The sign-in may sit behind another domain, an SSO, "
                          "or may not be publicly reachable."},
        "recommendation": {"en": "Name the sign-in URL for the audit so that "
                                 "authentication and session can be "
                                 "checked."},
        "manual_check": {"en": "Provide the login URL and a test account."},
    },
    "auth.admin.no_mfa": {
        "title": {"en": "No second factor recognisable"},
        "summary": {"en": {
            "allgemein": "Nothing on the sign-in pages found points to a "
                         "second factor. There is no blanket 2FA duty for "
                         "customer accounts – for entities subject to NIS2, "
                         "however, § 30 BSIG expressly names multi-factor or "
                         "continuous authentication. For privileged access "
                         "MFA is state of the art in any case.",
            "nis2": "Nothing on the sign-in pages found points to a second "
                    "factor. There is no blanket 2FA duty for customer "
                    "accounts – for entities subject to NIS2, however, § 30 "
                    "BSIG expressly names multi-factor or continuous "
                    "authentication. For privileged access MFA is state of "
                    "the art in any case. NIS2 duty per scope: yes."}},
        "recommendation": {"en": "Make phishing-resistant MFA "
                                 "(WebAuthn/passkey) mandatory at least for "
                                 "administrators and privileged roles; TOTP "
                                 "as a fallback."},
        "manual_check": {"en": "Check whether MFA is only requested after the "
                               "first factor – then it is not visible in the "
                               "HTML. Also check whether recovery bypasses "
                               "the second factor."},
    },
    "auth.mfa.detected": {
        "title": {"en": "Second factor recognisable: {methoden}"},
        "summary": {"en": {
            "stark": "Indications of a second factor found.",
            "schwach": "Indications of a second factor found. No "
                       "phishing-resistant method (WebAuthn/passkey) was "
                       "detected – TOTP and SMS do not protect against "
                       "real-time phishing."}},
        "recommendation": {"en": {
            "schwach": "Add WebAuthn/passkeys and make them mandatory for "
                       "administrators."}},
        "manual_check": {"en": "Check the recovery path: “forgot password” "
                               "must not bypass the second factor."},
    },
    "auth.mfa.sms_only": {
        "title": {"en": "SMS as the only second factor"},
        "summary": {"en": "SMS codes are not effective against SIM swapping "
                          "and real-time phishing and are not sufficient for "
                          "privileged access."},
        "recommendation": {"en": "Offer WebAuthn/passkey or at least TOTP."},
    },
    "auth.login.insecure_action": {
        "title": {"en": "Sign-in form posts to an HTTP endpoint"},
        "summary": {"en": "Credentials leave the encrypted channel."},
        "recommendation": {"en": "Switch the form action to HTTPS."},
    },
    "auth.password.autocomplete_off": {
        "title": {"en": "Password field blocks password managers"},
        "summary": {"en": "`autocomplete=\"off\"` makes password managers "
                          "harder to use and in practice leads to weaker, "
                          "reused passwords."},
        "recommendation": {"en": "Use `autocomplete=\"current-password\"` or "
                                 "`new-password`."},
    },
    "auth.password.maxlength": {
        "title": {"en": "Password length limited to {laenge} characters"},
        "summary": {"en": "Short maximum lengths prevent passphrases and "
                          "often point to insecure storage."},
        "recommendation": {"en": "Allow at least 64 characters, with no "
                                 "artificial character-class rules."},
    },
    "auth.session.cookie_flags": {
        "title": {"en": "Session cookie without {fehlend}"},
        "summary": {"en": "Session cookies without these attributes are "
                          "directly exploitable through XSS or cross-site "
                          "requests."},
        "recommendation": {"en": "Set Secure, HttpOnly and SameSite=Lax."},
    },
    "auth.session.rotation": {
        "title": {"en": "Session rotation and logout not automatically "
                        "verifiable"},
        "summary": {"en": "Whether the session ID rotates after login, "
                          "whether logout invalidates server-side and whether "
                          "rate limits bite against credential stuffing can "
                          "only be verified with a test account."},
        "recommendation": {"en": "Provide a test account and carry out the "
                                 "checks in an authenticated run."},
        "manual_check": {"en": "1) Compare the session ID before and after "
                               "login. 2) Reuse the old session after logout. "
                               "3) Test session fixation. 4) 20 failed "
                               "attempts: does a rate limit bite? 5) Does a "
                               "password reset invalidate existing "
                               "sessions?"},
    },
    "auth.oauth.weak_parameters": {
        "title": {"en": "OAuth/OIDC flow does not match the current security "
                        "BCP"},
        "summary": {"en": "RFC 9700 (OAuth 2.0 Security Best Current "
                          "Practice) requires authorization code with PKCE, "
                          "state and exact redirect URIs, and dispenses with "
                          "the implicit and password grants."},
        "recommendation": {"en": "Authorization code flow with PKCE, state "
                                 "and – for OIDC – nonce; never tokens in the "
                                 "URL; short token lifetimes; exact matching "
                                 "of redirect URIs."},
        "manual_check": {"en": "Verify the client configuration in the IdP – "
                               "a full assessment needs insight into the "
                               "server-side configuration (white box)."},
    },
    "auth.oauth.detected": {
        "title": {"en": "OAuth/OIDC flow detected"},
        "summary": {"en": "The visible parameters are unremarkable. OAuth is "
                          "an authorisation, not an authentication method – "
                          "an OIDC connection is no substitute for MFA."},
        "manual_check": {"en": "Check the client configuration in the IdP "
                               "(grant types, redirect URIs, token lifetimes, "
                               "revocation)."},
    },
    "auth.admin.exposed_no_protection": {
        "title": {"en": "Administration interface reachable from the internet "
                        "({anzahl} paths)"},
        "summary": {"en": "A publicly reachable administration is exposed to "
                          "continuous automated password guessing. Without an "
                          "additional layer of protection, a single weak "
                          "password suffices for a complete takeover."},
        "recommendation": {"en": "Restrict access to known networks or a VPN, "
                                 "and add MFA, rate limiting and alerting on "
                                 "failed attempts."},
        "manual_check": {"en": "Is the reachability required for business "
                               "reasons? If so: mandatory MFA, an IP "
                               "allowlist or VPN, monitoring."},
    },
})

# --- Scope-Fragen (checks/scope_gates.py) -----------------------------------
TEXTE.update({
    "dsa.scope.unknown": {
        "title": {"en": "DSA role not clarified"},
        "summary": {"en": "The Digital Services Act does not apply "
                          "automatically to every company website. It "
                          "addresses intermediary, hosting and platform "
                          "services – marketplaces, social networks or review "
                          "platforms, for instance. A purely first-party "
                          "presence usually does not fall under it."},
        "recommendation": {"en": "Answer the scope question `dsa_rolle`: is "
                                 "third-party content stored or publicly "
                                 "disseminated?"},
        "manual_check": {"en": "Determine the service category: pure "
                               "intermediary, hosting, online platform or – "
                               "from 45 million monthly EU users plus "
                               "designation – VLOP/VLOSE."},
    },
    "dsa.elements.ok": {
        "title": {"en": "Reporting route and contact point are findable on "
                        "the site"},
        "summary": {"en": "Both entry points required by Art. 11 and Art. 16 "
                          "DSA are recognisable in the page content. What is "
                          "checked is findability, not the quality of the "
                          "procedure behind it."},
        "manual_check": {"en": "Check the procedure behind it: acknowledgement "
                               "of receipt, processing deadline, reasoned "
                               "decision under Art. 17 DSA and complaint "
                               "handling under Art. 20."},
    },
    "dsa.transparency.manual": {
        "title": {"en": "DSA transparency duties can only be checked "
                        "internally"},
        "summary": {"en": "Art. 14 requires intelligible terms on moderation "
                          "and the algorithmic procedures used, Art. 15 an "
                          "annual transparency report, Art. 17 a statement of "
                          "reasons for every content restriction. Whether "
                          "these duties are met cannot be established from "
                          "outside."},
        "recommendation": {"en": "Provide a terms section on moderation, a "
                                 "transparency report and templates for "
                                 "statements of reasons, and link them in the "
                                 "scope file under `evidence.dsa_prozess`."},
        "manual_check": {"en": "Ask for the latest transparency report and "
                               "the version of the terms; check the "
                               "publication date."},
    },
    "dsa.notice_action.missing": {
        "title": {"en": "No notice-and-action procedure recognisable"},
        "summary": {"en": "Hosting services must offer an easily accessible "
                          "procedure for reporting allegedly illegal "
                          "content."},
        "recommendation": {"en": "Set up a notice-and-action form and "
                                 "document the acknowledgement and handling "
                                 "process."},
        "manual_check": {"en": "Check the process behind the form: deadlines, "
                               "documentation of decisions, statement of "
                               "reasons to the person affected."},
    },
    "dsa.contact_point.missing": {
        "title": {"en": "No designated contact point for authorities and "
                        "users"},
        "summary": {"en": "The DSA requires intermediary services to "
                          "designate contact points and – for providers "
                          "outside the EU – a legal representative."},
        "recommendation": {"en": "Designate and publish contact points."},
    },
    "dsa.minors.profiling": {
        "title": {"en": "Advertising and profiling towards minors"},
        "summary": {"en": "Online platforms must not serve advertising based "
                          "on profiling to minors; further restrictions apply "
                          "to sensitive data. Dark patterns are prohibited "
                          "too."},
        "recommendation": {"en": "Exclude profile-based advertising for "
                                 "minors technically and document the "
                                 "implementation."},
        "manual_check": {"en": "Check the age and data model: how is minority "
                               "recognised and how does it affect ad "
                               "targeting?"},
    },
    "nis2.scope.unknown": {
        "title": {"en": "NIS2/BSIG classification not clarified"},
        "summary": {"en": "The German NIS2 implementation act has been in "
                          "force since 6 December 2025. Whether the "
                          "organisation counts as an essential or important "
                          "entity depends on sector, size and turnover – and "
                          "decides whether the set of measures in § 30 BSIG "
                          "is binding (including MFA, supply chain security "
                          "and a duty to provide evidence)."},
        "recommendation": {"en": "Check and document the classification "
                                 "against the annexes of the BSIG; if "
                                 "covered, do not forget to register."},
        "manual_check": {"en": "Check sector, headcount and turnover against "
                               "the thresholds; also assess indirect coverage "
                               "through the supply chain."},
    },
    "a11y.bfsg.scope_unknown": {
        "title": {"en": "Applicability of the Accessibility Act not "
                        "clarified"},
        "summary": {"en": "The German Accessibility Strengthening Act has "
                          "applied since 28 June 2025 to, among other things, "
                          "services in electronic commerce towards consumers. "
                          "Service micro-enterprises are exempt. Without "
                          "details of the target group and company size the "
                          "duty cannot be determined."},
        "recommendation": {"en": "Answer the scope questions `zielgruppe`, "
                                 "`mitarbeiterzahl` and `jahresumsatz`."},
        "manual_check": {"en": "Micro-enterprise: fewer than 10 employees and "
                               "at most EUR 2 million annual turnover or "
                               "balance sheet total."},
    },
})

# --- Aktualitaet (checks/currency.py) ---------------------------------------
TEXTE.update({
    "cur.wp.version_unknown": {
        "title": {"en": "WordPress version could not be determined"},
        "summary": {"en": "The version is hidden (good) or could not be read. "
                          "A dependable statement needs a backend scan "
                          "(`--auth wordpress`)."},
        "recommendation": {"en": "Run a backend scan with credentials."},
    },
    "cur.wp.outdated": {
        "title": {"en": {
            "zweig": "WordPress security update missing in branch {zweig} "
                     "({aktuell} → {neueste})",
            "offline": "WordPress out of date ({aktuell} → {neueste})"}},
        "summary": {"en": {
            "zweig": "The installed version {aktuell} is not the newest in its "
                     "branch {zweig}. Updates within a branch are maintenance "
                     "and security releases without new features and are "
                     "considered low-risk.",
            "offline": "Without a query to WordPress.org it is unclear whether "
                       "the branch still receives security updates."}},
        "recommendation": {"en": {
            "zweig": "Install {neueste} (back up first, then briefly check the "
                     "home page, forms and shop if any) and enable automatic "
                     "maintenance updates.",
            "offline": "Apply the core update on staging, test it, then go "
                       "live; enable automatic minor updates."}},
    },
    "cur.wp.ok": {
        "title": {"en": "WordPress branch up to date ({aktuell})"},
        "summary": {"en": "Latest version overall: {neueste}"},
    },
    "cur.wp.default_content": {
        "title": {"en": "WordPress default content still online"},
        "summary": {"en": "Sample content from the WordPress installation is "
                          "still published. It looks unfinished, ends up in the "
                          "search index and reveals the system along the way."},
        "recommendation": {"en": "Delete it in the WordPress back end (Pages → "
                                 "“Sample Page”, Posts → “Hello world!”, "
                                 "Comments → demo comment) and empty the "
                                 "trash; then check that the address returns "
                                 "404."},
    },
    "cur.wp.branch_update": {
        "title": {"en": "New WordPress branch available ({zweig} → {neu})"},
        "summary": {"en": {
            "gepflegt": "WordPress {neueste} has been released. Branch {zweig} "
                        "still receives security updates; the switch brings new "
                        "features and can be planned calmly.",
            "ungepflegt": "Branch {zweig} no longer receives security updates. "
                          "Switching to {neu} is necessary."}},
        "recommendation": {"en": "Test the switch to {neueste} on a staging "
                                 "copy (theme, plugins, forms), then roll it "
                                 "out."},
    },
    "cur.woo.outdated": {
        "title": {"en": "WooCommerce out of date ({aktuell} → {neueste})"},
        "summary": {"en": "WooCommerce vulnerabilities affect order and "
                          "customer data directly and are actively "
                          "exploited."},
        "recommendation": {"en": "Test the update on staging (checkout, "
                                 "payments, shipping, taxes), then roll it "
                                 "out live."},
    },
    "cur.shopify.saas": {
        "title": {"en": "Shopify core is kept up to date by Shopify"},
        "summary": {"en": "The platform core is always current on the SaaS "
                          "side. What matters for currency here is the theme "
                          "version (Online Store 2.0), Liquid deprecations, "
                          "installed apps and custom scripts."},
        "recommendation": {"en": "Compare the theme against the current "
                                 "Dawn/OS 2.0 base; raise the Admin API "
                                 "version every six months."},
    },
    "cur.shopify.theme": {
        "title": {"en": {
            "mit_version": "Shopify theme detected: {theme} v{version}",
            "ohne_version": "Shopify theme detected: {theme}"}},
        "summary": {"en": "Theme updates contain performance and "
                          "accessibility improvements; custom changes have to "
                          "be carried over on update."},
        "recommendation": {"en": "Keep theme customisations in Git and merge "
                                 "them against the new theme version with the "
                                 "Shopify CLI."},
    },
    "cur.php.eol": {
        "title": {"en": "PHP {php} no longer receives security updates"},
        "summary": {"en": "End of support: {eol}. New PHP vulnerabilities "
                          "will no longer be fixed for this version."},
        "recommendation": {"en": "Migrate to a supported PHP release; check "
                                 "compatibility with PHPCompatibility or "
                                 "Rector beforehand."},
    },
    "cur.php.ok": {
        "title": {"en": "PHP version in support ({php})"},
        "summary": {"en": "End of support per endoflife.date: {eol}"},
    },
    "cur.server.eol": {
        "title": {"en": "Web server version out of support ({server})"},
        "summary": {"en": "{name} {version} has reached its end of support "
                          "({eol})."},
        "recommendation": {"en": "Raise the web server to a supported "
                                 "version."},
    },
    "cur.wp.plugins.outdated": {
        "title": {"en": "{anzahl} outdated WordPress plugins"},
        "summary": {"en": "Plugin vulnerabilities are by far the most common "
                          "route to compromise for WordPress "
                          "installations."},
        "recommendation": {"en": "Apply updates in a batch on staging, test, "
                                 "then go live. Afterwards enable automatic "
                                 "updates for non-critical plugins."},
    },
    "cur.wp.plugins.abandoned": {
        "title": {"en": "{anzahl} abandoned or removed plugins"},
        "summary": {"en": "Plugins no longer maintained receive no security "
                          "fixes. Plugins removed from the directory were "
                          "often blocked because of an unpatched hole."},
        "recommendation": {"en": "Replace or remove – priority by "
                                 "function."},
    },
    "cur.wp.plugins.premium": {
        "title": {"en": "{anzahl} plugins not in the official directory"},
        "summary": {"en": "Premium and custom plugins cannot be checked "
                          "automatically against a release feed. This is "
                          "exactly where updates are missing longest."},
        "recommendation": {"en": "Document licence status and update channel "
                                 "per plugin; for custom code introduce a "
                                 "repository with a review process."},
    },
    "cur.analytics.ua_eol": {
        "title": {"en": "Universal Analytics (UA) still embedded"},
        "summary": {"en": "Universal Analytics has been switched off – no "
                          "data is collected any more, but the script still "
                          "costs load time."},
        "recommendation": {"en": "Remove the UA snippet and embed GA4 or a "
                                 "privacy-friendly alternative cleanly."},
    },
    "cur.jquery_migrate": {
        "title": {"en": "jQuery Migrate active in production"},
        "summary": {"en": "jQuery Migrate is a transitional aid for outdated "
                          "code and a reliable indicator of technical debt."},
        "recommendation": {"en": "Evaluate the console warnings, modernise "
                                 "the code affected, then disable Migrate."},
    },
    "cur.todo_markers": {
        "title": {"en": "TODO/FIXME comments in the delivered HTML"},
        "summary": {"en": "Development leftovers are reaching production."},
        "recommendation": {"en": "Set up a build process with HTML "
                                 "minification and comment stripping."},
    },
})

# --- Security-Header (checks/security_headers.py) ---------------------------
TEXTE.update({
    "sec.hsts": {
        "title": {"en": "HSTS header missing"},
        "summary": {"en": "Without Strict-Transport-Security an attacker on "
                          "the same network can downgrade the first "
                          "connection to HTTP (SSL stripping)."},
        "recommendation": {"en": "Set the header: `Strict-Transport-Security: "
                                 "max-age=31536000; includeSubDomains`. "
                                 "Optionally `preload` – only if every "
                                 "subdomain can serve HTTPS permanently: the "
                                 "browser preload list is practically "
                                 "irreversible."},
    },
    "sec.csp": {
        "title": {"en": "Content-Security-Policy missing"},
        "summary": {"en": {
            "shop": "Without a CSP, injected JavaScript (XSS, a compromised "
                    "third-party script, a Magecart skimmer in the checkout) "
                    "runs unhindered.",
            "": "Without a CSP, injected JavaScript (XSS, a compromised "
                "third-party script) runs unhindered."}},
        "recommendation": {"en": {
            "shop": "Roll the CSP out in report-only mode first, collect "
                    "violations, then enforce it. Particularly important for "
                    "shops, because card skimmers attack exactly here.",
            "": "Roll the CSP out in report-only mode first, collect "
                "violations, then enforce it."}},
    },
    "sec.xcto": {
        "title": {"en": "X-Content-Type-Options missing"},
        "summary": {"en": "Browsers are allowed to guess the content type "
                          "(MIME sniffing)."},
        "recommendation": {"en": "Set `X-Content-Type-Options: nosniff`."},
    },
    "sec.referrer": {
        "title": {"en": "Referrer-Policy missing"},
        "summary": {"en": "Full URLs (including search terms and tokens in "
                          "query strings) are passed on to third-party "
                          "sites."},
        "recommendation": {"en": "Set `Referrer-Policy: "
                                 "strict-origin-when-cross-origin`."},
    },
    "sec.permissions": {
        "title": {"en": "Permissions-Policy missing"},
        "summary": {"en": "Embedded scripts and iframes may request the "
                          "camera, microphone, geolocation and so on."},
        "recommendation": {"en": "Set `Permissions-Policy: geolocation=(), "
                                 "camera=(), microphone=(), payment=(self)`."},
    },
    "sec.coop": {
        "title": {"en": "Cross-Origin-Opener-Policy missing"},
        "summary": {"en": "COOP isolates the browsing context against "
                          "cross-origin attacks."},
        "recommendation": {"en": "Consider `Cross-Origin-Opener-Policy: "
                                 "same-origin` (mind OAuth popups and payment "
                                 "iframes)."},
    },
    "sec.hsts.weak": {
        "title": {"en": "HSTS configuration too weak"},
        "summary": {"en": "HSTS is set but does not take full effect."},
        "recommendation": {"en": "Use `max-age=31536000; includeSubDomains`. "
                                 "`preload` is optional and only if every "
                                 "subdomain can serve HTTPS permanently – the "
                                 "preload list is practically irreversible."},
    },
    "sec.csp.weak": {
        "title": {"en": "Content-Security-Policy is too permissive"},
        "summary": {"en": "A CSP is present but partially undoes its own "
                          "protection."},
        "recommendation": {"en": "A nonce- or hash-based CSP instead of "
                                 "'unsafe-inline'; object-src 'none'; "
                                 "frame-ancestors 'self'; base-uri 'self'."},
    },
    "sec.clickjacking": {
        "title": {"en": "No clickjacking protection"},
        "summary": {"en": "The page can be embedded in a foreign iframe and "
                          "misused for click hijacking."},
        "recommendation": {"en": "Set `X-Frame-Options: SAMEORIGIN` and/or "
                                 "CSP `frame-ancestors 'self'`."},
    },
    "sec.info_leak": {
        "title": {"en": "Software versions are disclosed"},
        "summary": {"en": "Headers reveal specific versions and make it "
                          "easier for automated attackers to pick matching "
                          "exploits."},
        "recommendation": {"en": "Remove `X-Powered-By` (`expose_php = Off`), "
                                 "switch off server tokens (`server_tokens "
                                 "off;` / `ServerTokens Prod`)."},
    },
    "sec.cookie.secure": {
        "title": {"en": "Cookies without the Secure flag"},
        "summary": {"en": "Cookies without `Secure` can leak over unencrypted "
                          "connections."},
        "recommendation": {"en": "Deliver all cookies with `Secure`."},
    },
    "sec.cookie.httponly": {
        "title": {"en": "Session cookies without HttpOnly"},
        "summary": {"en": "Session cookies can be read by JavaScript – with "
                          "an XSS, session takeover is trivial."},
        "recommendation": {"en": "Set `HttpOnly` for all session and auth "
                                 "cookies."},
    },
    "sec.cookie.samesite": {
        "title": {"en": "Cookies without a SameSite attribute"},
        "summary": {"en": "Without SameSite, CSRF attacks are easier."},
        "recommendation": {"en": "Set `SameSite=Lax` (or `None; Secure` for "
                                 "cross-site payment flows)."},
    },
    "sec.mixed_content": {
        "title": {"en": "Mixed content (HTTP resources on an HTTPS page)"},
        "summary": {"en": "Resources loaded unencrypted are blocked by "
                          "browsers or marked as insecure."},
        "recommendation": {"en": "Switch all resources to https://; add "
                                 "`upgrade-insecure-requests` to the CSP."},
    },
    "sec.cors.wildcard_creds": {
        "title": {"en": "CORS: wildcard origin together with credentials"},
        "summary": {"en": "Any foreign page may read authenticated "
                          "requests."},
        "recommendation": {"en": "Use an origin allowlist instead of a "
                                 "wildcard."},
    },
    "sec.cors.wildcard": {
        "title": {"en": "CORS allows arbitrary origins"},
        "summary": {"en": "Access-Control-Allow-Origin: * – uncritical for "
                          "public assets, worth checking for API "
                          "endpoints."},
        "recommendation": {"en": "Switch data-bearing endpoints to an "
                                 "allowlist."},
    },
    "sec.form.password_http": {
        "title": {"en": "Password transmitted over HTTP"},
        "summary": {"en": "Credentials are transmitted unencrypted."},
        "recommendation": {"en": "Switch the form action to HTTPS "
                                 "immediately."},
    },
    "sec.form.http_action": {
        "title": {"en": "Forms post to HTTP endpoints"},
        "summary": {"en": "Form data leaves the encrypted channel."},
        "recommendation": {"en": "Switch all form actions to HTTPS."},
    },
    "sec.form.csrf": {
        "title": {"en": "POST forms without a recognisable CSRF token"},
        "summary": {"en": "Without a CSRF token, actions can be triggered in "
                          "the name of signed-in users. Note: some frameworks "
                          "set the token via JavaScript – please verify "
                          "manually."},
        "recommendation": {"en": "Generate and validate CSRF tokens "
                                 "server-side (WordPress: `wp_nonce_field()` "
                                 "/ `check_admin_referer()`)."},
    },
    "sec.no_https": {
        "title": {"en": "Page is not delivered over HTTPS"},
        "summary": {"en": "Without TLS, all content and input can be read and "
                          "manipulated."},
        "recommendation": {"en": "Set up a TLS certificate (Let's Encrypt) "
                                 "and force everything to HTTPS."},
    },
    "sec.https_redirect.temporary": {
        "title": {"en": "HTTP→HTTPS redirect is only temporary (302)"},
        "summary": {"en": "A 301 signals the permanent move to browsers and "
                          "search engines and passes on link equity."},
        "recommendation": {"en": "Switch to 301 (permanent)."},
    },
    "sec.https_redirect.missing": {
        "title": {"en": "No redirect from HTTP to HTTPS"},
        "summary": {"en": "The site stays reachable under http:// – users and "
                          "search engines land on the unencrypted variant."},
        "recommendation": {"en": "Set up a server-side 301 redirect to "
                                 "https://."},
    },
})

# --- GEO: KI-Sichtbarkeit und Lokalisierung (checks/geo.py) -----------------
TEXTE.update({
    "geo.ai.training_blocked": {
        "title": {"en": "{anzahl} AI training crawlers blocked"},
        "summary": {"en": "Only crawlers that collect training data are "
                          "blocked. Visibility in AI search answers is "
                          "unaffected – a legitimate decision."},
    },
    "geo.ai.blocked_crawlers": {
        "title": {"en": "{anzahl} AI search crawlers are locked out"},
        "summary": {"en": "Systems that are locked out can neither cite nor "
                          "link the site in AI answers. That may be "
                          "deliberate (content protection) – for visibility "
                          "it is a knock-out criterion."},
        "recommendation": {"en": "Document the deliberate decision. For "
                                 "visibility: allow search bots "
                                 "(OAI-SearchBot, PerplexityBot, "
                                 "Google-Extended) and handle pure training "
                                 "bots separately if needed."},
    },
    "geo.ai.crawlers_ok": {
        "title": {"en": "AI crawlers are not blocked"},
        "summary": {"en": "robots.txt contains no explicit blocks for AI "
                          "systems."},
    },
    "geo.ai.llms_txt": {
        "title": {"en": "llms.txt missing"},
        "summary": {"en": "llms.txt is the emerging convention by which AI "
                          "systems receive a curated overview of the most "
                          "important content in Markdown – instead of "
                          "fighting through navigation HTML."},
        "recommendation": {"en": "Create `/llms.txt` with a short description "
                                 "of the company and annotated links to core "
                                 "pages (products, pricing, FAQ, contact); "
                                 "optionally `/llms-full.txt` with the full "
                                 "texts."},
    },
    "geo.ai.llms_txt.ok": {
        "title": {"en": "llms.txt present"},
        "summary": {"en": "{zeichen} characters"},
    },
    "geo.ai.schema.missing": {
        "title": {"en": "No structured data (JSON-LD)"},
        "summary": {"en": "Without schema.org markup, AI systems have to "
                          "guess facts such as price, availability, opening "
                          "hours or author from the running text – the "
                          "likelihood of being cited drops noticeably."},
        "recommendation": {"en": {
            "shop": "At least Organization + WebSite globally, Product/Offer "
                    "on product pages, Article for guides, BreadcrumbList in "
                    "the navigation; FAQPage only for genuine Q&A content.",
            "allgemein": "At least Organization + WebSite globally, Article "
                         "for guides, BreadcrumbList in the navigation; "
                         "FAQPage only for genuine Q&A content."}},
    },
    "geo.ai.schema.incomplete": {
        "title": {"en": "Structured data incomplete"},
        "summary": {"en": "The markup present does not cover central entity "
                          "types."},
        "recommendation": {"en": "Add the missing types and check against the "
                                 "Schema.org validator."},
    },
    "geo.ai.schema.ok": {
        "title": {"en": "Structured data broadly covered"},
        "summary": {"en": "Types: {typen}"},
    },
    "geo.ai.schema.invalid": {
        "title": {"en": "Malformed JSON-LD"},
        "summary": {"en": "JSON-LD that cannot be parsed is ignored "
                          "entirely."},
        "recommendation": {"en": "Repair and validate the JSON-LD."},
    },
    "geo.ai.js_rendered": {
        "title": {"en": "Content is only produced by JavaScript"},
        "summary": {"en": "There is hardly any text in the delivered HTML. "
                          "Many AI crawlers do not render JavaScript – for "
                          "them the page is practically empty."},
        "recommendation": {"en": "Use server-side rendering, static "
                                 "generation or prerendering for crawlers."},
    },
    "geo.ai.citability": {
        "title": {"en": "Content is poorly prepared for citation"},
        "summary": {"en": "AI systems preferentially extract clearly "
                          "delimited, dated and evidenced statements – "
                          "unstructured running text is rarely cited."},
        "recommendation": {"en": "Add question-based subheadings, short "
                                 "answer paragraphs directly beneath them, "
                                 "comparison tables, an update date and "
                                 "author attribution."},
    },
    "geo.ai.entity": {
        "title": {"en": "No recognisable about/entity page"},
        "summary": {"en": "AI systems need an unambiguous description of who "
                          "the company is in order to anchor it as an "
                          "entity."},
        "recommendation": {"en": "Create an about page with clear "
                                 "positioning, year of founding, location, "
                                 "contacts and sameAs references (LinkedIn, "
                                 "Wikipedia, industry directories)."},
    },
    "geo.local.hreflang.issues": {
        "title": {"en": "hreflang markup faulty"},
        "summary": {"en": "Faulty hreflang entries mean users land on the "
                          "wrong language version or pages are treated as "
                          "duplicate content."},
        "recommendation": {"en": "Absolute URLs, mutual return references, "
                                 "add `x-default`, use valid ISO codes."},
    },
    "geo.local.hreflang.ok": {
        "title": {"en": "hreflang cleanly marked up"},
        "summary": {"en": "Language versions: {sprachen}"},
    },
    "geo.local.hreflang.missing": {
        "title": {"en": "Multilingual site without hreflang"},
        "summary": {"en": "There are solid indications of several language "
                          "versions but no hreflang markup – search engines "
                          "then assign the versions wrongly."},
        "recommendation": {"en": "Implement an hreflang cluster with mutual "
                                 "references and x-default."},
    },
    "geo.local.html_lang": {
        "title": {"en": "Language attribute missing from the <html> tag"},
        "summary": {"en": "Without a lang attribute, search engines, screen "
                          "readers and AI systems all lack the language "
                          "assignment."},
        "recommendation": {"en": "Set `<html lang=\"de-DE\">`."},
    },
    "geo.local.nap": {
        "title": {"en": "Location data not marked up machine-readably"},
        "summary": {"en": "Name, address and phone number (NAP) are missing "
                          "as structured data. For local search, map listings "
                          "and AI answers to questions like “providers near "
                          "me”, that is the foundation."},
        "recommendation": {"en": "Add LocalBusiness or Organization markup "
                                 "with PostalAddress, geo coordinates, "
                                 "openingHoursSpecification and areaServed; "
                                 "keep the NAP data identical across the site "
                                 "and reconcile it with the Google Business "
                                 "Profile."},
    },
    "geo.local.content_language": {
        "title": {"en": "No content language signal"},
        "summary": {"en": "Neither an HTTP header nor a lang attribute states "
                          "the language."},
        "recommendation": {"en": "Set a `Content-Language` header or a lang "
                                 "attribute."},
    },
    "geo.local.currency": {
        "title": {"en": "Currency not marked up machine-readably"},
        "summary": {"en": "Without `priceCurrency`, search engines and AI "
                          "systems cannot assign prices to a market."},
        "recommendation": {"en": "Output `priceCurrency` in the Offer markup "
                                 "and add regional price and shipping "
                                 "information."},
    },
})

# --- Technisches SEO (checks/seo.py) ----------------------------------------
TEXTE.update({
    "seo.title.missing": {
        "title": {"en": "Pages without a title tag"},
        "summary": {"en": "The title is the most important on-page signal and "
                          "the headline in the search result."},
        "recommendation": {"en": "Give every page a unique title of 50–60 "
                                 "characters with the main keyword and the "
                                 "brand."},
    },
    "seo.title.length": {
        "title": {"en": "Title length outside the optimum"},
        "summary": {"en": "Titles that are too short give away relevance, "
                          "titles that are too long get cut off in the "
                          "SERPs."},
        "recommendation": {"en": "Optimise to 50–60 characters."},
    },
    "seo.title.duplicate": {
        "title": {"en": "Duplicate title tags"},
        "summary": {"en": "Identical titles lead to keyword "
                          "cannibalisation."},
        "recommendation": {"en": "Differentiate titles per page."},
    },
    "seo.description.missing": {
        "title": {"en": "Pages without a meta description"},
        "summary": {"en": "Without a description Google generates an "
                          "arbitrary snippet – the click rate suffers."},
        "recommendation": {"en": "Write a description of 120–155 characters "
                                 "per page with a benefit and a call to "
                                 "action."},
    },
    "seo.description.length": {
        "title": {"en": "Meta description too short or too long"},
        "summary": {"en": "The snippet gets cut off or looks thin."},
        "recommendation": {"en": "Bring it to 120–155 characters."},
    },
    "seo.h1.missing": {
        "title": {"en": "Pages without an H1"},
        "summary": {"en": "The H1 defines the main topic for users, search "
                          "engines and screen readers."},
        "recommendation": {"en": "Set exactly one meaningful H1 per page."},
    },
    "seo.h1.multiple": {
        "title": {"en": "Several H1 headings"},
        "summary": {"en": "An unclear document hierarchy."},
        "recommendation": {"en": "Only one H1 per page, further levels as "
                                 "H2/H3."},
    },
    "seo.canonical.missing": {
        "title": {"en": "Canonical tag missing"},
        "summary": {"en": "Without a canonical, filter and parameter URLs "
                          "create duplicate content problems – particularly "
                          "common in a shop."},
        "recommendation": {"en": "Output a self-referencing `<link "
                                 "rel=\"canonical\">` with an absolute URL."},
    },
    "seo.noindex.disallowed": {
        "title": {"en": "{anzahl} pages with a noindex that is never read"},
        "summary": {"en": "These pages carry `noindex` but are also blocked "
                          "in robots.txt. The two cancel each other out: "
                          "whoever may not fetch the page never reads the "
                          "noindex. Search engines may still index the URL – "
                          "from links on other pages alone – and then show it "
                          "as a result without content. Exactly the opposite "
                          "of the intention."},
        "recommendation": {"en": "Remove the disallow rule so that the "
                                 "noindex can be read. If the page should not "
                                 "be fetched at all, set `X-Robots-Tag: "
                                 "noindex` as an HTTP header instead – that "
                                 "works without the document."},
    },
    "seo.noindex": {
        "title": {"en": "Pages set to noindex"},
        "summary": {"en": "These pages are excluded from the index – if "
                          "carried over from staging by accident, that is a "
                          "total loss of visibility."},
        "recommendation": {"en": "Check whether the exclusion is "
                                 "intended."},
    },
    "seo.lang.missing": {
        "title": {"en": "`<html lang>` missing"},
        "summary": {"en": "The language declaration is missing – relevant for "
                          "search engines, screen readers and AI systems."},
        "recommendation": {"en": "Set `<html lang=\"de\">` (or "
                                 "`de-DE`)."},
    },
    "seo.viewport.missing": {
        "title": {"en": "Viewport meta tag missing"},
        "summary": {"en": "Without a viewport meta tag the page is not "
                          "properly usable on mobile devices – Google indexes "
                          "mobile-first."},
        "recommendation": {"en": "Add `<meta name=\"viewport\" "
                                 "content=\"width=device-width, "
                                 "initial-scale=1\">`."},
    },
    "seo.img.alt": {
        "title": {"en": "{ohne} of {gesamt} images without an alt attribute"},
        "summary": {"en": "Alt text is a ranking factor for image search and "
                          "mandatory for accessibility (BFSG/EAA)."},
        "recommendation": {"en": "Maintain descriptive alt text; mark "
                                 "decorative images with `alt=\"\"`."},
    },
    "seo.thin_content": {
        "title": {"en": "Very little text content"},
        "summary": {"en": "Thin pages rank poorly and give AI systems nothing "
                          "worth citing."},
        "recommendation": {"en": "Increase depth: use cases, FAQ, "
                                 "specifications, guide content."},
    },
    "seo.robots.missing": {
        "title": {"en": "robots.txt missing"},
        "summary": {"en": "Without robots.txt there is no crawl control and "
                          "no sitemap reference."},
        "recommendation": {"en": "Create a robots.txt with a sitemap "
                                 "reference."},
    },
    "seo.robots.blocks_all": {
        "title": {"en": "robots.txt locks out search engines"},
        "summary": {"en": "robots.txt forbids Google or Bing to fetch the "
                          "home page – the site disappears from search."},
        "recommendation": {"en": "Remove the rule – a typical leftover from "
                                 "the staging phase."},
    },
    "seo.robots.no_sitemap": {
        "title": {"en": "No sitemap reference in robots.txt"},
        "summary": {"en": "Search engines find the sitemap more slowly."},
        "recommendation": {"en": "Add `Sitemap: https://…/sitemap.xml`."},
    },
    "seo.sitemap.missing": {
        "title": {"en": "No XML sitemap found"},
        "summary": {"en": "Without a sitemap, new and deeply linked pages are "
                          "picked up markedly more slowly."},
        "recommendation": {"en": "Generate an XML sitemap "
                                 "(Yoast/RankMath/Shopify produce one "
                                 "automatically) and submit it in Search "
                                 "Console."},
    },
    "seo.host.duplicate": {
        "title": {"en": "Site reachable with and without www"},
        "summary": {"en": "Both host variants return status 200 – duplicate "
                          "content and split link equity."},
        "recommendation": {"en": "Define one variant as canonical and 301 the "
                                 "other to it."},
    },
    "seo.soft404": {
        "title": {"en": "Soft 404: non-existent pages return status 200"},
        "summary": {"en": {
            "umleitung": "Search engines index error pages as full content – "
                         "it dilutes the quality assessment of the domain. "
                         "Cause: non-existent addresses are redirected to the "
                         "home page – usually a plugin such as “404 to "
                         "Homepage” or a rule in the Redirection plugin.",
            "status200": "Search engines index error pages as full content – "
                         "it dilutes the quality assessment of the domain. "
                         "Cause: the error page is delivered with status 200 – "
                         "usually the theme or server configuration."}},
        "recommendation": {"en": {
            "umleitung": "Deactivate the redirect plugin or rule so that "
                         "unknown addresses show an error page with HTTP 404; "
                         "create targeted 301 redirects only for moved pages.",
            "status200": "Deliver error pages with HTTP 404 (or 410)."}},
    },
    "seo.description.duplicate": {
        "title": {"en": "Duplicate meta descriptions"},
        "summary": {"en": "Several pages carry the same description. In search "
                          "results they look identical, and Google often "
                          "replaces duplicate descriptions with its own "
                          "excerpt."},
        "recommendation": {"en": "Write a separate description per page that "
                                 "names the difference."},
    },
    "seo.opengraph": {
        "title": {"en": "Open Graph data incomplete"},
        "summary": {"en": "Sharing on social networks and messengers produces "
                          "no appealing preview image."},
        "recommendation": {"en": "Add to the template: {fehlend}."},
    },
    "seo.twittercard": {
        "title": {"en": "Twitter Card tags missing"},
        "summary": {"en": "The preview on X/Twitter stays incomplete."},
        "recommendation": {"en": "Add `twitter:card`, `twitter:title` and "
                                 "`twitter:image`."},
    },
    "seo.broken_links.intern": {
        "title": {"en": "{anzahl} dead links within your own website"},
        "summary": {"en": "These references point to your own pages that no "
                          "longer exist. Visitors land nowhere, and search "
                          "engines lose the path to the content behind "
                          "them."},
        "recommendation": {"en": "Correct the target or 301 it to the "
                                 "appropriate successor page."},
    },
    "seo.broken_links.extern": {
        "title": {"en": "{anzahl} dead links to the outside"},
        "summary": {"en": "References to third-party pages that are no longer "
                          "reachable. Not a fault of your own website, but "
                          "visible to every visitor."},
        "recommendation": {"en": "Update the target, point to an archived "
                                 "version, or remove the link."},
    },
    "seo.redirect_chains": {
        "title": {"en": "{anzahl} links with a redirect chain"},
        "summary": {"en": "Every hop is an extra request before the content "
                          "arrives – noticeable on mobile networks. Search "
                          "engines abandon long chains at some point."},
        "recommendation": {"en": "Link directly to the final target; collapse "
                                 "server-side chains into a single "
                                 "redirect."},
    },
    "seo.interne_http_links": {
        "title": {"en": "{anzahl} internal links still point to http://"},
        "summary": {"en": "Every call runs unencrypted first and is then "
                          "redirected. That costs a hop and opens a window in "
                          "which the request can be diverted."},
        "recommendation": {"en": "Switch internal references to https:// or "
                                 "write them relative."},
    },
    "seo.links.budget": {
        "title": {"en": "{offen} further links not checked"},
        "summary": {"en": "{geprueft} of {gefunden} links found were checked "
                          "– your own first. The limit is set in the "
                          "configuration (max_link_checks)."},
        "manual_check": {"en": "For a complete check, raise max_link_checks; "
                               "every link costs a request."},
    },
})

# --- Performance und Core Web Vitals (checks/performance.py) ----------------
TEXTE.update({
    "perf.ttfb": {
        "title": {"en": "Server response time: {ms} ms"},
        "summary": {"en": {
            "langsam": "The server's response time feeds directly into LCP. "
                       "Google recommends under 800 ms; under 300 ms is good.",
            "ok": "Server response time in the good range."}},
        "recommendation": {"en": {
            "langsam": "Server caching (object/page cache, Redis), PHP "
                       "OPcache, better hosting or a CDN with edge "
                       "caching."}},
    },
    "perf.compression": {
        "title": {"en": "No compression active"},
        "summary": {"en": "HTML is delivered uncompressed – typically 60–80 % "
                          "of avoidable transfer volume."},
        "recommendation": {"en": "Enable Brotli (preferred) or gzip for text "
                                 "assets."},
    },
    "perf.html_size": {
        "title": {"en": "HTML document very large ({kb} KB)"},
        "summary": {"en": "Large HTML delays the first render, especially on "
                          "mobile connections."},
        "recommendation": {"en": "Move inline CSS/JS out, reduce page builder "
                                 "ballast, paginate content."},
    },
    "perf.static_cache": {
        "title": {"en": "Static assets without browser caching"},
        "summary": {"en": "Returning visitors reload CSS/JS on every call."},
        "recommendation": {"en": "Set `Cache-Control: public, "
                                 "max-age=31536000, immutable` for versioned "
                                 "assets."},
    },
    "perf.render_blocking": {
        "title": {"en": "{anzahl} render-blocking scripts in the <head>"},
        "summary": {"en": "Blocking scripts delay the first render and worsen "
                          "LCP directly."},
        "recommendation": {"en": "Set `defer` or `async`, or move scripts to "
                                 "the end of the page; inline critical CSS."},
    },
    "perf.img.dimensions": {
        "title": {"en": "{anzahl} images without width/height"},
        "summary": {"en": "Missing dimensions cause layout shifts (CLS) – one "
                          "of the three Core Web Vitals."},
        "recommendation": {"en": "Set width/height (or aspect-ratio) on all "
                                 "<img> elements."},
    },
    "perf.img.lazy": {
        "title": {"en": "Images without lazy loading"},
        "summary": {"en": "Images outside the visible area are loaded "
                          "immediately."},
        "recommendation": {"en": "`loading=\"lazy\"` below the fold; "
                                 "expressly do **not** lazy-load the LCP "
                                 "image, use `fetchpriority=\"high\"` "
                                 "instead."},
    },
    "perf.img.format": {
        "title": {"en": "No modern image formats (WebP/AVIF)"},
        "summary": {"en": "JPEG/PNG instead of WebP/AVIF typically means "
                          "25–50 % of unnecessary data volume."},
        "recommendation": {"en": "Deliver images as WebP/AVIF with a "
                                 "<picture> fallback; in a shop, automated "
                                 "through the platform's image service."},
    },
    "perf.third_party": {
        "title": {"en": "{anzahl} third-party domains embedded"},
        "summary": {"en": "Every additional domain costs a DNS lookup, a "
                          "connection setup and execution time – and is at "
                          "the same time a security and data protection "
                          "risk."},
        "recommendation": {"en": "Inventory the scripts, remove those no "
                                 "longer needed, load the rest deferred "
                                 "through consent management."},
    },
    "perf.lighthouse": {
        "title": {"en": "Lighthouse performance (mobile): {punkte}/100"},
        "summary": {"en": "A lab measurement under standardised conditions – "
                          "throttled mobile network, mid-range device. LCP "
                          "{lcp}, CLS {cls}, Total Blocking Time {tbt}."},
        "recommendation": {"en": {
            "schlecht": "Work through the individual actions listed – they "
                        "are sorted by the share of load time saved."}},
    },
    "perf.crux": {
        "title": {"en": "Core Web Vitals from real traffic: {urteil}"},
        "summary": {"en": "Measured on real visitors {herkunft} over the past "
                          "28 days. That is the number Google ranks on – the "
                          "Lighthouse lab value is only the simulation of "
                          "it."},
        "recommendation": {"en": {
            "schlecht": "Tackle the metric rated poor first; the individual "
                        "actions from Lighthouse show where the time is "
                        "lost."}},
    },
    "perf.crux.keine_daten": {
        "title": {"en": "No field data from real users available"},
        "summary": {"en": "Google publishes Core Web Vitals from real traffic "
                          "only above a minimum number of visits. For this "
                          "domain the traffic is not enough – the Lighthouse "
                          "lab value remains."},
    },
    "perf.massnahmen": {
        "title": {"en": "{anzahl} individual actions worth roughly "
                        "{sekunden} s"},
        "summary": {"en": "Lighthouse quantifies what each action saves. The "
                          "sum is an upper bound – the items partly "
                          "overlap."},
        "recommendation": {"en": "Work from top to bottom. In practice the "
                                 "first two or three items account for most "
                                 "of it."},
    },
    "perf.psi.nachgereicht": {
        "title": {"en": "Load time measurement to follow"},
        "summary": {"en": "The load time measurement with Google PageSpeed "
                          "Insights was not available for this run and will "
                          "follow. The other performance findings are "
                          "unaffected."},
    },
    "perf.psi.fehler": {
        "title": {"en": "PageSpeed Insights could not measure the page"},
        "summary": {"en": "Google could not load the home page. {grund} The "
                          "other performance findings are unaffected."},
        "manual_check": {"en": "Check that the home page is reachable without "
                               "login, geo-blocking or bot protection."},
    },
    "perf.lcp": {
        "title": {"en": "Largest element loads too slowly on mobile ({lcp})"},
        "summary": {"en": "Largest Contentful Paint is the moment a visitor "
                          "perceives the page as “there”. On mobile it is "
                          "{lcp}; Google calls up to 2.5 s good. The largest "
                          "element is {element}."},
        "recommendation": {"en": "{massnahmen_en}"},
    },
})

# --- Backend und Betrieb (checks/backend.py) --------------------------------
TEXTE.update({
    "backend.wp.core_update": {
        "title": {"en": {
            "mit_version": "WordPress core update pending (version {version})",
            "ohne_version": "WordPress core update pending"}},
        "summary": {"en": "A core update is available in the backend and has "
                          "not been applied yet."},
        "recommendation": {"en": "Apply the update on staging after a backup "
                                 "and test it."},
    },
    "backend.wp.plugin_updates": {
        "title": {"en": "{anzahl} pending plugin updates"},
        "summary": {"en": "Pending plugin updates are the most common route "
                          "to compromise in WordPress."},
        "recommendation": {"en": "Apply the updates in a batch; afterwards "
                                 "enable auto-updates for non-critical "
                                 "plugins."},
    },
    "backend.wp.plugins.pending": {
        "title": {"en": "{anzahl} plugins with an available update"},
        "summary": {"en": "An exact list from the backend (more reliable than "
                          "detection from outside)."},
        "recommendation": {"en": "Update on staging after a backup and test "
                                 "it."},
    },
    "backend.wp.plugins.inactive": {
        "title": {"en": "{anzahl} inactive plugins installed"},
        "summary": {"en": "Deactivated plugins remain in the file system and, "
                          "with certain vulnerabilities, can still be called "
                          "directly. They are also rarely updated."},
        "recommendation": {"en": "Uninstall plugins that are not needed "
                                 "entirely."},
    },
    "backend.wp.plugins.inventory": {
        "title": {"en": "Plugin inventory: {gesamt} plugins ({aktiv} active)"},
        "summary": {"en": "The complete list from the backend."},
    },
    "backend.wp.plugins.bloat": {
        "title": {"en": "Very many plugins ({anzahl})"},
        "summary": {"en": "Every plugin is attack surface, performance load "
                          "and update effort. More than 30 plugins point to "
                          "growth without pruning."},
        "recommendation": {"en": "A plugin audit: function, necessity, "
                                 "whether theme code could replace it."},
    },
    "backend.wp.database": {
        "title": {"en": "Database: {system} {version}"},
        "summary": {"en": "Read from Site Health."},
    },
    "backend.wp.debug_on": {
        "title": {"en": "WP_DEBUG is enabled in production"},
        "summary": {"en": "Debug output can reveal paths, SQL errors and "
                          "configuration to visitors."},
        "recommendation": {"en": "Set `WP_DEBUG` and `WP_DEBUG_DISPLAY` to "
                                 "false in wp-config.php; keep logging "
                                 "outside the web root."},
    },
    "backend.wp.file_edit": {
        "title": {"en": "File editor active in the backend"},
        "summary": {"en": "A compromised admin account can inject malicious "
                          "code directly through the theme or plugin "
                          "editor."},
        "recommendation": {"en": "`define('DISALLOW_FILE_EDIT', true);` in "
                                 "wp-config.php."},
    },
    "backend.wp.many_admins": {
        "title": {"en": "{anzahl} users with administrator rights"},
        "summary": {"en": "Every admin account is a full attack vector. Many "
                          "admin accounts are almost always a historical "
                          "accumulation."},
        "recommendation": {"en": "Reduce rights on the least-privilege "
                                 "principle, delete accounts of people who "
                                 "have left, make 2FA mandatory for all "
                                 "remaining admins."},
    },
    "backend.wp.default_admin": {
        "title": {"en": "Default username “admin” present"},
        "summary": {"en": "The username is half the work for brute force "
                          "attacks."},
        "recommendation": {"en": "Rename the account, or create a new admin "
                                 "account with an individual name and remove "
                                 "the old one."},
    },
    "backend.wp.rest.plugins_verwehrt": {
        "title": {"en": "Plugin overview not retrievable over REST"},
        "summary": {"en": "The stored access is not allowed to read "
                          "/wp-json/wp/v2/plugins. That needs the "
                          "administrator role; some security plugins block "
                          "the endpoint additionally."},
    },
    "backend.wp.rest.bestand": {
        "title": {"en": "{anzahl} plugins installed"},
        "summary": {"en": "The complete inventory from the backend."},
    },
    "backend.wp.rest.plugins_veraltet": {
        "title": {"en": "{anzahl} plugins are not up to date"},
        "summary": {"en": "The versions come from the backend and are "
                          "therefore exact – not guessed. Outdated plugins "
                          "are by far the most common way into WordPress."},
        "recommendation": {"en": "Apply the updates on a copy, test, then put "
                                 "them live. Switch on automatic updates for "
                                 "security releases."},
    },
    "backend.wp.rest.plugins_inaktiv": {
        "title": {"en": "{anzahl} inactive plugins lying around installed"},
        "summary": {"en": "Inactive plugins are not executed, but their files "
                          "sit in the web directory and often go unupdated "
                          "too. A hole in them is reachable nonetheless."},
        "recommendation": {"en": "Delete plugins that are not needed, do not "
                                 "merely deactivate them."},
    },
    "backend.wp.rest.themes_veraltet": {
        "title": {"en": "{anzahl} themes are not up to date"},
        "summary": {"en": "Even a theme that is not active is shipped along "
                          "and can contain a hole."},
        "recommendation": {"en": "Update the themes, delete unused ones – "
                                 "except one current default theme as a "
                                 "fallback."},
    },
    "backend.wp.rest.viele_admins": {
        "title": {"en": "{anzahl} users with administrator rights"},
        "summary": {"en": "Every administrator account is a full route into "
                          "the website. The more of them, the larger the "
                          "attack surface – and the more likely that one of "
                          "them belongs to nobody any more."},
        "recommendation": {"en": "Cut roles back to what is needed: editorial "
                                 "staff need the editor role, not "
                                 "administrator. Delete the accounts of "
                                 "people who have left."},
    },
    "backend.wp.rest.standardname": {
        "title": {"en": "User account with a guessable name"},
        "summary": {"en": "Accounts such as “admin” are the first line of "
                          "every sign-in list that gets tried. The attacker "
                          "then only has to guess the password instead of "
                          "both."},
        "recommendation": {"en": "Create a new administrator account with its "
                                 "own name, transfer the content, delete the "
                                 "old one."},
    },
    "backend.wp.rest.groessen": {
        "title": {"en": "Storage used by the installation"},
        "summary": {"en": "From the Site Health interface."},
    },
    "backend.shopify.theme": {
        "title": {"en": "Active theme: {name}"},
        "summary": {"en": "Last changed: {geaendert}. Theme store ID: "
                          "{store_id}"},
    },
    "backend.shopify.theme_stale": {
        "title": {"en": "Theme not updated for {monate} months"},
        "summary": {"en": "Theme updates contain performance, accessibility "
                          "and feature improvements (new Liquid objects, for "
                          "instance)."},
        "recommendation": {"en": "Compare the theme against the current "
                                 "version of the theme base and merge the "
                                 "customisations."},
    },
    "backend.shopify.script_tags": {
        "title": {"en": "{anzahl} ScriptTags active"},
        "summary": {"en": "Scripts inserted by apps often remain after "
                          "uninstallation and burden every page."},
        "recommendation": {"en": "Inventory the ScriptTags and remove the "
                                 "orphaned ones (Admin API DELETE "
                                 "/script_tags/{{id}})."},
    },
    "backend.shopify.webhooks": {
        "title": {"en": "No webhooks configured"},
        "summary": {"en": "Without webhooks, integrations (ERP, accounting, "
                          "fulfilment) run on polling only."},
        "recommendation": {"en": "Set up webhooks for the relevant events "
                                 "(orders/create, products/update, "
                                 "app/uninstalled)."},
    },
    "backend.shopify.shop": {
        "title": {"en": "Shop: {name} ({plan})"},
        "summary": {"en": "Domain: {domain}, currency: {waehrung}, country: "
                          "{land}"},
    },
})

# --- Dokumentarische Nachweise (checks/evidence.py) -------------------------
# Drei Befunde je Nachweis, und die Nachweise stehen in scope.py. Statt 60
# Eintraege von Hand werden sie hier erzeugt - der Titel des Nachweises
# kommt als Wert mit, die Huelle drumherum ist immer dieselbe.
def _nachweise_eintragen() -> None:
    from .scope import EVIDENCE_ITEMS

    for schluessel in EVIDENCE_ITEMS:
        TEXTE[f"evid.{schluessel}"] = {
            "title": {"en": "Evidence missing: {titel}"},
            "summary": {"en": "Required {wann}. This requirement cannot be "
                              "checked technically from outside – without "
                              "evidence on file, accountability stays open."},
            "recommendation": {"en": "Produce or obtain {titel} and store it "
                                     "in the scope file under "
                                     "`evidence.{schluessel}`."},
            "manual_check": {"en": "Request the document, check it is "
                                   "current and link it under "
                                   "`evidence.{schluessel}`."},
        }
        TEXTE[f"evid.{schluessel}.ok"] = {
            "title": {"en": {
                "erklaert": "Evidence declared: {titel}",
                "vorhanden": "Evidence on file: {titel}"}},
            "summary": {"en": "Stored as: {detail}"},
            "manual_check": {"en": {
                "erklaert": "A self-declaration without a stored artefact. "
                            "For accountability, request the document and "
                            "store it under `evidence.{schluessel}` as a path "
                            "or URL.",
                "vorhanden": "Checking the content for currency and "
                             "completeness remains a task for the "
                             "responsible function."}},
        }
        TEXTE[f"evid.{schluessel}.na"] = {
            "title": {"en": "Evidence not currently required: {titel}"},
            "summary": {"en": "Required {wann}. Not applicable under the "
                              "current scope – reassess if the scope "
                              "changes."},
        }


_nachweise_eintragen()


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
