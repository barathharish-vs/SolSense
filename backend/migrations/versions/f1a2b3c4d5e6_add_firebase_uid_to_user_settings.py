"""Add firebase_uid to user_settings for Firebase UID-based user isolation.

Revision ID: f1a2b3c4d5e6
Revises: e3d6054e6128
Create Date: 2026-12-21
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f1a2b3c4d5e6'
down_revision = 'e3d6054e6128'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user_settings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('firebase_uid', sa.String(length=128), nullable=True))
        batch_op.create_index('ix_user_settings_firebase_uid', ['firebase_uid'], unique=True)


def downgrade():
    with op.batch_alter_table('user_settings', schema=None) as batch_op:
        batch_op.drop_index('ix_user_settings_firebase_uid')
        batch_op.drop_column('firebase_uid')
