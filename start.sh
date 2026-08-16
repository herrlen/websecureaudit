#!/usr/bin/env bash
set -eu
PORT="${PORT:-8000}"
export PORT
exec "$(command -v python3 || command -v python)" app.py
