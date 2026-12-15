"""Baseline existing 6-table schema

Revision ID: d83a272647aa
Revises: 
Create Date: 2026-12-15 18:45:27.768511

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd83a272647aa'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Empty baseline: represents the existing 6-table schema already present in solsense_db.
    pass


def downgrade():
    # Empty baseline downgrade.
    pass
