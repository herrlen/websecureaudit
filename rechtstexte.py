"""Die englischen Fassungen der Rechtstexte.

Anders als Startseite, Hilfe und Portal sind das **keine übersetzten
Schnipsel in einer Tabelle**, sondern eigene Dokumente. Der Grund ist
nicht Bequemlichkeit, sondern Verbindlichkeit: Ein Rechtstext ist ein
zusammenhängendes Ganzes, dessen Sätze aufeinander verweisen. Aus einer
Wortliste zusammengesetzt, ließe sich nicht mehr prüfen, ob die englische
Fassung dasselbe sagt wie die deutsche – und genau das muss prüfbar
bleiben.

**Die deutsche Fassung ist verbindlich.** Jede Seite hier trägt oben den
Hinweis darauf. Das ist übliche Praxis und der Grund, warum die
Übersetzung überhaupt möglich ist, ohne neue Zusagen zu machen: Sie
informiert, sie verpflichtet nicht.

Besonders gilt das für die Widerrufsbelehrung. Sie folgt im Deutschen
dem gesetzlichen Muster (Anlage 1 zu Art. 246a § 1 Abs. 2 EGBGB); die
Wortwahl dort ist vorgegeben und nicht frei. Die englische Fassung gibt
sie inhaltlich wieder, ersetzt sie aber nicht – das Muster selbst bleibt
deutsch und bleibt maßgeblich.
"""
from __future__ import annotations

import html as _html


def vorbehalt() -> str:
    """Der Hinweis, der über jedem englischen Rechtstext steht.

    Bewusst als erstes Element und nicht in der Fußzeile: Wer die Seite
    öffnet, um sich auf etwas zu berufen, soll zuerst lesen, dass die
    deutsche Fassung gilt.
    """
    return ('<div class="note" lang="en">'
            '<p><strong>This is a courtesy translation.</strong> The German '
            'version of this document is the legally binding one. Where the '
            'two differ, the German text prevails. You find it at '
            '<a href="{deutsch}">the German page</a>.</p>'
            '</div>')


def mit_vorbehalt(pfad: str, rumpf: str) -> str:
    """Setzt den Hinweis vor den Text und verweist auf die deutsche Seite."""
    return vorbehalt().format(deutsch=_html.escape(pfad)) + rumpf


# ---------------------------------------------------------------------------
# Impressum
# ---------------------------------------------------------------------------

def impressum(anbieter: dict, systemaudit: str) -> str:
    a = anbieter
    return f"""
        <h2>Information pursuant to § 5 DDG</h2>
        <address>
          {_html.escape(a["name"])}<br>
          {_html.escape(a["strasse"])}<br>
          {_html.escape(a["ort"])}<br>
          {_html.escape(a["land"])}
        </address>

        <h2>Contact</h2>
        <p>Email: <a href="mailto:{a["mail"]}">{a["mail"]}</a><br>
           Second route: <a href="{systemaudit}">enquiry form</a><br>
           Postal address: as above</p>
        <p>No telephone number is maintained; enquiries are answered in
           writing, usually within two working days.</p>

        <h2>Owner</h2>
        <p>Owner: {_html.escape(a["inhaber"])}</p>

        <h2>Entry in the commercial register</h2>
        <p>Register court: {_html.escape(a["registergericht"])}<br>
           Register number: {_html.escape(a["registernummer"])}</p>

        <h2>VAT identification number</h2>
        <p>VAT identification number pursuant to § 27 a of the German VAT Act
           (UStG):<br>
           {_html.escape(a["ust_id"])}</p>

        <h2>Responsible for content pursuant to § 18 (2) MStV</h2>
        <p>{_html.escape(a["inhaber"])}, address as above.</p>

        <h2>Consumer dispute resolution / universal arbitration board</h2>
        <p>We are neither obliged nor willing to take part in dispute
           resolution proceedings before a consumer arbitration board.</p>

        <h2>Liability for content and audit results</h2>
        <p>The automated scan evaluates publicly retrievable characteristics
           of a website. The results are technical indicators and replace
           neither a manual security review nor legal advice. No liability is
           accepted for decisions based on the report alone.</p>
    """


# ---------------------------------------------------------------------------
# Widerrufsbelehrung
# ---------------------------------------------------------------------------

def widerruf(anbieter: dict, pfade: dict) -> str:
    """Die Belehrung auf Englisch – als Information, nicht als Ersatz.

    Der deutsche Text folgt dem gesetzlichen Muster. Diese Fassung gibt
    ihn inhaltlich wieder und weicht bewusst nicht ab; wo eine Formulierung
    im Deutschen vorgegeben ist, steht hier die nächstliegende englische
    Entsprechung und keine freiere, klarere.
    """
    a = anbieter
    return f"""
        <p>This notice applies to the <strong>paid purchase of additional
           scans</strong>. The free scan through the form is not a contract
           for consideration – there is nothing to withdraw from.</p>

        <h2>Right of withdrawal</h2>
        <p>You have the right to withdraw from this contract within fourteen
           days without giving any reason. The withdrawal period is fourteen
           days from the day the contract was concluded.</p>
        <p>To exercise your right of withdrawal you must inform us
           ({_html.escape(a["name"])}, {_html.escape(a["strasse"])},
           {_html.escape(a["ort"])},
           <a href="mailto:{a["mail"]}">{a["mail"]}</a>) of your decision to
           withdraw from this contract by an unequivocal statement (for
           example a letter sent by post or an email). You may use the
           <a href="#muster">model withdrawal form</a> for this, but it is not
           mandatory.</p>
        <p>To meet the withdrawal deadline it is sufficient for you to send
           your communication concerning the exercise of the right of
           withdrawal before the withdrawal period has expired.</p>

        <h2>Consequences of withdrawal</h2>
        <p>If you withdraw from this contract, we shall reimburse you all
           payments received from you without undue delay and no later than
           fourteen days from the day on which we receive notification of your
           withdrawal from this contract. For this reimbursement we will use
           the same means of payment that you used for the original
           transaction, unless expressly agreed otherwise with you; in no
           event will you be charged any fees for this reimbursement.</p>

        <h2>Early expiry of the right of withdrawal</h2>
        <p>For a contract on the supply of digital content not delivered on a
           tangible medium, the right of withdrawal expires <strong>once we
           have begun performance</strong>, provided that you have</p>
        <ol>
          <li>expressly consented to us beginning performance of the contract
              before the withdrawal period has expired, and</li>
          <li>confirmed your awareness that by giving your consent you lose
              your right of withdrawal once performance of the contract
              begins (§ 356 (5) BGB).</li>
        </ol>
        <p><strong>What that means in practice.</strong> When purchasing you
           tick a box containing exactly these two declarations. The purchased
           scans are available immediately afterwards. <strong>As long as you
           have used none of them, we will refund you anyway</strong> – strictly
           speaking you no longer have a claim to that, but we consider it the
           right thing to do. Just write to us.</p>

        <h2 id="muster">Model withdrawal form</h2>
        <p class="klein">The German original of this form is the one that
           applies. The following is a translation for understanding.</p>
        <p class="mono-block">To {_html.escape(a["name"])},
           {_html.escape(a["strasse"])}, {_html.escape(a["ort"])},
           {a["mail"]}:<br><br>
           I/we (*) hereby withdraw from the contract concluded by me/us (*)
           for the purchase of the following goods (*)/the provision of the
           following service (*)<br><br>
           Ordered on (*)/received on (*): ____________<br>
           Name of consumer(s): ____________<br>
           Address of consumer(s): ____________<br>
           Domain scanned: ____________<br>
           Signature (only for notification on paper): ____________<br>
           Date: ____________<br><br>
           (*) Delete as appropriate.</p>

        <p>Related pages:
           <a href="{pfade['nutzung']}">Terms of use</a> ·
           <a href="{pfade['datenschutz']}">Privacy policy</a> ·
           <a href="{pfade['impressum']}">Legal notice</a></p>
    """


# Titel, Beschreibung und SEO-Titel der englischen Fassungen.
KOEPFE: dict[str, dict[str, str]] = {
    "impressum": {
        "titel": "Legal notice",
        "beschreibung": "Provider, address, contact and register details "
                        "pursuant to § 5 DDG, and notes on liability for "
                        "audit results.",
        "seo_titel": "Legal notice and provider identification – websecureaudit"},
    "datenschutz": {
        "titel": "Privacy policy",
        "beschreibung": "What data the scan and the portal process, how "
                        "stored credentials are protected, how long we keep "
                        "things and what rights you have.",
        "seo_titel": "Privacy policy: data, retention and your rights"},
    "nutzungsbedingungen": {
        "titel": "Terms of use",
        "beschreibung": "Who may commission a scan, what the report does and "
                        "does not do, the allowance per 24 hours, prices and "
                        "liability.",
        "seo_titel": "Terms of use: allowance, prices and liability"},
    "auftragsverarbeitung": {
        "titel": "Data processing agreement",
        "beschreibung": "Data processing agreement for stored backend "
                        "access: subject matter, instructions, technical "
                        "measures, sub-processors and deletion.",
        "seo_titel": "Data processing under Art. 28 GDPR – websecureaudit"},
    "widerruf": {
        "titel": "Right of withdrawal",
        "beschreibung": "Right of withdrawal when purchasing additional "
                        "scans, when it expires under § 356 (5) BGB, the "
                        "consequences of withdrawal and the model form.",
        "seo_titel": "Right of withdrawal and model form for purchases"},
}


# ---------------------------------------------------------------------------
# Nutzungsbedingungen
# ---------------------------------------------------------------------------

def nutzungsbedingungen(anbieter: dict, pfade: dict, anzahl: int, preis: str,
                        stand: str) -> str:
    a = anbieter
    return f"""
        <p>These terms apply to the free scan on websecureaudit.de and to the
           customer portal on app.websecureaudit.de.</p>

        <h2>1. Provider</h2>
        <address>
          {_html.escape(a["name"])}<br>
          {_html.escape(a["strasse"])}<br>
          {_html.escape(a["ort"])}<br>
          Email: <a href="mailto:{a["mail"]}">{a["mail"]}</a>
        </address>

        <h2>2. What the service does</h2>
        <p>The service scans a website automatically for technical
           characteristics in the areas of security, data protection,
           findability, availability and statutory mandatory disclosures, and
           produces a report from them.</p>
        <p><strong>The report is not legal advice.</strong> It names technical
           observations and classifies them. Whether a finding is legally
           relevant in an individual case is a matter for legal advice – we
           provide none.</p>
        <p><strong>Nor is the report a guarantee of security.</strong> An
           automated scan from outside finds what it looks for. A report
           without findings does not mean a site is secure. The effort and
           cost figures given are ranges for budgeting and not an offer.</p>

        <h2>3. Who may commission a scan</h2>
        <p>You may only have websites scanned that belong to you or for which
           you have the owner's authorisation. That is not a formality: a scan
           puts load on someone else's system.</p>
        <p>Technically, therefore:</p>
        <ul>
          <li>For the free scan your email address must belong to the domain
              being scanned. The scan only starts once you click the link in
              our confirmation email to that address (double opt-in).</li>
          <li>Bare suffixes (such as <code>co.uk</code> or
              <code>github.io</code>) and domains of freemail services (such
              as <code>gmail.com</code>) cannot be scanned through the
              form.</li>
          <li>In the portal, proof of domain ownership is mandatory before a
              domain may be scanned repeatedly. It is checked again
              periodically; if it lapses, repeated scanning pauses.</li>
        </ul>
        <p>Scanning third-party sites without authorisation is prohibited and
           may be a criminal offence.</p>

        <h2>4. Account</h2>
        <ul>
          <li>An account is not needed for the free single scan.</li>
          <li>The details given at registration must be accurate; the email
              address must be yours.</li>
          <li>You keep your password secret and tell us if you suspect
              misuse. We recommend a password you use nowhere else.</li>
          <li>An account is personal. Passing sign-in details to third parties
              is not permitted.</li>
          <li>You can delete your account yourself at any time. We may block
              an account that breaches these terms; for minor breaches we
              point this out beforehand.</li>
        </ul>

        <h2>5. Stored access credentials</h2>
        <p>If you store access to your content or shop system in the portal,
           the <a href="{pfade['avv']}">data processing agreement</a> applies in
           addition. You warrant that you are entitled to grant this access.</p>
        <p>We expressly recommend an application password instead of the
           administrator password: it can be revoked on its own and opens only
           the programming interface. How we protect the access is described
           in section 5 of the
           <a href="{pfade['datenschutz']}">privacy policy</a>.</p>

        <h2>6. Fair use</h2>
        <p>The service is designed for normal use. Volume limits apply – one
           free scan per domain per 24 hours, plus a cap per hour and sender
           against bursts of requests and at most five requests through the
           form per recipient address per 24 hours. Not permitted are automated bulk
           queries, attempts to circumvent the limits, and any use that
           impairs operation or third-party systems.</p>

        <h2>7. Availability</h2>
        <p>The service is provided without guaranteed availability.
           Maintenance, faults and further development may cause
           interruptions. The free scan is a voluntary service; there is no
           entitlement to it.</p>

        <h2>8. Prices and allowance</h2>
        <p><strong>One scan per domain per 24 hours is free.</strong> That is
           set deliberately: every scan puts load on someone else's site and
           costs us compute, and scanning the same domain five times a day
           yields almost the same result five times.</p>
        <p>If that is not enough, you can buy <strong>{anzahl} further scans
           for {preis}</strong>. One-off, no subscription, no sign-up. They
           apply to the domain you bought them for and do not expire. You can
           repeat the purchase as often as you like.</p>
        <p>The price is a final price. Under § 19 UStG no value added tax is
           shown.</p>
        <p>Payment is made through PayPal. The contract comes into being when
           PayPal confirms the payment; the scans are available immediately
           afterwards. On withdrawal see the
           <a href="{pfade['widerruf']}">notice of withdrawal</a>.</p>
        <p><strong>If a paid scan fails for a reason on our side, it is
           credited back</strong> – automatically, without you having to get
           in touch.</p>
        <p>Paid services beyond this – the system audit with access, for
           instance – come into being only through a separate agreement in
           text form stating scope and price beforehand. Using the portal
           alone incurs no costs.</p>

        <h2>9. Rights in the reports</h2>
        <p>The report on your domain belongs to you. You may use it freely,
           pass it on and present it to third parties, your agency or service
           provider for example. The underlying software and the finding texts
           remain with the provider.</p>

        <h2>10. Liability</h2>
        <p>We are liable without limitation for intent and gross negligence
           and for damage arising from injury to life, body or health. In the
           case of simple negligence we are liable only for breach of an
           obligation whose fulfilment makes proper performance possible in
           the first place and on whose observance you may regularly rely, and
           limited in amount to the foreseeable damage typical of the
           contract. Liability under the German Product Liability Act remains
           unaffected.</p>
        <p>We are not liable for decisions you take on the basis of a report –
           see section 2.</p>

        <h2>11. Changes</h2>
        <p>We may change these terms if the service or the legal situation
           changes. We inform account holders of material changes by email at
           least 14 days in advance. If you object, you can delete your
           account before the changes take effect.</p>

        <h2>12. Final provisions</h2>
        <p>German law applies. If you are a consumer, the mandatory consumer
           protection provisions of your country of residence remain
           unaffected. We are neither obliged nor willing to take part in
           dispute resolution proceedings before a consumer arbitration
           board.</p>
        <p>As of: {stand}. Related pages:
           <a href="{pfade['datenschutz']}">Privacy policy</a> ·
           <a href="{pfade['avv']}">Data processing</a> ·
           <a href="{pfade['impressum']}">Legal notice</a></p>
    """


# ---------------------------------------------------------------------------
# Vertrag zur Auftragsverarbeitung (Art. 28 DSGVO)
# ---------------------------------------------------------------------------

def auftragsverarbeitung(anbieter: dict, pfade: dict, stand: str) -> str:
    """Der AVV auf Englisch.

    Von allen Rechtstexten der heikelste: Das ist kein Informationstext,
    sondern ein Vertrag, den der Kunde durch Hinterlegen eines Zugangs
    schliesst. Der Vorbehalt oben ist deshalb besonders wichtig – geschlossen
    wird der deutsche Vertrag, diese Fassung erklaert ihn nur.
    """
    a = anbieter
    return f"""
        <p><strong>In short:</strong> you only need this agreement if you
           store access to your content management system or shop in the
           portal. If you only use the scan from outside, we see nothing that
           is not public anyway – then there is nothing to regulate here and
           this agreement does not apply.</p>

        <h2>1. Parties</h2>
        <table>
          <tr><th>Controller</th>
              <td>The holder of the portal account, hereinafter the
                  “client”.</td></tr>
          <tr><th>Processor</th>
              <td>{_html.escape(a["name"])}, {_html.escape(a["strasse"])},
                  {_html.escape(a["ort"])},
                  <a href="mailto:{a["mail"]}">{a["mail"]}</a>, hereinafter the
                  “contractor”.</td></tr>
        </table>
        <p>The agreement comes into being when the client stores access to
           their system in the portal and confirms this agreement in doing so.
           It applies in text form pursuant to Art. 28 (9) GDPR.</p>

        <h2>2. Subject matter and duration</h2>
        <p><strong>The subject matter</strong> is the automated technical scan
           of the client's website and of the content or shop system behind
           it, to the extent that the stored access is used for it.</p>
        <p><strong>Duration:</strong> the agreement runs for as long as access
           is stored. It ends automatically as soon as the client removes the
           access, removes the domain or deletes their account.</p>

        <h2>3. Nature and purpose of the processing</h2>
        <p>The contractor signs in to the client's installation with the
           stored access and reads technical information there: installed
           extensions and their versions, pending updates, configuration
           values, and user accounts with their roles. The audit report is
           produced from this.</p>
        <p><strong>The processing is read-only.</strong> The contractor
           changes no content, installs nothing, deletes nothing and creates
           no users.</p>

        <h2>4. Type of data and categories of data subjects</h2>
        <table>
          <tr><th>Type of personal data</th>
              <td>Usernames, display names, email addresses, roles and
                  permissions, and the times of last sign-in, from the
                  client's installation.</td></tr>
          <tr><th>Categories of data subjects</th>
              <td>Employees, editors and other users holding a user account in
                  the client's installation.</td></tr>
        </table>
        <p>From the installation the contractor collects <strong>no content
           data</strong>: no orders, no customer records, no payment data, no
           messages. It calls only the technical administration interfaces
           needed for the scan.</p>

        <h2>5. Right to issue instructions</h2>
        <p>The contractor processes the data solely on documented instructions
           from the client. The instruction follows from this agreement and
           from the settings the client makes in the portal – in particular
           which domain they store and at what interval they have it scanned.
           Further instructions are issued in text form to
           <a href="mailto:{a["mail"]}">{a["mail"]}</a>.</p>
        <p>If the contractor considers an instruction unlawful, it says so and
           may suspend its execution.</p>

        <h2>6. Confidentiality</h2>
        <p>The contractor works without employees; processing is carried out
           solely by the owner named under number 1, who is bound to
           confidentiality. If people are brought in in future, the contractor
           will first bind them to confidentiality in writing pursuant to
           Art. 28 (3) (b) GDPR.</p>

        <h2>7. Technical and organisational measures (Art. 32 GDPR)</h2>
        <table>
          <tr><th>Encrypted storage of credentials</th>
              <td>The stored access exists in the database only as ciphertext
                  (Fernet: AES-128/CBC with HMAC-SHA256). The key sits in the
                  server environment, not in the database. Both would have to
                  be captured separately.</td></tr>
          <tr><th>No read-back</th>
              <td>A stored secret is never output again through the interface
                  and does not appear in the data export.</td></tr>
          <tr><th>Access control</th>
              <td>Sign-in with email and password, passwords stored only as a
                  PBKDF2 check value with a random salt, lockout after five
                  failed attempts, session tokens stored only as a check
                  value.</td></tr>
          <tr><th>Authorisation check</th>
              <td>Access can only be stored for a domain whose ownership the
                  client has previously proven.</td></tr>
          <tr><th>Transmission control</th>
              <td>HTTPS only, both in the portal and when calling the client's
                  installation.</td></tr>
          <tr><th>Input control</th>
              <td>Forms are protected against cross-site request forgery
                  (CSRF tokens).</td></tr>
          <tr><th>Separation control</th>
              <td>Every record belongs to exactly one account; queries are
                  limited to the signed-in account.</td></tr>
          <tr><th>Availability</th>
              <td>Daily backup of the database and the result files by the
                  hosting provider.</td></tr>
          <tr><th>Deletion policy</th>
              <td>Audit results are deleted automatically after 24 months;
                  stored access immediately on request.</td></tr>
        </table>
        <p>The measures are subject to technical progress. The contractor may
           adapt them as long as the level of protection is not reduced.</p>

        <h2>8. Sub-processors</h2>
        <p>The client consents to the engagement of the following
           sub-processor:</p>
        <table>
          <tr><th>Mittwald CM Service GmbH &amp; Co. KG</th>
              <td>Königsberger Straße 4–6, 32339 Espelkamp, Germany –
                  operation of server, database and mailbox. Server location
                  Germany.</td></tr>
        </table>
        <p>The contractor engages further sub-processors only after informing
           the client in advance. The client may object to a change within 14
           days for good cause; in that case either party may terminate the
           agreement.</p>

        <h2>9. Support for the client</h2>
        <p>The contractor supports the client, within what is reasonable,
           with:</p>
        <ul>
          <li>requests from data subjects under Art. 12 to 23 GDPR,</li>
          <li>the security of processing under Art. 32 GDPR,</li>
          <li>the notification of personal data breaches under Art. 33 and 34
              GDPR,</li>
          <li>a data protection impact assessment under Art. 35 and 36
              GDPR.</li>
        </ul>
        <p>If a data subject approaches the contractor directly, the
           contractor forwards the request to the client without undue delay
           and does not answer it itself.</p>

        <h2>10. Notification of breaches</h2>
        <p>The contractor notifies the client of every personal data breach
           that comes to its attention <strong>without undue delay, at the
           latest within 24 hours</strong> of becoming aware, by email to the
           address stored in the account. The notification describes the
           nature and extent of the breach and the measures taken.</p>

        <h2>11. Deletion and return</h2>
        <p>The client can remove the stored access themselves in the portal at
           any time; it is deleted immediately. When the agreement ends, the
           contractor deletes all stored credentials. Return does not arise,
           because by design the secret is never output again and the client
           holds it anyway.</p>
        <p>Audit reports are retained for the period of 24 months stated in
           the privacy policy, or deleted earlier at the client's request.</p>

        <h2>12. Evidence and audits</h2>
        <p>On request the contractor demonstrates compliance with this
           agreement in text form. The client is entitled to satisfy itself of
           compliance; audits must be announced with reasonable notice and
           must not unreasonably disrupt operations. The contractor's publicly
           available self-audit report counts as first evidence.</p>

        <h2>13. Third countries</h2>
        <p>No processing takes place outside the EU or the EEA.</p>

        <h2>14. Liability and final provisions</h2>
        <p>Art. 82 GDPR applies. In all other respects the portal's terms of
           use apply. Amendments require text form. Should any provision be
           invalid, the remainder of the agreement stays in force.</p>
        <p>As of: {stand}. Related pages:
           <a href="{pfade['datenschutz']}">Privacy policy</a> ·
           <a href="{pfade['nutzung']}">Terms of use</a></p>
    """


# ---------------------------------------------------------------------------
# Datenschutzerklärung
# ---------------------------------------------------------------------------

def datenschutz(anbieter: dict, pfade: dict, stand: str) -> str:
    """Der längste der Rechtstexte, 16 Abschnitte.

    Die Nummerierung folgt der deutschen Fassung genau, samt 8a und 8b.
    Wer sich in einer Auskunft auf „Abschnitt 5" beruft, soll in beiden
    Sprachen dasselbe finden.
    """
    a = anbieter
    return f"""
        <h2>1. Controller</h2>
        <address>
          {_html.escape(a["name"])}<br>
          {_html.escape(a["strasse"])}<br>
          {_html.escape(a["ort"])}<br>
          Email: <a href="mailto:{a["mail"]}">{a["mail"]}</a>
        </address>

        <h2>2. This policy covers two offerings</h2>
        <ul>
          <li><strong>websecureaudit.de</strong> – the public site with the
              free single scan. You need no account for it.</li>
          <li><strong>app.websecureaudit.de</strong> – the customer portal
              with an account, repeated scans and a stored history.</li>
        </ul>
        <p>If you only use the free scan, sections 4 and 5 do not concern
           you: without registration no account comes into being. What is
           stored then is your request and the scan run under section 3; for
           how long is set out in section 6.</p>

        <h2>3. Data in the free scan</h2>
        <table>
          <tr><th>Data</th><td>What for, on what basis, for how long</td></tr>
          <tr><th>The domain you enter</th>
              <td>To carry out the scan. Basis: your consent (Art. 6 (1) (a)
                  GDPR). The domain is part of your request and of the scan
                  run (both below) and is stored with them.</td></tr>
          <tr><th>Your email address</th>
              <td>To send you the confirmation email and the report. Basis:
                  your consent (Art. 6 (1) (a) GDPR). It is part of your
                  request and is stored as the recipient of the scan run. The
                  emails sent also remain in our outbox for as long as they
                  are filed there.</td></tr>
          <tr><th>Your request</th>
              <td>Domain, email address, chosen options, time and processing
                  status, plus a check value of the confirmation link – not
                  the link itself. So that the scan only starts after your
                  confirmation and the limits below apply. Basis: your consent
                  (Art. 6 (1) (a) GDPR) and our legitimate interest in limiting
                  misuse (Art. 6 (1) (f) GDPR). Requests that are never
                  confirmed are deleted automatically after 48 hours. For
                  confirmed requests no automatic deletion period is currently
                  set up; we delete them on an informal email.</td></tr>
          <tr><th>Scan run and result file</th>
              <td>After the scan we file the run: domain, time, score, number
                  of findings, the recipient address and the complete scan
                  result as a file. The result describes the scanned website;
                  it contains personal data only in so far as that data is
                  publicly visible there – a contact address in the legal
                  notice, for instance. What for: so that it remains traceable
                  which report went to whom, and so that you find it in the
                  portal if you later create an account with the same address
                  and verify the domain. Basis: legitimate interest (Art. 6 (1)
                  (f) GDPR). Retention: 24 months (section 6). If you object by
                  informal email, we delete the run earlier.</td></tr>
          <tr><th>IP address when submitting the form</th>
              <td>To limit misuse (at most three requests per hour per IP
                  address and per recipient address). What counts is the
                  address passed on by our own upstream server – not a value
                  the browser sends itself. Basis: legitimate interest
                  (Art. 6 (1) (f) GDPR). The address is held in memory only
                  and discarded after an hour – it is written neither to a
                  file nor to the database.</td></tr>
          <tr><th>Connection data when the page is called</th>
              <td>Technically necessary data that our hosting provider
                  processes when delivering the page. Basis: legitimate
                  interest in secure operation (Art. 6 (1) (f) GDPR).</td></tr>
        </table>
        <p><strong>Confirm first, then scan (double opt-in).</strong> So that
           a report only reaches those entitled to it, your email address must
           belong to the domain being scanned. We first send a confirmation
           email to that address; the scan only starts once you click the link
           in it. The link is valid for 24 hours and works exactly once.
           Whoever enters someone else's domain therefore receives nothing as
           long as nobody with access to that domain's mailbox agrees.</p>
        <p>Bare suffixes such as <code>de</code>, <code>co.uk</code> or
           <code>github.io</code> and domains of freemail services such as
           <code>gmail.com</code> or <code>gmx.de</code> are not accepted as
           targets: there a mailbox does not belong to the scanned website. At
           most five requests per 24 hours go to the same address, and there
           is an overall cap on all requests through the form. A scan
           requested through the form never uses credentials stored in the
           portal (section 5).</p>

        <h2>4. Data in the customer portal</h2>
        <p>Registering creates an account. The legal basis throughout is the
           performance of the user agreement, or steps taken at your request
           prior to entering into it (Art. 6 (1) (b) GDPR), unless stated
           otherwise below.</p>
        <table>
          <tr><th>Data</th><td>What for and on what basis</td></tr>
          <tr><th>Email address</th>
              <td>Your unique identifier for signing in, and the recipient of
                  confirmation, password and report emails. If someone tries
                  to sign in with your address and a password although your
                  account does not have one yet, we send a link to this
                  address with which you set one. You receive the same link
                  via “Forgot password” and via the “Reset password” button in
                  the account settings. In total, at most three emails with a
                  link per hour go to an account.</td></tr>
          <tr><th>Username</th>
              <td>Voluntary, only a display name used to address you. You can
                  leave the field empty.</td></tr>
          <tr><th>Password</th>
              <td>We do <strong>not store your password</strong>, only a check
                  value derived from it (PBKDF2 with a random salt). The
                  password cannot be recomputed from it. We cannot see it
                  either.</td></tr>
          <tr><th>Interface language</th>
              <td>German or English, stored with your account so that reports
                  and emails reach you in your language. You change it with
                  the “DE | EN” switch or in the account settings.</td></tr>
          <tr><th>Sign-in time, registration time</th>
              <td>Traceability of the account and your own oversight of active
                  sessions.</td></tr>
          <tr><th>Failed sign-in attempts</th>
              <td>After five failed attempts the account is locked for 15
                  minutes. That protects your account against systematic
                  password guessing. Basis: legitimate interest (Art. 6 (1)
                  (f) GDPR). The counter resets on the next successful
                  sign-in.</td></tr>
          <tr><th>Second factor (voluntary)</th>
              <td>If you set up a passkey or an authenticator app, we store
                  for the passkey only its public key, for the app the shared
                  secret in encrypted form (as in section 5) and the time step
                  of the last accepted code – every code works once. In
                  addition the name you give it and the times of setup and last
                  use. Recovery codes exist only as a check value.</td></tr>
          <tr><th>Failed attempts at the second factor</th>
              <td>We count them per session and per account. After five in
                  one session it ends; after five on the account – across all
                  sessions – the second factor is locked for 15 minutes, and we
                  send you an email about it to the account's address. That
                  protects against guessing codes when someone knows your
                  password. Basis: legitimate interest (Art. 6 (1) (f) GDPR).
                  The counter resets on the next successful
                  confirmation.</td></tr>
          <tr><th>Sessions</th>
              <td>So that you stay signed in. Only a check value of the
                  session token is stored, not the token itself. You can see
                  your active sessions on the account page.</td></tr>
          <tr><th>Your domains and their verification</th>
              <td>Domain name, verification method and time of confirmation.
                  Verification is mandatory before a domain may be scanned
                  repeatedly – it makes sure nobody has someone else's site
                  monitored under their own identity. Once it is older than
                  30 days, we check it again before the next scheduled scan and
                  before stored access is used; for this we retrieve the DNS
                  record or the verification file of your domain. If that
                  fails, the verification lapses and repeated scanning pauses
                  until you verify the domain again. With the verification we
                  assign to your account earlier free-scan runs of this domain
                  that went to your account's address.</td></tr>
          <tr><th>Scan jobs and scan runs</th>
              <td>Time, resulting score, number of findings and the reference
                  to the result file. The history and the comparison of two
                  runs are built from this.</td></tr>
          <tr><th>Result files</th>
              <td>The complete scan result is held as a file on the same
                  server. It describes <em>your website</em>; it contains
                  personal data only in so far as that data is publicly
                  visible on the scanned site – a contact address in the legal
                  notice, for instance.</td></tr>
        </table>

        <h2>5. Stored credentials for your own system</h2>
        <p>In the portal you can store access to your content management
           system or shop for a verified domain, a WordPress application
           password for instance. Only then does the scan see what stays
           invisible from outside: exact extension versions, pending updates,
           user roles.</p>
        <p><strong>This is the most sensitive thing we store – and we treat it
           accordingly.</strong></p>
        <table>
          <tr><th>Voluntary</th>
              <td>Without stored access the scan still runs, just without this
                  inside view. You can remove the access in the portal at any
                  time; it is then deleted immediately and permanently.</td></tr>
          <tr><th>Only for verified domains</th>
              <td>Without confirmed domain verification the form accepts no
                  access. Otherwise it would be a way to park someone else's
                  credentials under any identity.</td></tr>
          <tr><th>Stored encrypted</th>
              <td>The secret exists in the database only as ciphertext
                  (Fernet: AES-128 in CBC mode, secured with HMAC-SHA256). The
                  key for it sits separately in the server environment and not
                  in the database. Whoever captures the database still holds
                  none of your access.</td></tr>
          <tr><th>Never shown again</th>
              <td>Once stored, the portal never outputs the secret again – not
                  even to you. Whoever forgets it enters a new one. A form
                  that displays stored credentials again would be a read-out
                  channel for anyone who takes over a session.</td></tr>
          <tr><th>Not in the data export</th>
              <td>The export under Art. 20 GDPR states <em>that</em> access is
                  stored and of what kind – not the secret itself. An export
                  is a file that travels on by email; a live key has no
                  business being there.</td></tr>
          <tr><th>What it is used for</th>
              <td>Solely for scan runs of your own domain started by your
                  account – in the portal or as a recurring scan. A scan
                  through the form on the home page and runs of another
                  account that has verified the same domain never receive the
                  access. If your domain verification is older than 30 days, it
                  is checked again before use; if that fails, the access stays
                  unused. The scan reads: it changes no content, installs
                  nothing and deletes nothing.</td></tr>
          <tr><th>Only to your own site</th>
              <td>The access goes only to addresses with exactly the scheme,
                  host and port of your verified site; with redirects every
                  step is checked individually. External links, third-party
                  files, form targets on other servers and Google's load-time
                  measurement do not receive it. Shopify access goes only to
                  the administration interface of your shop under
                  <code>myshopify.com</code>.</td></tr>
          <tr><th>Basis</th>
              <td>Performance of the scan order (Art. 6 (1) (b) GDPR).</td></tr>
        </table>
        <p><strong>Our recommendation:</strong> store an application password,
           not your administrator password. An application password can be
           revoked on its own, opens only the programming interface and not
           the administration surface, and it works alongside two-factor
           sign-in. The administrator password remains possible because older
           installations can do nothing else – it is the worse route
           nonetheless.</p>
        <p>If the scan sees personal data from your installation through this
           access, the user accounts of your own editorial team for instance,
           then <em>you</em> are the controller for it and we are your
           processor. For that case the
           <a href="{pfade['avv']}">data processing agreement</a> under
           Art. 28 GDPR applies, which you conclude when storing access.</p>

        <h2>6. How long we store</h2>
        <table>
          <tr><th>Data</th><td>Retention</td></tr>
          <tr><th>Account</th>
              <td>Until you delete it. We do not delete it of our own accord
                  while you are using it.</td></tr>
          <tr><th>Scan runs and reports</th>
              <td><strong>24 months</strong> from the time of the run – for
                  the free scan too, there including the recipient address.
                  After that a daily job deletes the result file and the
                  history entry. This happens automatically, without you having
                  to do anything.</td></tr>
          <tr><th>Request through the form, never confirmed</th>
              <td>48 hours, then the daily job deletes it.</td></tr>
          <tr><th>Request through the form, confirmed</th>
              <td>Currently without an automatic deletion period; we delete it
                  on an informal email.</td></tr>
          <tr><th>Confirmation link of the free scan</th>
              <td>24 hours, invalid thereafter. It works exactly once.</td></tr>
          <tr><th>Domain verification</th>
              <td>Until you remove the domain or delete the account. Once it
                  is older than 30 days, it is checked again before its next
                  use and lapses if that fails.</td></tr>
          <tr><th>Stored access</th>
              <td>Until you remove it, remove the domain or delete the
                  account – whichever comes first.</td></tr>
          <tr><th>Session</th>
              <td>30 days, or until you sign out.</td></tr>
          <tr><th>Confirmation link for registration</th>
              <td>24 hours, invalid thereafter. It works exactly once.</td></tr>
          <tr><th>Link to set or reset the password</th>
              <td>60 minutes, invalid thereafter. It works exactly once.</td></tr>
          <tr><th>Lockout after failed attempts</th>
              <td>15 minutes – for the password as for the second
                  factor.</td></tr>
          <tr><th>IP address for the misuse limit</th>
              <td>One hour, in memory only.</td></tr>
        </table>
        <p>If you delete your account, the scan runs remain as anonymous rows:
           they then belong to no person, and neither account nor email
           address is attached to them any more. If you also want the reports
           themselves removed, delete the respective domain in the portal
           beforehand – the associated reports go with it.</p>

        <h2>7. Access, export and deletion – directly in the portal</h2>
        <p>You do not have to write to us for this. On the account page you
           will find:</p>
        <ul>
          <li><strong>Data export</strong> – all data stored for your account
              as a JSON file, in a common, machine-readable format (Art. 15
              and Art. 20 GDPR). Without the password check value and without
              stored secrets: both are means of access and not information
              about your person.</li>
          <li><strong>Delete account</strong> – deletes account, sessions,
              domains and stored access immediately and irreversibly (Art. 17
              GDPR). There is no follow-up email; the confirmation in the form
              is the last chance to turn back.</li>
          <li><strong>View sessions</strong> – which sign-ins are currently
              active.</li>
        </ul>

        <h2>8. Audience measurement with Matomo</h2>
        <p>We measure which pages are called – <strong>without cookies,
           without a consent banner and without your address ever arriving
           anywhere in full</strong>. For this we use Matomo, open-source
           software that we operate ourselves. It is not Google Analytics and
           not a service of an outside company.</p>
        <table>
          <tr><th>No cookies</th>
              <td>Matomo runs here in cookie-free mode
                  (<code>disableCookies</code>). Nothing is stored on your
                  device and nothing is read from it. That is why § 25 TDDDG
                  does not apply, and why there is no consent banner.</td></tr>
          <tr><th>Address shortened before it leaves us</th>
              <td>Your IP address is shortened on our web server – for IPv4 to
                  the first two blocks (<code>203.0.113.42</code> becomes
                  <code>203.0.0.0</code>), for IPv6 to the first 48 bits. Only
                  this shortened form reaches the analysis. The full address is
                  stored nowhere. This is not a setting that could change by
                  accident but is fixed in the software.</td></tr>
          <tr><th>On our own domain</th>
              <td>The counter is delivered by <code>websecureaudit.de</code>
                  itself and the measurements go to
                  <code>websecureaudit.de</code>. Your browser builds no
                  connection to an outside domain. The server running the
                  analysis is our own and also stands in Germany.</td></tr>
          <tr><th>Do Not Track is respected</th>
              <td>If you have activated “Do Not Track” in your browser,
                  nothing is measured. You need do nothing further.</td></tr>
          <tr><th>What is collected</th>
              <td>Page called, referrer, time, shortened IP address, browser
                  type, operating system and screen size. No names, no
                  addresses, no form entries. Our server passes only a fixed
                  list of measurement values on to the analysis; a visitor
                  identifier, location data or a timestamp that a browser
                  might send along is discarded.</td></tr>
          <tr><th>Basis and duration</th>
              <td>Legitimate interest in designing the website to suit demand
                  (Art. 6 (1) (f) GDPR). The measurement data is deleted after
                  12 months.</td></tr>
          <tr><th>Objection</th>
              <td>Activate “Do Not Track”, or write us an informal email to
                  <a href="mailto:{a["mail"]}">{a["mail"]}</a>
                  (Art. 21 GDPR).</td></tr>
        </table>
        <p><strong>Why we disclose this although it would go
           unnoticed:</strong> among other things we check other people's
           websites for whether they declare their measurement tools
           correctly. What we ask for there applies here first.</p>

        <h2>8a. Cookies</h2>
        <p><strong>websecureaudit.de sets no cookies</strong> and stores
           nothing on your device – the audience measurement included, see
           above. No advertising tools are embedded, and no content is loaded
           from outside servers: no external fonts, no CDN scripts, no
           embedded maps or videos.</p>
        <p><strong>app.websecureaudit.de sets at most two cookies.</strong>
           As soon as you sign in: <code>wsa_sitzung</code>. It holds your
           session token, is valid for 30 days, cannot be read by scripts in
           the browser (HttpOnly), is transmitted only over HTTPS (Secure) and
           is not sent to outside sites (SameSite=Lax). It is deleted when you
           sign out.</p>
        <p>If you choose a language – with the “DE | EN” switch, in the
           account settings or via a link from the English website – the
           portal remembers it in the cookie <code>wsa_sprache</code>. It
           holds only “de” or “en”, no identifier, is valid for one year,
           cannot be read by scripts (HttpOnly), is transmitted only over
           HTTPS (Secure) and is not sent to outside sites
           (SameSite=Lax).</p>
        <p>There is therefore no consent banner on either site, and for two
           separate reasons. The audience measurement stores nothing on your
           device and reads nothing from it – but § 25 TDDDG presupposes
           exactly that and therefore does not apply here. And the two
           cookies in the portal are exempt from consent under § 25 (2) no. 2
           TDDDG because they are strictly necessary for providing the service
           you expressly requested – without the sign-in cookie there is no
           sign-in, and the language cookie is only set when you choose a
           language, to deliver the pages to you in that language. We store
           nothing else on your device.</p>
        <p>The PayPal donation button is an ordinary link. Only when you click
           it do you reach PayPal; PayPal's privacy notices apply there.</p>

        <h2>8b. If you buy additional scans</h2>
        <p>If you buy additional scans, payment is handled through
           <strong>PayPal</strong>. The following data is processed:</p>
        <table>
          <tr><th>Transmitted to PayPal</th>
              <td>Amount, currency and the scanned domain as the payment
                  reference. <strong>You enter your payment details
                  exclusively at PayPal</strong> – account or card details
                  never reach us.</td></tr>
          <tr><th>Stored with us</th>
              <td>PayPal's order number, the domain, the amount, the payment
                  status and the time. With this we can show what the scans
                  were unlocked for.</td></tr>
          <tr><th>Basis</th>
              <td>Performance of the purchase contract (Art. 6 (1) (b) GDPR)
                  and retention duties under commercial and tax law
                  (Art. 6 (1) (c) GDPR).</td></tr>
          <tr><th>Retention</th>
              <td>Payment records <strong>10 years</strong> under § 147 AO and
                  § 257 HGB. This period takes precedence over deletion on
                  request – we may not shorten it.</td></tr>
          <tr><th>Third country</th>
              <td>PayPal is a provider seated outside the EEA (PayPal (Europe)
                  S.à r.l. et Cie, S.C.A., Luxembourg, with group ties to the
                  USA). The transfer relies on Art. 49 (1) (b) GDPR: it is
                  necessary for the performance of the contract you conclude
                  with us. PayPal's privacy notices apply in addition.</td></tr>
        </table>
        <p>If you only use the free scan, none of these records comes into
           being.</p>

        <h2>9. Purposes of processing at a glance</h2>
        <ul>
          <li>Carrying out the requested scan of a domain</li>
          <li>Delivering the report to the email address given</li>
          <li>Running an account with history and repeated scans</li>
          <li>Proving that a domain is attributable to you</li>
          <li>Handling enquiries through the system audit form</li>
          <li>Limiting misuse and operating securely</li>
          <li>Cookie-free audience measurement for designing the website</li>
          <li>Handling the purchase of additional scans</li>
        </ul>
        <p>No processing beyond this takes place. There is no automated
           decision-making and no profiling. We do not use your address for
           advertising and do not pass it on.</p>

        <h2>10. Data protection officer</h2>
        <p>No data protection officer has been appointed: the conditions of
           Art. 37 GDPR and § 38 BDSG are not met. For all data protection
           questions you reach the controller directly at
           <a href="mailto:{a["mail"]}">{a["mail"]}</a>.</p>

        <h2>11. Recipients</h2>
        <p>Website, portal, database and mailbox are operated at Mittwald CM
           Service GmbH &amp; Co. KG, Königsberger Straße 4–6, 32339
           Espelkamp. The company acts as a processor under Art. 28 GDPR; a
           corresponding agreement is in place. The servers stand in
           Germany.</p>
        <p>Your data is not passed on to any further third parties. We do not
           sell data.</p>

        <h2>12. Transfers to third countries</h2>
        <p>For the free scan, the portal and the audience measurement, no
           transfer of personal data to a third country outside the EU or the
           EEA takes place. Website, portal, scan, analysis and mailbox run
           entirely in Germany.</p>
        <p>For completeness we name three points of contact with providers
           outside the EEA:</p>
        <ul>
          <li><strong>When buying additional scans</strong>, payment data is
              transmitted to PayPal – see section 8b. This concerns only those
              who actually buy.</li>
        </ul>
        <ul>
          <li>The <strong>donation button</strong> links to PayPal. It is an
              ordinary link: as long as you do not click it, no data is
              transmitted to PayPal.</li>
          <li>To measure load time, the scan may call
              <strong>Google's PageSpeed Insights interface</strong>. What is
              transmitted is solely the address of the publicly reachable page
              being scanned – no data about you, no email address, no
              visitor's IP address. If the interface is not set up, the call
              does not happen, and the report says so.</li>
        </ul>

        <h2>13. What happens during the scan</h2>
        <p>The scan calls the domain given the way a visitor or a search
           engine would: read-only, without intervening in the system. No
           vulnerabilities are exploited. If you have stored access under
           section 5, the scan additionally signs in to your own system –
           likewise read-only.</p>
        <p>The report is sent by email to the confirmed address. The scan
           result is retained – for the free scan as in the portal – as
           described in section 6; the PDF is generated for sending and not
           filed separately.</p>

        <h2>14. Data security</h2>
        <ul>
          <li>All connections run exclusively over HTTPS.</li>
          <li>Passwords exist only as a PBKDF2 check value with a random
              salt.</li>
          <li>Session and one-time tokens are held in the database only as a
              check value.</li>
          <li>Links for confirming an account and for setting a password
              carry their token in the address; the server's access log masks
              it, as well as passwords transmitted in the address by
              mistake.</li>
          <li>Every account needs a password; without one, an account can only
              reach the page where it sets one. Changing or setting the
              password ends all other sessions.</li>
          <li>The second factor is protected against guessing; every code
              from the authenticator app works only once.</li>
          <li>Stored access is encrypted; the key sits separately from the
              database. It goes only to your verified site.</li>
          <li>Forms are protected against cross-site request forgery (CSRF
              tokens).</li>
          <li>The scan refuses targets on the internal network, so that it
              cannot be misused as a tool against third-party systems.</li>
        </ul>

        <h2>15. Your rights</h2>
        <ul>
          <li>Access to the data processed about you (Art. 15 GDPR)</li>
          <li>Rectification (Art. 16) and erasure (Art. 17)</li>
          <li>Restriction of processing (Art. 18)</li>
          <li>Data portability (Art. 20)</li>
          <li>Objection to processing based on legitimate interests
              (Art. 21)</li>
          <li>Withdrawal of consent given, with effect for the future
              (Art. 7 (3)) – an informal email is enough</li>
        </ul>
        <p>For access, export and deletion the quickest route is the account
           page in the portal (section 7). For everything else an email to
           <a href="mailto:{a["mail"]}">{a["mail"]}</a> is enough.</p>
        <p>Right to lodge a complaint with a supervisory authority; the one
           responsible for us is: Der Hamburgische Beauftragte für Datenschutz
           und Informationsfreiheit, Ludwig-Erhard-Straße 22, 20459
           Hamburg.</p>

        <h2>16. Status</h2>
        <p>This policy is as of {stand}. If something about the processing
           changes, we change it with it.</p>
    """
