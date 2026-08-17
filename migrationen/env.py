"""Alembic-Umgebung.

Die Verbindung kommt aus derselben Quelle wie im Betrieb: aus der .env neben
app.py. So kann eine Migration nicht versehentlich gegen eine andere
Datenbank laufen als der Dienst.
"""
from __future__ import annotations

import sys
from pathlib import Path

from alembic import context

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import _load_env_file  # noqa: E402
import datenbank  # noqa: E402

_load_env_file()
target_metadata = datenbank.Basis.metadata


def run_migrations_offline() -> None:
    context.configure(url=datenbank._url(), target_metadata=target_metadata,
                      literal_binds=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    with datenbank.engine().connect() as verbindung:
        context.configure(connection=verbindung, target_metadata=target_metadata,
                          compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
