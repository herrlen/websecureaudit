"""Registrierung mit Benutzername und Passwort

Loest die Anmeldung per Einmal-Link ab. Der Link bleibt als Traeger fuer
zwei Zwecke bestehen – Bestaetigung der Adresse und neues Passwort – und
bekommt dafuer eine Spalte `zweck`.

Bestandskonten haben kein Passwort. Sie bekommen `bestaetigt_am` auf ihr
Anlagedatum gesetzt: Wer sich je ueber einen Einmal-Link angemeldet hat,
hat sein Postfach bereits nachgewiesen. Ein Passwort setzen sie sich ueber
„Passwort vergessen“.

Revision: a1b2c3d4e5f6
Vorgaenger: d4331ca304ec
Erstellt: 2026-08-19
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'a1b2c3d4e5f6'
down_revision = 'd4331ca304ec'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('konto', sa.Column('benutzername', sa.String(length=64), nullable=True))
    op.add_column('konto', sa.Column('passwort_hash', sa.String(length=255), nullable=True))
    op.add_column('konto', sa.Column('bestaetigt_am', sa.DateTime(), nullable=True))
    op.add_column('konto', sa.Column('fehlversuche', sa.Integer(),
                                     nullable=False, server_default='0'))
    op.add_column('konto', sa.Column('gesperrt_bis', sa.DateTime(), nullable=True))
    op.add_column('anmeldelink', sa.Column('zweck', sa.String(length=20),
                                           nullable=False,
                                           server_default='bestaetigung'))
    op.add_column('anmeldelink', sa.Column('passwort_hash', sa.String(length=255),
                                           nullable=True))

    # Bestandskonten gelten als bestaetigt – sie sind ueber einen Einmal-Link
    # an ihr eigenes Postfach entstanden.
    op.execute("UPDATE konto SET bestaetigt_am = angelegt_am "
               "WHERE bestaetigt_am IS NULL")
    # Offene Einmal-Links aus der alten Welt verfallen; ihr Zweck gibt es
    # nicht mehr, und sie gelten ohnehin nur 30 Minuten.
    op.execute("DELETE FROM anmeldelink WHERE verbraucht_am IS NULL")


def downgrade() -> None:
    op.drop_column('anmeldelink', 'passwort_hash')
    op.drop_column('anmeldelink', 'zweck')
    op.drop_column('konto', 'gesperrt_bis')
    op.drop_column('konto', 'fehlversuche')
    op.drop_column('konto', 'bestaetigt_am')
    op.drop_column('konto', 'passwort_hash')
    op.drop_column('konto', 'benutzername')
