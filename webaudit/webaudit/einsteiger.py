"""Einsteiger-Modus: je Befund „Was heißt das?“, „Warum ist das wichtig?“,
„So gehst du vor“ – plattformspezifisch –, ein kopierbarer Prompt für
ChatGPT oder Claude und ein Glossar am Ende.

Für die häufigen Befunde stehen hier eigene Texte. Alle anderen bekommen
eine Fassung aus ihren vorhandenen Feldern: Zusammenfassung, Schweregrad und
Maßnahme. So hat jeder Befund im Einsteiger-Bericht alle drei Abschnitte.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .models import Finding, Severity
from .sprachhilfen import plattform_name


@dataclass(frozen=True)
class Erklaerung:
    was: str
    warum: str
    schritte: dict[str, tuple[str, ...]]   # plattform | "allgemein" → Schritte


def _e(was, warum, wordpress=(), allgemein=()) -> Erklaerung:
    schritte = {}
    if wordpress:
        schritte["wordpress"] = tuple(wordpress)
    if allgemein:
        schritte["allgemein"] = tuple(allgemein)
    return Erklaerung(was, warum, schritte)


HEADER_SCHRITTE_WP = (
    "Ein Backup der Website anlegen (z. B. mit UpdraftPlus).",
    "Das Plugin „Headers Security Advanced & HSTS WP“ installieren – oder, wenn "
    "dein Hoster das anbietet, die Header in dessen Oberfläche bzw. in der "
    ".htaccess setzen.",
    "In den Plugin-Einstellungen die empfohlenen Header aktivieren.",
    "Auf securityheaders.com deine Adresse prüfen: Die Header müssen dort "
    "grün erscheinen.",
)

TEXTE: dict[str, Erklaerung] = {
    "sec.hsts": _e(
        "Der Browser wird nicht angewiesen, deine Seite immer verschlüsselt "
        "aufzurufen.",
        "Im WLAN eines Cafés kann jemand den allerersten Aufruf abfangen und auf "
        "eine unverschlüsselte Fassung umlenken.",
        wordpress=HEADER_SCHRITTE_WP),
    "sec.csp": _e(
        "Es fehlt eine Liste, von welchen Quellen deine Seite Skripte laden darf.",
        "Gelangt fremder Code auf die Seite – etwa über ein gehacktes Plugin –, "
        "hält ihn ohne diese Liste nichts auf.",
        wordpress=("Mit einem Plugin wie „Headers Security Advanced & HSTS WP“ "
                   "eine Content-Security-Policy zunächst im Modus „Report-Only“ "
                   "anlegen – dann blockiert sie noch nichts, meldet aber.",
                   "Eine Woche lang die Meldungen ansehen und erlaubte Quellen "
                   "ergänzen (z. B. Google Tag Manager, Zahlungsanbieter).",
                   "Erst danach von Report-Only auf „scharf“ umstellen und die "
                   "Seite einmal komplett durchklicken.")),
    "expo.wp_users": _e(
        "Deine Seite verrät öffentlich die Benutzernamen der Redakteure und "
        "Admins.",
        "Wer den Benutzernamen kennt, muss nur noch das Passwort erraten – "
        "Bots probieren das automatisch.",
        wordpress=("Ein Sicherheits-Plugin wie „Wordfence“ oder „Solid Security“ "
                   "installieren.",
                   "Die Option „REST-API-Benutzer verbergen“ bzw. „Disable User "
                   "Enumeration“ aktivieren.",
                   "Prüfen: deine-domain.de/wp-json/wp/v2/users darf keine Namen "
                   "mehr zeigen.")),
    "expo.wp_install": _e(
        "Die Installationsdatei von WordPress ist noch aufrufbar.",
        "Meist zeigt sie nur „bereits installiert“ – sperren schadet aber nicht "
        "und verrät weniger über deine Seite.",
        wordpress=("Im Sicherheits-Plugin oder in der .htaccess den Zugriff auf "
                   "/wp-admin/install.php sperren.",)),
    "cur.wp.outdated": _e(
        "Deine WordPress-Version hat ein Sicherheitsupdate nicht bekommen.",
        "Für bekannte Lücken gibt es fertige Angriffswerkzeuge. Updates innerhalb "
        "deiner Version sind klein und risikoarm.",
        wordpress=("Backup anlegen.",
                   "Im Dashboard unter „Aktualisierungen“ WordPress aktualisieren.",
                   "Startseite, Kontaktformular und – falls vorhanden – Shop kurz "
                   "testen.",
                   "Unter „Aktualisierungen“ automatische Updates für "
                   "Wartungs- und Sicherheitsversionen einschalten.")),
    "cur.wp.branch_update": _e(
        "Es gibt eine neue Hauptversion von WordPress.",
        "Deine Version bekommt noch Sicherheitsupdates – der Wechsel ist planbar, "
        "aber kein Notfall.",
        wordpress=("Auf einer Kopie der Seite (Staging, oft beim Hoster per Klick) "
                   "das Update testen.",
                   "Wenn Theme und Plugins dort funktionieren, live aktualisieren.")),
    "cur.woo.outdated": _e(
        "Dein WooCommerce-Shop läuft mit einer älteren Version.",
        "WooCommerce verarbeitet Bestell- und Kundendaten – Lücken dort sind "
        "besonders begehrt.",
        wordpress=("Backup anlegen.", "Unter „Plugins“ WooCommerce aktualisieren.",
                   "Eine Testbestellung durchspielen (Warenkorb, Kasse, "
                   "Bestätigungsmail).")),
    "cur.wp.plugins.outdated": _e(
        "Einige Plugins sind nicht auf dem neuesten Stand.",
        "Veraltete Plugins sind der häufigste Weg, über den WordPress-Seiten "
        "gehackt werden.",
        wordpress=("Backup anlegen.",
                   "Unter „Plugins“ die aufgeführten Plugins aktualisieren.",
                   "Die Seite kurz durchklicken.",
                   "Für unkritische Plugins „Automatische Aktualisierungen "
                   "aktivieren“ anklicken.")),
    "cur.wp.plugins.premium": _e(
        "Mindestens ein Plugin kommt nicht aus dem offiziellen Verzeichnis – es "
        "aktualisiert sich nicht von allein.",
        "Bei gekauften Plugins läuft das Update über die Lizenz beim Hersteller. "
        "Läuft die Lizenz aus, bleiben Lücken offen.",
        wordpress=("Im Kundenkonto beim Hersteller prüfen, ob die Lizenz aktiv ist.",
                   "Den Lizenzschlüssel im Plugin hinterlegen, damit Updates "
                   "erscheinen.")),
    "cur.jquery_migrate": _e(
        "Deine Seite lädt eine Übergangshilfe für sehr alten JavaScript-Code.",
        "Sie kostet Ladezeit und zeigt, dass irgendwo veralteter Code steckt.",
        wordpress=("Das Plugin „Enable jQuery Migrate Helper“ zeigt, welches "
                   "Theme oder Plugin die Hilfe braucht.",
                   "Betroffene Plugins aktualisieren oder ersetzen, dann Migrate "
                   "abschalten (z. B. mit „Remove jQuery Migrate“).")),
    "cur.wp.default_content": _e(
        "Die Beispielinhalte von WordPress sind noch online.",
        "Das wirkt unfertig und landet in Google.",
        wordpress=("Unter „Seiten“ die „Beispiel-Seite“ und unter „Beiträge“ "
                   "„Hallo Welt!“ in den Papierkorb legen.",
                   "Den Papierkorb leeren.")),
    "consent.missing_cmp": _e(
        "Deine Seite lädt Dienste wie den Google Tag Manager, bevor der Besucher "
        "zugestimmt hat.",
        "Das verstößt gegen § 25 TDDDG und ist ein häufiger Abmahngrund.",
        wordpress=("Ein Consent-Tool installieren, z. B. „Real Cookie Banner“, "
                   "„Borlabs Cookie“ oder „Complianz“.",
                   "Im Tool alle Dienste anlegen und den Google Tag Manager "
                   "erst nach Zustimmung laden lassen.",
                   "„Google Consent Mode v2“ im Tool aktivieren.",
                   "Im privaten Browserfenster prüfen: Vor dem Klick auf "
                   "„Akzeptieren“ darf nichts von Google laden.")),
    "privacy.google_fonts": _e(
        "Deine Schriften werden von Google-Servern geladen.",
        "Dabei geht die IP-Adresse jedes Besuchers an Google. Gerichte haben "
        "dafür schon Schadensersatz zugesprochen.",
        wordpress=("Das Plugin „OMGF“ installieren – oder in deinem Theme die "
                   "Option „Google Fonts lokal laden“ einschalten.",
                   "Seite neu laden und im Quelltext nach „fonts.googleapis.com“ "
                   "suchen – es darf nichts mehr gefunden werden.",
                   "Google Fonts aus der Datenschutzerklärung streichen.")),
    "privacy.transfer.undocumented": _e(
        "Daten gehen an Anbieter in den USA, und das ist nirgends begründet.",
        "Die DSGVO verlangt eine Rechtsgrundlage für jede Übermittlung ins "
        "Ausland.",
        allgemein=("Auf dataprivacyframework.gov prüfen, ob der Anbieter "
                   "zertifiziert ist.",
                   "In der Datenschutzerklärung beim Dienst ergänzen: Übermittlung "
                   "auf Grundlage des EU-US Data Privacy Framework.")),
    "legal.imprint.incomplete": _e(
        "Im Impressum fehlt mindestens eine Pflichtangabe.",
        "Ein unvollständiges Impressum ist ein klassischer Abmahngrund.",
        allgemein=("Die fehlenden Angaben aus der Liste ergänzen.",
                   "Ein Impressum-Generator (z. B. von e-recht24) hilft bei der "
                   "Formulierung.")),
    "legal.imprint.missing": _e(
        "Es wurde kein Impressum gefunden.",
        "Geschäftsmäßige Websites brauchen es; ohne droht eine Abmahnung.",
        allgemein=("Eine Seite „Impressum“ anlegen.",
                   "Sie in der Fußzeile jeder Seite verlinken.")),
    "mail.dmarc": _e(
        "Für deine Domain ist nicht festgelegt, was mit gefälschten Mails "
        "passieren soll.",
        "Betrüger können dann Mails in deinem Namen verschicken, die bei "
        "Kunden ankommen.",
        allgemein=("Beim Domain-Anbieter im DNS den Eintrag _dmarc bearbeiten.",
                   "Erst „v=DMARC1; p=none; rua=mailto:dmarc@deine-domain.de“ "
                   "setzen und zwei bis vier Wochen die Berichte ansehen.",
                   "Dann auf p=quarantine und später p=reject umstellen.")),
    "mail.dmarc.missing": _e(
        "Für deine Domain fehlt ein DMARC-Eintrag.",
        "Ohne ihn kann jeder Mails im Namen deiner Domain verschicken.",
        allgemein=("Beim Domain-Anbieter im DNS einen TXT-Eintrag „_dmarc“ "
                   "anlegen: v=DMARC1; p=none; rua=mailto:dmarc@deine-domain.de",
                   "Nach einigen Wochen auf p=quarantine, später p=reject gehen.")),
    "perf.lcp": _e(
        "Das größte Element oben auf deiner Seite – meist das Titelbild – lädt "
        "auf dem Handy zu langsam.",
        "Besucher springen ab, wenn die Seite nach drei Sekunden noch leer ist, "
        "und Google bewertet das schlechter.",
        wordpress=("Das Titelbild in kleinerer Größe hochladen (für Handys reichen "
                   "rund 1200 Pixel Breite).",
                   "Ein Bild-Plugin wie „Converter for Media“ oder „ShortPixel“ "
                   "liefert WebP/AVIF aus.",
                   "Im Cache-Plugin (z. B. LiteSpeed Cache, WP Rocket) Lazy-Load "
                   "für das erste Bild abschalten bzw. es „vorladen“.",
                   "Auf pagespeed.web.dev erneut messen.")),
    "seo.description.missing": _e(
        "Einige Seiten haben keinen Beschreibungstext für Google.",
        "Google denkt sich dann selbst einen Auszug aus – oft einen "
        "unpassenden, und es wird seltener geklickt.",
        wordpress=("Ein SEO-Plugin wie „Yoast SEO“ oder „Rank Math“ nutzen.",
                   "Unter jeder genannten Seite im Feld „Meta-Beschreibung“ "
                   "120–155 Zeichen schreiben: worum es geht und warum klicken.")),
    "seo.h1.missing": _e(
        "Einigen Seiten fehlt die Hauptüberschrift.",
        "Google und Screenreader erkennen daran, worum es auf der Seite geht.",
        wordpress=("Die Seite im Editor öffnen.",
                   "Ganz oben einen Überschriften-Block einfügen und auf „H1“ "
                   "stellen – pro Seite genau einmal.")),
    "seo.title.length": _e(
        "Die Seitentitel sind zu kurz oder zu lang.",
        "Der Titel ist die blaue Überschrift im Google-Ergebnis – zu kurz "
        "verschenkt er Platz, zu lang wird er abgeschnitten.",
        wordpress=("Im SEO-Plugin unter „Darstellung in der Suche“ die "
                   "Titelvorlage anpassen, z. B. „%title% – Was du anbietest | "
                   "Marke“.",)),
    "seo.soft404": _e(
        "Nicht existierende Adressen zeigen keine Fehlerseite, sondern deine "
        "Startseite.",
        "Google hält dann Tippfehler-Adressen für echte Seiten und wertet die "
        "Website ab.",
        wordpress=("Unter „Plugins“ nach „404 to Homepage“, „All 404 Redirect“ "
                   "oder einer Regel im Plugin „Redirection“ suchen und "
                   "deaktivieren.",
                   "Testen: deine-domain.de/gibt-es-nicht muss eine Fehlerseite "
                   "zeigen.")),
    "seo.opengraph": _e(
        "Beim Teilen deiner Seite fehlt ein Vorschaubild.",
        "Links mit Bild werden in WhatsApp, LinkedIn & Co. deutlich häufiger "
        "angeklickt.",
        wordpress=("Im SEO-Plugin unter „Social“ bzw. „Soziale Netzwerke“ ein "
                   "Standardbild (1200 × 630 Pixel) hinterlegen.",)),
    "seo.thin_content": _e(
        "Einige Seiten haben sehr wenig Text.",
        "Google kann kaum erkennen, wofür die Seite stehen soll.",
        allgemein=("Je Seite einige Absätze ergänzen: wofür, für wen, wie, "
                   "was kostet es.",)),
    "seo.description.duplicate": _e(
        "Mehrere Seiten haben dieselbe Beschreibung für Google.",
        "Im Suchergebnis sehen sie dann gleich aus.",
        wordpress=("Im SEO-Plugin je Seite eine eigene Meta-Beschreibung "
                   "schreiben.",)),
    "geo.ai.schema.missing": _e(
        "Deiner Seite fehlen maschinenlesbare Angaben (strukturierte Daten).",
        "KI-Systeme und Google müssen Firma, Adresse und Angebot sonst aus dem "
        "Fließtext raten.",
        wordpress=("Im SEO-Plugin (Yoast, Rank Math) unter „Darstellung in der "
                   "Suche“ bzw. „Schema“ Organisation, Logo und Adresse "
                   "ausfüllen.",
                   "Mit dem Rich-Results-Test von Google prüfen.")),
    "geo.local.nap": _e(
        "Name, Adresse und Telefon deines Unternehmens sind nicht "
        "maschinenlesbar ausgezeichnet.",
        "Für Suchen wie „Anbieter in meiner Nähe“ und KI-Antworten ist das die "
        "Grundlage.",
        wordpress=("Im SEO-Plugin „Lokales SEO“ bzw. die Organisationsangaben "
                   "mit vollständiger Adresse und Telefon ausfüllen.",)),
    "geo.ai.llms_txt": _e(
        "Es fehlt eine kurze Übersichtsdatei für KI-Systeme (llms.txt).",
        "Eine junge, noch freiwillige Konvention – sie hilft KI-Assistenten, "
        "deine wichtigsten Seiten zu finden.",
        allgemein=("Eine Textdatei llms.txt mit Firmenbeschreibung und Links auf "
                   "die wichtigsten Seiten anlegen.",
                   "Sie ins Hauptverzeichnis hochladen (per Plugin „Website LLMs."
                   "txt“ oder FTP).")),
    "geo.ai.citability": _e(
        "Deine Inhalte sind für KI-Antworten schwer zu zitieren.",
        "KI-Systeme übernehmen bevorzugt klare Fragen, kurze Antworten, "
        "Listen und Tabellen.",
        allgemein=("Auf der Startseite zwei bis drei typische Kundenfragen als "
                   "Zwischenüberschrift formulieren und direkt darunter kurz "
                   "beantworten.",)),
    "mobile.viewport.zoom": _e(
        "Auf dem Handy lässt sich deine Seite nicht vergrößern.",
        "Wer schlecht sieht, kann den Text nicht lesen.",
        wordpress=("Im Theme (Customizer oder Theme-Einstellungen) nach „Zoom "
                   "deaktivieren“ suchen und abschalten – oder die Entwickler "
                   "bitten, „maximum-scale“ aus dem Viewport zu streichen.",)),
    "a11y.heading_order": _e(
        "Die Überschriften springen in der Ebene (z. B. von H2 direkt auf H5).",
        "Screenreader-Nutzer orientieren sich an dieser Gliederung.",
        wordpress=("Im Editor die Überschriften-Ebenen lückenlos setzen; die "
                   "Größe über die Typografie-Einstellung statt über die Ebene "
                   "steuern.",)),
    "a11y.skiplink": _e(
        "Es fehlt ein „Zum Inhalt springen“-Link.",
        "Wer per Tastatur navigiert, muss sonst bei jeder Seite das ganze Menü "
        "durchgehen.",
        wordpress=("Viele Themes haben dafür eine Option; sonst hilft das Plugin "
                   "„WP Accessibility“.",)),
    "a11y.statement": _e(
        "Es gibt keine Erklärung zur Barrierefreiheit.",
        "Shops für Verbraucher brauchen sie seit Juni 2025 (BFSG) – außer "
        "Kleinstunternehmen.",
        allgemein=("Erst klären, ob das BFSG für dich gilt (siehe Klärung).",
                   "Falls ja: eine Seite „Erklärung zur Barrierefreiheit“ "
                   "anlegen und in der Fußzeile verlinken.")),
    "auth.admin.exposed_no_protection": _e(
        "Die Anmeldeseite deines Backends ist offen im Internet erreichbar.",
        "Bots probieren dort rund um die Uhr Passwörter durch.",
        wordpress=("Ein Plugin wie „Limit Login Attempts Reloaded“ installieren.",
                   "Zwei-Faktor-Anmeldung für Admins einschalten (z. B. „Two "
                   "Factor“ oder im Sicherheits-Plugin).")),
}

GLOSSAR: dict[str, str] = {
    "HSTS": "Header, der den Browser anweist, die Seite nur verschlüsselt (HTTPS) "
            "aufzurufen.",
    "CSP": "Content-Security-Policy: Liste erlaubter Quellen für Skripte und "
           "andere Inhalte.",
    "Content-Security-Policy": "Liste erlaubter Quellen für Skripte und andere "
                               "Inhalte.",
    "DMARC": "DNS-Eintrag, der festlegt, was mit gefälschten Mails deiner "
             "Domain passiert.",
    "SPF": "DNS-Eintrag, der festlegt, welche Server Mails für deine Domain "
           "senden dürfen.",
    "DKIM": "Digitale Signatur für ausgehende Mails.",
    "DNS": "Das Adressbuch des Internets; dort stehen Einträge wie SPF und DMARC.",
    "CMP": "Consent-Management-Plattform: das Cookie-Banner samt Technik, die "
           "Dienste erst nach Zustimmung lädt.",
    "Consent Mode": "Google-Funktion, mit der Google-Dienste den "
                    "Zustimmungsstatus beachten.",
    "LCP": "Largest Contentful Paint: Zeitpunkt, zu dem das größte sichtbare "
           "Element geladen ist.",
    "JSON-LD": "Format für strukturierte Daten, das Suchmaschinen und KI lesen.",
    "Schema": "Wortschatz (schema.org) für strukturierte Daten.",
    "robots.txt": "Datei, die Suchmaschinen und KI-Crawlern sagt, was sie "
                  "lesen dürfen.",
    "noindex": "Anweisung an Suchmaschinen, eine Seite nicht aufzunehmen.",
    "Soft-404": "Nicht existierende Seite, die trotzdem „gefunden“ meldet.",
    "REST-API": "Programmierschnittstelle von WordPress unter /wp-json/.",
    "Plugin": "Erweiterung für WordPress.",
    "DPF": "EU-US Data Privacy Framework: Grundlage für Datenübermittlungen an "
           "zertifizierte US-Anbieter.",
    "SCC": "Standardvertragsklauseln der EU für Datenübermittlungen ins Ausland.",
    "TIA": "Transfer Impact Assessment: Prüfung des Datenschutzniveaus im "
           "Empfängerland.",
    "BFSG": "Barrierefreiheitsstärkungsgesetz.",
    "DSGVO": "Datenschutz-Grundverordnung der EU.",
    "TDDDG": "Gesetz über Datenschutz bei digitalen Diensten; § 25 regelt "
             "Cookies und Tracking.",
    "Open Graph": "Angaben für die Vorschau beim Teilen in sozialen Netzwerken.",
    "Meta-Description": "Beschreibungstext einer Seite für das Suchergebnis.",
    "llms.txt": "Übersichtsdatei für KI-Systeme im Hauptverzeichnis der Seite.",
    "Staging": "Kopie der Website zum gefahrlosen Testen.",
    "jQuery": "Verbreitete JavaScript-Bibliothek.",
    "WebP": "Modernes Bildformat mit kleineren Dateien.",
}


def _plattform_key(stack) -> str:
    return "wordpress" if stack.platform == "wordpress" else "allgemein"


def erklaerung(f: Finding, stack) -> Erklaerung:
    """Die Einsteiger-Fassung eines Befunds – eigene Texte oder Rückfall."""
    if f.id in TEXTE:
        return TEXTE[f.id]
    warum = {
        Severity.BLOCKER: "Solange das so ist, sollte die Seite nicht als fertig gelten.",
        Severity.CRITICAL: "Das ist ein akutes Risiko und sollte sofort behoben werden.",
        Severity.HIGH: "Das birgt ein echtes Risiko oder kostet spürbar Besucher.",
        Severity.MEDIUM: "Das ist kein Notfall, sollte aber zeitnah erledigt werden.",
        Severity.LOW: "Das ist eine Verbesserung, die sich lohnt, wenn Zeit ist.",
    }.get(f.severity, "Das solltest du kennen, auch wenn es kein Mangel ist.")
    schritte = tuple(s.strip() for s in re.split(r"(?<=[.!?])\s+", f.recommendation)
                     if s.strip())
    return Erklaerung(f.summary or f.title, warum, {"allgemein": schritte})


def schritte(f: Finding, stack) -> tuple[str, ...]:
    e = erklaerung(f, stack)
    return e.schritte.get(_plattform_key(stack)) or e.schritte.get("allgemein") \
        or tuple(e.schritte.values())[0] if e.schritte else ()


def prompt(f: Finding, stack, url: str) -> str:
    """Ein Prompt zum Kopieren für ChatGPT oder Claude."""
    plattform = plattform_name(stack)
    belege = "\n".join(f"- {e}" for e in f.evidence[:8]
                       if not e.startswith(("Teilaspekt:", "  ")))
    return (f"Ich betreibe die Website {url} ({plattform}). Ein Prüfbericht "
            f"meldet:\n\n„{f.title}“\n\n{f.summary}\n\n"
            + (f"Belege aus der Prüfung:\n{belege}\n\n" if belege else "")
            + (f"Empfohlene Maßnahme: {f.recommendation}\n\n" if f.recommendation else "")
            + f"Erkläre mir Schritt für Schritt, wie ich das in {plattform} "
              f"umsetze – ohne Programmierkenntnisse vorauszusetzen. Sag mir "
              f"auch, wie ich danach prüfe, dass es behoben ist, und worauf ich "
              f"vorher achten muss (z. B. Backup).")


def glossar(findings: list[Finding]) -> list[tuple[str, str]]:
    """Begriffe, die im Bericht vorkommen."""
    text = " ".join(f"{f.title} {f.summary} {f.recommendation}" for f in findings)
    return [(begriff, erklaerung_) for begriff, erklaerung_ in sorted(
        GLOSSAR.items(), key=lambda p: p[0].lower())
        if re.search(rf"(?<![\w-]){re.escape(begriff)}(?![\w-])", text, re.I)]
