"""Add laboratory-owned test and sample-type catalogs.

Revision ID: c91a6e2f4d70
Revises: ab41d96e2358
Create Date: 2026-11-19
"""
from alembic import op
import sqlalchemy as sa


revision = "c91a6e2f4d70"
down_revision = "ab41d96e2358"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "sample_types",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("laboratory_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["laboratory_id"],
            ["laboratories.id"],
            name="fk_sample_types_laboratory_id_laboratories"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "laboratory_id",
            "name",
            name="uq_sample_type_laboratory_name"
        )
    )

    op.create_table(
        "test_catalogs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("laboratory_id", sa.Integer(), nullable=False),
        sa.Column("test_code", sa.String(length=50), nullable=False),
        sa.Column("test_name", sa.String(length=100), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("result_type", sa.String(length=20), nullable=False),
        sa.Column("unit", sa.String(length=50), nullable=True),
        sa.Column("qualitative_values", sa.JSON(), nullable=True),
        sa.Column("reference_min", sa.Float(), nullable=True),
        sa.Column("reference_max", sa.Float(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["laboratory_id"],
            ["laboratories.id"],
            name="fk_test_catalogs_laboratory_id_laboratories"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "laboratory_id",
            "test_code",
            name="uq_test_catalog_laboratory_code"
        )
    )

    with op.batch_alter_table("sample", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("sample_type_id", sa.Integer(), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_sample_sample_type_id_sample_types",
            "sample_types",
            ["sample_type_id"],
            ["id"]
        )

    test_indexes = {
        index["name"]
        for index in sa.inspect(op.get_bind()).get_indexes("test")
    }

    if "ix_test_sample_id" not in test_indexes:
        op.create_index("ix_test_sample_id", "test", ["sample_id"])

    with op.batch_alter_table("test", schema=None) as batch_op:
        batch_op.add_column(sa.Column("catalog_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_test_catalog_id_test_catalogs",
            "test_catalogs",
            ["catalog_id"],
            ["id"]
        )
        batch_op.create_unique_constraint(
            "uq_test_sample_catalog",
            ["sample_id", "catalog_id"]
        )


def downgrade():
    connection = op.get_bind()
    catalog_count = connection.execute(
        sa.text("SELECT COUNT(*) FROM test_catalogs")
    ).scalar_one()
    sample_type_count = connection.execute(
        sa.text("SELECT COUNT(*) FROM sample_types")
    ).scalar_one()

    if catalog_count or sample_type_count:
        raise RuntimeError(
            "Refusing to remove laboratory catalog data during downgrade"
        )

    with op.batch_alter_table("test", schema=None) as batch_op:
        batch_op.drop_constraint(
            "fk_test_catalog_id_test_catalogs",
            type_="foreignkey"
        )
        batch_op.drop_constraint("uq_test_sample_catalog", type_="unique")
        batch_op.drop_column("catalog_id")

    with op.batch_alter_table("sample", schema=None) as batch_op:
        batch_op.drop_constraint(
            "fk_sample_sample_type_id_sample_types",
            type_="foreignkey"
        )
        batch_op.drop_column("sample_type_id")

    op.drop_table("test_catalogs")
    op.drop_table("sample_types")
