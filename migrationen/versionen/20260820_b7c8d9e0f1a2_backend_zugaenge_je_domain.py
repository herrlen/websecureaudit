"""Backend-Zugänge je Domain

Nimmt die hinterlegten Zugangsdaten zu WordPress und Shopify auf. Das
Geheimnis steht ausschliesslich verschluesselt in `geheim_chiffre`; der
Schluessel dazu liegt in der Umgebung (`ZUGANG_SCHLUESSEL`) und damit an
einem anderen Ort als die Daten.

`benutzer` bleibt im Klartext: Ein Benutzername oder eine Shopdomain ist
kein Geheimnis, und im Fehlerfall muss sichtbar sein, mit welchem Konto es
versucht wurde.

Revision: b7c8d9e0f1a2
Vorgaenger: a1b2c3d4e5f6
Erstellt: 2026-08-20
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'b7c8d9e0f1a2'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'zugang',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('domain_id', sa.BigInteger(), nullable=False),
        sa.Column('art', sa.String(length=30), nullable=False),
        sa.Column('benutzer', sa.String(length=255), nullable=False),
        sa.Column('geheim_chiffre', sa.Text(), nullable=False),
        sa.Column('angelegt_am', sa.DateTime(), nullable=False),
        sa.Column('geaendert_am', sa.DateTime(), nullable=False),
        sa.Column('zuletzt_geprueft_am', sa.DateTime(), nullable=True),
        sa.Column('letzter_status', sa.String(length=20), nullable=True),
        sa.Column('letzte_meldung', sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(['domain_id'], ['domain.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('domain_id', name='uq_zugang_domain'),
    )


def downgrade() -> None:
    op.drop_table('zugang')
