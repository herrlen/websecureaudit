"""Findet die Befunde eines Prüfmoduls, ohne es auszuführen.

Ausführen ginge nicht: Die Prüfungen brauchen DNS, eine erreichbare
Domain und teils einen Backend-Zugang. Gesucht wird deshalb im Quelltext.

Das ist aufwendiger, als es klingt, weil die Module drei Bauarten
mischen – und jede einzelne hat mich schon einmal eine stillschweigend
leere Prüfung gekostet:

1. `Finding(id="...", title="...")` – der einfache Fall.
2. Ein Helfer, der ein Finding zurückgibt: `_f(id=...)` in
   security_headers, `_agg(ctx, "seo.title.missing", "…")` in seo. Beim
   zweiten stehen ID und Titel **positional**, nicht als Schlüsselwort.
3. Eine Tabelle, über die eine Schleife läuft und daraus Befunde baut –
   exposure. Dort ist die ID im Aufruf nur eine Variable.
"""
from __future__ import annotations

import ast
import pathlib
import re

WURZEL = pathlib.Path(__file__).resolve().parents[1] / "webaudit" / "checks"


def _helfer(baum: ast.Module) -> dict[str, list[str]]:
    """Funktionen, die ein Finding zurückgeben, samt Parameternamen."""
    gefunden = {}
    for k in ast.walk(baum):
        if not isinstance(k, ast.FunctionDef):
            continue
        baut_befund = any(
            isinstance(u, ast.Return) and isinstance(u.value, ast.Call)
            and getattr(u.value.func, "id", "") == "Finding"
            for u in ast.walk(k))
        if baut_befund:
            gefunden[k.name] = [a.arg for a in k.args.args]
    return gefunden


def _felder(aufruf: ast.Call, parameter: list[str] | None) -> dict:
    """Bindet Positions- und Schlüsselwortargumente an Namen."""
    felder = {kw.arg: kw.value for kw in aufruf.keywords}
    if parameter:
        for i, wert in enumerate(aufruf.args):
            if i < len(parameter):
                felder.setdefault(parameter[i], wert)
    return felder


def befunde(modul: str) -> list[dict]:
    """Alle Befunde eines Moduls: ID, gesetzte Textfelder, hat werte."""
    baum = ast.parse((WURZEL / f"{modul}.py").read_text(encoding="utf-8"))
    helfer = _helfer(baum)
    # Im Helfer selbst steht der Finding-Aufruf, der die Parameter
    # durchreicht – der zaehlt nicht als eigener Befund.
    innerhalb = set()
    for k in ast.walk(baum):
        if isinstance(k, ast.FunctionDef) and k.name in helfer:
            innerhalb.update(id(u) for u in ast.walk(k)
                             if isinstance(u, ast.Call)
                             and getattr(u.func, "id", "") == "Finding")

    TEXTFELDER = ("title", "summary", "recommendation", "manual_check")
    # Im Helfer kann ein Textfeld anders heissen als im Modell.
    raus = []
    for k in ast.walk(baum):
        if not isinstance(k, ast.Call):
            continue
        name = getattr(k.func, "id", "")
        if name == "Finding" and id(k) not in innerhalb:
            felder = _felder(k, None)
        elif name in helfer:
            felder = _felder(k, helfer[name])
        else:
            continue
        kennung = felder.get("id") or felder.get("fid")
        if not isinstance(kennung, ast.Constant):
            continue
        raus.append({
            "id": kennung.value,
            "felder": {f for f in TEXTFELDER if f in felder},
            "hat_werte": "werte" in felder,
            "zeile": k.lineno,
        })
    return raus


# Eine Befund-ID sieht immer gleich aus: Kleinbuchstaben, mindestens ein
# Punkt. Ohne diese Schranke hielt der Sammler in mobile.py jeden zweiten
# Tupeleintrag fuer eine ID und meldete "email" als fehlende Uebersetzung.
_ID = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$")


def tabellen_ids(modul: str) -> list[str]:
    """IDs, die nur in einer Tabelle stehen – exposure baut daraus Befunde."""
    baum = ast.parse((WURZEL / f"{modul}.py").read_text(encoding="utf-8"))
    ids = []
    for k in ast.walk(baum):
        if not isinstance(k, ast.Assign):
            continue
        if not getattr(k.targets[0], "id", "").isupper():
            continue
        if not isinstance(k.value, ast.List):
            continue
        for eintrag in k.value.elts:
            # security_headers fuehrt eine Liste von Woerterbuechern statt
            # von Tupeln - dort steht die ID unter dem Schluessel "id".
            if isinstance(eintrag, ast.Dict):
                for schluessel, wert in zip(eintrag.keys, eintrag.values):
                    if (isinstance(schluessel, ast.Constant)
                            and schluessel.value == "id"
                            and isinstance(wert, ast.Constant)
                            and _ID.match(str(wert.value))):
                        ids.append(wert.value)
                continue
            if isinstance(eintrag, ast.Tuple) and len(eintrag.elts) >= 2:
                zweites = eintrag.elts[1]
                if (isinstance(zweites, ast.Constant)
                        and isinstance(zweites.value, str)
                        and _ID.match(zweites.value)):
                    ids.append(zweites.value)
    return ids


def alle_ids(modul: str) -> set[str]:
    return {b["id"] for b in befunde(modul)} | set(tabellen_ids(modul))


def helfer_setzt_werte(modul: str) -> bool:
    """Setzt ein Helfer im Modul `werte` selbst?

    exposure baut seine Befunde in `_check_path`, und dort steht auch das
    `werte=`. Am Aufruf ist davon nichts zu sehen – wer nur dort schaut,
    haelt die Werte fuer fehlend.
    """
    baum = ast.parse((WURZEL / f"{modul}.py").read_text(encoding="utf-8"))
    for k in ast.walk(baum):
        if (isinstance(k, ast.Call) and getattr(k.func, "id", "") == "Finding"
                and any(kw.arg == "werte" for kw in k.keywords)):
            return True
    return False


def nachweis_ids() -> set[str]:
    """Die IDs aus checks/evidence.py.

    Eine fuenfte Bauart: Das Modul geht EVIDENCE_ITEMS aus scope.py durch
    und baut daraus drei Befunde je Nachweis – `evid.<key>`,
    `evid.<key>.ok` und `evid.<key>.na`. Im Quelltext von evidence.py steht
    keine einzige feste ID; wer nur dort sucht, findet nichts.
    """
    import sys

    sys.path.insert(0, str(WURZEL.parents[1]))
    from webaudit.scope import EVIDENCE_ITEMS

    return {f"evid.{k}{zusatz}" for k in EVIDENCE_ITEMS
            for zusatz in ("", ".ok", ".na")}
