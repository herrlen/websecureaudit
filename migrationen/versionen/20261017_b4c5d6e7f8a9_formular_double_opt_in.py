"""Formular: Prüfung erst nach Bestätigung per Mail (Double-Opt-in)

Sicherheitsprüfung vom 17.10.2026, Befund 8: Über das Formular der
Startseite ließ sich jede Domain prüfen, deren Endung zu einem fremden
Postfach passte. Jetzt wartet der Auftrag als „unbestaetigt“, bis der Link
in der Mail an den Empfänger angeklickt wird; gespeichert wird nur der
SHA-256 des Tokens.

Revision: b4c5d6e7f8a9
Vorgaenger: a3b4c5d6e7f8
Erstellt: 2026-10-17
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'b4c5d6e7f8a9'
down_revision = 'a3b4c5d6e7f8'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("auftrag", sa.Column("bestaetigung_hash", sa.String(64),
                                       nullable=True))
    op.create_index("ix_auftrag_bestaetigung_hash", "auftrag",
                    ["bestaetigung_hash"])


def downgrade() -> None:
    op.drop_index("ix_auftrag_bestaetigung_hash", table_name="auftrag")
    op.drop_column("auftrag", "bestaetigung_hash")
