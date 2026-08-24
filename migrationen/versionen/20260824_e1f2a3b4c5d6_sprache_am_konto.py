"""Sprache am Konto

Bis hierher war alles deutsch. Mit der englischen Fassung braucht das
Konto eine Sprache – und zwar am Konto und nicht nur in der Sitzung: Der
Bericht und die Mails dazu entstehen im Hintergrund, lange nachdem die
Sitzung geschlossen ist. Ein Wert im Cookie hilft dem Cronjob nicht.

`de` als server_default, damit bestehende Zeilen nicht auf NULL laufen
und der Code nirgends auf „keine Sprache" prüfen muss. Fünf Zeichen
Länge: Platz für `pt-BR`, falls je eine Sprache mit Region dazukommt.

Revision: e1f2a3b4c5d6
Vorgaenger: d0e1f2a3b4c5
Erstellt: 2026-08-24
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'e1f2a3b4c5d6'
down_revision = 'd0e1f2a3b4c5'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("konto", sa.Column("sprache", sa.String(length=5),
                                     nullable=False,
                                     server_default=sa.text("'de'")))


def downgrade() -> None:
    op.drop_column("konto", "sprache")
