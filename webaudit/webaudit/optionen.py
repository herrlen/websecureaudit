"""Was der Auftraggeber wählt: Berichtsmodus, Module, Scope-Antworten.

Die Optionen reisen vom Bestellformular über die Auftragstabelle (JSON) bis
in Scanner und Bericht. Jede beantwortete Scope-Frage löst ein „unknown“ auf
– eine Angabe des Verantwortlichen schlägt jede Ableitung aus dem Crawl.

Standard ohne Formularangaben: Modus und Module aus der Umgebung
(WEBAUDIT_MODUS, WEBAUDIT_MODULE), sonst „profi“ und alle Module.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from .models import Category
from .scope import Scope

MODI = ("profi", "einsteiger")

MODULE: dict[str, str] = {
    "sicherheit": "Sicherheit",
    "recht": "Recht & Datenschutz",
    "seo": "SEO",
    "geo": "GEO (KI-Sichtbarkeit)",
    "performance": "Performance & Mobil",
    "barrierefreiheit": "Barrierefreiheit",
}

# Welche Kategorien zu welchem Modul gehören
MODUL_KATEGORIEN: dict[str, set[Category]] = {
    "sicherheit": {Category.SECURITY, Category.AUTH, Category.CURRENCY,
                   Category.BACKEND, Category.AI_SECURITY},
    "recht": {Category.PRIVACY, Category.CONSENT, Category.LEGAL, Category.NIS2,
              Category.DSA, Category.AI_GOVERNANCE, Category.EVIDENCE},
    "seo": {Category.SEO},
    "geo": {Category.GEO_AI, Category.GEO_LOCAL},
    "performance": {Category.PERFORMANCE, Category.MOBILE},
    "barrierefreiheit": {Category.ACCESSIBILITY},
}

# Welche Prüfmodule ein Modul braucht. Eine Prüfung läuft, sobald eines
# ihrer Module gewählt ist; was sie für abgewählte Module liefert, fällt
# danach über die Kategorie weg.
PRUEFUNG_MODULE: dict[str, set[str]] = {
    "security_headers": {"sicherheit"}, "tls": {"sicherheit"},
    "exposure": {"sicherheit"}, "authn": {"sicherheit"},
    "currency": {"sicherheit"}, "mail": {"sicherheit"}, "backend": {"sicherheit"},
    "seo": {"seo", "geo"},           # der Crawler-Zugang wird für GEO gebraucht
    "geo": {"geo"},
    "performance": {"performance"}, "mobile": {"performance"},
    "accessibility": {"barrierefreiheit"},
    "consent": {"recht"}, "legal": {"recht"}, "ai_systems": {"recht", "sicherheit"},
    "privacy": {"recht"}, "scope_gates": {"recht", "barrierefreiheit"},
    "evidence": {"recht"},
}

# Formularantworten → Scope-Felder. Klassen werden auf Zahlen abgebildet,
# die der ScopeResolver vergleichen kann.
MITARBEITER = {"unter_10": "5", "10_49": "25", "50_249": "120", "ab_250": "300"}
UMSATZ = {"bis_2": "1", "2_10": "5", "10_50": "25", "ueber_50": "60"}
ZIELGRUPPEN = ("b2c", "b2b", "beides")
ROLLEN = ("eigener_shop", "marktplatz", "hosting", "plattform", "keine")
JA_NEIN = ("yes", "no")


@dataclass
class Optionen:
    modus: str = "profi"
    module: tuple[str, ...] = tuple(MODULE)
    antworten: dict[str, str] = field(default_factory=dict)

    @classmethod
    def standard(cls) -> "Optionen":
        modus = os.getenv("WEBAUDIT_MODUS", "profi")
        module = tuple(m.strip() for m in os.getenv("WEBAUDIT_MODULE", "").split(",")
                       if m.strip() in MODULE) or tuple(MODULE)
        return cls(modus=modus if modus in MODI else "profi", module=module)

    @classmethod
    def aus_dict(cls, daten: dict | None) -> "Optionen":
        basis = cls.standard()
        if not daten:
            return basis
        modus = daten.get("modus") if daten.get("modus") in MODI else basis.modus
        module = tuple(m for m in (daten.get("module") or []) if m in MODULE) \
            or basis.module
        antworten = {k: str(v) for k, v in (daten.get("antworten") or {}).items()
                     if _gueltig(k, str(v))}
        return cls(modus=modus, module=module, antworten=antworten)

    @classmethod
    def aus_formular(cls, form: dict[str, str]) -> "Optionen":
        """Aus einem Formular mit Feldern modus, modul_<key>, scope_<key>.

        Ohne den aufgeklappten Bereich (`optionen_gesendet` fehlt) gelten die
        Standards – sonst hieße „kein Häkchen gesendet“ „kein Modul“.
        """
        if form.get("optionen_gesendet") != "ja":
            return cls.standard()
        module = [m for m in MODULE if form.get(f"modul_{m}") == "ja"]
        antworten = {k[len("scope_"):]: v for k, v in form.items()
                     if k.startswith("scope_") and v}
        return cls.aus_dict({"modus": form.get("modus"), "module": module,
                             "antworten": antworten})

    def to_dict(self) -> dict:
        return {"modus": self.modus, "module": list(self.module),
                "antworten": dict(self.antworten)}

    # ------------------------------------------------------------------
    def scope(self) -> Scope:
        """Ein Scope mit den Antworten des Auftraggebers – nicht abgeleitet."""
        s = Scope()
        a = self.antworten
        if a.get("zielgruppe") in ZIELGRUPPEN:
            s.zielgruppe = a["zielgruppe"]
        if a.get("rolle") in ROLLEN:
            s.rolle = a["rolle"]
            s.dsa_rolle = "no" if a["rolle"] in ("eigener_shop", "keine") else "yes"
        if a.get("mitarbeiterzahl") in MITARBEITER:
            s.mitarbeiterzahl = MITARBEITER[a["mitarbeiterzahl"]]
        if a.get("jahresumsatz") in UMSATZ:
            s.jahresumsatz = UMSATZ[a["jahresumsatz"]]
        if a.get("dpo") in JA_NEIN:
            s.dpo = a["dpo"]
        if a.get("ki_einsatz") in JA_NEIN:
            s.ki_einsatz = a["ki_einsatz"]
        return s

    def kategorie_aktiv(self, category: Category) -> bool:
        return any(category in MODUL_KATEGORIEN[m] for m in self.module)

    def pruefung_aktiv(self, name: str) -> bool:
        return bool(PRUEFUNG_MODULE.get(name, set(MODULE)) & set(self.module))


def _gueltig(key: str, wert: str) -> bool:
    return ((key == "zielgruppe" and wert in ZIELGRUPPEN)
            or (key == "rolle" and wert in ROLLEN)
            or (key == "mitarbeiterzahl" and wert in MITARBEITER)
            or (key == "jahresumsatz" and wert in UMSATZ)
            or (key in ("dpo", "ki_einsatz") and wert in JA_NEIN))
