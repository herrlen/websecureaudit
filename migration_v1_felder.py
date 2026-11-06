"""Hebt verschlüsselte Felder auf das Format v1 (AES-256-GCM mit Kontext).

Betroffen: `zugang.geheim_chiffre` (Backend-Zugänge der Kunden) und
`mfa_faktor.geheim_chiffre` (TOTP-Geheimnisse). Altdatensätze sind
Fernet-Tokens; sie bleiben auch ohne diesen Lauf lesbar – das Skript macht
sie nur kontextgebunden und hebt Datensätze eines älteren Schlüssels auf den
aktuellen (Rotation).

* **Idempotent.** Was schon v1 mit dem aktuellen Schlüssel ist, bleibt
  unberührt; ein zweiter Lauf ändert nichts.
* **Erst schauen:** `--dry-run` zählt nur und schreibt nichts.
* **Nur mit Backup:** Ohne `--backup-vorhanden` bricht ein echter Lauf ab.
  Vorher einen Dump der Datenbank ziehen.
* **Umkehrbar:** Ein echter Lauf schreibt die alten Chiffretexte (weiterhin
  verschlüsselt, kein Klartext) in eine Datei mit Rechten 600;
  `--rueckgaengig <datei>` spielt sie zurück. Die alten Schlüssel müssen
  dafür in `ZUGANG_SCHLUESSEL` bleiben.

    python migration_v1_felder.py --dry-run
    python migration_v1_felder.py --backup-vorhanden
    python migration_v1_felder.py --rueckgaengig daten/migration-v1-….json

Nicht automatisch ausführen – nur von Hand nach Freigabe (Krypto-Audit
2026-11).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

WURZEL = Path(__file__).resolve().parent
sys.path.insert(0, str(WURZEL))
sys.path.insert(0, str(WURZEL / "portal"))

import umgebung  # noqa: E402

umgebung.laden()

import datenbank  # noqa: E402
import geheimnis  # noqa: E402


def _felder():
    """(Tabellenname, Modell, Kontextfunktion) je verschlüsseltem Feld."""
    import mfa
    import zugaenge

    return [
        ("zugang", datenbank.Zugang, lambda z: zugaenge.kontext(z.domain_id)),
        ("mfa_faktor", datenbank.MfaFaktor, lambda f: mfa.kontext(f.konto_id)),
    ]


def heben(trocken: bool) -> dict:
    """Gibt Zählwerte und (bei echtem Lauf) die alten Chiffretexte zurück."""
    stand = {"geprueft": 0, "gehoben": 0, "fehler": 0, "alt": []}
    with datenbank.sitzung() as sitzung:
        for tabelle, modell, kontext in _felder():
            for zeile in (sitzung.query(modell)
                          .filter(modell.geheim_chiffre.isnot(None))
                          .with_for_update().all()):
                stand["geprueft"] += 1
                if not geheimnis.braucht_neuverschluesselung(zeile.geheim_chiffre):
                    continue
                try:
                    neu = geheimnis.neu_verschluesseln(zeile.geheim_chiffre,
                                                       kontext(zeile))
                except geheimnis.GeheimnisFehler as fehler:
                    stand["fehler"] += 1
                    print(f"{tabelle} #{zeile.id}: {fehler}", file=sys.stderr)
                    continue
                stand["gehoben"] += 1
                if not trocken:
                    stand["alt"].append({"tabelle": tabelle, "id": zeile.id,
                                         "chiffre": zeile.geheim_chiffre})
                    zeile.geheim_chiffre = neu
        if trocken:
            sitzung.rollback()
        else:
            sitzung.commit()
    return stand


def rueckgaengig(datei: Path) -> int:
    eintraege = json.loads(datei.read_text(encoding="utf-8"))
    modelle = {t: m for t, m, _ in _felder()}
    with datenbank.sitzung() as sitzung:
        for e in eintraege:
            zeile = sitzung.get(modelle[e["tabelle"]], e["id"])
            if zeile is not None:
                zeile.geheim_chiffre = e["chiffre"]
        sitzung.commit()
    return len(eintraege)


def main(argv=None) -> int:
    teile = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    teile.add_argument("--dry-run", action="store_true",
                       help="nur zählen, nichts schreiben")
    teile.add_argument("--backup-vorhanden", action="store_true",
                       help="bestätigt, dass ein aktueller DB-Dump existiert")
    teile.add_argument("--rueckgaengig", type=Path,
                       help="Datei eines früheren Laufs zurückspielen")
    args = teile.parse_args(argv)

    if not datenbank.ist_konfiguriert():
        print("Keine Datenbank konfiguriert (DB_*).", file=sys.stderr)
        return 2
    if not geheimnis.konfiguriert():
        print("ZUGANG_SCHLUESSEL fehlt oder ist ungültig.", file=sys.stderr)
        return 2

    if args.rueckgaengig:
        if not args.backup_vorhanden:
            print("Bitte erst einen DB-Dump ziehen, dann --backup-vorhanden.",
                  file=sys.stderr)
            return 2
        print(f"{rueckgaengig(args.rueckgaengig)} Datensätze zurückgespielt.")
        return 0

    if not args.dry_run and not args.backup_vorhanden:
        print("Echter Lauf nur mit --backup-vorhanden (vorher DB-Dump ziehen) "
              "– oder --dry-run.", file=sys.stderr)
        return 2

    stand = heben(trocken=args.dry_run)
    art = "würde heben" if args.dry_run else "gehoben"
    print(f"Geprüft: {stand['geprueft']}, {art}: {stand['gehoben']}, "
          f"nicht lesbar: {stand['fehler']} (aktueller Schlüssel "
          f"{geheimnis.aktuelle_key_id()})")
    if stand["alt"]:
        ordner = Path(os.environ.get("DATEN_DIR", WURZEL / "daten"))
        ordner.mkdir(parents=True, exist_ok=True)
        zeit = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        datei = ordner / f"migration-v1-{zeit}.json"
        datei.write_text(json.dumps(stand["alt"]), encoding="utf-8")
        try:
            os.chmod(datei, 0o600)
        except OSError:  # pragma: no cover - Windows
            pass
        print(f"Alte Chiffretexte (verschlüsselt) für --rueckgaengig: {datei}")
    return 1 if stand["fehler"] else 0


if __name__ == "__main__":       # pragma: no cover
    raise SystemExit(main())
