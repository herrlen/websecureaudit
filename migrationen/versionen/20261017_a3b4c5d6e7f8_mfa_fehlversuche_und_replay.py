"""Zweiter Faktor: Fehlversuche begrenzen, TOTP-Codes nur einmal

Sicherheitsprüfung vom 17.10.2026: Der TOTP-Code ließ sich unbegrenzt
durchprobieren – mit bekanntem Passwort war der zweite Faktor in etwa zwei
Stunden erraten. Und ein abgefangener Code galt 90 Sekunden lang beliebig
oft.

- sitzung.mfa_fehlversuche: nach fünf Fehlversuchen endet die Sitzung
- konto.mfa_fehlversuche, konto.mfa_gesperrt_bis: über alle Sitzungen
  gezählt, nach fünf ist der zweite Faktor eine Viertelstunde gesperrt
- mfa_faktor.totp_letzter_schritt: die Zeitscheibe des zuletzt
  angenommenen Codes (Replay-Schutz)

Revision: a3b4c5d6e7f8
Vorgaenger: f2a3b4c5d6e7
Erstellt: 2026-10-17
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'a3b4c5d6e7f8'
down_revision = 'f2a3b4c5d6e7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sitzung", sa.Column("mfa_fehlversuche", sa.Integer(),
                                       nullable=False, server_default="0"))
    op.add_column("konto", sa.Column("mfa_fehlversuche", sa.Integer(),
                                     nullable=False, server_default="0"))
    op.add_column("konto", sa.Column("mfa_gesperrt_bis", sa.DateTime(),
                                     nullable=True))
    op.add_column("mfa_faktor", sa.Column("totp_letzter_schritt",
                                          sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("mfa_faktor", "totp_letzter_schritt")
    op.drop_column("konto", "mfa_gesperrt_bis")
    op.drop_column("konto", "mfa_fehlversuche")
    op.drop_column("sitzung", "mfa_fehlversuche")
