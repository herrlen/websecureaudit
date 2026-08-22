"""Guthaben je Domain und Zahlungen

Die kostenlose Prüfung ist ab jetzt auf eine je 24 Stunden begrenzt. Wer
mehr braucht, kauft fünf weitere für 4,90 €.

Das Guthaben hängt an der **Domain**, nicht an einer Person: Geprüft wird
eine Website, bezahlt wird für deren Prüfung, und die Absenderadresse muss
ohnehin zur Domain gehören.

Die Zahlungszeile entsteht **vor** der Weiterleitung zu PayPal. Sonst gäbe
es keinen Anker, an dem sich eine Zahlung wiederfinden liesse, deren Käufer
den Rücksprung abgebrochen hat – der Webhook findet sie über `order_id`.

Revision: c9d0e1f2a3b4
Vorgaenger: b7c8d9e0f1a2
Erstellt: 2026-08-22
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'c9d0e1f2a3b4'
down_revision = 'b7c8d9e0f1a2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "guthaben",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("domain_name", sa.String(length=253), nullable=False),
        sa.Column("verbleibend", sa.Integer(), nullable=False,
                  server_default=sa.text("0")),
        sa.Column("gekauft_gesamt", sa.Integer(), nullable=False,
                  server_default=sa.text("0")),
        sa.Column("angelegt_am", sa.DateTime(), nullable=False),
        sa.Column("geaendert_am", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        # Eine Zeile je Domain: Zwei Guthabenkonten fuer dieselbe Domain
        # waeren zwei Wahrheiten, und beim Verbrauchen entschiede der Zufall.
        sa.UniqueConstraint("domain_name", name="uq_guthaben_domain"),
    )
    op.create_table(
        "zahlung",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("order_id", sa.String(length=64), nullable=False),
        sa.Column("domain_name", sa.String(length=253), nullable=False),
        sa.Column("empfaenger", sa.String(length=254), nullable=True),
        sa.Column("betrag_cent", sa.Integer(), nullable=False),
        sa.Column("waehrung", sa.String(length=3), nullable=False,
                  server_default="EUR"),
        sa.Column("pruefungen", sa.Integer(), nullable=False,
                  server_default=sa.text("0")),
        sa.Column("status", sa.String(length=20), nullable=False,
                  server_default="angelegt"),
        sa.Column("capture_id", sa.String(length=64), nullable=True),
        sa.Column("angelegt_am", sa.DateTime(), nullable=False),
        sa.Column("bezahlt_am", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        # Der Riegel gegen die doppelte Gutschrift: Ruecksprung und Webhook
        # treffen beide ein, und zweimal fuenf Pruefungen waeren ein Geschenk.
        sa.UniqueConstraint("order_id", name="uq_zahlung_order"),
    )
    op.create_index("ix_zahlung_domain", "zahlung", ["domain_name"])
    # Merkt am Auftrag, ob eine bezahlte Pruefung verbraucht wurde. Nur dann
    # gibt es sie bei einem Fehlschlag zurueck.
    op.add_column("auftrag", sa.Column("bezahlt", sa.Boolean(), nullable=False,
                                       server_default=sa.text("0")))


def downgrade() -> None:
    op.drop_column("auftrag", "bezahlt")
    op.drop_index("ix_zahlung_domain", table_name="zahlung")
    op.drop_table("zahlung")
    op.drop_table("guthaben")
