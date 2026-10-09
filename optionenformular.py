"""Der aufklappbare Bereich „Umfang und Angaben“ im Bestellformular.

Startseite und Portal zeigen dasselbe Formular. Alles ist optional: Wer nichts
aufklappt, bekommt den Standard (alle Module, Profi-Bericht). Beantwortete
Fragen lösen offene Klärungen im Bericht auf – BFSG, DSA, NIS2, AI Act.

Das Feld `optionen_gesendet` unterscheidet „altes Formular ohne Bereich“ von
„alle Module abgewählt“: Ein Kontrollkästchen ohne Haken wird nicht gesendet.
Felder in einem geschlossenen <details> gehen trotzdem mit – deshalb ist die
Vorauswahl der konfigurierte Standard (WEBAUDIT_MODUS, WEBAUDIT_MODULE).
"""
from __future__ import annotations

import html

TEXTE = {
    "titel": {"de": "Umfang und Angaben (optional)",
              "en": "Scope and details (optional)"},
    "hinweis": {"de": "Jede Angabe macht den Bericht genauer: Was du hier "
                      "beantwortest, muss der Bericht nicht als offene Frage "
                      "stellen.",
                "en": "Every answer makes the report more precise: what you "
                      "answer here, the report does not have to leave open."},
    "modus": {"de": "Bericht", "en": "Report"},
    "modus.profi": {"de": "Profi – kompakt, für Entwickler und Agenturen",
                    "en": "Professional – compact, for developers and agencies"},
    "modus.einsteiger": {"de": "Einsteiger – mit Erklärungen, Schritt-für-Schritt-"
                               "Anleitungen und Prompts für ChatGPT/Claude",
                         "en": "Beginner – with explanations, step-by-step guides "
                               "and prompts for ChatGPT/Claude"},
    "module": {"de": "Module", "en": "Modules"},
    "fragen": {"de": "Angaben zum Unternehmen", "en": "About your business"},
    "unbekannt": {"de": "keine Angabe", "en": "not specified"},
    "zielgruppe": {"de": "Kundschaft", "en": "Customers"},
    "rolle": {"de": "Art der Website", "en": "Type of website"},
    "mitarbeiterzahl": {"de": "Beschäftigte", "en": "Employees"},
    "jahresumsatz": {"de": "Jahresumsatz", "en": "Annual revenue"},
    "dpo": {"de": "Datenschutzbeauftragter benannt?",
            "en": "Data protection officer appointed?"},
    "ki_einsatz": {"de": "Setzt ihr KI ein (Chatbot, Texte, Empfehlungen)?",
                   "en": "Do you use AI (chatbot, texts, recommendations)?"},
}

MODULE = {
    "sicherheit": {"de": "Sicherheit", "en": "Security"},
    "recht": {"de": "Recht & Datenschutz", "en": "Legal & data protection"},
    "seo": {"de": "SEO", "en": "SEO"},
    "geo": {"de": "GEO (KI-Sichtbarkeit)", "en": "GEO (AI visibility)"},
    "performance": {"de": "Performance & Mobil", "en": "Performance & mobile"},
    "barrierefreiheit": {"de": "Barrierefreiheit", "en": "Accessibility"},
}

AUSWAHL = {
    "zielgruppe": [("b2c", {"de": "Verbraucher (B2C)", "en": "Consumers (B2C)"}),
                   ("b2b", {"de": "nur Gewerbe (B2B)", "en": "Businesses only (B2B)"}),
                   ("beides", {"de": "beides", "en": "both"})],
    "rolle": [("eigener_shop", {"de": "Shop mit eigener Ware", "en": "Shop selling own goods"}),
              ("keine", {"de": "Firmen- oder Info-Website", "en": "Company or info website"}),
              ("marktplatz", {"de": "Marktplatz mit fremden Händlern",
                              "en": "Marketplace with third-party sellers"}),
              ("plattform", {"de": "Community, Bewertungen oder Uploads von Nutzern",
                             "en": "Community, reviews or user uploads"}),
              ("hosting", {"de": "Hosting fremder Inhalte", "en": "Hosting third-party content"})],
    "mitarbeiterzahl": [("unter_10", {"de": "unter 10", "en": "under 10"}),
                        ("10_49", {"de": "10–49", "en": "10–49"}),
                        ("50_249", {"de": "50–249", "en": "50–249"}),
                        ("ab_250", {"de": "250 oder mehr", "en": "250 or more"})],
    "jahresumsatz": [("bis_2", {"de": "bis 2 Mio. €", "en": "up to €2m"}),
                     ("2_10", {"de": "2–10 Mio. €", "en": "€2–10m"}),
                     ("10_50", {"de": "10–50 Mio. €", "en": "€10–50m"}),
                     ("ueber_50", {"de": "über 50 Mio. €", "en": "over €50m"})],
    "dpo": [("yes", {"de": "ja", "en": "yes"}), ("no", {"de": "nein", "en": "no"})],
    "ki_einsatz": [("yes", {"de": "ja", "en": "yes"}), ("no", {"de": "nein", "en": "no"})],
}


def _t(key: str, sprache: str) -> str:
    eintrag = TEXTE[key]
    return html.escape(eintrag.get(sprache) or eintrag["de"])


def feld(sprache: str = "de") -> str:
    """Das HTML des aufklappbaren Bereichs."""
    from webaudit.optionen import Optionen
    standard = Optionen.standard()
    s = sprache if sprache in ("de", "en") else "de"

    def an(bedingung: bool) -> str:
        return " checked" if bedingung else ""
    module = "".join(
        f'<label class="optionen-wahl"><input type="checkbox" name="modul_{k}" '
        f'value="ja"{an(k in standard.module)}> '
        f'{html.escape(namen.get(s, namen["de"]))}</label>'
        for k, namen in MODULE.items())
    fragen = []
    for key, werte in AUSWAHL.items():
        optionen = [f'<option value="">{_t("unbekannt", s)}</option>'] + [
            f'<option value="{w}">{html.escape(namen.get(s, namen["de"]))}</option>'
            for w, namen in werte]
        fragen.append(
            f'<div class="optionen-frage"><label for="scope_{key}">{_t(key, s)}</label>'
            f'<select id="scope_{key}" name="scope_{key}">{"".join(optionen)}</select></div>')
    return (
        f'<details class="optionen"><summary>{_t("titel", s)}</summary>'
        f'<input type="hidden" name="optionen_gesendet" value="ja">'
        f'<p class="field-hint">{_t("hinweis", s)}</p>'
        f'<fieldset><legend>{_t("modus", s)}</legend>'
        f'<label class="optionen-wahl"><input type="radio" name="modus" value="profi"'
        f'{an(standard.modus == "profi")}> {_t("modus.profi", s)}</label>'
        f'<label class="optionen-wahl"><input type="radio" name="modus" '
        f'value="einsteiger"{an(standard.modus == "einsteiger")}> '
        f'{_t("modus.einsteiger", s)}</label></fieldset>'
        f'<fieldset><legend>{_t("module", s)}</legend>{module}</fieldset>'
        f'<fieldset><legend>{_t("fragen", s)}</legend>{"".join(fragen)}</fieldset>'
        f'</details>')
