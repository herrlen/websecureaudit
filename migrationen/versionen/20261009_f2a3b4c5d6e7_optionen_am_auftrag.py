"""Optionen am Auftrag

Seit webaudit 1.20 wählt der Auftraggeber Berichtsmodus (Profi/Einsteiger),
Module und beantwortet Scope-Fragen schon im Bestellformular. Der Auftrag
wird später vom Cronjob abgearbeitet – die Auswahl muss also in der Tabelle
stehen, nicht in der Sitzung.

JSON als Text: Die Form ändert sich mit neuen Fragen, eine Spalte je Frage
hieße eine Migration je Frage. NULL heißt „Standard“.

Revision: f2a3b4c5d6e7
Vorgaenger: e1f2a3b4c5d6
Erstellt: 2026-10-09
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'f2a3b4c5d6e7'
down_revision = 'e1f2a3b4c5d6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("auftrag", sa.Column("optionen", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("auftrag", "optionen")
