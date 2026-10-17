"""Die Texte der E-Mails, deutsch und englisch nebeneinander.

Eigenes Modul, weil beide Anwendungen sie brauchen: Das Portal schickt
Bestätigung und Passwortlink, die Verkaufsseite die Meldung über eine
gescheiterte Prüfung.

**Wonach sich die Sprache richtet.** Bei allem, was zu einem bestehenden
Konto gehört, nach `konto.sprache` – die Mail geht in ein Postfach, dessen
Besitzer die Einstellung getroffen hat, und sie entsteht oft im Cronjob,
wenn niemand mehr am Bildschirm sitzt. Nur die Bestätigungsmail bei der
Registrierung kann das nicht: Da gibt es das Konto noch nicht. Sie nimmt
die Sprache der Seite, auf der das Formular stand – und dieselbe Sprache
wird gleich die des neuen Kontos.

Der Betreff steht hier mit; er ist das Erste, was jemand sieht, und eine
deutsche Betreffzeile über englischem Text wäre der schlechteste Fall.
"""
from __future__ import annotations

import sprachen

# Auszeichnung der HTML-Fassungen. Inline-Stile, weil Mailprogramme kein
# Stylesheet laden – siehe emaildesign.md.
RAHMEN = ('font-family:Arial,sans-serif;color:#0b0b0b;line-height:1.6;'
          'padding:24px;')
KNOPF = ('display:inline-block;background:#0369a1;color:#fff;'
         'text-decoration:none;padding:12px 20px;border-radius:10px;'
         'font-weight:bold;')
KLEIN = 'color:#41464d;font-size:14px;'
ROH = 'color:#6b7280;font-size:13px;word-break:break-all;'

TEXTE: dict[str, dict[str, str]] = {

    # --- Bestätigung der Registrierung -----------------------------------
    "bestaetigung.betreff": {
        "de": "Bitte bestätige deine Anmeldung bei websecureaudit",
        "en": "Please confirm your registration at websecureaudit"},
    "bestaetigung.anrede": {"de": "Hallo {name},", "en": "Hello {name},"},
    "bestaetigung.anrede_ohne": {"de": "Hallo,", "en": "Hello,"},
    "bestaetigung.zur_domain": {"de": " für {domain}", "en": " for {domain}"},
    "bestaetigung.angelegt": {
        "de": "Dein Konto{domainteil} ist angelegt. Bitte bestätige noch "
              "deine E-Mail-Adresse:",
        "en": "Your account{domainteil} has been created. Please confirm your "
              "email address:"},
    "bestaetigung.knopf": {
        "de": "E-Mail-Adresse bestätigen", "en": "Confirm email address"},
    "bestaetigung.gueltig": {
        "de": "Der Link gilt {stunden} Stunden und genau einmal. Danach bist "
              "du angemeldet.",
        "en": "The link is valid for {stunden} hours and exactly once. After "
              "that you are signed in."},
    "bestaetigung.nicht_du": {
        "de": "Falls du dich nicht registriert hast, kannst du diese "
              "Nachricht ignorieren – ohne den Link entsteht kein nutzbares "
              "Konto.",
        "en": "If you did not register, you can ignore this message – without "
              "the link no usable account comes into being."},

    # --- Neues Passwort ---------------------------------------------------
    "passwort.betreff": {
        "de": "Neues Passwort für websecureaudit",
        "en": "New password for websecureaudit"},
    "passwort.angefordert": {
        "de": "Du hast ein neues Passwort angefordert. Hier ist der Link:",
        "en": "You requested a new password. Here is the link:"},
    "passwort.angefordert_html": {
        "de": "Du hast ein neues Passwort für <strong>websecureaudit</strong> "
              "angefordert.",
        "en": "You requested a new password for "
              "<strong>websecureaudit</strong>."},
    "passwort.knopf": {
        "de": "Neues Passwort setzen", "en": "Set a new password"},
    "passwort.gueltig": {
        "de": "Der Link gilt {minuten} Minuten und genau einmal. Sobald du "
              "das neue Passwort gesetzt hast, werden alle offenen "
              "Anmeldungen beendet.",
        "en": "The link is valid for {minuten} minutes and exactly once. As "
              "soon as you have set the new password, all open sessions are "
              "ended."},
    "passwort.nicht_du": {
        "de": "Falls du das nicht warst, kannst du diese Nachricht ignorieren "
              "– dein bisheriges Passwort gilt unverändert weiter.",
        "en": "If this was not you, you can ignore this message – your "
              "current password stays valid unchanged."},

    # --- Anmeldeversuch bei einem Konto ohne Passwort -----------------------
    "ohne_passwort.betreff": {
        "de": "Passwort für websecureaudit festlegen",
        "en": "Set a password for websecureaudit"},
    "ohne_passwort.text": {
        "de": "Gerade wollte sich jemand mit dieser Adresse und einem "
              "Passwort anmelden. Dein Konto hat noch kein Passwort. Mit "
              "diesem Link legst du eins fest:",
        "en": "Someone just tried to sign in with this address and a "
              "password. Your account does not have a password yet. Use this "
              "link to set one:"},
    "ohne_passwort.html": {
        "de": "Gerade wollte sich jemand mit dieser Adresse und einem "
              "Passwort bei <strong>websecureaudit</strong> anmelden. Dein "
              "Konto hat noch kein Passwort – mit dem Knopf legst du eins fest.",
        "en": "Someone just tried to sign in to <strong>websecureaudit</strong> "
              "with this address and a password. Your account does not have "
              "a password yet – use the button to set one."},
    "ohne_passwort.knopf": {
        "de": "Passwort festlegen", "en": "Set a password"},
    "ohne_passwort.gueltig": {
        "de": "Der Link gilt {minuten} Minuten und genau einmal.",
        "en": "The link is valid for {minuten} minutes and exactly once."},
    "ohne_passwort.nicht_du": {
        "de": "Falls du das nicht warst, kannst du diese Nachricht ignorieren "
              "– ohne den Link ändert sich an deinem Konto nichts.",
        "en": "If this was not you, you can ignore this message – without the "
              "link nothing changes about your account."},

    # --- Formular der Startseite: Prüfung bestätigen ----------------------
    "optin.betreff": {
        "de": "Prüfung von {domain} bestätigen",
        "en": "Confirm the scan of {domain}"},
    "optin.h1": {
        "de": "Prüfung von {domain} bestätigen",
        "en": "Confirm the scan of {domain}"},
    "optin.text": {
        "de": "Über das Formular auf websecureaudit.de wurde eine Prüfung von "
              "{domain} mit Bericht an diese Adresse angefordert. Erst wenn du "
              "bestätigst, prüfen wir die Seite:",
        "en": "A scan of {domain} with the report going to this address was "
              "requested via the form on websecureaudit.de. We only scan the "
              "site once you confirm:"},
    "optin.knopf": {"de": "Prüfung bestätigen", "en": "Confirm the scan"},
    "optin.gueltig": {
        "de": "Der Link gilt 24 Stunden und genau einmal.",
        "en": "The link is valid for 24 hours and exactly once."},
    "optin.nicht_du": {
        "de": "Warst du das nicht, ignoriere diese Mail – ohne Bestätigung "
              "prüfen wir nichts.",
        "en": "If this was not you, ignore this mail – without confirmation "
              "we scan nothing."},

    # --- Zweiter Faktor nach Fehlversuchen gesperrt ------------------------
    "mfa_gesperrt.betreff": {
        "de": "websecureaudit: Zweiter Faktor vorübergehend gesperrt",
        "en": "websecureaudit: second factor temporarily locked"},
    "mfa_gesperrt.text": {
        "de": "Bei der Anmeldung in dein Konto wurde der zweite Faktor "
              "mehrfach falsch eingegeben – das Passwort davor stimmte. Wir "
              "haben den zweiten Faktor für {minuten} Minuten gesperrt.",
        "en": "During sign-in to your account the second factor was entered "
              "wrongly several times – the password before it was correct. "
              "We have locked the second factor for {minuten} minutes."},
    "mfa_gesperrt.rat": {
        "de": "Warst du das nicht, kennt vermutlich jemand dein Passwort. "
              "Bitte ändere es gleich unter „Konto“ oder über „Passwort "
              "vergessen“.",
        "en": "If this was not you, someone probably knows your password. "
              "Please change it right away under “Account” or via “Forgot "
              "password”."},

    # --- Konto besteht bereits --------------------------------------------
    "besteht.betreff": {
        "de": "Du hast bereits ein Konto bei websecureaudit",
        "en": "You already have an account at websecureaudit"},
    "besteht.text": {
        "de": "Für diese Adresse besteht bereits ein Konto. Deshalb haben wir "
              "kein zweites angelegt.",
        "en": "An account already exists for this address. That is why we did "
              "not create a second one."},
    "besteht.html": {
        "de": "Für diese Adresse besteht bereits ein Konto bei "
              "<strong>websecureaudit</strong>. Deshalb haben wir kein "
              "zweites angelegt.",
        "en": "An account already exists for this address at "
              "<strong>websecureaudit</strong>. That is why we did not create "
              "a second one."},
    "besteht.falls_vergessen": {
        "de": "Falls du dein Passwort nicht mehr weißt, setz hier ein neues:",
        "en": "If you no longer know your password, set a new one here:"},
    "besteht.falls_vergessen_html": {
        "de": "Falls du dein Passwort nicht mehr weißt:",
        "en": "If you no longer know your password:"},
    "besteht.gueltig": {
        "de": "Der Link gilt {minuten} Minuten und genau einmal.",
        "en": "The link is valid for {minuten} minutes and exactly once."},
    "besteht.nicht_du": {
        "de": "Falls du das nicht warst, kannst du diese Nachricht ignorieren "
              "– an deinem Konto hat sich nichts geändert.",
        "en": "If this was not you, you can ignore this message – nothing has "
              "changed about your account."},

    # --- Prüfung nicht möglich ---------------------------------------------
    "fehlschlag.betreff": {
        "de": "WebSecureAudit – Prüfung für {domain} nicht möglich",
        "en": "WebSecureAudit – scan of {domain} not possible"},
    "fehlschlag.h1": {
        "de": "Prüfung für {domain} nicht möglich",
        "en": "Scan of {domain} not possible"},
    "fehlschlag.text": {
        "de": "Die Prüfung von {domain} konnte nicht abgeschlossen werden.",
        "en": "The scan of {domain} could not be completed."},
    "fehlschlag.analyse": {
        "de": "Die Analyse konnte nicht abgeschlossen werden.",
        "en": "The analysis could not be completed."},
    "fehlschlag.grund": {"de": "Grund:", "en": "Reason:"},
    "fehlschlag.ursache": {
        "de": "Häufigste Ursache: Die Seite war nicht erreichbar oder hat die "
              "Prüfung blockiert.",
        "en": "Most common cause: the site was unreachable or blocked the "
              "scan."},
    "fehlschlag.ursache_html": {
        "de": "Häufigste Ursache ist eine nicht erreichbare Seite oder eine "
              "Firewall, die automatisierte Zugriffe blockiert. Du kannst es "
              "später erneut versuchen.",
        "en": "The most common cause is an unreachable site or a firewall "
              "blocking automated access. You can try again later."},
}


def t(schluessel: str, sprache: str = sprachen.STANDARD, **werte) -> str:
    """Der Text zum Schlüssel. Fehlt die Übersetzung, kommt Deutsch."""
    eintrag = TEXTE[schluessel]
    text = eintrag.get(sprachen.normalisieren(sprache)) or eintrag[sprachen.STANDARD]
    return text.format(**werte) if werte else text
