"""Add farm and flock to registrations

Revision ID: 5cd739c9427c
Revises: b1db3dc4ccbf
Create Date: 2026-11-02 19:26:51.770068

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '5cd739c9427c'
down_revision = 'b1db3dc4ccbf'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('registrations', schema=None) as batch_op:

        batch_op.add_column(
            sa.Column('farm_id', sa.Integer(), nullable=True)
        )

        batch_op.add_column(
            sa.Column('flock_id', sa.Integer(), nullable=True)
        )

        batch_op.create_index(
            'ix_registrations_farm_id',
            ['farm_id'],
            unique=False
        )

        batch_op.create_index(
            'ix_registrations_flock_id',
            ['flock_id'],
            unique=False
        )

        batch_op.create_foreign_key(
            'fk_registrations_farm_id',
            'farms',
            ['farm_id'],
            ['id']
        )

        batch_op.create_foreign_key(
            'fk_registrations_flock_id',
            'flocks',
            ['flock_id'],
            ['id']
        )


def downgrade():
    with op.batch_alter_table('registrations', schema=None) as batch_op:

        batch_op.drop_constraint(
            'fk_registrations_flock_id',
            type_='foreignkey'
        )

        batch_op.drop_constraint(
            'fk_registrations_farm_id',
            type_='foreignkey'
        )

        batch_op.drop_index('ix_registrations_flock_id')
        batch_op.drop_index('ix_registrations_farm_id')

        batch_op.drop_column('flock_id')
        batch_op.drop_column('farm_id')

    # ### end Alembic commands ###
