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
    "menue.anfrage": {"de": "Audit Start", "en": "Start audit"},
    "menue.report": {"de": "Der Report", "en": "The report"},
    "menue.ablauf": {"de": "Ablauf", "en": "How it works"},
    "menue.wege": {"de": "Mit oder ohne Konto", "en": "With or without an account"},
    "menue.preise": {"de": "Preise", "en": "Pricing"},
    "menue.backend": {"de": "Backend-Audit", "en": "Backend audit"},
    "menue.beispiel": {"de": "Beispiel", "en": "Example"},
    "menue.hilfe": {"de": "Hilfe", "en": "Help"},
    "menue.kontakt": {"de": "Kontakt", "en": "Contact"},
    "menue.titel": {"de": "Hauptmenü", "en": "Main menu"},

    "kopf.anmelden": {"de": "Anmelden", "en": "Sign in"},
    "kopf.registrieren": {"de": "Konto anlegen", "en": "Create account"},
    "kopf.dunkel": {"de": "Dunkel", "en": "Dark"},
    "kopf.hell": {"de": "Hell", "en": "Light"},
    "kopf.zum_inhalt": {"de": "Direkt zum Inhalt", "en": "Skip to content"},

    # Sprachumschalter. Die Beschriftung steht in der Zielsprache – wer die
    # deutsche Seite nicht lesen kann, erkennt „Deutsch" trotzdem.
    "sprache.umschalten": {"de": "English", "en": "Deutsch"},
    "sprache.titel": {"de": "Switch to English", "en": "Auf Deutsch wechseln"},
    "sprache.hinweis": {
        "de": "This page is also available in English.",
        "en": "Diese Seite gibt es auch auf Deutsch."},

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
    "fehler.email_ungueltig": {
        "de": "Bitte gib eine gültige E-Mail-Adresse ein.",
        "en": "Please enter a valid email address."},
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
