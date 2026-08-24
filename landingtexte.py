"""Die Fließtexte der Startseite, deutsch und englisch nebeneinander.

Warum eine Tabelle und nicht zwei Seiten: Die Startseite ist in beiden
Sprachen dieselbe Seite – dieselben Abschnitte, dieselben Sprungmarken,
dasselbe Raster. Was wechselt, ist der Text. Zwei getrennte Fassungen
hießen, jede Änderung am Aufbau zweimal zu machen, und die zweite bliebe
irgendwann liegen.

Bei den Rechtstexten ist das anders: Dort ist die englische Fassung ein
eigenes Dokument mit eigenem Vorbehalt, keine Übersetzung von Schnipseln.
Die bekommen deshalb keine Tabelle wie diese.

Platzhalter in geschweiften Klammern werden von `texte()` eingesetzt. Sie
stehen hier und nicht im HTML, damit derselbe Satz in beiden Sprachen
dieselben Werte bekommt.
"""
from __future__ import annotations

import sprachen

# Reihenfolge wie auf der Seite. Wer einen Abschnitt sucht, findet ihn hier
# an derselben Stelle wie im Browser.
TEXTE: dict[str, dict[str, str]] = {

    # --- Kopf und Formular ---------------------------------------------
    "skip": {
        "de": "Direkt zum Inhalt",
        "en": "Skip to content"},
    "eyebrow": {
        "de": "Kostenloser Website-Scan",
        "en": "Free website scan"},
    "h1": {
        "de": "Wie sicher und zukunftsfähig ist deine Website?",
        "en": "How secure and future-proof is your website?"},
    "lead": {
        "de": "Ein passiver Scan prüft Security-Header, TLS, Consent, "
              "technisches SEO, Core Web Vitals und deine Sichtbarkeit in "
              "KI-Systemen. Du bekommst einen Report mit Bewertung, "
              "technischen Belegen, Prioritäten und konkreten nächsten "
              "Schritten.",
        "en": "A passive scan checks security headers, TLS, consent, "
              "technical SEO, Core Web Vitals and how visible you are to "
              "AI systems. You get a report with a rating, technical "
              "evidence, priorities and concrete next steps."},
    "scan.titel": {
        "de": "Audit Start", "en": "Start audit"},
    "scan.ein_scan": {
        "de": "Ein kostenloser Scan je Domain innerhalb von 24 Stunden.",
        "en": "One free scan per domain within 24 hours."},
    "scan.domain": {"de": "Deine Domain", "en": "Your domain"},
    "scan.email": {"de": "Deine E-Mail-Adresse", "en": "Your email address"},
    "scan.email_hinweis": {
        "de": "Den Report senden wir nur an eine E-Mail-Adresse, die zu "
              "deiner Domain gehört.",
        "en": "We only send the report to an email address that belongs to "
              "your domain."},
    "scan.consent": {
        "de": "Ich habe die <a href=\"{datenschutz}\">Datenschutzbestimmungen</a> "
              "gelesen und bin damit einverstanden, dass meine Domain geprüft "
              "und der Bericht an meine E-Mail-Adresse geschickt wird.",
        "en": "I have read the <a href=\"{datenschutz}\">privacy policy</a> and "
              "agree that my domain will be scanned and the report sent to my "
              "email address."},
    "scan.absenden": {"de": "Audit Start", "en": "Start audit"},
    "scan.reassure": {
        "de": "<b>Kein Konto nötig</b> · Passiver Scan · Kein Eingriff in "
              "deine Website",
        "en": "<b>No account needed</b> · Passive scan · No changes to your "
              "website"},
    "scan.beispiel": {"de": "Beispiel ansehen", "en": "See an example"},
    "scan.anmelden": {"de": "Anmelden", "en": "Sign in"},
    "scan.registrieren": {"de": "Konto anlegen", "en": "Create account"},

    # Die Sprache des Reports – die Wahl am Einverständnis-Haken
    "scan.reportsprache": {
        "de": "Sprache des Reports",
        "en": "Report language"},
    "scan.reportsprache_hinweis": {
        "de": "Voreingestellt ist die Sprache dieser Seite. Report und "
              "E-Mail kommen in der gewählten Sprache.",
        "en": "Defaults to the language of this page. The report and its "
              "email arrive in the language you pick."},
    "sprache.de": {"de": "Deutsch", "en": "German"},
    "sprache.en": {"de": "Englisch", "en": "English"},

    # --- Der ehrliche Absatz unter dem Formular ------------------------
    "honest.oben": {
        "de": "Kein Plugin, kein Agent, keine Installation. Der Scan verhält "
              "sich wie ein Crawler: lesende Aufrufe auf bis zu {seiten} "
              "Seiten, dazu DNS-Einträge und das TLS-Zertifikat. Er weist "
              "sich im User-Agent als <code>WebSecureAudit</code> aus, führt "
              "keine Angriffe aus und rät keine Zugangsdaten. 17 Prüfbereiche, "
              "Ergebnis in wenigen Minuten als PDF per E-Mail.",
        "en": "No plugin, no agent, no installation. The scan behaves like a "
              "crawler: read-only requests to up to {seiten} pages, plus DNS "
              "records and the TLS certificate. It identifies itself as "
              "<code>WebSecureAudit</code> in the user agent, runs no attacks "
              "and guesses no credentials. 17 areas checked, results within "
              "minutes as a PDF by email."},

    # --- Abschnitt: Der Report -----------------------------------------
    "report.h2": {
        "de": "Du bekommst nicht nur eine Fehlerliste.",
        "en": "You get more than a list of faults."},
    "report.intro": {
        "de": "Der Report zeigt nicht nur, was auffällig ist, sondern auch, "
              "wie relevant ein Befund ist, warum er wichtig ist, wie er sich "
              "beheben lässt, was zuerst dran ist und welchen Aufwand die "
              "Behebung ungefähr verursacht.",
        "en": "The report shows not only what stands out, but how relevant a "
              "finding is, why it matters, how to fix it, what to tackle "
              "first and roughly what the fix will cost you."},
    "report.status.h3": {"de": "Klarer Status", "en": "A clear verdict"},
    "report.status.p": {
        "de": "Eine Gesamtnote von 0 bis 100 mit Freigabeurteil: freigegeben, "
              "Prüfung nötig oder blockiert. Jeder Befund trägt eine Schwere "
              "von Blocker bis Info und einen Nachweisgrad – technisch "
              "beobachtet, Selbstauskunft oder Dokument hinterlegt.",
        "en": "An overall score from 0 to 100 with a release verdict: "
              "cleared, review needed or blocked. Every finding carries a "
              "severity from blocker to info and a level of evidence – "
              "technically observed, self-declared or document on file."},
    "report.prio.h3": {"de": "Klare Prioritäten", "en": "Clear priorities"},
    "report.prio.p": {
        "de": "Jeder Befund landet in genau einer Umsetzungsphase, von "
              "Sofortmaßnahme bis Ausbau. Du arbeitest die Liste von oben "
              "nach unten ab, statt zu raten, was zuerst dran ist.",
        "en": "Every finding lands in exactly one implementation phase, from "
              "immediate action to long-term work. You work the list top to "
              "bottom instead of guessing what comes first."},
    "report.massnahmen.h3": {
        "de": "Konkrete Maßnahmen", "en": "Concrete actions"},
    "report.massnahmen.p": {
        "de": "Zu jedem Befund ein technischer Beleg – die Header-Zeile, der "
              "HTTP-Status, die URL – dazu Empfehlung, Aufwandsspanne und die "
              "Norm, auf die er sich bezieht: DSGVO Art. 32, OWASP Top 10, "
              "§ 25 TDDDG, BFSG, AI Act.",
        "en": "Every finding comes with technical evidence – the header line, "
              "the HTTP status, the URL – plus a recommendation, an effort "
              "range and the standard it refers to: GDPR Art. 32, OWASP Top "
              "10, § 25 TDDDG, the German Accessibility Act, the AI Act."},
    "report.mehr": {
        "de": "Was im Report im Einzelnen steht",
        "en": "What the report contains in detail"},
    "report.li1": {
        "de": "Gesamtnote 0–100 und Freigabeurteil: freigegeben, Prüfung "
              "nötig oder blockiert",
        "en": "Overall score 0–100 and release verdict: cleared, review "
              "needed or blocked"},
    "report.li2": {
        "de": "Einzelbefunde mit Schwere, Nachweisgrad und technischem Beleg",
        "en": "Individual findings with severity, level of evidence and "
              "technical proof"},
    "report.li3": {
        "de": "Empfehlung, Aufwandsspanne und Normbezug je Befund",
        "en": "Recommendation, effort range and applicable standard per "
              "finding"},
    "report.li4": {
        "de": "Maßnahmen, sortiert nach Umsetzungsphasen mit Zeitfenster und "
              "Kostenindikation",
        "en": "Actions sorted into implementation phases with time windows "
              "and cost indications"},
    "report.li5": {
        "de": "Punkte, die ein Scan von außen nicht beurteilen kann, und die "
              "organisatorischen Nachweise, die dafür fehlen",
        "en": "Points an external scan cannot judge, and the organisational "
              "evidence missing for them"},
    "report.li6": {
        "de": "Core Web Vitals aus dem Chrome UX Report neben dem "
              "Lighthouse-Laborwert, je Metrik als Verteilung",
        "en": "Core Web Vitals from the Chrome UX Report alongside the "
              "Lighthouse lab value, each metric as a distribution"},
    "report.li7": {
        "de": "Security-Header, TLS, Cookies und offene Pfade",
        "en": "Security headers, TLS, cookies and exposed paths"},
    "report.li8": {
        "de": "Consent-Mechanik und Pflichtangaben als technische Indikatoren",
        "en": "Consent mechanics and mandatory disclosures as technical "
              "indicators"},
    "report.li9": {
        "de": "Technisches SEO, GEO und die Sichtbarkeit in KI-Systemen",
        "en": "Technical SEO, GEO and visibility in AI systems"},

    # --- Abschnitt: Beispiel -------------------------------------------
    "beispiel.h2": {
        "de": "Sieh dir an, was du bekommst",
        "en": "See what you get"},
    "beispiel.intro": {
        "de": "Der Beispiel-Report zeigt dir den vollständigen Aufbau einer "
              "Prüfung – Bewertung, Befunde, Belege, Prioritäten und "
              "Maßnahmen. Geprüft wurde ein absichtlich schlecht "
              "konfigurierter Beispielshop, damit alle Befundarten vorkommen.",
        "en": "The example report shows the full structure of a scan – "
              "rating, findings, evidence, priorities and actions. The "
              "subject was a deliberately misconfigured demo shop, so that "
              "every kind of finding appears."},
    "beispiel.kopf": {
        "de": "<b>16 von 100 · Note E</b> Freigabe blockiert · 15 Blocker · "
              "34 hohe Befunde · Auszug aus dem Beispiel-Report",
        "en": "<b>16 out of 100 · Grade E</b> Release blocked · 15 blockers · "
              "34 high findings · Excerpt from the example report"},
    "beispiel.badge": {"de": "Blocker", "en": "Blocker"},
    "beispiel.befund": {
        "de": ".env-Datei öffentlich erreichbar",
        "en": ".env file publicly reachable"},
    "beispiel.befund_p": {
        "de": "Produktive Geheimnisse bzw. Quellcode sind öffentlich "
              "abrufbar; Zugangsdaten müssen rotiert werden.",
        "en": "Production secrets or source code are publicly retrievable; "
              "credentials must be rotated."},
    "beispiel.dt_beleg": {"de": "Beleg", "en": "Evidence"},
    "beispiel.dd_beleg": {
        "de": "<code>/.env</code> → HTTP 200 (49 Bytes)",
        "en": "<code>/.env</code> → HTTP 200 (49 bytes)"},
    "beispiel.dt_empfehlung": {"de": "Empfehlung", "en": "Recommendation"},
    "beispiel.dd_empfehlung": {
        "de": ".env aus dem Webroot nehmen, Zugriff sperren und alle darin "
              "enthaltenen Zugangsdaten sofort rotieren.",
        "en": "Move .env out of the web root, block access to it and "
              "immediately rotate every credential it contains."},
    "beispiel.meta": {
        "de": "Aufwand 0,3–2,0 h · OBSERVED · technisch beobachtet · "
              "Beobachtungssicherheit 90 % · DSGVO Art. 32 · OWASP Top 10 "
              "A02 · Behebung automatisierbar",
        "en": "Effort 0.3–2.0 h · OBSERVED · technically observed · "
              "observation confidence 90 % · GDPR Art. 32 · OWASP Top 10 "
              "A02 · fix can be automated"},
    "beispiel.knopf": {
        "de": "Beispiel-Report ansehen", "en": "View the example report"},

    # --- Abschnitt: Was der Scan prüft ---------------------------------
    "pruefung.h2": {
        "de": "Was der Scan prüft", "en": "What the scan checks"},
    "pruefung.intro": {
        "de": "17 Prüfbereiche, gruppiert nach dem, was sie dir sagen. Jeder "
              "Befund kommt mit dem Beleg, an dem er hängt.",
        "en": "17 areas, grouped by what they tell you. Every finding comes "
              "with the evidence it rests on."},
    "pruefung.sicherheit.h3": {
        "de": "Sicherheit &amp; Transport", "en": "Security &amp; transport"},
    "pruefung.sicherheit.p": {
        "de": "HSTS, Content-Security-Policy, X-Frame-Options, "
              "X-Content-Type-Options, Referrer- und Permissions-Policy. "
              "Cookie-Flags <code>Secure</code>, <code>HttpOnly</code> und "
              "<code>SameSite</code>, CORS-Wildcards, Mixed Content, "
              "Formulare ohne CSRF-Token oder über HTTP. Dazu TLS-Protokolle, "
              "Zertifikatskette und Restlaufzeit.",
        "en": "HSTS, Content-Security-Policy, X-Frame-Options, "
              "X-Content-Type-Options, Referrer and Permissions Policy. "
              "Cookie flags <code>Secure</code>, <code>HttpOnly</code> and "
              "<code>SameSite</code>, CORS wildcards, mixed content, forms "
              "without a CSRF token or served over HTTP. Plus TLS protocols, "
              "certificate chain and remaining validity."},
    "pruefung.pfade.h3": {"de": "Offene Pfade", "en": "Exposed paths"},
    "pruefung.pfade.p": {
        "de": "Was auf dem Server liegt, aber niemanden etwas angeht: "
              "<code>.env</code>, <code>.git</code>, <code>phpinfo.php</code>, "
              "Debug-Logs, Backup-Archive, vergessene "
              "<code>wp-config</code>-Sicherungen, offene Verzeichnislisten. "
              "Der häufigste Blocker im Report.",
        "en": "What sits on the server but is nobody's business: "
              "<code>.env</code>, <code>.git</code>, <code>phpinfo.php</code>, "
              "debug logs, backup archives, forgotten <code>wp-config</code> "
              "copies, open directory listings. The most common blocker in "
              "the report."},
    "pruefung.datenschutz.h3": {
        "de": "Datenschutz &amp; Consent", "en": "Privacy &amp; consent"},
    "pruefung.datenschutz.p": {
        "de": "Erkennung der Consent-Lösung, Tracking vor der Einwilligung, "
              "vorangekreuzte Kästchen, fehlender Ablehnen- oder "
              "Widerrufsweg, nicht klassifizierte Cookies. Dazu Impressum, "
              "Datenschutzerklärung, AGB und Widerruf auf Vollständigkeit – "
              "als technische Indikatoren zu DSGVO und § 25 TDDDG.",
        "en": "Which consent tool is in use, tracking before consent, "
              "pre-ticked boxes, a missing reject or withdraw path, "
              "unclassified cookies. Plus legal notice, privacy policy, terms "
              "and right of withdrawal checked for completeness – as "
              "technical indicators for the GDPR and § 25 TDDDG."},
    "pruefung.seo.h3": {"de": "Technisches SEO", "en": "Technical SEO"},
    "pruefung.seo.p": {
        "de": "Title und Meta-Description nach Länge und Dubletten, H1, "
              "Canonical, <code>robots.txt</code> und XML-Sitemap, "
              "ungewolltes <code>noindex</code>, Redirect-Ketten, Soft-404, "
              "defekte interne und externe Links, Bild-Alt-Texte, "
              "www-/non-www-Dubletten, Open Graph, Twitter Card, "
              "<code>hreflang</code> und <code>html lang</code>.",
        "en": "Title and meta description by length and duplication, H1, "
              "canonical, <code>robots.txt</code> and XML sitemap, unintended "
              "<code>noindex</code>, redirect chains, soft 404s, broken "
              "internal and external links, image alt text, www/non-www "
              "duplicates, Open Graph, Twitter Card, <code>hreflang</code> "
              "and <code>html lang</code>."},
    "pruefung.geo.h3": {
        "de": "KI-Sichtbarkeit (GEO)", "en": "AI visibility (GEO)"},
    "pruefung.geo.p": {
        "de": "Ob <code>llms.txt</code> existiert und ob GPTBot, ClaudeBot, "
              "PerplexityBot, OAI-SearchBot, Google-Extended und "
              "Applebot-Extended durchkommen oder in der "
              "<code>robots.txt</code> blockiert sind. Dazu strukturierte "
              "Daten nach Schema.org als JSON-LD, ob deine Inhalte ohne "
              "JavaScript lesbar sind, und wie zitierfähig die Seite für "
              "generative Suche ist.",
        "en": "Whether <code>llms.txt</code> exists and whether GPTBot, "
              "ClaudeBot, PerplexityBot, OAI-SearchBot, Google-Extended and "
              "Applebot-Extended get through or are blocked in "
              "<code>robots.txt</code>. Plus structured data as Schema.org "
              "JSON-LD, whether your content is readable without JavaScript, "
              "and how citable the page is for generative search."},
    "pruefung.performance.h3": {
        "de": "Performance &amp; Core Web Vitals",
        "en": "Performance &amp; Core Web Vitals"},
    "pruefung.performance.p": {
        "de": "LCP, INP und CLS aus dem Chrome UX Report – die Felddaten "
              "echter Besucher, nach denen Google rankt – neben dem "
              "Lighthouse-Laborwert. Dazu TTFB, render-blockierende "
              "Ressourcen, fehlende Kompression, Cache-Header, "
              "Third-Party-Skripte, Bildformate, Bildmaße und Lazy Loading.",
        "en": "LCP, INP and CLS from the Chrome UX Report – field data from "
              "real visitors, the numbers Google actually ranks on – "
              "alongside the Lighthouse lab value. Plus TTFB, render-blocking "
              "resources, missing compression, cache headers, third-party "
              "scripts, image formats, image dimensions and lazy loading."},
    "pruefung.mail.h3": {
        "de": "E-Mail-Zustellbarkeit", "en": "Email deliverability"},
    "pruefung.mail.p": {
        "de": "SPF, DKIM und DMARC im DNS, dazu die MX-Einträge. Fehlt oder "
              "taugt einer davon nichts, landen Bestellbestätigungen und "
              "Newsletter im Spam – oder jemand verschickt Mails in deinem "
              "Namen.",
        "en": "SPF, DKIM and DMARC in DNS, plus the MX records. If one of "
              "them is missing or weak, order confirmations and newsletters "
              "land in spam – or someone sends mail in your name."},
    "pruefung.a11y.h3": {
        "de": "Barrierefreiheit &amp; Mobil",
        "en": "Accessibility &amp; mobile"},
    "pruefung.a11y.p": {
        "de": "Überschriftenreihenfolge, Formularlabels, Landmarks, "
              "Skip-Link, <code>tabindex</code> und die Erklärung zur "
              "Barrierefreiheit (BFSG). Mobil: Viewport, gesperrter Zoom, zu "
              "kleine Schrift, feste Breiten, falscher Tastaturtyp im "
              "Formular.",
        "en": "Heading order, form labels, landmarks, skip link, "
              "<code>tabindex</code> and the accessibility statement required "
              "by the German Accessibility Act. Mobile: viewport, blocked "
              "zoom, text too small, fixed widths, the wrong keyboard type on "
              "form fields."},
    "pruefung.betrieb.h3": {
        "de": "Aktualität &amp; Betrieb", "en": "Currency &amp; operations"},
    "pruefung.betrieb.p": {
        "de": "Erkanntes System und erkannte Bibliotheken samt "
              "Versionsstand, Server-Kennungen, Authentifizierung und "
              "Sitzungsbehandlung. Was hinter der Anmeldung liegt, sieht erst "
              "der <a href=\"#backend\">Backend-Audit</a>.",
        "en": "The detected platform and libraries with their versions, "
              "server banners, authentication and session handling. What sits "
              "behind the login is only visible to the "
              "<a href=\"#backend\">backend audit</a>."},
    "pruefung.honest": {
        "de": "<strong>Jeder Befund sagt dazu, worauf er beruht.</strong> "
              "<em>Technisch beobachtet</em> heißt: Der Scan hat es selbst "
              "gemessen und legt den Beleg bei. Andere Punkte lassen sich nur "
              "organisatorisch belegen – ein Löschkonzept, ein Verzeichnis "
              "der Verarbeitungstätigkeiten, ein "
              "Auftragsverarbeitungsvertrag; dort weist der Report aus, "
              "welcher Nachweis fehlt, statt ihn zu bewerten. Rechtliche "
              "Einordnungen sind technische Indikatoren und ersetzen keine "
              "Rechtsberatung.",
        "en": "<strong>Every finding states what it rests on.</strong> "
              "<em>Technically observed</em> means the scan measured it "
              "itself and attaches the evidence. Other points can only be "
              "proven organisationally – a deletion policy, a record of "
              "processing activities, a data processing agreement; there the "
              "report states which document is missing instead of judging it. "
              "Legal classifications are technical indicators and are no "
              "substitute for legal advice."},
    "pruefung.ladezeit.summary": {
        "de": "Wie die Ladezeit gemessen wird",
        "en": "How load time is measured"},
    "pruefung.ladezeit.p": {
        "de": "Die Ladezeit wird nicht geschätzt, sondern bei Google "
              "gemessen – über dieselbe Schnittstelle, aus der PageSpeed "
              "Insights seine Werte bezieht. Der Bericht zeigt beides "
              "getrennt: den <b>Laborwert</b>, der unter genormten "
              "Bedingungen entsteht und Vergleiche erlaubt, und die "
              "<b>Felddaten</b> echter Besucher der letzten 28 Tage – den "
              "Wert, nach dem Google tatsächlich rankt. Weichen beide "
              "auseinander, gilt das Feld.",
        "en": "Load time is not estimated but measured at Google – through "
              "the same interface PageSpeed Insights draws its numbers from. "
              "The report keeps the two apart: the <b>lab value</b>, produced "
              "under standardised conditions and therefore comparable, and "
              "the <b>field data</b> from real visitors over the past 28 "
              "days – the number Google actually ranks on. Where the two "
              "disagree, the field wins."},

    # --- Abschnitt: Ablauf ---------------------------------------------
    "ablauf.h2": {
        "de": "So funktioniert der Scan", "en": "How the scan works"},
    "ablauf.1.h3": {"de": "Domain eingeben", "en": "Enter your domain"},
    "ablauf.1.p": {
        "de": "Du gibst deine Website und deine E-Mail-Adresse ein.",
        "en": "You enter your website and your email address."},
    "ablauf.2.h3": {
        "de": "Website wird geprüft", "en": "The website is scanned"},
    "ablauf.2.p": {
        "de": "Der Crawler liest bis zu {seiten} Seiten, Header, Zertifikat "
              "und DNS. Meist unter einer Minute.",
        "en": "The crawler reads up to {seiten} pages, headers, certificate "
              "and DNS. Usually under a minute."},
    "ablauf.3.h3": {"de": "Report erhalten", "en": "Receive the report"},
    "ablauf.3.p": {
        "de": "Als PDF per E-Mail: Note, Freigabeurteil, Einzelbefunde mit "
              "Beleg, Phasenplan und Kostenindikation.",
        "en": "As a PDF by email: score, release verdict, individual "
              "findings with evidence, phase plan and cost indication."},
    "ablauf.4.h3": {
        "de": "Verbesserungen prüfen", "en": "Check your fixes"},
    "ablauf.4.p": {
        "de": "Nach dem Deploy erneut scannen. Der Report zeigt, welcher "
              "Befund weg ist – und welcher neu dazugekommen ist.",
        "en": "Scan again after deploying. The report shows which finding is "
              "gone – and which one is new."},

    # --- Abschnitt: Mit oder ohne Konto --------------------------------
    "wege.h2": {
        "de": "Einmal prüfen oder dauerhaft im Blick behalten",
        "en": "Scan once, or keep an eye on it"},
    "wege.einmal.h3": {
        "de": "Einmal prüfen – ohne Konto",
        "en": "Scan once – no account"},
    "wege.einmal.p": {
        "de": "<b>Ein Scan reicht dir? Dann brauchst du kein Konto.</b> "
              "Domain und E-Mail-Adresse eingeben, der Report kommt als PDF. "
              "Wir speichern nichts von dir außer der Adresse, an die er geht.",
        "en": "<b>One scan is enough? Then you need no account.</b> Enter "
              "domain and email address, the report arrives as a PDF. We "
              "store nothing about you beyond the address it goes to."},
    "wege.einmal.hint": {
        "de": "Gut für die einmalige Bestandsaufnahme – vor einem Relaunch, "
              "nach einer Übergabe oder wenn du wissen willst, wo eine "
              "Website gerade steht.",
        "en": "Good for a one-off stocktake – before a relaunch, after a "
              "handover, or when you want to know where a website currently "
              "stands."},
    "wege.einmal.knopf": {"de": "Audit Start", "en": "Start audit"},
    "wege.konto.h3": {
        "de": "Dauerhaft im Blick behalten", "en": "Keep an eye on it"},
    "wege.konto.p": {
        "de": "<b>Ein einzelner Scan ist eine Momentaufnahme.</b> "
              "Deployments, Plugin-Updates, ein neues Tracking-Skript, ein "
              "abgelaufenes Zertifikat – jede Änderung kann einen Befund "
              "zurückbringen, den du längst behoben hattest. Mit einem "
              "kostenlosen Konto siehst du das, statt es beim nächsten "
              "Zufallsscan zu erfahren.",
        "en": "<b>A single scan is a snapshot.</b> Deployments, plugin "
              "updates, a new tracking script, an expired certificate – any "
              "change can bring back a finding you fixed long ago. With a "
              "free account you see that, instead of learning it at the next "
              "random scan."},
    "wege.konto.li1": {
        "de": "Reports bleiben gespeichert und bleiben abrufbar",
        "en": "Reports are stored and stay available"},
    "wege.konto.li2": {
        "de": "Verlauf der Gesamtnote über alle Läufe",
        "en": "History of the overall score across all runs"},
    "wege.konto.li3": {
        "de": "Zwei Läufe direkt vergleichen: behoben, offen, neu",
        "en": "Compare two runs directly: fixed, open, new"},
    "wege.konto.li4": {
        "de": "Geplante Prüfungen, wöchentlich oder monatlich – Mail nur, "
              "wenn sich etwas geändert hat",
        "en": "Scheduled scans, weekly or monthly – email only when "
              "something has changed"},
    "wege.konto.li5": {
        "de": "Mehrere Domains in einem Konto",
        "en": "Several domains in one account"},
    "wege.konto.li6": {
        "de": "Lesezugang für den <a href=\"#backend\">Backend-Audit</a> "
              "hinterlegen – über das Frontend allein nicht messbar",
        "en": "Store read access for the <a href=\"#backend\">backend "
              "audit</a> – not measurable from the front end alone"},
    "wege.konto.knopf": {
        "de": "Kostenloses Konto anlegen", "en": "Create a free account"},

    # --- Abschnitt: Umsetzung ------------------------------------------
    "umsetzung.h2": {
        "de": "Vom Befund zur Umsetzung",
        "en": "From finding to fix"},
    "umsetzung.intro": {
        "de": "Viele technische Befunde lassen sich direkt in strukturierte "
              "Aufgaben für Claude überführen. Neben dem Report steht ein "
              "Ordner <code>claude-fixes/</code> mit Projektinformationen, "
              "fertigen Prompts, Dateihinweisen und einer <code>run.sh</code> "
              "– die Grundlage für die Umsetzung, nicht die Umsetzung selbst. "
              "Ein fehlender Security-Header oder eine offene "
              "<code>.env</code> ist damit eine Aufgabe von Minuten statt "
              "eine Recherche.",
        "en": "Many technical findings translate directly into structured "
              "tasks for Claude. Next to the report sits a "
              "<code>claude-fixes/</code> folder with project information, "
              "ready-made prompts, file hints and a <code>run.sh</code> – the "
              "basis for the work, not the work itself. A missing security "
              "header or an exposed <code>.env</code> becomes a task of "
              "minutes instead of a research job."},
    "umsetzung.honest": {
        "de": "<strong>Claude erstellt die technische Grundlage. Prüfung, "
              "Freigabe und rechtliche Bewertung bleiben beim "
              "Menschen.</strong> Die 94 % im Beispiel sind der Anteil der "
              "Befunde, für die ein Aufgabenpaket erzeugt wird – nicht der "
              "Anteil, der sich von selbst erledigt.",
        "en": "<strong>Claude prepares the technical groundwork. Review, "
              "sign-off and legal judgement stay with a human.</strong> The "
              "94 % in the example is the share of findings for which a task "
              "package is generated – not the share that fixes itself."},
    "umsetzung.nachtrag": {
        "de": "Ob es gewirkt hat, sagt dir ein erneuter Scan: Er prüft "
              "gezielt nach, ob der Befund verschwunden ist.",
        "en": "Whether it worked is what a new scan tells you: it checks "
              "specifically whether the finding is gone."},

    # --- Abschnitt: Backend-Audit --------------------------------------
    "backend.h2": {
        "de": "Frontend-Audit und Backend-Audit",
        "en": "Front-end audit and backend audit"},
    "backend.intro": {
        "de": "<b>Der Standardscan ist ein Frontend-Audit.</b> Er sieht, was "
              "ausgeliefert wird: gerendertes Markup, Response-Header, "
              "TLS-Zertifikat, eingebundene Skripte und Third-Party-Requests "
              "– also genau das, was auch ein Crawler oder ein Besucher "
              "sieht. Serverseitiger Code, Benutzerkonten und Plugin-Stände "
              "bleiben zu. Für diese Bereiche gibt es den "
              "<b>Backend-Audit</b>. Dafür hinterlegst du im "
              "<a href=\"{portal}\">Portal</a> einen Lesezugang – ein "
              "WordPress-Anwendungspasswort, ein Shopify-Admin-API-Token, "
              "Basic-Auth oder ein Session-Cookie, je nach System. Erst nach "
              "einem Domain-Nachweis per TXT-Eintrag oder Datei, damit "
              "niemand fremde Systeme prüfen lässt. Du brauchst dafür ein "
              "Konto; die Prüfung startest du dann selbst.",
        "en": "<b>The standard scan is a front-end audit.</b> It sees what "
              "gets delivered: rendered markup, response headers, the TLS "
              "certificate, embedded scripts and third-party requests – "
              "exactly what a crawler or a visitor sees. Server-side code, "
              "user accounts and plugin versions stay shut. For those there "
              "is the <b>backend audit</b>. For it you store read access in "
              "the <a href=\"{portal}\">portal</a> – a WordPress application "
              "password, a Shopify admin API token, basic auth or a session "
              "cookie, depending on the system. Only after proving the domain "
              "by TXT record or file, so that nobody has someone else's "
              "system scanned. You need an account for this; you start the "
              "scan yourself."},
    "backend.zusatz.h3": {
        "de": "Was dabei zusätzlich geprüft wird",
        "en": "What gets checked on top"},
    "backend.zusatz.li1": {
        "de": "Benutzerkonten, Rollen und verwaiste Zugänge",
        "en": "User accounts, roles and orphaned access"},
    "backend.zusatz.li2": {
        "de": "Plugin- und Theme-Stände samt bekannter Schwachstellen",
        "en": "Plugin and theme versions with their known vulnerabilities"},
    "backend.zusatz.li3": {
        "de": "Ausstehende Updates und ihre Dringlichkeit",
        "en": "Pending updates and how urgent they are"},
    "backend.zusatz.li4": {
        "de": "Systemdiagnose und Konfigurationsfehler",
        "en": "System diagnostics and configuration errors"},
    "backend.zusatz.li5": {
        "de": "Datenverarbeitung, die von außen nicht sichtbar ist",
        "en": "Data processing that is invisible from outside"},
    "backend.systeme.h3": {
        "de": "Für welche Systeme", "en": "Which systems"},
    "backend.systeme.li1": {
        "de": "Shopsysteme – WooCommerce, Shopware, Shopify, Magento, "
              "PrestaShop und andere",
        "en": "Shop platforms – WooCommerce, Shopware, Shopify, Magento, "
              "PrestaShop and others"},
    "backend.systeme.li2": {
        "de": "Content-Management – WordPress, TYPO3, Drupal, Joomla, Contao "
              "und andere",
        "en": "Content management – WordPress, TYPO3, Drupal, Joomla, Contao "
              "and others"},
    "backend.systeme.li3": {
        "de": "CRM- und Portalsysteme mit Weboberfläche",
        "en": "CRM and portal systems with a web interface"},
    "backend.systeme.li4": {
        "de": "Eigene Webanwendungen, unabhängig von der Technik",
        "en": "Custom web applications, whatever they are built on"},
    "backend.systeme.hint": {
        "de": "Der Zugang passt sich dem System an: Konto mit Leserechten, "
              "API-Token, Basic-Auth oder Session-Cookie. Leserechte genügen "
              "– es wird nichts geändert, nichts installiert, nichts gelöscht.",
        "en": "Access adapts to the system: an account with read rights, an "
              "API token, basic auth or a session cookie. Read rights are "
              "enough – nothing is changed, installed or deleted."},
    "backend.umgang.h3": {
        "de": "Wie wir damit umgehen", "en": "How we handle it"},
    "backend.umgang.li1": {
        "de": "Zugang nur für den vereinbarten Zeitraum, danach entziehst du "
              "ihn wieder",
        "en": "Access only for the agreed period, after which you revoke it"},
    "backend.umgang.li2": {
        "de": "Eigenes Konto mit Leserechten für die Prüfung, kein geteiltes "
              "Admin-Passwort",
        "en": "A dedicated read-only account for the scan, not a shared admin "
              "password"},
    "backend.umgang.li3": {
        "de": "Keine unnötigen Rechte; es wird nichts installiert, nichts "
              "geändert, nichts gelöscht",
        "en": "No unnecessary rights; nothing is installed, changed or "
              "deleted"},
    "backend.umgang.li4": {
        "de": "Zugangsdaten kommen nie über das öffentliche Formular",
        "en": "Credentials never travel through the public form"},
    "backend.umgang.li5": {
        "de": "Umfang, Aufwand und Preis werden vorher schriftlich vereinbart",
        "en": "Scope, effort and price are agreed in writing beforehand"},
    "backend.calc": {
        "de": "<strong>Noch weiter: das System-Audit auf Anfrage.</strong> "
              "Für alles, was über den Backend-Audit hinausgeht – manuelle "
              "Prüfung, Code-Analyse, eigene Webanwendungen – schreib an "
              "<a href=\"mailto:{mail}\">{mail}</a> mit der Domain und dem "
              "eingesetzten System. Du bekommst einen Vorschlag über Umfang "
              "und Preis; der Zugang wird erst danach eingerichtet. Das ist "
              "eine gesonderte, <strong>kostenpflichtige</strong> "
              "Vereinbarung, kein Selbstbedienungsknopf. "
              "<a href=\"{systemaudit}\">System-Audit anfragen</a>",
        "en": "<strong>Going further: the system audit on request.</strong> "
              "For everything beyond the backend audit – manual review, code "
              "analysis, custom web applications – write to "
              "<a href=\"mailto:{mail}\">{mail}</a> with the domain and the "
              "system in use. You get a proposal covering scope and price; "
              "access is set up only afterwards. This is a separate, "
              "<strong>paid</strong> arrangement, not a self-service button. "
              "<a href=\"{systemaudit}\">Request a system audit</a>"},

    # --- Abschnitt: Phasen ---------------------------------------------
    "phasen.h2": {
        "de": "Was solltest du zuerst beheben?",
        "en": "What should you fix first?"},
    "phasen.intro": {
        "de": "Nicht jeder Befund ist gleich wichtig. Eine offene "
              "<code>.env</code> ist ein anderes Problem als ein fehlender "
              "Alt-Text – aber beide stehen in derselben Liste, wenn niemand "
              "sie sortiert. Der Report ordnet Maßnahmen nach Dringlichkeit "
              "und sinnvoller Reihenfolge; jeder Befund landet in genau einer "
              "Phase mit Zeitfenster, Maßnahmenzahl und Kostenindikation. Die "
              "Fenster und Ziele stammen aus dem Werkzeug selbst, die Zahlen "
              "aus dem <a href=\"{beispiel}#plan\">Beispiel-Report</a>.",
        "en": "Not every finding matters equally. An exposed "
              "<code>.env</code> is a different problem from a missing alt "
              "text – but both sit in the same list if nobody sorts them. The "
              "report orders actions by urgency and sensible sequence; every "
              "finding lands in exactly one phase with a time window, a "
              "number of actions and a cost indication. The windows and goals "
              "come from the tool itself, the numbers from the "
              "<a href=\"{beispiel}#plan\">example report</a>."},

    # --- Abschnitt: Preise ---------------------------------------------
    "preise.h2": {"de": "Was kostet ein Scan?", "en": "What does a scan cost?"},
    "preise.intro": {
        "de": "Ein Scan je Domain und 24 Stunden ist kostenlos – mit vollem "
              "Funktionsumfang, ohne Konto, ohne Zahlungsdaten. Brauchst du "
              "im selben Zeitraum mehr, etwa während eines Relaunches, gibt "
              "es {anzahl} weitere Prüfungen für {preis} – einmalig, kein "
              "Abo, keine Anmeldung.",
        "en": "One scan per domain per 24 hours is free – full feature set, "
              "no account, no payment details. If you need more in the same "
              "window, during a relaunch for instance, {anzahl} further scans "
              "cost {preis} – one-off, no subscription, no sign-up."},
    "preise.kontingent": {
        "de": "Das Kontingent hängt an der Domain, nicht am Konto – eine "
              "bezahlte Prüfung gilt also mit und ohne Konto.",
        "en": "The allowance belongs to the domain, not to the account – a "
              "paid scan therefore counts with or without an account."},
    "preise.grenze": {
        "de": "<strong>Warum überhaupt eine Grenze:</strong> Jede Prüfung "
              "erzeugt Last auf einer fremden Seite und Rechenzeit bei uns, "
              "und dieselbe Domain fünfmal am Tag zu prüfen liefert fünfmal "
              "fast dasselbe Ergebnis.",
        "en": "<strong>Why a limit at all:</strong> every scan puts load on "
              "someone else's site and costs us compute, and scanning the "
              "same domain five times a day yields almost the same result "
              "five times."},
    "preise.knopf": {"de": "Audit Start", "en": "Start audit"},

    # --- Fußzeile -------------------------------------------------------
    "fuss.rechtsstand": {
        "de": "Rechtsstand der geprüften Normen: <strong>{stand}</strong>. "
              "Die rechtlichen Einordnungen im Report sind technische "
              "Indikatoren und ersetzen keine Rechtsberatung.",
        "en": "Legal status of the standards checked: <strong>{stand}</strong>. "
              "The legal classifications in the report are technical "
              "indicators and are no substitute for legal advice."},
    "fuss.zahlen": {
        "de": "Alle Zahlen auf dieser Seite stammen aus dem "
              "<a href=\"{beispiel}\">Beispiel-Report</a>. Aufwände und "
              "Kosten sind Spannen zur Budgetplanung, kein Angebot.",
        "en": "Every number on this page comes from the "
              "<a href=\"{beispiel}\">example report</a>. Effort and cost are "
              "ranges for budgeting, not a quotation."},
    "fuss.portal": {"de": "Portal", "en": "Portal"},
    "fuss.systemaudit": {"de": "System-Audit", "en": "System audit"},
    "fuss.hilfe": {"de": "Hilfe", "en": "Help"},
    "fuss.kontakt": {"de": "Kontakt", "en": "Contact"},
    "fuss.datenschutz": {"de": "Datenschutz", "en": "Privacy"},
    "fuss.nutzungsbedingungen": {"de": "Nutzungsbedingungen", "en": "Terms"},
    "fuss.widerruf": {"de": "Widerruf", "en": "Right of withdrawal"},
    "fuss.impressum": {"de": "Impressum", "en": "Legal notice"},
    "fuss.beispiel": {"de": "Beispiel-Report", "en": "Example report"},
    "fuss.spende": {
        "de": "Der Scan ist kostenlos. Wenn du das Projekt unterstützen "
              "möchtest:",
        "en": "The scan is free. If you would like to support the project:"},
    "fuss.paypal": {"de": "PayPal spenden", "en": "Donate via PayPal"},
}


def texte(sprache: str, **werte) -> dict[str, str]:
    """Alle Texte der Startseite in einer Sprache, Platzhalter eingesetzt.

    Der Rückgabewert geht als `T` in die Seitenvorlage. Fehlt eine
    Übersetzung, kommt die deutsche Fassung – eine Zeile Deutsch fällt auf
    und ist reparierbar, eine leere Zeile fällt niemandem auf.
    """
    sprache = sprachen.normalisieren(sprache)
    fertig = {}
    for schluessel, eintrag in TEXTE.items():
        text = eintrag.get(sprache) or eintrag[sprachen.STANDARD]
        fertig[schluessel] = text.format(**werte) if "{" in text else text
    return fertig


# --- Die fünf Phasenkarten -------------------------------------------------
# LANDING_PHASES in app.py bleibt die deutsche Quelle; hier steht nur, was
# davon auf der Seite erscheint, in englischer Fassung. Nach Index
# zugeordnet - `phasen()` prüft, dass die Reihenfolge zusammenpasst, damit
# eine neue Phase nicht stillschweigend die falsche Übersetzung bekommt.
PHASEN_EN = [
    {
        "name": "Phase G – Release & obligations",
        "window": "immediately",
        "goal": "Everything blocking release: close blockers, settle open "
                "scope and evidence questions.",
        "count": "11 actions",
        "items": ["§ 30 BSIG: 3 of 10 families of measures without evidence",
                  "Prompt injection resistance not demonstrated",
                  "Evidence missing: ISMS certification / risk register",
                  "Evidence missing: AI inventory / AI BOM incl. model "
                  "versions"],
    },
    {
        "name": "Phase 0 – Immediate action",
        "window": "0–2 weeks",
        "goal": "Close acute risks before they are exploited. Imminent "
                "danger.",
        "count": "2 actions",
        "items": ["robots.txt blocks the entire site",
                  "install.php reachable"],
    },
    {
        "name": "Phase 1 – Hardening & currency",
        "window": "2–6 weeks",
        "goal": "Bring the technical base to a maintainable state, reduce "
                "the attack surface for good.",
        "count": "28 actions",
        "items": ["Evidence missing: legitimate interest assessment",
                  "Evidence missing: standard contractual clauses and "
                  "transfer impact assessment",
                  "Evidence missing: AI impact assessment",
                  "Evidence missing: accessibility statement"],
    },
    {
        "name": "Phase 2 – Visibility & performance",
        "window": "6–14 weeks",
        "goal": "Become findable in classic search and in AI systems, "
                "improve load times and conversion.",
        "count": "23 actions",
        "items": ["No structured data (JSON-LD)",
                  "1 AI crawler blocked by robots.txt",
                  "Very little text content",
                  "Evidence missing: penetration test or security review"],
    },
    {
        "name": "Phase 3 – Refinement & operations",
        "window": "3–6 months",
        "goal": "Polish, accessibility, monitoring and a process that holds "
                "the standard.",
        "count": "1 action",
        "items": ["No skip link to the main content"],
    },
]

# Beschriftungen der Karten selbst.
PHASEN_TEXTE: dict[str, dict[str, str]] = {
    "phase.im_beispiel": {
        "de": "im Beispiel-Report", "en": "in the example report"},
    "phase.befunde": {
        "de": "Beispielbefunde", "en": "Example findings"},
}


def phasen(sprache: str, deutsch: list[dict]) -> list[dict]:
    """Die Phasenkarten in der gewünschten Sprache.

    `deutsch` ist LANDING_PHASES aus app.py – die Quelle. Auf Deutsch kommt
    sie unverändert zurück; auf Englisch wird nach Index überlagert. Stimmt
    die Anzahl nicht mehr überein, ist eine Phase dazugekommen, ohne
    übersetzt zu werden: Dann lieber die deutsche Fassung ausliefern als
    eine, die die Zahlen der falschen Phase zeigt.
    """
    if sprachen.normalisieren(sprache) == sprachen.STANDARD:
        return deutsch
    if len(PHASEN_EN) != len(deutsch):
        return deutsch
    return [{**karte, **PHASEN_EN[i]} for i, karte in enumerate(deutsch)]


def beschriftung(schluessel: str, sprache: str) -> str:
    eintrag = PHASEN_TEXTE[schluessel]
    return eintrag.get(sprachen.normalisieren(sprache)) or eintrag[sprachen.STANDARD]
