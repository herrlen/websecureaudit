#!/bin/sh
# Startbefehl der Portal-App. gunicorn statt des Entwicklungsservers von
# Flask: mehrere Arbeiter, saubere Zeitlimits, kein Neuladen im Betrieb.
set -eu
PORT="${PORT:-8000}"
exec python -m gunicorn \
  --bind "0.0.0.0:${PORT}" \
  --workers 2 \
  --threads 4 \
  --timeout 120 \
  --access-logfile - \
  --error-logfile - \
  portal:app
