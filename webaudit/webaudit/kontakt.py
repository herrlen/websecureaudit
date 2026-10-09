"""Kontaktangaben – einmal ermittelt, von Impressum und NAP gemeinsam genutzt.

Bis 1.19 suchte jede Prüfung selbst. Die NAP-Prüfung fand „Telefon: ja“ in
Zahlenfolgen aus Skripten, die Impressumsprüfung „Telefon fehlt“ – im selben
Bericht (charcoal24, 09.10.2026). Hier zählt nur, was ein Besucher sieht:
tel:-Links und Telefonnummern im sichtbaren Text, dazu Kontaktformulare.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

TEL_TEXT = re.compile(
    r"(?:tel(?:efon)?|phone|fon|mobil|fax|telefax)\.?\s*:?\s*"
    r"(\+?\d[\d\s/().-]{5,}\d)", re.I)


@dataclass
class Kontakt:
    telefone: list[str] = field(default_factory=list)
    emails: list[str] = field(default_factory=list)
    formulare: list[str] = field(default_factory=list)   # URLs mit Kontaktformular

    @property
    def zweiter_weg(self) -> bool:
        """§ 5 DDG: neben der E-Mail ein weiterer schneller Kontaktweg –
        Telefon oder Kontaktformular (EuGH C-298/07)."""
        return bool(self.telefone or self.formulare)


def _ist_kontaktformular(form) -> bool:
    if form.find("textarea") and form.find("input", attrs={"type": re.compile(
            "email", re.I)}):
        return True
    merkmale = " ".join([form.get("id") or "", " ".join(form.get("class") or []),
                         form.get("action") or ""])
    return bool(re.search(r"wpforms|wpcf7|contact|kontakt|gform|ninja-forms|"
                          r"fluentform|elementor-form", merkmale, re.I))


def ermitteln(ctx) -> Kontakt:
    if "kontakt" in ctx.extra:
        return ctx.extra["kontakt"]
    k = Kontakt()
    seiten = list(ctx.pages) + [p for p in getattr(ctx, "pflichtseiten", {}).values()
                                if p not in ctx.pages]
    for page in seiten:
        soup = ctx.soup(page)
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if href.lower().startswith("tel:"):
                nummer = re.sub(r"[^\d+]", "", href[4:])
                if len(nummer) >= 6 and nummer not in k.telefone:
                    k.telefone.append(nummer)
            elif href.lower().startswith("mailto:"):
                adresse = href[7:].split("?")[0].lower()
                if adresse and adresse not in k.emails:
                    k.emails.append(adresse)
        text = ctx.nur_text(page)
        for m in TEL_TEXT.finditer(text):
            nummer = re.sub(r"[^\d+]", "", m.group(1))
            if len(nummer) >= 6 and nummer not in k.telefone:
                k.telefone.append(nummer)
        for adresse in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}", text, re.I):
            if adresse.lower() not in k.emails:
                k.emails.append(adresse.lower())
        if any(_ist_kontaktformular(f) for f in soup.find_all("form")):
            k.formulare.append(page.final_url or page.url)
    ctx.extra["kontakt"] = k
    return k
