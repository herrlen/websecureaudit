"""Der Kostenrahmen – gemeinsam für PDF, HTML, Markdown und Mail.

Drei getrennte Zahlen: die technische Umsetzung (die Hauptzahl), optional
das Dokumentationspaket, und informativ, was von offenen Klärungen abhängt.
Die Formel steht darunter, damit niemand raten muss, wie die Zahl entsteht.
"""
from __future__ import annotations

from ..models import Finding


def geld(wert: float) -> str:
    return f"{wert:,.0f}".replace(",", ".")


def prozent(wert: float) -> str:
    return f"{wert * 100:.0f} %"


def formel(plan: dict) -> str:
    f = plan["kosten"]["formel"]
    if f["rollen_saetze"]:
        r = plan.get("rates", {})
        satz = (f"Stundensätze je Rolle: Backend {r.get('dev_backend', 0):.0f}, "
                f"Frontend {r.get('dev_frontend', 0):.0f}, DevOps "
                f"{r.get('devops', 0):.0f}, SEO {r.get('seo', 0):.0f}, PM "
                f"{r.get('pm', 0):.0f} {f['waehrung']}/h")
    else:
        satz = f"Stundensatz {f['stundensatz']:.0f} €/h"
    return (f"Technische Umsetzung = Stunden × {satz}; darauf "
            f"{f['pm_min'] * 100:.0f}–{prozent(f['pm_max'])} Projektmanagement "
            f"und Qualitätssicherung und {prozent(f['risiko'])} "
            f"Risikozuschlag auf Umsetzung und PM. Dokumentationspaket: 1–3 h je "
            f"Dokument mit Vorlage, optional. Punkte, die von einer Klärung "
            f"abhängen, sind nicht eingerechnet. Alle Beträge netto, Indikation "
            f"für die Budgetplanung – kein Angebot.")


def zeilen(plan: dict) -> list[dict]:
    """Zeilen des Kostenrahmens: label, von, bis, art (teil|summe|optional|info)."""
    k = plan["kosten"]
    u = k["umsetzung"]
    raus = [
        {"label": f"Umsetzung ({u['stunden_min']:g}–{u['stunden_max']:g} h)",
         "von": u["basis_min"], "bis": u["basis_max"], "art": "teil"},
        {"label": "Projektmanagement und QA", "von": u["pm_min"], "bis": u["pm_max"],
         "art": "teil"},
        {"label": "Risikozuschlag", "von": u["risiko_min"], "bis": u["risiko_max"],
         "art": "teil"},
        {"label": "Technische Umsetzung", "von": u["min"], "bis": u["max"],
         "art": "summe"},
    ]
    d = k["dokumentation"]
    if d["anzahl"]:
        raus.append({"label": f"Optional: Dokumentationspaket ({d['anzahl']} "
                              f"Dokument{'' if d['anzahl'] == 1 else 'e'}, mit Vorlagen)",
                     "von": d["min"], "bis": d["max"], "art": "optional"})
    b = k["bedingt"]
    if b["anzahl"]:
        raus.append({"label": f"Abhängig von Klärungen ({b['anzahl']} "
                              f"Punkt{'' if b['anzahl'] == 1 else 'e'}, nicht eingerechnet)",
                     "von": b["min"], "bis": b["max"], "art": "info"})
    return raus


def posten_titel(f: Finding) -> str:
    """Titel im Phasenplan – ein Paket heißt wie das Paket."""
    werte = f.werte or {}
    if werte.get("paket_name") and werte.get("paket_mitglieder"):
        return f"{werte['paket_name']} ({werte['paket_mitglieder']})"
    return f.title
