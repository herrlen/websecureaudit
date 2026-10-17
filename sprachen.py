"""Zweisprachigkeit: Deutsch und Englisch.

Deutsch bleibt die Sprache ohne Präfix. `/hilfe` ist deutsch, `/en/hilfe`
ist englisch – kein `/de/`. Das hält jede bestehende Adresse gültig: Ein
Umzug aller deutschen Seiten auf `/de/` würde jeden Link, jeden Treffer in
der Suche und jeden Verweis aus dem Portal brechen, und zwar für den
Gewinn, dass beide Sprachen symmetrisch aussehen. Der Preis ist zu hoch.

**Keine automatische Weiterleitung nach `Accept-Language`.** Wer die
deutsche Adresse aufruft, bekommt die deutsche Seite. Das ist keine
Bequemlichkeitslücke, sondern Absicht: Eine Weiterleitung nach Kopfzeile
macht dieselbe URL für zwei Besucher verschieden, verwirrt Suchmaschinen
beim Indexieren und nimmt dem Besucher die Wahl, die er gerade getroffen
hat. Die Kopfzeile darf einen Hinweis auslösen, mehr nicht.

Was hier steht, ist die Oberfläche: Menü, Knöpfe, Formularbeschriftungen,
Meldungen. Die langen Fließtexte – Rechtstexte, Hilfe, die Abschnitte der
Verkaufsseite – sind eigene Dokumente je Sprache und keine Wortliste; sie
gehören nicht in einen Katalog aus Schnipseln.
"""
from __future__ import annotations

SPRACHEN = ("de", "en")
STANDARD = "de"

# Was im <html lang> und in og:locale steht.
HTML_LANG = {"de": "de", "en": "en"}
OG_LOCALE = {"de": "de_DE", "en": "en_US"}

# Wie die Sprache im Formular und in der Datenbank heisst.
FELD = "sprache"


def normalisieren(wert: str | None) -> str:
    """Macht aus irgendeiner Eingabe eine unterstützte Sprache.

    Alles Unbekannte wird deutsch. Ein Wert aus einem Formular, einer
    Kopfzeile oder einer alten Datenbankzeile darf nie dazu führen, dass
    eine Seite gar nicht rendert.
    """
    if not wert:
        return STANDARD
    kurz = str(wert).strip().lower().replace("_", "-").split("-")[0]
    return kurz if kurz in SPRACHEN else STANDARD


def aus_pfad(pfad: str) -> tuple[str, str]:
    """Zerlegt `/en/hilfe` in ("en", "/hilfe").

    Ohne Präfix bleibt der Pfad, wie er ist, und die Sprache ist deutsch.
    `/en` allein gilt als `/en/` – sonst führte der Menüpunkt ohne
    Schrägstrich ins Leere.
    """
    if pfad == "/en" or pfad.startswith("/en/"):
        rest = pfad[3:] or "/"
        if not rest.startswith("/"):
            rest = "/" + rest
        return "en", rest
    return STANDARD, pfad


def mit_praefix(pfad: str, sprache: str) -> str:
    """Die Adresse desselben Inhalts in der gewünschten Sprache."""
    sprache = normalisieren(sprache)
    if sprache == STANDARD:
        return pfad
    return "/en" if pfad == "/" else f"/en{pfad}"


# Welche Seiten der Verkaufsseite es auf Englisch gibt. Steht hier und
# nicht in app.py, weil auch das Portal die Antwort braucht: Seine Fusszeile
# verweist auf die Verkaufsseite, und ein Verweis auf /en/impressum liefe
# ins Leere, solange das Impressum nur deutsch ist.
ENGLISCHE_SEITEN: set[str] = {
    "/", "/hilfe", "/kontakt", "/system-audit",
    "/impressum", "/widerruf", "/datenschutz", "/nutzungsbedingungen",
    "/auftragsverarbeitung",
}


def seiten_link(pfad: str, sprache: str) -> str:
    """Der Verweis auf eine Seite der Verkaufsseite, in der Sprache falls es sie gibt.

    Gibt es die Seite nicht auf Englisch, kommt der deutsche Pfad zurueck.
    Lieber ein Sprachbruch als ein 404: Wer aus dem englischen Portal auf
    das Impressum klickt, will das Impressum.
    """
    if normalisieren(sprache) == STANDARD or pfad not in ENGLISCHE_SEITEN:
        return pfad
    return mit_praefix(pfad, sprache)


# Der Name jeder Sprache in ihr selbst – „English" auch auf der deutschen
# Seite. Wer die Seite nicht versteht, erkennt so seine eigene Sprache.
SPRACHNAMEN = {"de": "Deutsch", "en": "English"}


def umschalter(sprache: str, ziele: dict[str, str]) -> str:
    """Der Sprachumschalter „DE | EN" für die Kopfleiste.

    `ziele` nennt je Sprache die Adresse derselben Seite. Die aktive
    Sprache ist kein Verweis, sondern trägt `aria-current` – ein Link auf
    die Seite, auf der man schon steht, ist für Tastatur und Vorleser nur
    ein Halt mehr. Die Kürzel sind sichtbar, der volle Name steht für
    Vorleser dahinter; so beginnt der zugängliche Name mit dem, was zu
    sehen ist (WCAG 2.5.3).
    """
    from html import escape
    sprache = normalisieren(sprache)
    teile = []
    for code in SPRACHEN:
        inhalt = (f'{code.upper()}<span class="sr-only"> – '
                  f'{SPRACHNAMEN[code]}</span>')
        if code == sprache:
            teile.append(f'<span class="sprachwahl-aktiv" lang="{code}" '
                         f'aria-current="true">{inhalt}</span>')
        else:
            teile.append(f'<a href="{escape(ziele[code])}" hreflang="{code}" '
                         f'lang="{code}">{inhalt}</a>')
    trenner = '<span class="sprachwahl-trenner" aria-hidden="true">|</span>'
    return (f'<nav class="sprachwahl" '
            f'aria-label="{escape(t("sprache.wahl", sprache))}">'
            + trenner.join(teile) + '</nav>')


# Gemeinsame Gestalt des Umschalters für die Verkaufsseite. Das Portal
# trägt dieselben Regeln in portal/statisch/portal.css.
UMSCHALTER_CSS = """
.sprachwahl { display:inline-flex; align-items:center; gap:2px;
              font-size:0.88rem; line-height:1.2; }
.sprachwahl a, .sprachwahl-aktiv, .sprachwahl button {
  display:inline-block; padding:6px 8px; border-radius:8px; font-weight:700;
  letter-spacing:0.02em; }
.sprachwahl a { color:var(--link); text-decoration:none; }
.sprachwahl a:hover { background:var(--surface-2); color:var(--link-hover);
                      text-decoration:underline; }
.sprachwahl a:focus-visible { outline:3px solid var(--link); outline-offset:2px; }
.sprachwahl-aktiv { color:var(--ink); text-decoration:underline;
                    text-decoration-thickness:2px; text-underline-offset:4px; }
.sprachwahl-trenner { color:var(--ink-3); }
.sr-only { position:absolute; width:1px; height:1px; padding:0; margin:-1px;
           overflow:hidden; clip:rect(0,0,0,0); white-space:nowrap; border:0; }
"""


def andere(sprache: str) -> str:
    return "en" if normalisieren(sprache) == "de" else "de"


def aus_kopfzeile(accept_language: str | None) -> str | None:
    """Was der Browser bevorzugt – als Hinweis, nicht als Weiche.

    Gibt None zurück, wenn sich daraus nichts Unterstütztes lesen lässt.
    Der Rückgabewert darf einen Hinweis auslösen („This page is also
    available in English"), aber keine Weiterleitung.
    """
    if not accept_language:
        return None
    for teil in accept_language.split(","):
        marke = teil.split(";")[0].strip().lower()
        if not marke or marke == "*":
            continue
        kurz = marke.replace("_", "-").split("-")[0]
        if kurz in SPRACHEN:
            return kurz
    return None


# ---------------------------------------------------------------------------
# Oberflächentexte
# ---------------------------------------------------------------------------
# Ein Schlüssel je Zeichenkette, beide Sprachen nebeneinander. Nebeneinander
# und nicht in zwei Dateien, damit beim Ändern sofort auffaellt, wenn eine
# Sprache stehen bleibt.

TEXTE: dict[str, dict[str, str]] = {
    # Kopfleiste und Menü
    "menue.anfrage": {"de": "Start", "en": "Start"},
    "menue.report": {"de": "Report", "en": "Report"},
    "menue.wege": {"de": "Konto", "en": "Account"},
    "menue.preise": {"de": "Preis", "en": "Pricing"},
    "menue.backend": {"de": "Backend", "en": "Backend"},
    "menue.beispiel": {"de": "Muster", "en": "Sample"},
    "menue.hilfe": {"de": "Hilfe", "en": "Help"},
    "menue.kontakt": {"de": "Kontakt", "en": "Contact"},
    "menue.titel": {"de": "Hauptmenü", "en": "Main menu"},

    "kopf.anmelden": {"de": "Anmelden", "en": "Sign in"},
    "kopf.registrieren": {"de": "Konto anlegen", "en": "Create account"},
    "kopf.dunkel": {"de": "Dunkel", "en": "Dark"},
    "kopf.hell": {"de": "Hell", "en": "Light"},
    "kopf.zum_inhalt": {"de": "Direkt zum Inhalt", "en": "Skip to content"},

    # Sprachumschalter „DE | EN". Die Gruppe heisst in beiden Sprachen
    # zugleich – wer die Seite nicht lesen kann, soll den Umschalter
    # trotzdem finden. Die Namen der Sprachen stehen in ihrer eigenen
    # Sprache, siehe SPRACHNAMEN.
    "sprache.wahl": {"de": "Sprache / Language", "en": "Language / Sprache"},
    "sprache.hinweis": {
        "de": "This page is also available in English.",
        "en": "Diese Seite gibt es auch auf Deutsch."},

    # Fusszeile der Unterseiten
    "seite.rechtsstand": {"de": "Rechtsstand", "en": "Legal status as of"},
    "seite.zurueck": {"de": "Zurück zur Startseite",
                      "en": "Back to the home page"},

    # Formular auf der Startseite
    "form.domain": {"de": "Deine Domain", "en": "Your domain"},
    "form.email": {"de": "Deine E-Mail-Adresse", "en": "Your email address"},
    "form.email_hinweis": {
        "de": "Den Report senden wir nur an eine E-Mail-Adresse, die zu "
              "deiner Domain gehört.",
        "en": "We only send the report to an email address that belongs to "
              "your domain."},
    "form.consent": {
        "de": "Ich habe die <a href=\"{datenschutz}\">Datenschutzbestimmungen</a> "
              "gelesen und bin damit einverstanden, dass meine Domain geprüft "
              "und der Bericht an meine E-Mail-Adresse geschickt wird.",
        "en": "I have read the <a href=\"{datenschutz}\">privacy policy</a> and "
              "agree that my domain will be scanned and the report sent to my "
              "email address."},
    "form.absenden": {"de": "Audit Start", "en": "Start audit"},
    "form.ein_scan": {
        "de": "Ein kostenloser Scan je Domain innerhalb von 24 Stunden.",
        "en": "One free scan per domain within 24 hours."},

    # Sprache des Berichts – die Auswahl am Einverständnis-Haken
    "form.reportsprache": {
        "de": "Sprache des Reports", "en": "Report language"},
    "form.reportsprache_hinweis": {
        "de": "Voreingestellt ist die Sprache dieser Seite. Der Report und "
              "die E-Mail dazu kommen in der gewählten Sprache.",
        "en": "Defaults to the language of this page. The report and its "
              "email arrive in the language you pick."},
    "sprache.de": {"de": "Deutsch", "en": "German"},
    "sprache.en": {"de": "Englisch", "en": "English"},

    # Meldungen des Formulars
    "fehler.abgelaufen": {
        "de": "Das Formular ist abgelaufen. Bitte lade die Seite neu und "
              "sende es erneut.",
        "en": "The form has expired. Please reload the page and submit again."},
    "fehler.domain_fehlt": {
        "de": "Bitte gib eine Domain ein.",
        "en": "Please enter a domain."},
    "fehler.domain_ungueltig": {
        "de": "Bitte gib eine gültige Domain ein.",
        "en": "Please enter a valid domain."},
    "fehler.domain_suffix": {
        "de": "Das ist keine einzelne Domain, sondern eine Endung. Bitte gib "
              "deine eigene Domain ein.",
        "en": "That is not a single domain but a suffix. Please enter your "
              "own domain."},
    "fehler.domain_freemail": {
        "de": "Domains von E-Mail-Anbietern prüfen wir nicht. Bitte gib deine "
              "eigene Domain ein.",
        "en": "We do not scan domains of email providers. Please enter your "
              "own domain."},
    "fehler.email_ungueltig": {
        "de": "Bitte gib eine gültige E-Mail-Adresse ein.",
        "en": "Please enter a valid email address."},
    "fehler.email_fremd": {
        "de": "Die E-Mail-Adresse muss zur geprüften Domain gehören – also "
              "auf @{domain} enden. So geht der Bericht nur an jemanden, der "
              "die Domain betreut.",
        "en": "The email address must belong to the domain being scanned – "
              "so it has to end in @{domain}. That way the report only "
              "reaches someone who looks after the domain."},
    "fehler.consent": {
        "de": "Bitte bestätige die Datenschutzbestimmungen.",
        "en": "Please confirm the privacy policy."},
    "fehler.dns": {
        "de": "Diese Domain ist im DNS nicht auflösbar.",
        "en": "This domain cannot be resolved in DNS."},
    "fehler.nicht_oeffentlich": {
        "de": "Diese Adresse wird nicht geprüft.",
        "en": "This address will not be scanned."},
    "fehler.kein_versand": {
        "de": "Der Versand ist derzeit nicht konfiguriert. Bitte versuch es "
              "später erneut.",
        "en": "Sending is not configured at the moment. Please try again "
              "later."},
    "fehler.zu_viele": {
        "de": "Es sind maximal {anzahl} Prüfungen pro Stunde möglich. Bitte "
              "später erneut versuchen.",
        "en": "At most {anzahl} scans per hour are possible. Please try "
              "again later."},
    "fehler.warteschlange": {
        "de": "Es warten derzeit zu viele Prüfungen. Bitte versuch es in "
              "einigen Minuten erneut.",
        "en": "Too many scans are queued right now. Please try again in a "
              "few minutes."},

    # Bestaetigung nach dem Absenden
    "erfolg.eingereicht": {
        "de": "Der Bericht für {domain} wird jetzt erstellt und in wenigen "
              "Minuten an {empfaenger} gesendet.",
        "en": "The report for {domain} is being generated and will be sent "
              "to {empfaenger} within a few minutes."},

    # Double-Opt-in des Formulars (seit 2026-10-17)
    "erfolg.bestaetigen": {
        "de": "Fast geschafft: Wir haben dir an {empfaenger} einen Link "
              "geschickt. Erst wenn du ihn anklickst, prüfen wir {domain} und "
              "schicken den Bericht.",
        "en": "Almost done: we have sent a link to {empfaenger}. Only once you "
              "click it do we scan {domain} and send the report."},
    "optin.ungueltig": {
        "de": "Dieser Bestätigungslink ist ungültig, schon benutzt oder "
              "abgelaufen. Bitte fordere die Prüfung neu an.",
        "en": "This confirmation link is not valid, already used or expired. "
              "Please request the scan again."},
    "optin.seite_titel": {
        "de": "Prüfung bestätigen", "en": "Confirm the scan"},
    "optin.seite_text": {
        "de": "Soll {domain} jetzt geprüft und der Bericht an {empfaenger} "
              "geschickt werden?",
        "en": "Should {domain} be scanned now and the report sent to "
              "{empfaenger}?"},
    "optin.seite_knopf": {
        "de": "Ja, jetzt prüfen", "en": "Yes, scan now"},
    "fehler.tagesgrenze": {
        "de": "Heute sind keine weiteren Prüfungen über das Formular möglich. "
              "Bitte versuch es morgen erneut.",
        "en": "No further scans via the form are possible today. Please try "
              "again tomorrow."},
    "fehler.zu_viele_adresse": {
        "de": "An diese Adresse sind heute schon genug Anfragen gegangen. "
              "Bitte sieh im Postfach nach.",
        "en": "Enough requests have already gone to this address today. "
              "Please check your inbox."},

    # Anfrage zum System-Audit
    "feld.name": {"de": "deinen Namen", "en": "your name"},
    "feld.domain": {"de": "die Domain", "en": "the domain"},
    "feld.system": {
        "de": "das eingesetzte System", "en": "the system in use"},
    "feld.email": {
        "de": "deine E-Mail-Adresse", "en": "your email address"},
    "feld.nachricht": {
        "de": "eine kurze Beschreibung", "en": "a short description"},
    "sa.feld_fehlt": {
        "de": "Bitte gib {feld} an.", "en": "Please provide {feld}."},
    "sa.kein_versand": {
        "de": "Der Versand ist derzeit nicht konfiguriert. Bitte schreib an "
              "{mail}.",
        "en": "Sending is not configured at the moment. Please write to "
              "{mail}."},
    "sa.zu_viele": {
        "de": "Es sind maximal {anzahl} Anfragen pro Stunde möglich. Bitte "
              "später erneut versuchen.",
        "en": "At most {anzahl} enquiries per hour are possible. Please try "
              "again later."},
    "sa.versand_fehl": {
        "de": "Die Anfrage konnte gerade nicht versendet werden. Bitte "
              "schreib an {mail}.",
        "en": "The enquiry could not be sent just now. Please write to "
              "{mail}."},
    "sa.erfolg": {
        "de": "Danke, deine Anfrage ist angekommen. Wir melden uns in der "
              "Regel innerhalb von zwei Werktagen.",
        "en": "Thank you, your enquiry has arrived. We usually get back "
              "within two working days."},

    # Das Angebot, wenn das Tageskontingent aufgebraucht ist
    "kauf.angebot": {
        "de": "<b>{anzahl} weitere Prüfungen für {preis}.</b> Einmalig, kein "
              "Abo, keine Anmeldung. Sie gelten für <code>{domain}</code> "
              "und verfallen nicht.",
        "en": "<b>{anzahl} more scans for {preis}.</b> One-off, no "
              "subscription, no sign-up. They apply to <code>{domain}</code> "
              "and do not expire."},
    "kauf.sofort": {
        "de": "Ich verlange ausdrücklich, dass mit der Leistung sofort "
              "begonnen wird. Mir ist bekannt, dass ich mein Widerrufsrecht "
              "mit der vollständigen Erbringung verliere "
              "(<a href=\"{widerruf}\">Widerrufsbelehrung</a>).",
        "en": "I expressly request that performance begin immediately. I am "
              "aware that I lose my right of withdrawal once the service has "
              "been fully performed "
              "(<a href=\"{widerruf}\">notice of withdrawal</a>)."},
    "kauf.knopf": {
        "de": "Mit PayPal bezahlen", "en": "Pay with PayPal"},
    "kauf.sofort_fehlt": {
        "de": "Bitte bestätige den sofortigen Beginn der Leistung.",
        "en": "Please confirm that performance should begin immediately."},
    "kauf.start_fehl": {
        "de": "Die Bezahlung lässt sich gerade nicht starten. Bitte versuch "
              "es in einigen Minuten erneut.",
        "en": "Payment cannot be started right now. Please try again in a "
              "few minutes."},
    "kauf.ohne_nummer": {
        "de": "Zu dieser Rückkehr fehlt die Bestellnummer.",
        "en": "This return from PayPal is missing the order number."},
    "kauf.nicht_bestaetigt": {
        "de": "Die Zahlung ließ sich nicht bestätigen. Falls PayPal sie "
              "abgebucht hat, meld dich bitte – wir schalten von Hand frei.",
        "en": "The payment could not be confirmed. If PayPal has charged "
              "you, please get in touch – we will unlock the scans by hand."},
    "kauf.nicht_abgeschlossen": {
        "de": "Die Zahlung ist bei PayPal nicht als abgeschlossen vermerkt. "
              "Es wurde nichts freigeschaltet.",
        "en": "PayPal does not show the payment as completed. Nothing has "
              "been unlocked."},
    "kauf.bezahlt": {
        "de": "Vielen Dank. Für {domain} stehen jetzt {stand} bezahlte "
              "Prüfungen bereit – du kannst die Domain oben direkt erneut "
              "eintragen.",
        "en": "Thank you. {stand} paid scans are now available for {domain} "
              "– you can enter the domain above again right away."},
    "fehler.zu_gross": {
        "de": "Die Anfrage ist zu groß.",
        "en": "The request is too large."},
    "kauf.nicht_buchbar": {
        "de": "Weitere Prüfungen sind derzeit nicht buchbar. Bitte versuch "
              "es morgen erneut.",
        "en": "Additional scans cannot be booked right now. Please try again "
              "tomorrow."},
}


def t(schluessel: str, sprache: str = STANDARD, **werte) -> str:
    """Der Text zum Schlüssel in der gewünschten Sprache.

    Fehlt die Übersetzung, kommt die deutsche Fassung – eine halbe Seite
    ist besser als eine leere. Fehlt der Schlüssel ganz, ist das ein
    Programmierfehler und soll auffallen.
    """
    eintrag = TEXTE[schluessel]
    text = eintrag.get(normalisieren(sprache)) or eintrag[STANDARD]
    return text.format(**werte) if werte else text
