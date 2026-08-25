"""Die Texte der Inhaltsseiten, deutsch und englisch nebeneinander.

Hier stehen Hilfe und Kontakt. Beide sind wie die Startseite gebaut:
gleicher Aufbau in beiden Sprachen, nur der Text wechselt – deshalb eine
Tabelle und keine zwei Seitenfassungen. Siehe die Begründung in
[landingtexte.py](landingtexte.py).

Die Rechtstexte kommen hier ausdrücklich **nicht** hinein. Dort ist die
englische Fassung ein eigenes Dokument mit eigenem Vorbehalt, kein
übersetzter Schnipsel.
"""
from __future__ import annotations

import sprachen

KONTAKT: dict[str, dict[str, str]] = {
    "titel": {"de": "Kontakt", "en": "Contact"},
    "seo_titel": {
        "de": "Kontakt zum Website-Audit: E-Mail und Postanschrift",
        "en": "Contact the website audit: email and postal address"},
    "beschreibung": {
        "de": "So erreichst du uns: E-Mail und Postanschrift für Fragen zur "
              "Prüfung, zum Portal, zu Rechnungen und für Anfragen zum "
              "System-Audit mit Zugang.",
        "en": "How to reach us: email and postal address for questions about "
              "the scan, the portal, invoices and requests for a system "
              "audit with access."},
    "einleitung": {
        "de": "Fragen zum Bericht, zu einem einzelnen Befund oder zur "
              "Zusammenarbeit beantworten wir per E-Mail.",
        "en": "Questions about the report, about a single finding or about "
              "working together are answered by email."},
    "h_mail": {"de": "E-Mail", "en": "Email"},
    "antwortzeit": {
        "de": "Wir antworten in der Regel innerhalb von zwei Werktagen. Wenn "
              "es um einen konkreten Bericht geht, nenn bitte die geprüfte "
              "Domain und das Datum der Prüfung – beides steht im Kopf des "
              "Berichts.",
        "en": "We usually reply within two working days. If it is about a "
              "particular report, please name the domain scanned and the "
              "date of the scan – both are in the report header."},
    "h_anschrift": {"de": "Anschrift", "en": "Postal address"},
    "h_start": {"de": "Audit Start", "en": "Start an audit"},
    "start": {
        "de": "Einen Scan startest du direkt über das "
              "<a href=\"{anfrage}\">Formular auf der Startseite</a>. Dafür "
              "brauchst du kein Konto; die E-Mail-Adresse muss lediglich zur "
              "geprüften Domain gehören.",
        "en": "You start a scan directly from the "
              "<a href=\"{anfrage}\">form on the home page</a>. No account "
              "needed; the email address merely has to belong to the domain "
              "being scanned."},
    "luecke": {
        "de": "<strong>Sicherheitslücke gefunden?</strong> Wenn du ein "
              "Problem an dieser Seite selbst entdeckst, schreib bitte an "
              "<a href=\"mailto:{mail}\">{mail}</a>, bevor du es "
              "veröffentlichst. Wir melden uns zurück.",
        "en": "<strong>Found a security hole?</strong> If you discover a "
              "problem in this site itself, please write to "
              "<a href=\"mailto:{mail}\">{mail}</a> before publishing it. We "
              "will get back to you."},
}

# Die 17 Prüfbereiche, in der Reihenfolge der Seite.
HILFE_BEREICHE = {
    "de": ["Sicherheit: Header, Cookies, Formulare, Mixed Content",
           "Authentifizierung, Session und Zugriff",
           "TLS und Zertifikat",
           "Öffentlich erreichbare Pfade und Dateien",
           "Aktualität von Core, Plugins und Bibliotheken",
           "SEO",
           "GEO – Sichtbarkeit in KI-Systemen",
           "GEO – Geo-Targeting und Mehrsprachigkeit",
           "Performance und Core Web Vitals – inklusive Google Lighthouse und "
           "den Felddaten echter Nutzer aus dem Chrome UX Report",
           "Barrierefreiheit / BFSG",
           "Backend und Betrieb",
           "Datenschutz / DSGVO",
           "Consent und § 25 TDDDG",
           "Pflichtangaben und Informationspflichten",
           "NIS2 / BSIG",
           "Digital Services Act",
           "KI-Governance nach AI Act und KI-Sicherheit"],
    "en": ["Security: headers, cookies, forms, mixed content",
           "Authentication, session and access",
           "TLS and certificate",
           "Publicly reachable paths and files",
           "Currency of core, plugins and libraries",
           "SEO",
           "GEO – visibility in AI systems",
           "GEO – geo-targeting and multilingual setup",
           "Performance and Core Web Vitals – including Google Lighthouse and "
           "field data from real users in the Chrome UX Report",
           "Accessibility / German Accessibility Act",
           "Backend and operations",
           "Data protection / GDPR",
           "Consent and § 25 TDDDG",
           "Mandatory disclosures and information duties",
           "NIS2 / BSIG",
           "Digital Services Act",
           "AI governance under the AI Act, and AI security"],
}

HILFE: dict[str, dict[str, str]] = {
    "titel": {"de": "Hilfe", "en": "Help"},
    "seo_titel": {
        "de": "Hilfe: Ablauf, Prüfbereiche und Grenzen der Prüfung",
        "en": "Help: how the scan works, what it covers and where it stops"},
    "beschreibung": {
        "de": "Wie die Prüfung abläuft, welche 17 Bereiche geprüft werden, "
              "wie das Freigabeurteil zu lesen ist, was die Ladezeitwerte "
              "bedeuten und wo die Grenzen liegen.",
        "en": "How the scan runs, which 17 areas it covers, how to read the "
              "release verdict, what the load-time numbers mean and where "
              "the limits are."},
    "einleitung": {
        "de": "Diese Seite erklärt, was die Prüfung tut, was du bekommst und "
              "wo die Grenzen liegen. Wenn eine Frage offenbleibt, schreib an "
              "<a href=\"mailto:{mail}\">{mail}</a>.",
        "en": "This page explains what the scan does, what you get and where "
              "the limits are. If a question stays open, write to "
              "<a href=\"mailto:{mail}\">{mail}</a>."},

    "h_kurz": {"de": "In drei Sätzen", "en": "In three sentences"},
    "kurz": {
        "de": "Du gibst eine Domain und eine dazugehörige E-Mail-Adresse ein. "
              "Wir rufen die Seite lesend ab, bewerten sie in 17 "
              "Prüfbereichen und erzeugen daraus einen Bericht mit "
              "Freigabeurteil, Einzelbefunden, Phasenplan und "
              "Kostenindikation. Den Bericht bekommst du als PDF per E-Mail.",
        "en": "You enter a domain and a matching email address. We fetch the "
              "site read-only, assess it across 17 areas and produce a report "
              "with a release verdict, individual findings, a phase plan and "
              "a cost indication. The report arrives as a PDF by email."},

    "h_ablauf": {"de": "Ablauf", "en": "How it runs"},
    "ablauf.1": {
        "de": "<strong>Formular absenden.</strong> Die Seite bestätigt "
              "sofort; die Prüfung läuft im Hintergrund.",
        "en": "<strong>Submit the form.</strong> The page confirms "
              "immediately; the scan runs in the background."},
    "ablauf.2": {
        "de": "<strong>Prüfung.</strong> Wir rufen bis zu acht Seiten der "
              "Domain ab. Das dauert meist unter einer Minute.",
        "en": "<strong>Scan.</strong> We fetch up to eight pages of the "
              "domain. That usually takes under a minute."},
    "ablauf.3": {
        "de": "<strong>Bericht.</strong> Du bekommst eine E-Mail mit dem PDF "
              "im Anhang. In der Mail stehen bereits Note, Freigabeurteil und "
              "die dringendsten Punkte.",
        "en": "<strong>Report.</strong> You get an email with the PDF "
              "attached. The mail already carries the score, the release "
              "verdict and the most urgent points."},

    "h_voraussetzungen": {"de": "Voraussetzungen", "en": "Requirements"},
    "vor.1": {
        "de": "<strong>Die E-Mail-Adresse muss zur Domain gehören.</strong> "
              "Für <code>beispiel.de</code> also eine Adresse, die auf "
              "<code>@beispiel.de</code> endet. Andernfalls bricht das "
              "Formular mit einer Fehlermeldung ab. So geht ein Bericht über "
              "eine Domain nur an jemanden, der ein Postfach dieser Domain "
              "lesen kann.",
        "en": "<strong>The email address must belong to the domain.</strong> "
              "For <code>example.com</code> that means an address ending in "
              "<code>@example.com</code>. Otherwise the form stops with an "
              "error. That way a report about a domain only reaches someone "
              "who can read a mailbox of that domain."},
    "vor.2": {
        "de": "<strong>Die Domain muss öffentlich erreichbar sein.</strong> "
              "Adressen im lokalen Netz, <code>localhost</code> und interne "
              "IP-Bereiche werden abgewiesen.",
        "en": "<strong>The domain must be publicly reachable.</strong> "
              "Addresses on the local network, <code>localhost</code> and "
              "internal IP ranges are rejected."},
    "vor.3": {
        "de": "<strong>Höchstens drei Prüfungen pro Stunde</strong> je "
              "Absender und je Empfängeradresse.",
        "en": "<strong>At most three scans per hour</strong> per sender and "
              "per recipient address."},

    "h_geprueft": {"de": "Was geprüft wird", "en": "What gets checked"},
    "geprueft_ende": {
        "de": "Wie das im Ergebnis aussieht, zeigt der "
              "<a href=\"{beispiel}\">Beispiel-Report</a>.",
        "en": "What that looks like in practice is shown by the "
              "<a href=\"{beispiel}\">example report</a>."},

    "h_ladezeit": {
        "de": "Ladezeit: was die Zahlen bedeuten",
        "en": "Load time: what the numbers mean"},
    "ladezeit.intro": {
        "de": "Die Ladezeit schätzen wir nicht, wir holen sie bei Google – "
              "über dieselbe Schnittstelle, aus der auch PageSpeed Insights "
              "seine Werte bezieht. Im Bericht stehen deshalb <strong>zwei "
              "Messungen, die nicht dasselbe sind</strong>. Sie zu "
              "verwechseln ist der häufigste Fehler beim Lesen solcher "
              "Berichte.",
        "en": "We do not estimate load time, we fetch it from Google – "
              "through the same interface PageSpeed Insights draws its "
              "numbers from. The report therefore carries <strong>two "
              "measurements that are not the same thing</strong>. Confusing "
              "them is the most common mistake when reading such reports."},
    "ladezeit.labor_th": {
        "de": "Laborwert (Lighthouse)", "en": "Lab value (Lighthouse)"},
    "ladezeit.labor_td": {
        "de": "Eine einzelne Messung unter genormten Bedingungen: "
              "gedrosseltes Mobilfunknetz, Mittelklassegerät, leerer Cache. "
              "Sie sagt nicht, wie schnell deine Seite für einen bestimmten "
              "Besucher ist – sondern wie schnell sie unter immer gleichen "
              "Bedingungen ist. Genau deshalb lässt sich damit vergleichen, "
              "ob eine Änderung etwas gebracht hat. Enthalten: LCP, FCP, "
              "Speed Index, Total Blocking Time und CLS.",
        "en": "A single measurement under standardised conditions: throttled "
              "mobile network, mid-range device, empty cache. It does not say "
              "how fast your page is for any particular visitor – it says how "
              "fast it is under conditions that never change. That is exactly "
              "why it lets you compare whether a change achieved anything. "
              "Included: LCP, FCP, Speed Index, Total Blocking Time and CLS."},
    "ladezeit.feld_th": {
        "de": "Felddaten (Core Web Vitals)",
        "en": "Field data (Core Web Vitals)"},
    "ladezeit.feld_td": {
        "de": "Was echte Besucher in den letzten 28 Tagen erlebt haben, "
              "erhoben im Chrome UX Report. <strong>Das ist der Wert, nach "
              "dem Google rankt</strong> – der Laborwert ist nur die "
              "Simulation dazu. Weichen beide auseinander, gilt das Feld.",
        "en": "What real visitors experienced over the past 28 days, "
              "collected in the Chrome UX Report. <strong>This is the number "
              "Google ranks on</strong> – the lab value is only the "
              "simulation of it. Where the two disagree, the field wins."},
    "ladezeit.torte": {
        "de": "Die Felddaten erscheinen im Bericht als <strong>Tortendiagramm "
              "je Metrik</strong>: wie viele Besucher gut, "
              "verbesserungswürdig oder schlecht bedient wurden. Das ist die "
              "Information, die eine einzelne Zahl unterschlägt. Ein "
              "mittelmäßiger Durchschnitt kann bedeuten, dass alle "
              "mittelmäßig laden – oder dass die meisten sehr schnell laden "
              "und eine Minderheit sehr langsam. Nur der zweite Fall hat eine "
              "klare Ursache, und nur dann lohnt es, ihr nachzugehen.",
        "en": "The field data appears in the report as a <strong>pie chart "
              "per metric</strong>: how many visitors were served well, "
              "adequately or badly. That is the information a single number "
              "hides. A mediocre average can mean everyone loads mediocrely – "
              "or that most load very fast and a minority very slowly. Only "
              "the second case has a clear cause, and only then is it worth "
              "chasing."},
    "ladezeit.perzentil": {
        "de": "Der ausgewiesene Wert ist immer das <strong>75. "
              "Perzentil</strong>: drei von vier Aufrufen waren mindestens so "
              "schnell. Google nimmt bewusst nicht den Durchschnitt, weil der "
              "genau die langsamen Aufrufe verdeckt, um die es geht.",
        "en": "The figure shown is always the <strong>75th "
              "percentile</strong>: three out of four visits were at least "
              "that fast. Google deliberately avoids the average, because it "
              "hides precisely the slow visits that matter."},
    "ladezeit.wenig_verkehr": {
        "de": "<strong>Hat deine Seite zu wenig Verkehr, gibt es keine "
              "Felddaten.</strong> Google veröffentlicht sie erst ab einer "
              "Mindestzahl von Aufrufen, damit sich daraus keine einzelnen "
              "Personen ableiten lassen. Der Bericht sagt das dann "
              "ausdrücklich. Es ist keine schlechte Note, sondern eine "
              "Auskunft über die Datenlage – bewertet wird dann allein nach "
              "dem Laborwert.",
        "en": "<strong>If your site has too little traffic, there is no field "
              "data.</strong> Google only publishes it above a minimum number "
              "of visits, so that individual people cannot be derived from "
              "it. The report says so explicitly. It is not a bad mark but a "
              "statement about the data available – the assessment then rests "
              "on the lab value alone."},
    "ladezeit.massnahmen": {
        "de": "Dazu führt der Bericht die <strong>Einzelmaßnahmen</strong> "
              "auf, die Lighthouse gefunden hat, jeweils mit dem bezifferten "
              "Zeitgewinn in Sekunden und dem eingesparten Volumen. Sie sind "
              "danach sortiert. Die Summe ist eine Obergrenze, keine "
              "Addition: Die Posten überschneiden sich teilweise, weil "
              "dieselbe Datei in mehreren Zeilen auftauchen kann.",
        "en": "On top of that the report lists the <strong>individual "
              "actions</strong> Lighthouse found, each with the time saved in "
              "seconds and the bytes saved. They are sorted by that. The sum "
              "is an upper bound, not an addition: the items overlap in "
              "places, because the same file can appear in several rows."},

    "h_systeme": {
        "de": "Welche Systeme lassen sich prüfen?",
        "en": "Which systems can be scanned?"},
    "systeme.jede": {
        "de": "<strong>Jede Website, die über HTTP oder HTTPS erreichbar "
              "ist</strong> – die eingesetzte Technik spielt für den größten "
              "Teil der Prüfung keine Rolle. Header, Zertifikat, Consent, "
              "Pflichtangaben, SEO und Barrierefreiheit werden unabhängig "
              "davon bewertet, womit die Seite gebaut wurde.",
        "en": "<strong>Any website reachable over HTTP or HTTPS</strong> – "
              "the technology behind it is irrelevant to most of the scan. "
              "Headers, certificate, consent, mandatory disclosures, SEO and "
              "accessibility are assessed regardless of what the site was "
              "built with."},
    "systeme.erkannt": {
        "de": "Für Versions- und Aktualitätsprüfungen muss das System erkannt "
              "werden. Erkannt werden derzeit unter anderem WordPress und "
              "WooCommerce, Shopify, Shopware, TYPO3, Drupal, Joomla, Contao, "
              "PrestaShop und Laravel, dazu verbreitete Frontend-Bibliotheken "
              "wie React, Vue, Nuxt, Alpine, htmx und jQuery sowie "
              "vorgelagerte Dienste wie Cloudflare, Akamai oder Netlify. Wird "
              "nichts davon erkannt, läuft die Prüfung trotzdem – nur die "
              "systemspezifischen Befunde entfallen.",
        "en": "Version and currency checks need the system to be recognised. "
              "Currently recognised are, among others, WordPress and "
              "WooCommerce, Shopify, Shopware, TYPO3, Drupal, Joomla, Contao, "
              "PrestaShop and Laravel, plus common front-end libraries such "
              "as React, Vue, Nuxt, Alpine, htmx and jQuery, and upstream "
              "services such as Cloudflare, Akamai or Netlify. If none of "
              "them is recognised the scan still runs – only the "
              "system-specific findings fall away."},
    "h_gelesen": {
        "de": "Was gelesen und ausgewertet wird",
        "en": "What gets read and evaluated"},
    "gelesen.1": {
        "de": "HTML der abgerufenen Seiten", "en": "HTML of the pages fetched"},
    "gelesen.2": {
        "de": "HTTP-Header und Cookies", "en": "HTTP headers and cookies"},
    "gelesen.3": {
        "de": "<code>robots.txt</code>, <code>sitemap.xml</code>, "
              "<code>llms.txt</code>",
        "en": "<code>robots.txt</code>, <code>sitemap.xml</code>, "
              "<code>llms.txt</code>"},
    "gelesen.4": {
        "de": "Strukturierte Daten (JSON-LD) und Metaangaben",
        "en": "Structured data (JSON-LD) and meta tags"},
    "gelesen.5": {
        "de": "Eingebundene Skripte und deren Versionsangaben",
        "en": "Embedded scripts and the versions they declare"},
    "gelesen.6": {
        "de": "TLS-Zertifikat und Verbindungsparameter",
        "en": "TLS certificate and connection parameters"},

    "h_grenzen_aussen": {
        "de": "Was von außen nicht geht",
        "en": "What cannot be done from outside"},
    "aussen.1": {
        "de": "Nicht jede Syntax lässt sich analysieren – ausgewertet wird, "
              "was der Server ausliefert. <strong>Quelltext, der auf dem "
              "Server bleibt, ist unsichtbar:</strong> PHP, Python, Java, "
              "Datenbankinhalte, Konfigurationsdateien. Ebenso alles hinter "
              "einer Anmeldung: Benutzerkonten, Plugin-Stände, "
              "Systemdiagnose. Reine APIs ohne HTML-Oberfläche und native "
              "Apps sind ebenfalls kein Ziel dieser Prüfung.",
        "en": "Not every syntax can be analysed – what gets evaluated is what "
              "the server delivers. <strong>Source code that stays on the "
              "server is invisible:</strong> PHP, Python, Java, database "
              "contents, configuration files. Likewise everything behind a "
              "login: user accounts, plugin versions, system diagnostics. "
              "Pure APIs without an HTML surface and native apps are also not "
              "targets of this scan."},
    "aussen.2": {
        "de": "Genau dafür gibt es das <a href=\"{backend}\">Backend-Audit</a>: "
              "mit einem Lesezugang zum jeweiligen System – Shopsystem, CMS, "
              "CRM oder eigene Webanwendung, gleich welcher Technik. Je nach "
              "System ist das ein Konto mit Leserechten, ein API-Token, "
              "Basic-Auth oder ein Session-Cookie. Für WordPress, WooCommerce "
              "und Shopify läuft ein Teil der Prüfung automatisiert; bei "
              "allen anderen Systemen wird der Zugang für die manuelle "
              "Durchsicht genutzt. Das ist <strong>kostenpflichtig und läuft "
              "nur über eine Anfrage</strong>, nicht über das Formular auf "
              "der Startseite. Zugangsdaten schick bitte nie über das "
              "Formular; Umfang und Preis werden vorher vereinbart, der "
              "Zugang gilt nur für den vereinbarten Zeitraum und braucht "
              "lediglich Leserechte.",
        "en": "That is exactly what the <a href=\"{backend}\">backend "
              "audit</a> is for: with read access to the system in question – "
              "shop platform, CMS, CRM or a custom web application, whatever "
              "it is built on. Depending on the system that is an account "
              "with read rights, an API token, basic auth or a session "
              "cookie. For WordPress, WooCommerce and Shopify part of the "
              "check runs automatically; for every other system the access is "
              "used for a manual review. This is <strong>paid and only "
              "happens on request</strong>, not through the form on the home "
              "page. Please never send credentials through the form; scope "
              "and price are agreed beforehand, the access applies only for "
              "the agreed period and needs read rights only."},

    "h_freigabe": {
        "de": "Das Freigabeurteil verstehen",
        "en": "Understanding the release verdict"},
    "freigabe.erteilt_th": {
        "de": "Freigabe erteilt", "en": "Release granted"},
    "freigabe.erteilt_td": {
        "de": "Kein Befund steht der Freigabe entgegen.",
        "en": "No finding stands in the way of release."},
    "freigabe.pruefung_th": {
        "de": "Freigabe nach Prüfung", "en": "Release after review"},
    "freigabe.pruefung_td": {
        "de": "Keine Blocker, aber Punkte, die vor der Freigabe jemand "
              "bewerten muss.",
        "en": "No blockers, but points someone has to assess before release."},
    "freigabe.blockiert_th": {
        "de": "Freigabe blockiert", "en": "Release blocked"},
    "freigabe.blockiert_td": {
        "de": "Mindestens ein Befund verhindert die Freigabe – etwa ein "
              "fehlendes Impressum oder eine fehlende Datenschutzerklärung.",
        "en": "At least one finding prevents release – a missing legal notice "
              "or a missing privacy policy, for instance."},

    "h_kosten": {
        "de": "Aufwände und Kosten im Bericht",
        "en": "Effort and cost in the report"},
    "kosten": {
        "de": "Jeder Befund bekommt eine Aufwandsspanne, die mit dem "
              "Stundensatz des passenden Gewerks multipliziert wird – Backend "
              "110 €, Frontend 100 €, DevOps 125 €, SEO 95 €, "
              "Projektmanagement 115 €. Dazu kommen Projektmanagement und ein "
              "Risikozuschlag von 15 %. Das Ergebnis ist eine "
              "<strong>Indikation für die Budgetplanung, kein "
              "Angebot</strong>.",
        "en": "Every finding gets an effort range, multiplied by the hourly "
              "rate of the trade it belongs to – backend €110, frontend €100, "
              "DevOps €125, SEO €95, project management €115. On top come "
              "project management and a 15 % risk margin. The result is an "
              "<strong>indication for budgeting, not a quotation</strong>."},

    "h_grenzen": {"de": "Grenzen", "en": "Limits"},
    "grenzen.1": {
        "de": "Die Prüfung ist <strong>passiv</strong>: lesender Abruf, keine "
              "Anmeldung, kein Ausnutzen von Schwachstellen. Sie ersetzt "
              "keinen Penetrationstest.",
        "en": "The scan is <strong>passive</strong>: read-only fetching, no "
              "login, no exploitation of weaknesses. It is no substitute for "
              "a penetration test."},
    "grenzen.2": {
        "de": "Rechtliche Einordnungen sind <strong>technische "
              "Indikatoren</strong> und ersetzen keine Rechtsberatung.",
        "en": "Legal classifications are <strong>technical indicators</strong> "
              "and are no substitute for legal advice."},
    "grenzen.3": {
        "de": "Automatisierbar heißt: Für den Befund lässt sich ein "
              "Aufgabenpaket erzeugen, das ein Entwurf ist. Freigaben, "
              "fachliche und rechtliche Bewertungen bleiben beim Menschen.",
        "en": "Automatable means: a task package can be generated for the "
              "finding, and it is a draft. Sign-off and any technical or "
              "legal judgement stay with a human."},
    "grenzen.4": {
        "de": "Geprüft wird der Zustand zum Zeitpunkt des Abrufs. "
              "Rechtsstand der hinterlegten Normen: {stand}.",
        "en": "What is assessed is the state at the moment of fetching. Legal "
              "status of the standards on file: {stand}."},

    "h_probleme": {
        "de": "Wenn etwas nicht klappt", "en": "When something goes wrong"},
    "problem.mail_h3": {
        "de": "Die E-Mail kommt nicht an", "en": "The email does not arrive"},
    "problem.mail": {
        "de": "Sieh zuerst im Spam-Ordner nach; der Absender ist "
              "<code>{mail}</code>. Kommt nach 15 Minuten nichts an, schreib "
              "uns mit der geprüften Domain.",
        "en": "Check the spam folder first; the sender is <code>{mail}</code>. "
              "If nothing arrives within 15 minutes, write to us with the "
              "domain you scanned."},
    "problem.adresse_h3": {
        "de": "„Die E-Mail-Adresse muss zur geprüften Domain gehören\"",
        "en": "“The email address must belong to the domain being scanned”"},
    "problem.adresse": {
        "de": "Das ist die Eigentumsprüfung. Nutz eine Adresse der Domain. "
              "Hast du keine, meld dich per <a href=\"{kontakt}\">Kontakt</a>.",
        "en": "That is the ownership check. Use an address of the domain. If "
              "you have none, get in touch via <a href=\"{kontakt}\">"
              "contact</a>."},
    "problem.dns_h3": {
        "de": "„Diese Domain ist im DNS nicht auflösbar\"",
        "en": "“This domain cannot be resolved in DNS”"},
    "problem.dns": {
        "de": "Tippfehler oder die Domain ist nicht öffentlich erreichbar. "
              "Gib sie ohne <code>https://</code> und ohne Pfad ein, also "
              "<code>beispiel.de</code>.",
        "en": "A typo, or the domain is not publicly reachable. Enter it "
              "without <code>https://</code> and without a path, so "
              "<code>example.com</code>."},
    "problem.blockiert_h3": {
        "de": "Die Prüfung meldet, die Seite sei nicht erreichbar",
        "en": "The scan reports the site as unreachable"},
    "problem.blockiert": {
        "de": "Häufig blockiert eine Firewall oder ein Bot-Schutz "
              "automatisierte Zugriffe. Unser Abruf weist sich als "
              "<code>WebSecureAudit</code> aus und kann in der Konfiguration "
              "zugelassen werden.",
        "en": "Often a firewall or bot protection blocks automated access. "
              "Our request identifies itself as <code>WebSecureAudit</code> "
              "and can be allowed in the configuration."},
}


SYSTEMAUDIT: dict[str, dict[str, str]] = {
    "titel": {"de": "System Audit", "en": "System audit"},
    "seo_titel": {
        "de": "System-Audit mit Lesezugang ins Backend und Anfrage",
        "en": "System audit with read access to the backend, and enquiry"},
    "beschreibung": {
        "de": "System-Audit mit Lesezugang für Shopsysteme, CMS, CRM und "
              "eigene Webanwendungen: Vorgehensweise in sechs Schritten, "
              "Ladezeitmessung und Anfrageformular.",
        "en": "System audit with read access for shop platforms, CMS, CRM "
              "and custom web applications: six-step procedure, load time "
              "measurement and enquiry form."},
    "einleitung": {
        "de": "Das kostenlose Audit prüft, was von außen sichtbar ist. Das "
              "System-Audit geht mit einem Lesezugang hinter die Anmeldung – "
              "für Shopsysteme, CMS, CRM und eigene Webanwendungen. Es ist "
              "kostenpflichtig und beginnt immer mit einer Anfrage, nie mit "
              "einem Zugang.",
        "en": "The free audit checks what is visible from outside. The "
              "system audit goes behind the login with read access – for "
              "shop platforms, CMS, CRM and custom web applications. It is "
              "paid and always begins with an enquiry, never with an "
              "access."},

    "h_vorgehen": {"de": "Vorgehensweise", "en": "How it proceeds"},
    "s1.h3": {"de": "Anfrage", "en": "Enquiry"},
    "s1.p": {
        "de": "Du schilderst kurz, um welches System es geht und worum es dir "
              "dabei geht. Zugangsdaten gehören <strong>nicht</strong> in "
              "dieses Formular.",
        "en": "You briefly describe which system is involved and what matters "
              "to you about it. Credentials do <strong>not</strong> belong in "
              "this form."},
    "s2.h3": {
        "de": "Vorgespräch und Angebot", "en": "Initial talk and quotation"},
    "s2.p": {
        "de": "Wir klären den Umfang und was geprüft werden soll. Du bekommst "
              "ein schriftliches Angebot mit Aufwand und Preis. Erst danach "
              "geht es weiter.",
        "en": "We settle the scope and what is to be checked. You get a "
              "written quotation with effort and price. Only after that does "
              "it continue."},
    "s3.h3": {"de": "Zugang einrichten", "en": "Set up access"},
    "s3.p": {
        "de": "Du legst ein eigenes Konto mit Leserechten an – kein geteiltes "
              "Admin-Passwort. Je nach System auch API-Token, Basic-Auth oder "
              "Session-Cookie. Der Zugang gilt nur für den vereinbarten "
              "Zeitraum.",
        "en": "You create a dedicated account with read rights – not a shared "
              "admin password. Depending on the system also an API token, "
              "basic auth or a session cookie. The access applies only for "
              "the agreed period."},
    "s4.h3": {"de": "Prüfung", "en": "The audit"},
    "s4.p": {
        "de": "Öffentlicher Teil automatisiert, Backend je nach System "
              "automatisiert oder manuell. Es wird nur gelesen: nichts "
              "geändert, nichts installiert, nichts gelöscht.",
        "en": "The public part automated, the backend automated or manual "
              "depending on the system. Only reading takes place: nothing "
              "changed, nothing installed, nothing deleted."},
    "s5.h3": {
        "de": "Bericht und Besprechung", "en": "Report and discussion"},
    "s5.p": {
        "de": "Du bekommst den Bericht mit Freigabeurteil, Einzelbefunden, "
              "Phasenplan und Kostenindikation – auf Wunsch mit Durchsprache.",
        "en": "You get the report with a release verdict, individual "
              "findings, a phase plan and a cost indication – with a "
              "walkthrough if you want one."},
    "s6.h3": {"de": "Zugang entziehen", "en": "Revoke access"},
    "s6.p": {
        "de": "Nach Abschluss löschst du das Konto beziehungsweise widerrufst "
              "den Token. Das ist Teil des Ablaufs, keine Bitte am Rande.",
        "en": "When it is done you delete the account or revoke the token. "
              "That is part of the procedure, not a request on the side."},

    "h_ladezeit": {
        "de": "Ladezeit: gemessen, nicht geschätzt",
        "en": "Load time: measured, not estimated"},
    "ladezeit.intro": {
        "de": "Beim System-Audit gilt dasselbe wie bei der kostenlosen "
              "Prüfung: Die Ladezeit kommt aus <strong>Google PageSpeed "
              "Insights</strong> und nicht aus einer eigenen Faustregel. Der "
              "Bericht führt dazu getrennt auf:",
        "en": "The same applies to the system audit as to the free scan: "
              "load time comes from <strong>Google PageSpeed Insights</strong> "
              "and not from a rule of thumb of our own. The report lists "
              "separately:"},
    "ladezeit.labor": {
        "de": "<strong>Den Laborwert.</strong> Google Lighthouse misst unter "
              "genormten Bedingungen – gedrosseltes Mobilfunknetz, "
              "Mittelklassegerät, leerer Cache. Reproduzierbar, und damit die "
              "Grundlage, um vorher und nachher zu vergleichen. Enthalten "
              "sind LCP, FCP, Speed Index, Total Blocking Time und CLS mit "
              "Einzelbewertung.",
        "en": "<strong>The lab value.</strong> Google Lighthouse measures "
              "under standardised conditions – throttled mobile network, "
              "mid-range device, empty cache. Reproducible, and therefore the "
              "basis for comparing before and after. Included are LCP, FCP, "
              "Speed Index, Total Blocking Time and CLS, each rated "
              "individually."},
    "ladezeit.feld": {
        "de": "<strong>Die Felddaten.</strong> Was echte Besucher in den "
              "letzten 28 Tagen erlebt haben, aus dem Chrome UX Report. Das "
              "ist der Wert, nach dem Google rankt. Jede Metrik erscheint als "
              "<strong>Tortendiagramm</strong>: wie viele Besucher gut, "
              "verbesserungswürdig oder schlecht bedient wurden. Eine "
              "einzelne Zahl verschweigt genau das – ein mittelmäßiger "
              "Schnitt kann heißen, dass alle mittelmäßig laden, oder dass "
              "die meisten sehr schnell laden und eine Minderheit sehr "
              "langsam. Nur der zweite Fall hat eine klare Ursache.",
        "en": "<strong>The field data.</strong> What real visitors "
              "experienced over the past 28 days, from the Chrome UX Report. "
              "That is the number Google ranks on. Each metric appears as a "
              "<strong>pie chart</strong>: how many visitors were served "
              "well, adequately or badly. A single number hides exactly that "
              "– a mediocre average can mean everyone loads mediocrely, or "
              "that most load very fast and a minority very slowly. Only the "
              "second case has a clear cause."},
    "ladezeit.massnahmen": {
        "de": "<strong>Die Einzelmaßnahmen.</strong> Lighthouse beziffert je "
              "Maßnahme den Zeitgewinn in Sekunden und das eingesparte "
              "Volumen. Der Bericht sortiert danach, sodass die Reihenfolge "
              "der Arbeit feststeht.",
        "en": "<strong>The individual actions.</strong> Lighthouse quantifies "
              "the time saved in seconds and the bytes saved for each action. "
              "The report sorts by that, so the order of work is settled."},
    "ladezeit.wenig": {
        "de": "Hat eine Domain zu wenig Verkehr, veröffentlicht Google keine "
              "Felddaten. Der Bericht sagt das dann ausdrücklich, statt eine "
              "Lücke zu lassen – es ist keine schlechte Note, sondern eine "
              "Auskunft über die Datenlage.",
        "en": "If a domain has too little traffic, Google publishes no field "
              "data. The report then says so explicitly instead of leaving a "
              "gap – it is not a bad mark but a statement about the data "
              "available."},

    "h_anfrage": {"de": "Anfrage stellen", "en": "Make an enquiry"},
    "f.name": {"de": "Name", "en": "Name"},
    "f.firma": {"de": "Firma", "en": "Company"},
    "f.optional": {"de": "(optional)", "en": "(optional)"},
    "f.domain": {"de": "Domain", "en": "Domain"},
    "f.system": {"de": "Eingesetztes System", "en": "System in use"},
    "f.system_platzhalter": {
        "de": "WooCommerce, Shopware, TYPO3, eigene Anwendung …",
        "en": "WooCommerce, Shopware, TYPO3, custom application …"},
    "f.email": {"de": "E-Mail", "en": "Email"},
    "f.nachricht": {"de": "Worum geht es?", "en": "What is it about?"},
    "f.nachricht_hinweis": {
        "de": "Bitte keine Zugangsdaten, keine Passwörter, keine Token. Der "
              "Zugang wird später separat vereinbart.",
        "en": "Please no credentials, no passwords, no tokens. Access is "
              "agreed separately later."},
    "f.consent": {
        "de": "Ich habe die <a href=\"{datenschutz}\">Datenschutzbestimmungen</a> "
              "gelesen und bin damit einverstanden, dass meine Angaben zur "
              "Bearbeitung dieser Anfrage verarbeitet werden.",
        "en": "I have read the <a href=\"{datenschutz}\">privacy policy</a> and "
              "agree that my details are processed in order to handle this "
              "enquiry."},
    "f.absenden": {"de": "Anfrage senden", "en": "Send enquiry"},

    "h_code": {"de": "Code-Analyse", "en": "Code analysis"},
    "code.intro": {
        "de": "Von außen ist der Quelltext unsichtbar – die häufigsten "
              "schweren Fehler stecken aber genau dort. Liegt der Code vor "
              "(Repository-Zugang oder Archiv), wird er zusätzlich gegen "
              "einen festen Regelkatalog geprüft:",
        "en": "From outside the source code is invisible – yet the most "
              "common serious faults sit precisely there. If the code is "
              "available (repository access or an archive), it is checked "
              "additionally against a fixed set of rules:"},
    "code.1": {
        "de": "<strong>Geheimnisse im Code</strong> – Schlüssel, Token, "
              "Passwörter, versehentlich eingecheckte "
              "<code>.env</code>-Dateien",
        "en": "<strong>Secrets in the code</strong> – keys, tokens, "
              "passwords, <code>.env</code> files checked in by accident"},
    "code.2": {
        "de": "<strong>SQL ohne Platzhalter</strong>, unescapte Ausgaben, "
              "fehlende Eingabebereinigung – die Wege zu SQL-Injection und "
              "XSS",
        "en": "<strong>SQL without placeholders</strong>, unescaped output, "
              "missing input sanitisation – the routes to SQL injection and "
              "XSS"},
    "code.3": {
        "de": "<strong>Fehlende Rechte- und Nonce-Prüfungen</strong> vor "
              "schreibenden Aktionen",
        "en": "<strong>Missing permission and nonce checks</strong> before "
              "writing actions"},
    "code.4": {
        "de": "<strong>Tracking vor der Einwilligung</strong> im Template",
        "en": "<strong>Tracking before consent</strong> in the template"},
    "code.5": {
        "de": "<strong>Entwicklungsartefakte</strong> im Auslieferungsstand: "
              "Debug-Ausgaben, Testzugänge, offene Konfiguration",
        "en": "<strong>Development leftovers</strong> in the shipped state: "
              "debug output, test accounts, open configuration"},
    "code.ergebnis": {
        "de": "Das Ergebnis ist eine Liste mit Datei und Zeile, dazu die "
              "Regel, die verletzt wurde – nachvollziehbar und wiederholbar "
              "prüfbar.",
        "en": "The result is a list with file and line, plus the rule that "
              "was broken – traceable and repeatably verifiable."},

    "h_bekommst": {"de": "Was du bekommst", "en": "What you get"},
    "b.1": {
        "de": "Bericht über den öffentlichen und den angemeldeten Teil",
        "en": "Report on the public and the signed-in part"},
    "b.2": {
        "de": "Befunde aus der Code-Analyse mit Datei und Zeile, sofern Code "
              "vorliegt",
        "en": "Findings from the code analysis with file and line, if code is "
              "available"},
    "b.3": {
        "de": "Benutzerkonten, Rollen und verwaiste Zugänge",
        "en": "User accounts, roles and orphaned access"},
    "b.4": {
        "de": "Plugin- und Theme-Stände samt bekannter Schwachstellen",
        "en": "Plugin and theme versions with their known vulnerabilities"},
    "b.5": {
        "de": "Ausstehende Updates mit Dringlichkeit",
        "en": "Pending updates with their urgency"},
    "b.6": {
        "de": "Konfigurationsfehler und Systemdiagnose",
        "en": "Configuration errors and system diagnostics"},
    "b.7": {
        "de": "Phasenplan mit Aufwand und Kostenindikation",
        "en": "Phase plan with effort and cost indication"},
    "schluss": {
        "de": "Wie ein Bericht aussieht, zeigt der "
              "<a href=\"{beispiel}\">Beispiel-Report</a>. Fragen vorab "
              "beantworten wir unter <a href=\"mailto:{mail}\">{mail}</a>.",
        "en": "What a report looks like is shown by the "
              "<a href=\"{beispiel}\">example report</a>. We answer questions "
              "beforehand at <a href=\"mailto:{mail}\">{mail}</a>."},
}


def texte(tabelle: dict[str, dict[str, str]], sprache: str,
          **werte) -> dict[str, str]:
    """Eine Seitentabelle in einer Sprache, Platzhalter eingesetzt."""
    sprache = sprachen.normalisieren(sprache)
    fertig = {}
    for schluessel, eintrag in tabelle.items():
        text = eintrag.get(sprache) or eintrag[sprachen.STANDARD]
        fertig[schluessel] = text.format(**werte) if "{" in text else text
    return fertig


def bereiche(sprache: str) -> list[str]:
    """Die 17 Prüfbereiche. Bleibt die Zahl nicht gleich, gilt Deutsch."""
    sprache = sprachen.normalisieren(sprache)
    liste = HILFE_BEREICHE.get(sprache) or HILFE_BEREICHE[sprachen.STANDARD]
    if len(liste) != len(HILFE_BEREICHE[sprachen.STANDARD]):
        return HILFE_BEREICHE[sprachen.STANDARD]
    return liste
