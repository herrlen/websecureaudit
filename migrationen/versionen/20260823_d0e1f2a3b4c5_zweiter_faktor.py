"""Zweiter Faktor: Passkeys, TOTP und Wiederherstellungscodes

Bis hierher reichte ein Passwort. Im Portal liegen Prüfberichte fremder
Seiten – und ein Bericht ist eine Landkarte der Schwachstellen. Ein
Passwort, das anderswo geleakt ist, darf dafür nicht genügen.

`sitzung.mfa_offen` ist der Zwischenstand zwischen Passwort und zweitem
Faktor. Die Sitzung existiert dann schon, gibt aber keinen Zugriff – sie
muss existieren, weil der WebAuthn-Ablauf einen Ort für die Challenge
braucht. Die Alternative wäre, das Passwort im Browser zwischenzulagern.

Revision: d0e1f2a3b4c5
Vorgaenger: c9d0e1f2a3b4
Erstellt: 2026-08-23
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'd0e1f2a3b4c5'
down_revision = 'c9d0e1f2a3b4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sitzung", sa.Column("mfa_offen", sa.Boolean(), nullable=False,
                                       server_default=sa.text("0")))
    op.add_column("sitzung", sa.Column("mfa_challenge", sa.String(length=255),
                                       nullable=True))
    op.create_table(
        "mfa_faktor",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("konto_id", sa.BigInteger(), nullable=False),
        sa.Column("art", sa.String(length=10), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("credential_id", sa.String(length=255), nullable=True),
        sa.Column("public_key", sa.Text(), nullable=True),
        sa.Column("sign_count", sa.Integer(), nullable=False,
                  server_default=sa.text("0")),
        sa.Column("geheim_chiffre", sa.Text(), nullable=True),
        sa.Column("bestaetigt_am", sa.DateTime(), nullable=True),
        sa.Column("angelegt_am", sa.DateTime(), nullable=False),
        sa.Column("zuletzt_benutzt", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["konto_id"], ["konto.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        # Eine Anmeldedaten-Kennung gehoert genau einem Konto. Zweimal
        # dieselbe waere ein Weg, sich an einem fremden Konto anzumelden.
        sa.UniqueConstraint("credential_id", name="uq_mfa_credential"),
    )
    op.create_index("ix_mfa_faktor_konto", "mfa_faktor", ["konto_id"])
    op.create_table(
        "wiederherstellungscode",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("konto_id", sa.BigInteger(), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("angelegt_am", sa.DateTime(), nullable=False),
        sa.Column("verbraucht_am", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["konto_id"], ["konto.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code_hash", name="uq_wiederherstellung_code"),
    )
    op.create_index("ix_wiederherstellung_konto", "wiederherstellungscode",
                    ["konto_id"])


def downgrade() -> None:
    op.drop_index("ix_wiederherstellung_konto", table_name="wiederherstellungscode")
    op.drop_table("wiederherstellungscode")
    op.drop_index("ix_mfa_faktor_konto", table_name="mfa_faktor")
    op.drop_table("mfa_faktor")
    op.drop_column("sitzung", "mfa_challenge")
    op.drop_column("sitzung", "mfa_offen")
