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

        <h2>Authorised representative</h2>
        <p>{_html.escape(a["name"])} (sole proprietorship, not entered in the
           commercial register).</p>

        <h2>Responsible for content pursuant to § 18 (2) MStV</h2>
        <p>{_html.escape(a["name"])}, address as above.</p>

        <h2>Consumer dispute resolution</h2>
        <p>We are neither obliged nor willing to take part in dispute
           resolution proceedings before a consumer arbitration board
           (§ 36 VSBG).</p>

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
        "beschreibung": "Provider, address and contact pursuant to § 5 DDG, "
                        "person responsible under § 18 MStV, and notes on "
                        "liability for audit results.",
        "seo_titel": "Legal notice and provider identification – websecureaudit"},
    "widerruf": {
        "titel": "Right of withdrawal",
        "beschreibung": "Right of withdrawal when purchasing additional "
                        "scans, when it expires under § 356 (5) BGB, the "
                        "consequences of withdrawal and the model form.",
        "seo_titel": "Right of withdrawal and model form for purchases"},
}
