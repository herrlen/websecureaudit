#!/bin/bash
# Von einem Cronjob gestartet. Der Cron-Dienst von Mittwald fuehrt genau eine
# Datei aus und keine Befehlszeile mit && – deshalb dieses Skript.
cd "$(dirname "$0")" || exit 1
exec python auftraege.py "$@"
