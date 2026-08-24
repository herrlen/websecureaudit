#!/usr/bin/env bash
set -eu
PORT="${PORT:-8000}"
export PORT

# Mindestens 3.10. datenbank.py schreibt `str | None` in die Modelle, und
# SQLAlchemy loest das auf 3.9 nicht auf. Der Fehler faellt nicht beim
# Start, sondern erst wenn jemand das Formular abschickt - _queue_audit
# importiert datenbank. Lieber hier abbrechen als dort.
#
# Auf dem Server gibt es nur `python`, kein `python3` (siehe
# mittwald-deploy.md); der steht deshalb mit in der Liste. Gefragt wird
# nicht nach dem Namen, sondern nach der Fassung.
for kandidat in python3.13 python3.12 python3.11 python3.10 python3 python; do
  pfad="$(command -v "$kandidat" || true)"
  [ -n "$pfad" ] || continue
  if "$pfad" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
    exec "$pfad" app.py
  fi
done

echo "start.sh: kein Python ab 3.10 gefunden. Gesucht wurde nach" >&2
echo "python3.13 bis python3.10, python3 und python." >&2
exit 1
