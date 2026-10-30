"""Add laboratory ID to users

Revision ID: 64d048d324c1
Revises: bafcba3e8954
Create Date: 2026-10-29 13:01:24.249735

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '64d048d324c1'
down_revision = 'bafcba3e8954'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('laboratory_id', sa.Integer(), nullable=True)
        )

        batch_op.create_foreign_key(
            'fk_users_laboratory_id',
            'laboratories',
            ['laboratory_id'],
            ['id']
        )


def downgrade():
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_constraint(
            'fk_users_laboratory_id',
            type_='foreignkey'
        )

        batch_op.drop_column('laboratory_id')

  
