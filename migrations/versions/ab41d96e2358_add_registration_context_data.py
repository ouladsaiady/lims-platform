"""Add extensible context data to registrations.

Revision ID: ab41d96e2358
Revises: f9db1385fda4
Create Date: 2026-11-18
"""
from alembic import op
import sqlalchemy as sa


revision = "ab41d96e2358"
down_revision = "f9db1385fda4"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("registrations", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("context_data", sa.JSON(), nullable=True)
        )


def downgrade():
    with op.batch_alter_table("registrations", schema=None) as batch_op:
        batch_op.drop_column("context_data")
