#!/bin/sh
# Startbefehl der Portal-App. gunicorn statt des Entwicklungsservers von
# Flask: mehrere Arbeiter, saubere Zeitlimits, kein Neuladen im Betrieb.
# Der eigene Logger nimmt die Einmal-Tokens aus dem Zugriffsprotokoll –
# siehe zugriffsprotokoll.py.
set -eu
PORT="${PORT:-8000}"
exec python -m gunicorn \
  --bind "0.0.0.0:${PORT}" \
  --workers 2 \
  --threads 4 \
  --timeout 120 \
  --access-logfile - \
  --logger-class zugriffsprotokoll.OhneTokens \
  --error-logfile - \
  portal:app
