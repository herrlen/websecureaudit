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
        "summary": {"en": "Anyone with poor eyesight cannot enlarge the page. "
                          "WCAG 2.1 requires at least 200 % under 1.4.4 – "
                          "since the German Accessibility Act that is a legal "
                          "duty for B2C shops, not merely a recommendation. "
                          "iOS now ignores the lock, Android does not."},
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
