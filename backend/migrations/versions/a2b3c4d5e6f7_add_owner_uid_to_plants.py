"""Add nullable owner_uid column and index to plants table.

Revision ID: a2b3c4d5e6f7
Revises: f1a2b3c4d5e6
Create Date: 2026-12-21
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a2b3c4d5e6f7'
down_revision = 'f1a2b3c4d5e6'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('plants', schema=None) as batch_op:
        batch_op.add_column(sa.Column('owner_uid', sa.String(length=128), nullable=True))
        batch_op.create_index('ix_plants_owner_uid', ['owner_uid'], unique=False)


def downgrade():
    with op.batch_alter_table('plants', schema=None) as batch_op:
        batch_op.drop_index('ix_plants_owner_uid')
        batch_op.drop_column('owner_uid')
