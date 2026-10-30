"""Add laboratory ID to patients

Revision ID: 3290fd59deb3
Revises: 64d048d324c1
Create Date: 2026-10-29 13:17:48.633600

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '3290fd59deb3'
down_revision = '64d048d324c1'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('patient', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('laboratory_id', sa.Integer(), nullable=True)
        )

        batch_op.create_foreign_key(
            'fk_patient_laboratory_id',
            'laboratories',
            ['laboratory_id'],
            ['id']
        )


def downgrade():
    with op.batch_alter_table('patient', schema=None) as batch_op:
        batch_op.drop_constraint(
            'fk_patient_laboratory_id',
            type_='foreignkey'
        )

        batch_op.drop_column('laboratory_id')
