"""Die Texte des Portals, deutsch und englisch nebeneinander.

Aufgerufen wird das in den Vorlagen als `{{ t("schluessel") }}`; die
Sprache steckt schon drin, sie kommt aus `g.sprache`. Wo ein Text
Auszeichnung enthält, steht in der Vorlage `|safe` dahinter – deshalb
gehört in diese Tabelle **niemals** etwas, das aus einer Eingabe stammt.
Platzhalter werden mit `format` gefüllt und sind für Zahlen und Namen da,
nicht für Markup.

Reihenfolge: Gerüst, dann die Seiten in der Reihenfolge, in der ein neuer
Nutzer sie sieht.
"""
from __future__ import annotations

import sprachen

TEXTE: dict[str, dict[str, str]] = {

    # --- Gerüst: Kopfleiste, Menü, Fußzeile ----------------------------
    "geruest.zum_inhalt": {"de": "Direkt zum Inhalt", "en": "Skip to content"},
    "geruest.portal": {"de": "Portal", "en": "Portal"},
    "geruest.menue": {"de": "Portalmenü", "en": "Portal menu"},
    "geruest.uebersicht": {"de": "Übersicht", "en": "Overview"},
    "geruest.domains": {"de": "Domains", "en": "Domains"},
    "geruest.berichte": {"de": "Berichte", "en": "Reports"},
    "geruest.konto": {"de": "Konto", "en": "Account"},
    "geruest.anmelden": {"de": "Anmelden", "en": "Sign in"},
    "geruest.registrieren": {"de": "Registrieren", "en": "Register"},
    "geruest.zur_website": {"de": "Zur Website", "en": "To the website"},
    "geruest.abmelden": {"de": "Abmelden", "en": "Sign out"},
    "geruest.hilfe": {"de": "Hilfe", "en": "Help"},
    "geruest.kontakt": {"de": "Kontakt", "en": "Contact"},
    "geruest.datenschutz": {"de": "Datenschutz", "en": "Privacy"},
    "geruest.nutzungsbedingungen": {"de": "Nutzungsbedingungen", "en": "Terms"},
    "geruest.impressum": {"de": "Impressum", "en": "Legal notice"},
    # Der Umschalter trägt seine Beschriftung in der Zielsprache.
    "geruest.sprache": {"de": "English", "en": "Deutsch"},
    "geruest.sprache_titel": {
        "de": "Switch to English", "en": "Auf Deutsch wechseln"},

    # --- Anmelden -------------------------------------------------------
    "anmelden.titel": {"de": "Anmelden", "en": "Sign in"},
    "anmelden.bestaetigung_h2": {
        "de": "Bestätigung ist unterwegs",
        "en": "Confirmation is on its way"},
    "anmelden.bestaetigung_p": {
        "de": "Wenn zu dieser Adresse ein noch unbestätigtes Konto gehört, "
              "liegt der Link jetzt im Postfach. Er gilt 24 Stunden und genau "
              "einmal.",
        "en": "If an unconfirmed account belongs to this address, the link is "
              "now in the mailbox. It is valid for 24 hours and exactly once."},
    "anmelden.zurueck": {
        "de": "Zurück zur Anmeldung", "en": "Back to sign-in"},
    "anmelden.unbestaetigt": {
        "de": "Dein Passwort stimmt – es fehlt nur noch die Bestätigung "
              "deiner Adresse.",
        "en": "Your password is correct – only the confirmation of your "
              "address is missing."},
    "anmelden.nochmal_schicken": {
        "de": "Bestätigungsmail noch einmal schicken",
        "en": "Send the confirmation email again"},
    "anmelden.email": {"de": "E-Mail-Adresse", "en": "Email address"},
    "anmelden.passwort": {"de": "Passwort", "en": "Password"},
    "anmelden.knopf": {"de": "Anmelden", "en": "Sign in"},
    "anmelden.vergessen": {
        "de": "Passwort vergessen", "en": "Forgot your password"},
    "anmelden.neues_konto": {
        "de": "Neues Konto anlegen", "en": "Create a new account"},

    # --- Registrieren ---------------------------------------------------
    "registrieren.titel": {"de": "Registrieren", "en": "Register"},
    "registrieren.h1": {
        "de": "Behalte deine Website im Blick",
        "en": "Keep an eye on your website"},
    "registrieren.h1_gesendet": {
        "de": "Konto anlegen", "en": "Create account"},
    "registrieren.postfach_h2": {
        "de": "Sieh bitte in dein Postfach",
        "en": "Please check your mailbox"},
    "registrieren.postfach_p": {
        "de": "An <strong>{email}</strong> ist eine Nachricht unterwegs. Mit "
              "dem Link darin bestätigst du deine Adresse und bist gleich "
              "angemeldet.",
        "en": "A message is on its way to <strong>{email}</strong>. The link "
              "in it confirms your address and signs you straight in."},
    "registrieren.postfach_spam": {
        "de": "Der Link gilt 24 Stunden und genau einmal. Nichts angekommen? "
              "Sieh im Spam-Ordner nach – Absender ist "
              "<code>info@websecureaudit.de</code>.",
        "en": "The link is valid for 24 hours and exactly once. Nothing "
              "arrived? Check the spam folder – the sender is "
              "<code>info@websecureaudit.de</code>."},
    "registrieren.postfach_doppelt": {
        "de": "Besteht zu dieser Adresse bereits ein Konto, haben wir kein "
              "zweites angelegt und stattdessen einen Hinweis geschickt.",
        "en": "If an account already exists for this address, we did not "
              "create a second one and sent a note instead."},
    "registrieren.lead": {
        "de": "Mit deinem kostenlosen Konto bleiben deine Reports "
              "gespeichert. Du kannst Veränderungen verfolgen, Scans "
              "vergleichen und deine Website regelmäßig erneut prüfen.",
        "en": "With your free account your reports stay stored. You can "
              "follow changes, compare scans and re-check your website "
              "regularly."},
    "registrieren.nutzen": {
        "de": "Reports speichern · Ergebnisse vergleichen · Wiederkehrend "
              "prüfen",
        "en": "Store reports · Compare results · Scan repeatedly"},
    "registrieren.benutzername": {"de": "Benutzername", "en": "Username"},
    "registrieren.benutzername_hinweis": {
        "de": "Nur die Anrede in Portal und E-Mails. Angemeldet wird mit der "
              "Adresse unten.",
        "en": "Only how we address you in the portal and in emails. You sign "
              "in with the address below."},
    "registrieren.email": {"de": "E-Mail-Adresse", "en": "Email address"},
    "registrieren.domain": {
        "de": "Domain, die geprüft werden soll",
        "en": "Domain to be scanned"},
    "registrieren.domain_hinweis": {
        "de": "Ohne <code>https://</code> und ohne Pfad. Weitere Domains "
              "kannst du später hinzufügen.",
        "en": "Without <code>https://</code> and without a path. You can add "
              "more domains later."},
    "registrieren.passwort": {"de": "Passwort", "en": "Password"},
    "registrieren.passwort_hinweis": {
        "de": "Mindestens 10 Zeichen. Ein Satz, den nur du kennst, ist "
              "sicherer und leichter zu merken als ein kurzes Kunstwort.",
        "en": "At least 10 characters. A sentence only you know is safer and "
              "easier to remember than a short invented word."},
    "registrieren.passwort2": {
        "de": "Passwort wiederholen", "en": "Repeat password"},
    "registrieren.zustimmung": {
        "de": "Ich habe die <a href=\"{datenschutz}\">Datenschutz&shy;erklärung</a> "
              "gelesen. Gespeichert werden Benutzername, Adresse, Domains und "
              "Berichte.",
        "en": "I have read the <a href=\"{datenschutz}\">privacy policy</a>. "
              "What is stored: username, address, domains and reports."},
    "registrieren.knopf": {"de": "Konto anlegen", "en": "Create account"},
    "registrieren.schon_konto": {
        "de": "Du hast schon ein Konto? Hier anmelden",
        "en": "Already have an account? Sign in here"},

    # --- Passwort vergessen ---------------------------------------------
    "vergessen.titel": {"de": "Passwort vergessen", "en": "Forgot password"},
    "vergessen.gesendet_h2": {
        "de": "Wenn es das Konto gibt, ist die Mail unterwegs",
        "en": "If the account exists, the email is on its way"},
    "vergessen.gesendet_p": {
        "de": "Wir schreiben nicht, ob zu dieser Adresse ein Konto besteht – "
              "sonst wäre dieses Formular eine Auskunft für jeden, der eine "
              "Adresse eintippt.",
        "en": "We do not say whether an account exists for this address – "
              "otherwise this form would be an information service for "
              "anyone who types in an address."},
    "vergessen.gesendet_klein": {
        "de": "Der Link gilt 60 Minuten und genau einmal. Sobald du das neue "
              "Passwort gesetzt hast, werden alle offenen Anmeldungen "
              "beendet.",
        "en": "The link is valid for 60 minutes and exactly once. As soon as "
              "you have set the new password, all open sessions are ended."},
    "vergessen.lead": {
        "de": "Gib deine E-Mail-Adresse ein. Du bekommst einen Link, mit dem "
              "du ein neues Passwort setzt.",
        "en": "Enter your email address. You will get a link for setting a "
              "new password."},
    "vergessen.knopf": {"de": "Link schicken", "en": "Send the link"},

    # --- Neues Passwort --------------------------------------------------
    "passwortneu.titel": {"de": "Neues Passwort", "en": "New password"},
    "passwortneu.h1": {
        "de": "Neues Passwort setzen", "en": "Set a new password"},
    "passwortneu.hinweis": {
        "de": "Sobald das neue Passwort steht, werden alle offenen "
              "Anmeldungen beendet – auch auf anderen Geräten.",
        "en": "Once the new password is set, all open sessions end – on "
              "other devices too."},
    "passwortneu.passwort": {"de": "Neues Passwort", "en": "New password"},
    "passwortneu.mindestens": {
        "de": "Mindestens 10 Zeichen.", "en": "At least 10 characters."},
    "passwortneu.passwort2": {
        "de": "Neues Passwort wiederholen", "en": "Repeat new password"},
    "passwortneu.knopf": {
        "de": "Passwort setzen und anmelden",
        "en": "Set password and sign in"},
    "passwortneu.neuer_link": {
        "de": "Neuen Link anfordern", "en": "Request a new link"},

    # --- Konto gelöscht ---------------------------------------------------
    "geloescht.titel": {"de": "Konto gelöscht", "en": "Account deleted"},
    "geloescht.lead": {
        "de": "Deine Daten sind entfernt und du bist abgemeldet.",
        "en": "Your data has been removed and you are signed out."},
    "geloescht.neu": {
        "de": "Du kannst jederzeit ein neues Konto anlegen – "
              "<a href=\"/anmelden\">hier entlang</a>.",
        "en": "You can create a new account at any time – "
              "<a href=\"/anmelden\">this way</a>."},

    # --- Fehlerseite ------------------------------------------------------
    "fehler.titel": {"de": "Fehler {code}", "en": "Error {code}"},
    "fehler.404": {
        "de": "Diese Seite gibt es hier nicht.",
        "en": "This page does not exist here."},
    "fehler.400": {
        "de": "Die Anfrage war nicht in Ordnung.",
        "en": "The request was not in order."},
    "fehler.sonst": {
        "de": "Auf unserer Seite ist etwas schiefgegangen.",
        "en": "Something went wrong on our side."},
    "fehler.zur_uebersicht": {
        "de": "Zur Übersicht", "en": "To the overview"},

    # --- Spracheinstellung im Konto ---------------------------------------
    "sprache.h2": {"de": "Sprache", "en": "Language"},
    "sprache.erklaerung": {
        "de": "Gilt für das Portal und für alles, was daran hängt: die "
              "E-Mails zu deinen Prüfungen und – sobald verfügbar – die "
              "Berichte selbst. Die Wahl steht am Konto, nicht am Gerät: "
              "Berichte entstehen im Hintergrund, wenn keine Sitzung mehr "
              "offen ist.",
        "en": "Applies to the portal and to everything attached to it: the "
              "emails about your scans and – once available – the reports "
              "themselves. The choice sits with the account, not the device: "
              "reports are produced in the background, when no session is "
              "open any more."},
    "sprache.deutsch": {"de": "Deutsch", "en": "German"},
    "sprache.englisch": {"de": "Englisch", "en": "English"},
    "sprache.knopf": {"de": "Sprache speichern", "en": "Save language"},
    "sprache.gespeichert": {
        "de": "Die Sprache ist gespeichert.",
        "en": "The language has been saved."},
    "sprache.report_hinweis": {
        "de": "Die Berichte selbst erscheinen vorerst weiter auf Deutsch – "
              "die Befundtexte sind noch nicht übersetzt. Sobald sie es "
              "sind, gilt diese Einstellung auch für sie.",
        "en": "The reports themselves stay in German for now – the finding "
              "texts are not translated yet. As soon as they are, this "
              "setting will apply to them too."},
}


def t(schluessel: str, sprache: str = sprachen.STANDARD, **werte) -> str:
    """Der Text zum Schlüssel. Fehlt die Übersetzung, kommt Deutsch."""
    eintrag = TEXTE[schluessel]
    text = eintrag.get(sprachen.normalisieren(sprache)) or eintrag[sprachen.STANDARD]
    return text.format(**werte) if werte else text
