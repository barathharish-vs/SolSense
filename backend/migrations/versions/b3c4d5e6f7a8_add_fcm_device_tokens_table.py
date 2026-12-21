"""Add fcm_device_tokens table for multi-device push notification registration.

Revision ID: b3c4d5e6f7a8
Revises: a2b3c4d5e6f7
Create Date: 2026-12-21
"""
from alembic import op
import sqlalchemy as sa


revision = 'b3c4d5e6f7a8'
down_revision = 'a2b3c4d5e6f7'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'fcm_device_tokens',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('firebase_uid', sa.String(length=128), nullable=False),
        sa.Column('token', sa.String(length=512), nullable=False),
        sa.Column('device_label', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token'),
    )
    op.create_index('ix_fcm_device_tokens_firebase_uid', 'fcm_device_tokens', ['firebase_uid'], unique=False)


def downgrade():
    op.drop_index('ix_fcm_device_tokens_firebase_uid', table_name='fcm_device_tokens')
    op.drop_table('fcm_device_tokens')
