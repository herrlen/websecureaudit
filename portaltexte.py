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
    # Der Umschalter „DE | EN". Die Gruppe heisst in beiden Sprachen, die
    # Namen der Sprachen stehen in sprachen.SPRACHNAMEN in ihrer eigenen.
    "geruest.sprache_wahl": {
        "de": "Sprache / Language", "en": "Language / Sprache"},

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
    "anmelden.link_frage": {
        "de": "Passwort vergessen oder noch keins festgelegt?",
        "en": "Forgot your password or never set one?"},
    "anmelden.link_senden": {
        "de": "Link zum Neusetzen senden", "en": "Send a reset link"},
    "anmelden.versuch": {
        "de": "{n}. Fehlversuch", "en": "Failed attempt {n}"},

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

    # --- Registrierung bestaetigen ----------------------------------------
    "bestaetigen.titel": {"de": "Adresse bestätigen", "en": "Confirm address"},
    "bestaetigen.h1": {
        "de": "E-Mail-Adresse bestätigen", "en": "Confirm your email address"},
    "bestaetigen.hinweis": {
        "de": "Gib zur Bestätigung das Passwort ein, das du bei der "
              "Registrierung gewählt hast. So wird nur ein Passwort wirksam, "
              "das du selbst kennst.",
        "en": "To confirm, enter the password you chose when registering. "
              "That way only a password you know yourself takes effect."},
    "bestaetigen.passwort": {"de": "Passwort", "en": "Password"},
    "bestaetigen.knopf": {
        "de": "Bestätigen und anmelden", "en": "Confirm and sign in"},
    "bestaetigen.vergessen": {
        "de": "Nicht selbst registriert oder Passwort vergessen?",
        "en": "Did not register yourself or forgot the password?"},
    "m.bestaetigung_pw_falsch": {
        "de": "Das Passwort passt nicht zu dieser Registrierung. Hast du dich "
              "nicht selbst registriert oder das Passwort vergessen, leg über "
              "„Passwort vergessen“ ein eigenes fest.",
        "en": "The password does not match this registration. If you did not "
              "register yourself or forgot the password, set your own via "
              "“Forgot password”."},

    # --- Erstes Passwort festlegen ---------------------------------------
    "festlegen.titel": {"de": "Passwort festlegen", "en": "Set a password"},
    "festlegen.h1": {
        "de": "Bitte leg ein Passwort fest", "en": "Please set a password"},
    "festlegen.hinweis": {
        "de": "Für dein Konto ist noch kein Passwort hinterlegt. Jedes Konto "
              "meldet sich mit E-Mail-Adresse und Passwort an – bevor es "
              "weitergeht, leg bitte eins fest. Alle anderen Anmeldungen "
              "werden dabei beendet.",
        "en": "Your account has no password yet. Every account signs in with "
              "email address and password – please set one before you "
              "continue. All other sessions end when you do."},
    "festlegen.knopf": {
        "de": "Passwort festlegen", "en": "Set password"},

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

    # --- Startseite des Portals (abgemeldet) ------------------------------
    "start.titel": {"de": "Übersicht", "en": "Overview"},
    "start.h1": {"de": "Portal", "en": "Portal"},
    "start.lead": {
        "de": "Hier kannst du deine Website wiederholt prüfen, Reports "
              "aufrufen und Scans miteinander vergleichen.",
        "en": "Here you can scan your website repeatedly, open reports and "
              "compare scans with each other."},
    "start.anmelden_h2": {
        "de": "Anmelden oder Konto anlegen",
        "en": "Sign in or create an account"},
    "start.anmelden_p": {
        "de": "Für ein Konto brauchst du Benutzername, E-Mail-Adresse, die zu "
              "prüfende Domain und ein Passwort. Die Adresse bestätigst du "
              "über einen Link, den wir dir schicken.",
        "en": "For an account you need a username, an email address, the "
              "domain to be scanned and a password. You confirm the address "
              "through a link we send you."},
    "start.status_h2": {
        "de": "Was hier gerade läuft", "en": "What is running here"},
    "start.anwendung": {"de": "Anwendung", "en": "Application"},
    "start.datenbank": {"de": "Datenbank", "en": "Database"},
    "start.anmeldung": {"de": "Anmeldung", "en": "Sign-in"},
    "start.explorer": {
        "de": "Explorer und Verlauf", "en": "Explorer and history"},
    "start.laeuft": {"de": "läuft", "en": "running"},
    "start.verbunden": {"de": "verbunden", "en": "connected"},
    "start.nicht_konfiguriert": {
        "de": "nicht konfiguriert", "en": "not configured"},
    "start.ohne_konto_h2": {"de": "Ohne Konto", "en": "Without an account"},
    "start.ohne_konto_p": {
        "de": "Einen einzelnen Scan startest du auch ohne Konto über das "
              "<a href=\"{formular}\">Formular auf der Website</a>. Mit einem "
              "Konto kommen wiederholte Läufe, der Verlauf und der Vergleich "
              "zweier Läufe dazu.",
        "en": "You can start a single scan without an account through the "
              "<a href=\"{formular}\">form on the website</a>. An account adds "
              "repeated runs, the history and the comparison of two runs."},

    # --- Übersicht (angemeldet) -------------------------------------------
    "uebersicht.titel": {"de": "Übersicht", "en": "Overview"},
    "uebersicht.angemeldet": {
        "de": "Angemeldet als {email}.", "en": "Signed in as {email}."},
    "uebersicht.domains_h2": {"de": "Deine Domains", "en": "Your domains"},
    "uebersicht.nachgewiesen": {"de": "nachgewiesen", "en": "verified"},
    "uebersicht.nachweis_offen": {
        "de": "Nachweis offen", "en": "verification pending"},
    "uebersicht.keine_domain": {
        "de": "Noch keine Domain hinterlegt. "
              "<a href=\"/domains\">Domain hinzufügen und nachweisen</a> – "
              "danach gehören alle Berichte dieser Domain zu deinem Konto.",
        "en": "No domain on file yet. "
              "<a href=\"/domains\">Add and verify a domain</a> – after that "
              "every report for that domain belongs to your account."},
    "uebersicht.berichte_h2": {"de": "Deine Berichte", "en": "Your reports"},
    "uebersicht.keine_berichte": {
        "de": "Noch keine Berichte diesem Konto zugeordnet. Läufe, die über "
              "das Formular auf der Website entstehen, ordnen wir zu, sobald "
              "die Domain hier nachgewiesen ist.",
        "en": "No reports assigned to this account yet. Runs created through "
              "the form on the website are assigned as soon as the domain is "
              "verified here."},

    # --- Tabellenköpfe, mehrfach gebraucht ---------------------------------
    "tabelle.domain": {"de": "Domain", "en": "Domain"},
    "tabelle.zeitpunkt": {"de": "Zeitpunkt", "en": "Time"},
    "tabelle.punkte": {"de": "Punkte", "en": "Score"},
    "tabelle.note": {"de": "Note", "en": "Grade"},
    "tabelle.urteil": {"de": "Urteil", "en": "Verdict"},
    "tabelle.blocker": {"de": "Blocker", "en": "Blockers"},
    "tabelle.hoch": {"de": "Hoch", "en": "High"},

    # --- Domains ------------------------------------------------------------
    "domains.titel": {"de": "Domains", "en": "Domains"},
    "domains.lead": {
        "de": "Für eine Domain, deren Besitz nachgewiesen ist, siehst du alle "
              "zurückliegenden Berichte und kannst jederzeit erneut prüfen "
              "lassen.",
        "en": "For a domain whose ownership is proven you see every past "
              "report and can have it scanned again at any time."},
    "domains.hinzufuegen_h2": {
        "de": "Domain hinzufügen", "en": "Add a domain"},
    "domains.name": {"de": "Domain", "en": "Domain"},
    "domains.name_hinweis": {
        "de": "Ohne <code>https://</code> und ohne Pfad. Ein vorangestelltes "
              "<code>www.</code> lassen wir weg.",
        "en": "Without <code>https://</code> and without a path. A leading "
              "<code>www.</code> is dropped."},
    "domains.verfahren": {"de": "Nachweis über", "en": "Verify via"},
    "domains.verfahren_dns": {
        "de": "DNS – TXT-Eintrag (empfohlen)",
        "en": "DNS – TXT record (recommended)"},
    "domains.verfahren_datei": {
        "de": "Datei auf dem Server", "en": "File on the server"},
    "domains.verfahren_hinweis": {
        "de": "DNS gilt für die ganze Domain und übersteht einen Serverumzug. "
              "Die Datei ist schneller eingerichtet, wenn du keinen Zugriff "
              "auf die DNS-Verwaltung hast.",
        "en": "DNS covers the whole domain and survives a server move. The "
              "file is quicker to set up if you have no access to DNS "
              "management."},
    "domains.knopf": {"de": "Hinzufügen", "en": "Add"},
    "domains.hinterlegt_h2": {
        "de": "Hinterlegte Domains", "en": "Domains on file"},
    "domains.nachweis": {"de": "Nachweis", "en": "Verification"},
    "domains.verfahren_spalte": {"de": "Verfahren", "en": "Method"},
    "domains.wiederholung": {"de": "Wiederholung", "en": "Repetition"},
    "domains.bestaetigt": {"de": "bestätigt", "en": "confirmed"},
    "domains.offen": {"de": "offen", "en": "pending"},
    "domains.datei": {"de": "Datei", "en": "File"},
    "domains.woechentlich": {"de": "wöchentlich", "en": "weekly"},
    "domains.monatlich": {"de": "monatlich", "en": "monthly"},
    "domains.anleitung": {
        "de": "Anleitung und Prüfung", "en": "Instructions and scan"},

    # --- Berichte -----------------------------------------------------------
    "berichte.titel": {"de": "Berichte", "en": "Reports"},
    "berichte.keine": {
        "de": "Noch keine Berichte. Sobald eine "
              "<a href=\"/domains\">nachgewiesene Domain</a> geprüft wurde, "
              "erscheinen die Läufe hier – auch die, die über das Formular "
              "auf der Website entstanden sind.",
        "en": "No reports yet. As soon as a "
              "<a href=\"/domains\">verified domain</a> has been scanned, the "
              "runs appear here – including those created through the form on "
              "the website."},
    "berichte.vergleich": {"de": "Vergleich", "en": "Compare"},
    "berichte.verlauf": {
        "de": "Notenverlauf, älteste Prüfung links.",
        "en": "Score history, oldest scan on the left."},
    "berichte.verlauf_alt": {
        "de": "Notenverlauf: {werte} von 100 Punkten",
        "en": "Score history: {werte} out of 100 points"},
    "berichte.von_hundert": {
        "de": "{wert} von 100", "en": "{wert} out of 100"},

    # --- Vergleich ----------------------------------------------------------
    "vergleich.titel": {"de": "Vergleich", "en": "Comparison"},
    "vergleich.punkte": {"de": "Punkte", "en": "points"},
    "vergleich.unveraendert_marke": {
        "de": "unverändert", "en": "unchanged"},
    "vergleich.behoben": {"de": "Behoben", "en": "Fixed"},
    "vergleich.nichts_behoben": {
        "de": "Nichts behoben zwischen diesen beiden Läufen.",
        "en": "Nothing fixed between these two runs."},
    "vergleich.neu": {"de": "Neu", "en": "New"},
    "vergleich.nichts_neu": {
        "de": "Nichts Neues dazugekommen.", "en": "Nothing new appeared."},
    "vergleich.geblieben": {"de": "Unverändert", "en": "Unchanged"},
    "vergleich.nichts_geblieben": {
        "de": "Kein Befund ist gleich geblieben.",
        "en": "No finding stayed the same."},

    # --- Vollbericht ---------------------------------------------------------
    "bericht.titel": {"de": "Bericht", "en": "Report"},
    "bericht.vorlesen": {
        "de": "Vollständiger Bericht für {domain} vom {datum}",
        "en": "Full report for {domain} from {datum}"},
    "bericht.kopf": {
        "de": "<b>{domain}</b> · geprüft am {datum} Uhr · {punkte} von 100 · "
              "Note {note}",
        "en": "<b>{domain}</b> · scanned on {datum} · {punkte} out of 100 · "
              "grade {note}"},
    "bericht.zur_uebersicht": {
        "de": "Zur Übersicht", "en": "To the overview"},
    "bericht.neuer_tab": {
        "de": "In neuem Tab öffnen", "en": "Open in a new tab"},
    "bericht.rahmen_titel": {
        "de": "Vollständiger Prüfbericht für {domain}",
        "en": "Full audit report for {domain}"},
    # Der Bericht selbst bleibt vorerst deutsch – seine Befundtexte sind es.
    # Der Hinweis erscheint nur auf der englischen Fassung; die Vorlage
    # fragt nach der Sprache, nicht nach einem leeren Text. Ein leerer Wert
    # waere hier bequem und genau das, was die Pruefung auf
    # Vollstaendigkeit nicht mehr von einer vergessenen Uebersetzung
    # unterscheiden koennte.
    "bericht.noch_deutsch": {
        "de": "Der Bericht unten ist auf Deutsch.",
        "en": "The report below is still in German: its finding texts are "
              "not translated yet."},

    # --- Zweiter Faktor bei der Anmeldung ----------------------------------
    "mfa.titel": {"de": "Bestätigung", "en": "Confirmation"},
    "mfa.h1": {"de": "Noch ein Schritt", "en": "One more step"},
    "mfa.lead": {
        "de": "Angemeldet als <b>{email}</b>. Bitte bestätige mit deinem "
              "zweiten Faktor.",
        "en": "Signed in as <b>{email}</b>. Please confirm with your second "
              "factor."},
    "mfa.passkey_h2": {"de": "Passkey", "en": "Passkey"},
    "mfa.passkey_klein": {
        "de": "Fingerabdruck, Gesicht oder Geräte-PIN. Funktioniert nur auf "
              "dieser Domain – auf einer nachgebauten Anmeldeseite nicht.",
        "en": "Fingerprint, face or device PIN. Works only on this domain – "
              "not on a copied sign-in page."},
    "mfa.passkey_knopf": {
        "de": "Mit Passkey bestätigen", "en": "Confirm with a passkey"},
    "mfa.totp_h2": {"de": "Code aus der App", "en": "Code from the app"},
    "mfa.totp_label": {
        "de": "Sechsstelliger Code", "en": "Six-digit code"},
    "mfa.bestaetigen": {"de": "Bestätigen", "en": "Confirm"},
    "mfa.kein_geraet": {
        "de": "Kein Gerät zur Hand?", "en": "No device to hand?"},
    "mfa.code_klein": {
        "de": "Verwende einen deiner Wiederherstellungscodes. Jeder gilt "
              "genau einmal.",
        "en": "Use one of your recovery codes. Each one works exactly once."},
    "mfa.code_label": {
        "de": "Wiederherstellungscode", "en": "Recovery code"},
    "mfa.code_knopf": {"de": "Code einlösen", "en": "Redeem code"},
    "mfa.abbrechen": {
        "de": "Abbrechen und abmelden", "en": "Cancel and sign out"},

    # --- Kontoseite ---------------------------------------------------------
    "konto.titel": {"de": "Konto", "en": "Account"},
    "konto.passwort_h2": {"de": "Passwort ändern", "en": "Change password"},
    "konto.passwort_ok": {
        "de": "Das Passwort ist geändert.", "en": "The password has been changed."},
    "konto.passwort_alt": {
        "de": "Bisheriges Passwort", "en": "Current password"},
    "konto.passwort_neu": {"de": "Neues Passwort", "en": "New password"},
    "konto.mindestens": {
        "de": "Mindestens 10 Zeichen.", "en": "At least 10 characters."},
    "konto.passwort_neu2": {
        "de": "Neues Passwort wiederholen", "en": "Repeat new password"},
    "konto.passwort_knopf": {
        "de": "Passwort ändern", "en": "Change password"},
    "konto.passwort_andere": {
        "de": "Nach dem Ändern werden alle anderen Anmeldungen beendet – "
              "diese hier bleibt bestehen.",
        "en": "After the change, all other sessions end – this one stays "
              "open."},
    "konto.zuruecksetzen_h3": {
        "de": "Passwort zurücksetzen", "en": "Reset password"},
    "konto.zuruecksetzen_klein": {
        "de": "Bisheriges Passwort nicht zur Hand? Wir schicken dir einen "
              "Link an die Adresse dieses Kontos. Mit ihm setzt du ein neues "
              "Passwort; danach werden alle Anmeldungen beendet, auch diese.",
        "en": "Current password not at hand? We send a link to this "
              "account's address. With it you set a new password; after "
              "that all sessions end, this one too."},
    "konto.zuruecksetzen_knopf": {
        "de": "Passwort zurücksetzen", "en": "Reset password"},
    "konto.zuruecksetzen_ok": {
        "de": "Der Link ist unterwegs. Bitte sieh in deinem Postfach nach – "
              "er gilt 60 Minuten.",
        "en": "The link is on its way. Please check your mailbox – it is "
              "valid for 60 minutes."},

    "konto.mfa_h2": {"de": "Zweiter Faktor", "en": "Second factor"},
    "konto.mfa_klein": {
        "de": "Hier liegen Prüfberichte – und ein Bericht zeigt, wo eine "
              "Website angreifbar ist. Ein Passwort allein sollte dafür nicht "
              "genügen, erst recht nicht eines, das anderswo geleakt sein "
              "könnte.",
        "en": "Audit reports live here – and a report shows where a website "
              "is open to attack. A password alone should not be enough for "
              "that, least of all one that may have leaked elsewhere."},
    "konto.codes_hinweis": {
        "de": "<b>Deine Wiederherstellungscodes.</b> Du siehst sie <b>jetzt "
              "und nie wieder</b> – wir speichern nur Prüfwerte. Bewahr sie "
              "dort auf, wo du auch ohne dein Telefon herankommst. Jeder gilt "
              "einmal.",
        "en": "<b>Your recovery codes.</b> You see them <b>now and never "
              "again</b> – we only store check values. Keep them somewhere "
              "you can reach without your phone. Each one works once."},
    "konto.faktor": {"de": "Faktor", "en": "Factor"},
    "konto.art": {"de": "Art", "en": "Type"},
    "konto.zuletzt_benutzt": {"de": "Zuletzt benutzt", "en": "Last used"},
    "konto.authenticator": {
        "de": "Authenticator-App", "en": "Authenticator app"},
    "konto.noch_nie": {"de": "noch nie", "en": "never"},
    "konto.entfernen": {"de": "Entfernen", "en": "Remove"},
    "konto.entfernen_frage": {
        "de": "Diesen Faktor wirklich entfernen?",
        "en": "Really remove this factor?"},
    "konto.offene_codes": {
        "de": "Noch {anzahl} unbenutzte Wiederherstellungscodes.",
        "en": "{anzahl} unused recovery codes left."},
    "konto.neue_codes": {
        "de": "Neue Codes erzeugen", "en": "Generate new codes"},
    "konto.kein_faktor": {
        "de": "Für dieses Konto ist noch kein zweiter Faktor hinterlegt. Die "
              "Anmeldung erfolgt allein mit dem Passwort.",
        "en": "No second factor is on file for this account yet. Signing in "
              "relies on the password alone."},
    "konto.passkey_h3": {
        "de": "Passkey hinzufügen", "en": "Add a passkey"},
    "konto.passkey_klein": {
        "de": "Fingerabdruck, Gesicht oder Geräte-PIN. Ein Passkey ist an "
              "diese Domain gebunden und funktioniert auf einer nachgebauten "
              "Anmeldeseite nicht – das ist der Unterschied zur App.",
        "en": "Fingerprint, face or device PIN. A passkey is bound to this "
              "domain and does not work on a copied sign-in page – that is "
              "the difference from the app."},
    "konto.geraetename": {"de": "Name des Geräts", "en": "Device name"},
    "konto.mein_geraet": {"de": "Mein Gerät", "en": "My device"},
    "konto.passkey_knopf": {"de": "Passkey anlegen", "en": "Create passkey"},
    "konto.totp_h3": {
        "de": "Authenticator-App einrichten",
        "en": "Set up an authenticator app"},
    "konto.totp_scannen": {
        "de": "Scann den Code mit deiner App und gib danach den angezeigten "
              "sechsstelligen Code ein. Erst dann ist der Faktor aktiv – so "
              "sperrt sich niemand aus, bei dem die Übertragung schiefging.",
        "en": "Scan the code with your app and then enter the six-digit code "
              "it shows. Only then is the factor active – so nobody locks "
              "themselves out after a transfer went wrong."},
    "konto.totp_handisch": {
        "de": "Geht das Scannen nicht, trag diesen Schlüssel von Hand ein:",
        "en": "If scanning does not work, enter this key by hand:"},
    "konto.totp_code": {"de": "Code aus der App", "en": "Code from the app"},
    "konto.totp_abschliessen": {
        "de": "Einrichtung abschließen", "en": "Finish setup"},
    "konto.totp_klein": {
        "de": "Ein sechsstelliger Code, der alle 30 Sekunden wechselt. "
              "Schützt gegen geleakte Passwörter – gegen eine gut nachgebaute "
              "Anmeldeseite aber nicht, denn dort wird der Code gleich "
              "mitabgefragt.",
        "en": "A six-digit code that changes every 30 seconds. Protects "
              "against leaked passwords – but not against a well-made copy of "
              "the sign-in page, because there the code is asked for too."},
    "konto.totp_einrichten": {
        "de": "App einrichten", "en": "Set up the app"},

    "konto.geraete_h2": {
        "de": "Angemeldete Geräte", "en": "Signed-in devices"},
    "konto.seit": {"de": "Angemeldet seit", "en": "Signed in since"},
    "konto.letzter_zugriff": {"de": "Letzter Zugriff", "en": "Last access"},
    "konto.gueltig_bis": {"de": "Gültig bis", "en": "Valid until"},
    "konto.ueberall_abmelden": {
        "de": "Überall abmelden", "en": "Sign out everywhere"},

    "konto.daten_h2": {"de": "Deine Daten", "en": "Your data"},
    "konto.daten_p": {
        "de": "Alles, was zu diesem Konto gespeichert ist – Benutzername, "
              "Adresse, Domains, Berichte und angemeldete Geräte – als "
              "JSON-Datei.",
        "en": "Everything stored for this account – username, address, "
              "domains, reports and signed-in devices – as a JSON file."},
    "konto.daten_knopf": {
        "de": "Daten herunterladen", "en": "Download data"},
    "konto.loeschen_h2": {"de": "Konto löschen", "en": "Delete account"},
    "konto.loeschen_p": {
        "de": "Löscht Benutzername, Adresse, Passwort, Domains und alle "
              "Anmeldungen unwiderruflich. Die Prüfberichte bleiben ohne "
              "Personenbezug erhalten: Sie hängen an einer Domain, nicht an "
              "dir.",
        "en": "Irreversibly deletes username, address, password, domains and "
              "all sessions. The audit reports remain, without any link to a "
              "person: they belong to a domain, not to you."},
    "konto.loeschen_zustimmung": {
        "de": "Ja, dieses Konto endgültig löschen.",
        "en": "Yes, delete this account permanently."},

    # --- Eine einzelne Domain -----------------------------------------------
    "domain.bestaetigt_am": {
        "de": "Nachweis bestätigt am {datum} Uhr.",
        "en": "Ownership verified on {datum}."},
    "domain.nachweis_fehlt": {
        "de": "Der Nachweis fehlt noch. Danach gehören alle Berichte dieser "
              "Domain zu deinem Konto.",
        "en": "Verification is still missing. After it, every report for this "
              "domain belongs to your account."},
    "domain.kauf_hinweis": {
        "de": "Für heute ist die kostenlose Prüfung dieser Domain "
              "aufgebraucht. Weitere Prüfungen kannst du auf "
              "<a href=\"{ziel}\">websecureaudit.de</a> freischalten – das "
              "Guthaben hängt an der Domain und gilt hier genauso.",
        "en": "Today's free scan for this domain is used up. You can unlock "
              "more scans at <a href=\"{ziel}\">websecureaudit.de</a> – the "
              "allowance belongs to the domain and counts here too."},
    "domain.eingereiht_h2": {
        "de": "Prüfung eingereiht", "en": "Scan queued"},
    "domain.eingereiht_p": {
        "de": "Der Auftrag steht in der Warteschlange und wird in den "
              "nächsten Minuten abgearbeitet. Den Bericht bekommst du per "
              "E-Mail, und er erscheint danach in deiner Übersicht.",
        "en": "The job is in the queue and will run within the next few "
              "minutes. You get the report by email, and it appears in your "
              "overview afterwards."},
    "domain.nachweis_ok_h2": {
        "de": "Nachweis bestätigt", "en": "Ownership verified"},
    "domain.gefunden_unter": {
        "de": "Gefunden unter <code>{wo}</code>.",
        "en": "Found at <code>{wo}</code>."},
    "domain.zugeordnet": {
        "de": "{anzahl} bereits vorhandene Berichte dieser Domain wurden "
              "deinem Konto zugeordnet.",
        "en": "{anzahl} existing reports for this domain were assigned to "
              "your account."},
    "domain.zugeordnet_eins": {
        "de": "Ein bereits vorhandener Bericht dieser Domain wurde deinem "
              "Konto zugeordnet.",
        "en": "One existing report for this domain was assigned to your "
              "account."},
    "domain.noch_nicht": {
        "de": "<strong>Noch nicht bestätigt.</strong> Geprüft wurde "
              "<code>{wo}</code>.",
        "en": "<strong>Not confirmed yet.</strong> Checked was "
              "<code>{wo}</code>."},
    "domain.gefunden_wurde": {"de": "Gefunden wurde:", "en": "What was found:"},
    "domain.erwartet": {
        "de": "Erwartet wird genau: <code>{wert}</code>",
        "en": "Expected exactly: <code>{wert}</code>"},
    "domain.nichts_gefunden": {
        "de": "Es war nichts zu finden. Bei DNS kann es bis zu einer Stunde "
              "dauern, bis ein neuer Eintrag überall bekannt ist.",
        "en": "Nothing was found. With DNS it can take up to an hour for a "
              "new record to be known everywhere."},
    "domain.nachweis_h2": {
        "de": "So weist du die Domain nach",
        "en": "How to verify the domain"},
    "domain.dns_p": {
        "de": "Leg in der DNS-Verwaltung deiner Domain diesen TXT-Eintrag an:",
        "en": "Create this TXT record in your domain's DNS management:"},
    "domain.typ": {"de": "Typ", "en": "Type"},
    "domain.name": {"de": "Name", "en": "Name"},
    "domain.wert": {"de": "Wert", "en": "Value"},
    "domain.dns_klein": {
        "de": "Manche Anbieter erwarten im Feld „Name\" nur "
              "<code>_websecureaudit</code> ohne die Domain dahinter. Beides "
              "führt zum selben Eintrag.",
        "en": "Some providers expect only <code>_websecureaudit</code> in the "
              "“Name” field, without the domain after it. Both lead to the "
              "same record."},
    "domain.datei_p": {
        "de": "Leg auf deinem Server diese Datei ab:",
        "en": "Place this file on your server:"},
    "domain.adresse": {"de": "Adresse", "en": "Address"},
    "domain.inhalt": {"de": "Inhalt", "en": "Content"},
    "domain.datei_klein": {
        "de": "Die Datei muss ohne Weiterleitung mit Status 200 erreichbar "
              "sein und genau diesen einen Wert enthalten.",
        "en": "The file must be reachable with status 200 and no redirect, "
              "and contain exactly this one value."},
    "domain.jetzt_pruefen": {"de": "Jetzt prüfen", "en": "Check now"},

    "domain.pruefen_h2": {"de": "Prüfen", "en": "Scan"},
    "domain.pruefen_p": {
        "de": "Eine Prüfung dauert unter einer Minute. Den Bericht bekommst "
              "du per E-Mail als PDF.",
        "en": "A scan takes under a minute. You get the report by email as a "
              "PDF."},
    "domain.wiederholen_h3": {
        "de": "Automatisch wiederholen", "en": "Repeat automatically"},
    "domain.wiederholen_klein": {
        "de": "Bei geplanten Prüfungen schicken wir nur dann eine E-Mail, "
              "wenn sich etwas geändert hat – sonst liest sie nach dem "
              "dritten Mal niemand mehr.",
        "en": "For scheduled scans we only send an email when something has "
              "changed – otherwise nobody reads it after the third time."},
    "domain.keine_wiederholung": {
        "de": "keine Wiederholung", "en": "no repetition"},
    "domain.uebernehmen": {"de": "Übernehmen", "en": "Apply"},
    "domain.naechste": {
        "de": "Nächste Prüfung nicht vor {datum}.",
        "en": "Next scan not before {datum}."},

    "domain.zugang_h2": {
        "de": "Backend-Zugang für die CMS-Prüfung",
        "en": "Backend access for the CMS check"},
    "domain.zugang_p": {
        "de": "Mit einem Zugang sieht die Prüfung, was von außen unsichtbar "
              "bleibt: die genauen Plugin-Versionen samt ausstehender "
              "Updates, inaktive Plugins, Benutzerrollen. Ohne Zugang läuft "
              "die Prüfung wie bisher von außen – nur eben ohne diesen Teil.",
        "en": "With access the scan sees what stays invisible from outside: "
              "exact plugin versions with their pending updates, inactive "
              "plugins, user roles. Without access the scan runs from outside "
              "as before – just without that part."},
    "domain.zugang_nicht_verfuegbar": {
        "de": "Die Zugangsverwaltung ist derzeit nicht verfügbar. Bitte wende "
              "dich an den Kontakt auf der Website.",
        "en": "Access management is unavailable right now. Please use the "
              "contact details on the website."},
    "domain.zugang_gespeichert": {
        "de": "Der Zugang ist hinterlegt. Ob er trägt, zeigt sich beim "
              "nächsten Lauf.",
        "en": "The access is on file. Whether it works shows on the next run."},
    "domain.zugang_art": {"de": "Art", "en": "Type"},
    "domain.zugang_benutzer": {"de": "Benutzer", "en": "User"},
    "domain.zugang_hinterlegt": {"de": "Hinterlegt", "en": "On file since"},
    "domain.zugang_letzter": {
        "de": "Letzter Versuch", "en": "Last attempt"},
    "domain.zugang_unbenutzt": {
        "de": "noch nicht verwendet", "en": "not used yet"},
    "domain.zugang_erfolg": {
        "de": "erfolgreich am {datum}", "en": "succeeded on {datum}"},
    "domain.zugang_fehlschlag": {
        "de": "fehlgeschlagen am {datum} – {meldung}",
        "en": "failed on {datum} – {meldung}"},
    "domain.zugang_loeschen": {
        "de": "Zugang löschen", "en": "Delete access"},
    "domain.zugang_geheim_klein": {
        "de": "Das Geheimnis selbst wird nie wieder angezeigt – auch uns "
              "gegenüber nicht. Zum Ändern trag unten ein neues ein.",
        "en": "The secret itself is never shown again – not even to us. To "
              "change it, enter a new one below."},
    "domain.zugang_ersetzen": {
        "de": "Zugang ersetzen", "en": "Replace access"},
    "domain.zugang_hinterlegen": {
        "de": "Zugang hinterlegen", "en": "Store access"},
    "domain.zugang_system": {"de": "System", "en": "System"},
    "domain.zugang_benutzerfeld": {
        "de": "Benutzername oder Shop-Domain",
        "en": "Username or shop domain"},
    "domain.zugang_geheimfeld": {
        "de": "Anwendungspasswort, Passwort oder Token",
        "en": "Application password, password or token"},
    "domain.zugang_zustimmung": {
        "de": "Ich bin berechtigt, diesen Zugang zu hinterlegen, und stimme "
              "zu, dass er verschlüsselt gespeichert und für wiederholte "
              "Prüfungen dieser Domain verwendet wird. Es gilt der "
              "<a href=\"{avv}\">Vertrag zur Auftragsverarbeitung</a> nach "
              "Art. 28 DSGVO.",
        "en": "I am entitled to store this access and agree that it is kept "
              "encrypted and used for repeated scans of this domain. The "
              "<a href=\"{avv}\">data processing agreement</a> under Art. 28 "
              "GDPR applies."},
    "domain.zugang_speichern": {
        "de": "Zugang speichern", "en": "Save access"},
    "domain.welchen_h3": {
        "de": "Welchen Zugang du anlegen solltest",
        "en": "Which access to create"},
    "domain.wordpress": {
        "de": "<strong>WordPress:</strong> Bitte ein "
              "<em>Anwendungspasswort</em>, nicht dein Admin-Passwort. Du "
              "findest es unter <code>Benutzer → Profil → "
              "Anwendungspasswörter</code>. Es lässt sich einzeln widerrufen, "
              "öffnet nur die REST-Schnittstelle und nicht das wp-admin, und "
              "es funktioniert neben deiner Zwei-Faktor-Anmeldung. Läuft "
              "etwas schief, widerrufst du genau diesen einen Schlüssel – "
              "dein eigenes Passwort bleibt davon unberührt.",
        "en": "<strong>WordPress:</strong> please use an <em>application "
              "password</em>, not your admin password. You find it under "
              "<code>Users → Profile → Application Passwords</code>. It can "
              "be revoked on its own, opens only the REST interface and not "
              "wp-admin, and it works alongside your two-factor sign-in. If "
              "something goes wrong you revoke exactly that one key – your "
              "own password stays untouched."},
    "domain.wordpress_klein": {
        "de": "Das Admin-Passwort bleibt als Weg für ältere Installationen, "
              "die noch keine Anwendungspasswörter kennen (vor WordPress "
              "5.6). Es ist der schlechtere Weg: Es ist voll nutzbar, lässt "
              "sich nicht einzeln zurücknehmen und bricht bei "
              "Zwei-Faktor-Anmeldung.",
        "en": "The admin password stays as a route for older installations "
              "that do not know application passwords yet (before WordPress "
              "5.6). It is the worse route: it is fully usable, cannot be "
              "revoked on its own and breaks with two-factor sign-in."},
    "domain.shopify": {
        "de": "<strong>Shopify:</strong> Leg im Adminbereich unter "
              "<code>Einstellungen → Apps → App entwickeln</code> eine eigene "
              "App mit <em>Lesezugriff</em> an. Gebraucht wird das "
              "Admin-API-Token, das mit <code>shpat_</code> beginnt.",
        "en": "<strong>Shopify:</strong> in the admin area under "
              "<code>Settings → Apps → Develop app</code> create your own app "
              "with <em>read access</em>. What is needed is the admin API "
              "token starting with <code>shpat_</code>."},
    "domain.zugang_schluss": {
        "de": "Gespeichert wird verschlüsselt; der Schlüssel dazu liegt "
              "getrennt von der Datenbank. Verwendet wird der Zugang "
              "ausschließlich für Prüfläufe dieser Domain. Du kannst ihn hier "
              "jederzeit löschen, und beim Löschen der Domain oder des Kontos "
              "verschwindet er mit.",
        "en": "It is stored encrypted; the key for it sits apart from the "
              "database. The access is used solely for scans of this domain. "
              "You can delete it here at any time, and it goes with the "
              "domain or the account when either is deleted."},

    "domain.entfernen_h2": {"de": "Domain entfernen", "en": "Remove domain"},
    "domain.entfernen_p": {
        "de": "Entfernt die Domain aus deinem Konto. Die Berichte bleiben "
              "gespeichert, verlieren aber die Zuordnung – ein neuer Nachweis "
              "stellt sie wieder her.",
        "en": "Removes the domain from your account. The reports stay stored "
              "but lose their assignment – a new verification restores it."},
    "domain.entfernen_zustimmung": {
        "de": "Ja, {name} entfernen.", "en": "Yes, remove {name}."},
    "domain.entfernen_knopf": {"de": "Entfernen", "en": "Remove"},

    # Die Bezeichnungen der Zugangsarten. zugaenge.ARTEN bleibt die deutsche
    # Quelle; fehlt hier ein Schluessel, nimmt die Vorlage sie.
    "zugang.art.wordpress_app": {
        "de": "WordPress – Anwendungspasswort",
        "en": "WordPress – application password"},
    "zugang.art.wordpress_passwort": {
        "de": "WordPress – Admin-Passwort",
        "en": "WordPress – admin password"},
    "zugang.art.shopify": {
        "de": "Shopify – Admin-API-Token",
        "en": "Shopify – admin API token"},

    # --- Berichtsansicht ----------------------------------------------------
    # Achtung: Befundtitel, Bereichsnamen und Urteile kommen aus dem
    # Pruefwerkzeug und sind deutsch. Uebersetzt ist hier das Geruest.
    "lauf.vorlesen": {
        "de": "Bericht für {domain} vom {datum}",
        "en": "Report for {domain} from {datum}"},
    "lauf.ganzer": {"de": "Ganzer Bericht", "en": "Full report"},
    "lauf.nav": {"de": "Bericht", "en": "Report"},
    "lauf.dieser": {"de": "Dieser Lauf", "en": "This run"},
    "lauf.ueberblick": {"de": "Überblick", "en": "Overview"},
    "lauf.weitere": {"de": "Weitere Läufe", "en": "Other runs"},
    "lauf.alle_bereiche": {"de": "Alle Bereiche", "en": "All areas"},
    "lauf.quer": {
        "de": "Alle Befunde dieser Schwere, quer über die Bereiche.",
        "en": "Every finding of this severity, across all areas."},
    "lauf.massnahme": {"de": "Maßnahme:", "en": "Action:"},
    "lauf.manuell": {
        "de": "Manuell zu prüfen:", "en": "To check manually:"},
    "lauf.aufwand": {"de": "Aufwand {wert}", "en": "Effort {wert}"},
    "lauf.quelle": {"de": "Quelle:", "en": "Source:"},
    "lauf.freigabe": {
        "de": "Freigabeentscheidung", "en": "Release decision"},
    "lauf.nach_bereich": {
        "de": "Befunde nach Bereich", "en": "Findings by area"},
    "lauf.bereich": {"de": "Bereich", "en": "Area"},
    "lauf.befunde": {"de": "Befunde", "en": "Findings"},
    "lauf.psi_h3": {
        "de": "Ladezeit · Google PageSpeed Insights",
        "en": "Load time · Google PageSpeed Insights"},
    "lauf.psi_labor": {
        "de": "Lighthouse-Performance (mobil): <b>{punkte} von 100</b> – "
              "{note}. Laborwert unter genormten Bedingungen.",
        "en": "Lighthouse performance (mobile): <b>{punkte} out of 100</b> – "
              "{note}. Lab value under standardised conditions."},
    "lauf.psi_feld": {
        "de": "Core Web Vitals aus echtem Nutzerverkehr der letzten 28 Tage: "
              "<b>{urteil}</b>. Jede Torte zeigt, wie sich die Besucher auf "
              "die Bewertungsklassen verteilen – grün gut, gelb "
              "verbesserungswürdig, rot schlecht.",
        "en": "Core Web Vitals from real traffic over the past 28 days: "
              "<b>{urteil}</b>. Each pie shows how visitors spread across the "
              "rating classes – green good, amber needs improvement, red "
              "poor."},
    "lauf.metrik": {"de": "Metrik", "en": "Metric"},
    "lauf.wert": {"de": "Wert", "en": "Value"},
    "lauf.gut": {"de": "gut", "en": "good"},
    "lauf.mittel": {"de": "mittel", "en": "medium"},
    "lauf.schlecht": {"de": "schlecht", "en": "poor"},
    "lauf.zu_wenig": {
        "de": "Für Core Web Vitals aus echtem Nutzerverkehr hat die Domain zu "
              "wenig Aufrufe – Google veröffentlicht sie erst ab einer "
              "Mindestzahl. Das ist keine schlechte Note, sondern eine "
              "Auskunft über die Datenlage; es bleibt der Laborwert oben.",
        "en": "The domain has too few visits for Core Web Vitals from real "
              "traffic – Google only publishes them above a minimum. That is "
              "not a bad mark but a statement about the data available; the "
              "lab value above still stands."},
    "lauf.alle_laborwerte": {
        "de": "Alle Laborwerte, die Einzelmaßnahmen mit beziffertem "
              "Zeitgewinn und die ausführliche Erklärung stehen im "
              "<a href=\"{ziel}\">ganzen Bericht</a>.",
        "en": "All lab values, the individual actions with their quantified "
              "time savings and the full explanation are in the "
              "<a href=\"{ziel}\">full report</a>."},
    "lauf.baum_hinweis": {
        "de": "Links im Baum einen Bereich wählen – die Befunde erscheinen "
              "hier und lassen sich einzeln aufklappen.",
        "en": "Pick an area in the tree on the left – the findings appear "
              "here and can be expanded one by one."},

    # --- Meldungen aus den Modulen ------------------------------------------
    # Der deutsche Text steht weiterhin an der Ausnahme; hier liegt die
    # Uebersetzung dazu. Schluessel siehe meldungen.py.
    "m.email_ungueltig": {
        "de": "Bitte gib eine gültige E-Mail-Adresse ein.",
        "en": "Please enter a valid email address."},
    "m.name_kurz": {
        "de": "Bitte gib einen Benutzernamen mit mindestens zwei Zeichen ein.",
        "en": "Please enter a username of at least two characters."},
    "m.name_lang": {
        "de": "Der Benutzername darf höchstens 64 Zeichen lang sein.",
        "en": "The username may be at most 64 characters long."},
    "m.name_zeichen": {
        "de": "Der Benutzername enthält unerlaubte Zeichen.",
        "en": "The username contains characters that are not allowed."},
    "m.pw_kurz": {
        "de": "Das Passwort muss mindestens {anzahl} Zeichen lang sein. Ein "
              "Satz, den nur du kennst, ist sicherer und leichter zu merken "
              "als ein kurzes Kunstwort.",
        "en": "The password must be at least {anzahl} characters long. A "
              "sentence only you know is safer and easier to remember than a "
              "short invented word."},
    "m.pw_lang": {
        "de": "Das Passwort darf höchstens {anzahl} Zeichen lang sein.",
        "en": "The password may be at most {anzahl} characters long."},
    "m.pw_bekannt": {
        "de": "Dieses Passwort steht in jeder Liste geknackter Passwörter. "
              "Bitte wähl ein anderes.",
        "en": "This password appears in every list of cracked passwords. "
              "Please choose a different one."},
    "m.pw_einfach": {
        "de": "Das Passwort besteht aus zu wenigen verschiedenen Zeichen.",
        "en": "The password uses too few different characters."},
    "m.pw_name": {
        "de": "Das Passwort darf nicht deinen Namen oder deine "
              "E-Mail-Adresse enthalten.",
        "en": "The password must not contain your name or your email "
              "address."},
    "m.kein_versand": {
        "de": "Der Versand ist derzeit nicht möglich. Bitte versuch es "
              "später erneut.",
        "en": "Sending is not possible right now. Please try again later."},
    "m.link_ungueltig": {
        "de": "Dieser Link ist ungültig.", "en": "This link is not valid."},
    "m.zu_viele_mails": {
        "de": "Es wurden bereits {anzahl} Mails an diese Adresse geschickt. "
              "Bitte sieh im Postfach nach oder warte eine Stunde.",
        "en": "{anzahl} emails have already gone to this address. Please "
              "check the mailbox or wait an hour."},
    "m.anmeldung_falsch": {
        "de": "E-Mail-Adresse oder Passwort stimmt nicht. Falls dein Konto "
              "noch kein Passwort hat, haben wir dir gerade einen Link "
              "geschickt, mit dem du eins festlegst.",
        "en": "Email address or password is incorrect. If your account does "
              "not have a password yet, we have just sent you a link to set "
              "one."},
    "m.gesperrt": {
        "de": "Dieses Konto ist gesperrt. Bitte wende dich an den Kontakt "
              "auf der Website.",
        "en": "This account is locked. Please use the contact details on the "
              "website."},
    "m.zu_viele_versuche": {
        "de": "Zu viele Fehlversuche. Bitte warte {rest} Minuten – oder setz "
              "dein Passwort neu.",
        "en": "Too many failed attempts. Please wait {rest} minutes – or set "
              "a new password."},
    "m.link_benutzt": {
        "de": "Dieser Link wurde bereits benutzt oder ist ungültig. Bitte "
              "forder einen neuen an.",
        "en": "This link has already been used or is not valid. Please "
              "request a new one."},
    "m.link_abgelaufen": {
        "de": "Dieser Link ist abgelaufen. Bitte forder einen neuen an.",
        "en": "This link has expired. Please request a new one."},
    "m.konto_weg": {
        "de": "Dieses Konto steht nicht zur Verfügung.",
        "en": "This account is not available."},
    "m.konto_fehlt": {
        "de": "Konto nicht gefunden.", "en": "Account not found."},
    "m.pw_schon_gesetzt": {
        "de": "Für dieses Konto ist bereits ein Passwort festgelegt.",
        "en": "A password is already set for this account."},
    "m.pw_falsch": {
        "de": "Das bisherige Passwort stimmt nicht.",
        "en": "The current password is not correct."},

    "m.keine_verschluesselung": {
        "de": "Die Verschlüsselung ist nicht eingerichtet – ohne sie "
              "speichern wir kein TOTP-Geheimnis.",
        "en": "Encryption is not set up – without it we store no TOTP "
              "secret."},
    "m.vorgang_abgelaufen": {
        "de": "Der Vorgang ist abgelaufen. Bitte erneut beginnen.",
        "en": "The process has expired. Please start again."},
    "m.kein_passkey": {
        "de": "Für dieses Konto ist kein Passkey hinterlegt.",
        "en": "No passkey is on file for this account."},
    "m.faktor_fremd": {
        "de": "Dieser Faktor gehört nicht zu deinem Konto.",
        "en": "This factor does not belong to your account."},
    "m.keine_einrichtung": {
        "de": "Es liegt keine Einrichtung vor. Bitte erneut beginnen.",
        "en": "There is no setup in progress. Please start again."},
    "m.code_falsch": {
        "de": "Der Code stimmt nicht. Bitte den aktuellen sechsstelligen "
              "Code aus der App eingeben.",
        "en": "The code is not correct. Please enter the current six-digit "
              "code from the app."},
    "m.sitzung_abgelaufen": {
        "de": "Die Sitzung ist abgelaufen. Bitte neu anmelden.",
        "en": "The session has expired. Please sign in again."},
    "m.pw_bestaetigen_falsch": {
        "de": "Das Passwort stimmt nicht.",
        "en": "The password is not correct."},
    "konto.pw_bestaetigen": {
        "de": "Zur Bestätigung dein Passwort",
        "en": "Your password, to confirm"},
    "m.mfa_gesperrt": {
        "de": "Zu viele Fehlversuche beim zweiten Faktor. Bitte warte {rest} "
              "Minuten.",
        "en": "Too many failed attempts at the second factor. Please wait "
              "{rest} minutes."},
    "m.mfa_neu_anmelden": {
        "de": "Zu viele Fehlversuche beim zweiten Faktor. Bitte melde dich "
              "neu an.",
        "en": "Too many failed attempts at the second factor. Please sign in "
              "again."},
    "m.faktor_fehl": {
        "de": "Der zweite Faktor ließ sich nicht bestätigen.",
        "en": "The second factor could not be confirmed."},
    "m.passkey_fehl": {
        "de": "Der Passkey ließ sich nicht bestätigen. Bitte erneut "
              "versuchen.",
        "en": "The passkey could not be confirmed. Please try again."},

    "m.domain_fehlt": {
        "de": "Bitte gib eine Domain ein.", "en": "Please enter a domain."},
    "m.domain_form": {
        "de": "Das sieht nicht nach einer Domain aus. Erwartet wird etwas "
              "wie beispiel.de – ohne https:// und ohne Pfad.",
        "en": "That does not look like a domain. Expected something like "
              "example.com – without https:// and without a path."},
    "m.verfahren_unbekannt": {
        "de": "Unbekanntes Nachweisverfahren.",
        "en": "Unknown verification method."},
    "m.domain_privat": {
        "de": "Diese Domain ist nicht öffentlich erreichbar oder zeigt in "
              "ein privates Netz.",
        "en": "This domain is not publicly reachable or points into a "
              "private network."},
    "m.domain_doppelt": {
        "de": "Diese Domain ist in deinem Konto schon hinterlegt.",
        "en": "This domain is already on file in your account."},
    "m.domain_zu_viele": {
        "de": "Mehr als {anzahl} Domains sind derzeit nicht möglich. Bitte "
              "meld dich bei uns.",
        "en": "More than {anzahl} domains are not possible at the moment. "
              "Please get in touch with us."},
    "m.domain_fremd": {
        "de": "Diese Domain gehört nicht zu deinem Konto.",
        "en": "This domain does not belong to your account."},
    "m.erst_nachweis": {
        "de": "Erst der Nachweis, dann die Wiederholung.",
        "en": "Verification first, repetition afterwards."},

    "m.zugang_ohne_nachweis": {
        "de": "Für diese Domain ist der Nachweis noch nicht bestätigt. Ein "
              "Backend-Zugang lässt sich erst danach hinterlegen.",
        "en": "Ownership of this domain is not confirmed yet. Backend access "
              "can only be stored after that."},
    "m.art_unbekannt": {
        "de": "Unbekannte Zugangsart.", "en": "Unknown type of access."},
    "m.feld_fehlt": {
        "de": "Bitte {feld} angeben.", "en": "Please provide {feld}."},
    "m.angabe_lang": {
        "de": "Die Angabe ist zu lang.", "en": "That entry is too long."},
    "m.geheim_lang": {
        "de": "Das Geheimnis ist zu lang.", "en": "The secret is too long."},
    "m.zugang_aus": {
        "de": "Die Zugangsverwaltung ist derzeit nicht verfügbar. Bitte "
              "wende dich an den Kontakt auf der Website.",
        "en": "Access management is unavailable right now. Please use the "
              "contact details on the website."},
    "m.wp_app_form": {
        "de": "Ein Anwendungspasswort besteht aus 24 Zeichen, die WordPress "
              "in sechs Vierergruppen anzeigt. Bitte die Zeichenfolge so "
              "übernehmen, wie WordPress sie nach dem Anlegen zeigt.",
        "en": "An application password is 24 characters, which WordPress "
              "shows in six groups of four. Please copy the string exactly "
              "as WordPress shows it after creating it."},
    "m.shop_domain": {
        "de": "Erwartet wird die Shop-Domain in der Form "
              "beispiel.myshopify.com – nicht die Wunschdomain des Shops.",
        "en": "The shop domain is expected in the form "
              "example.myshopify.com – not the shop's custom domain."},
    "m.shop_token": {
        "de": "Ein Admin-API-Token beginnt mit shpat_. Der API-Schlüssel und "
              "das Geheimnis der App sind etwas anderes – gebraucht wird das "
              "Token, das beim Installieren der eigenen App angezeigt wird.",
        "en": "An admin API token starts with shpat_. The app's API key and "
              "secret are something else – what is needed is the token shown "
              "when the custom app is installed."},

    # Meldungen, die die Route selbst erzeugt
    "m.pw_ungleich": {
        "de": "Die beiden Passwörter stimmen nicht überein.",
        "en": "The two passwords do not match."},
    "m.passkey_hinterlegt": {
        "de": "Der Passkey ist hinterlegt.",
        "en": "The passkey is on file."},
    "m.app_eingerichtet": {
        "de": "Die Authenticator-App ist eingerichtet.",
        "en": "The authenticator app is set up."},
    "m.faktor_entfernt": {
        "de": "Der Faktor wurde entfernt.",
        "en": "The factor has been removed."},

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


def t_html(schluessel: str, sprache: str = sprachen.STANDARD, **werte):
    """Für die Vorlagen: Text als Markup, eingesetzte Werte maskiert.

    Etliche Texte tragen Auszeichnung und werden mit `|safe` ausgegeben.
    Mit `str.format` landeten dabei auch die eingesetzten Werte roh im HTML
    – eine E-Mail-Adresse wie `"<img src=x onerror=…>"@x.de` auf der Seite
    nach der Registrierung (Sicherheitsprüfung 17.10.2026). `Markup.format`
    maskiert jeden Wert; der Text selbst bleibt, wie er ist.
    """
    from markupsafe import Markup

    eintrag = TEXTE[schluessel]
    text = eintrag.get(sprachen.normalisieren(sprache)) or eintrag[sprachen.STANDARD]
    return Markup(text).format(**werte) if werte else text
