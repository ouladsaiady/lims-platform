"""link samples to registrations

Revision ID: b1db3dc4ccbf
Revises: 69c28ee71f50
Create Date: 2026-11-02 18:05:34.559327

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision = 'b1db3dc4ccbf'
down_revision = '69c28ee71f50'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("sample", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("registration_id", sa.Integer(), nullable=True)
        )

        batch_op.alter_column(
            "order_id",
            existing_type=mysql.INTEGER(),
            nullable=True
        )

        batch_op.create_foreign_key(
            "fk_sample_registration_id",
            "registrations",
            ["registration_id"],
            ["id"]
        )

        batch_op.create_check_constraint(
            "ck_sample_exactly_one_parent",
            "(order_id IS NOT NULL AND registration_id IS NULL) "
            "OR (order_id IS NULL AND registration_id IS NOT NULL)"
        )


def downgrade():
    with op.batch_alter_table("sample", schema=None) as batch_op:
        batch_op.drop_constraint(
            "ck_sample_exactly_one_parent",
            type_="check"
        )

        batch_op.drop_constraint(
            "fk_sample_registration_id",
            type_="foreignkey"
        )

        batch_op.alter_column(
            "order_id",
            existing_type=mysql.INTEGER(),
            nullable=False
        )

        batch_op.drop_column("registration_id")

    # ### end Alembic commands ###
