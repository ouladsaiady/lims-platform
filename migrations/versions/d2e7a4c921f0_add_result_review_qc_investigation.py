"""Add result interpretation, review, quality control, and investigations.

Revision ID: d2e7a4c921f0
Revises: c91a6e2f4d70
Create Date: 2026-11-27
"""
from alembic import op
import sqlalchemy as sa


revision = "d2e7a4c921f0"
down_revision = "c91a6e2f4d70"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("test_catalogs") as batch_op:
        batch_op.add_column(sa.Column("method", sa.String(length=150)))
        batch_op.add_column(sa.Column("qualitative_interpretations", sa.JSON()))
        batch_op.add_column(sa.Column("critical_min", sa.Float()))
        batch_op.add_column(sa.Column("critical_max", sa.Float()))

    with op.batch_alter_table("result") as batch_op:
        batch_op.add_column(sa.Column("abnormal_flag", sa.String(length=20)))
        batch_op.add_column(sa.Column("interpretation", sa.String(length=100)))
        batch_op.add_column(
            sa.Column("is_critical", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(sa.Column("reference_min_snapshot", sa.Float()))
        batch_op.add_column(sa.Column("reference_max_snapshot", sa.Float()))
        batch_op.add_column(sa.Column("critical_min_snapshot", sa.Float()))
        batch_op.add_column(sa.Column("critical_max_snapshot", sa.Float()))
        batch_op.add_column(sa.Column("method_snapshot", sa.String(length=150)))
        batch_op.add_column(sa.Column("result_type_snapshot", sa.String(length=20)))
        batch_op.add_column(sa.Column("qualitative_interpretations_snapshot", sa.JSON()))
        batch_op.add_column(sa.Column("qualitative_values_snapshot", sa.JSON()))
        batch_op.add_column(sa.Column("reviewed_by", sa.Integer()))
        batch_op.add_column(sa.Column("reviewed_at", sa.DateTime(timezone=True)))
        batch_op.add_column(sa.Column("released_by", sa.Integer()))
        batch_op.add_column(sa.Column("released_at", sa.DateTime(timezone=True)))
        batch_op.add_column(sa.Column("rejection_reason", sa.Text()))
        batch_op.add_column(sa.Column("correction_reason", sa.Text()))
        batch_op.create_foreign_key(
            "fk_result_reviewed_by_users", "users", ["reviewed_by"], ["id"]
        )
        batch_op.create_foreign_key(
            "fk_result_released_by_users", "users", ["released_by"], ["id"]
        )
    with op.batch_alter_table("registrations") as batch_op:
        batch_op.add_column(sa.Column("suspected_diseases", sa.JSON()))
        batch_op.add_column(sa.Column("investigation_notes", sa.Text()))
        batch_op.add_column(sa.Column("preliminary_findings", sa.Text()))
        batch_op.add_column(sa.Column("final_conclusion", sa.Text()))

    with op.batch_alter_table("order") as batch_op:
        batch_op.add_column(sa.Column("suspected_diseases", sa.JSON()))
        batch_op.add_column(sa.Column("investigation_notes", sa.Text()))
        batch_op.add_column(sa.Column("preliminary_findings", sa.Text()))
        batch_op.add_column(sa.Column("final_conclusion", sa.Text()))

    op.create_table(
        "quality_control_configurations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("laboratory_id", sa.Integer(), nullable=False),
        sa.Column("catalog_id", sa.Integer(), nullable=True),
        sa.Column("method", sa.String(length=150), nullable=True),
        sa.Column("control_type", sa.String(length=30), nullable=False),
        sa.Column("expected_value", sa.String(length=100), nullable=False),
        sa.Column("tolerance", sa.Float(), nullable=True),
        sa.Column(
            "validity_hours",
            sa.Integer(),
            nullable=False,
            server_default="24"
        ),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_required", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "catalog_id IS NOT NULL OR method IS NOT NULL",
            name="ck_qc_configuration_target"
        ),
        sa.ForeignKeyConstraint(
            ["laboratory_id"], ["laboratories.id"],
            name="fk_qc_configuration_laboratory"
        ),
        sa.ForeignKeyConstraint(
            ["catalog_id"], ["test_catalogs.id"],
            name="fk_qc_configuration_catalog"
        ),
        sa.PrimaryKeyConstraint("id")
    )
    op.create_index(
        "ix_quality_control_configurations_laboratory_id",
        "quality_control_configurations",
        ["laboratory_id"]
    )

    op.create_table(
        "quality_control_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("laboratory_id", sa.Integer(), nullable=False),
        sa.Column("configuration_id", sa.Integer(), nullable=False),
        sa.Column("test_id", sa.Integer(), nullable=False),
        sa.Column("expected_value_snapshot", sa.String(length=100), nullable=False),
        sa.Column("tolerance_snapshot", sa.Float(), nullable=True),
        sa.Column(
            "configuration_version_snapshot",
            sa.Integer(),
            nullable=False,
            server_default="1"
        ),
        sa.Column("observed_value", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("operator_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["laboratory_id"], ["laboratories.id"],
            name="fk_qc_record_laboratory"
        ),
        sa.ForeignKeyConstraint(
            ["configuration_id"], ["quality_control_configurations.id"],
            name="fk_qc_record_configuration"
        ),
        sa.ForeignKeyConstraint(["test_id"], ["test.id"], name="fk_qc_record_test"),
        sa.ForeignKeyConstraint(["operator_id"], ["users.id"], name="fk_qc_record_operator"),
        sa.PrimaryKeyConstraint("id")
    )
    op.create_index(
        "ix_quality_control_records_laboratory_id",
        "quality_control_records",
        ["laboratory_id"]
    )

    op.create_table(
        "investigation_updates",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("registration_id", sa.Integer(), nullable=True),
        sa.Column("order_id", sa.Integer(), nullable=True),
        sa.Column("laboratory_id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=False),
        sa.Column("suspected_diseases", sa.JSON(), nullable=True),
        sa.Column("investigation_notes", sa.Text(), nullable=True),
        sa.Column("preliminary_findings", sa.Text(), nullable=True),
        sa.Column("final_conclusion", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(registration_id IS NOT NULL AND order_id IS NULL) OR "
            "(registration_id IS NULL AND order_id IS NOT NULL)",
            name="ck_investigation_update_exactly_one_parent"
        ),
        sa.ForeignKeyConstraint(
            ["registration_id"], ["registrations.id"],
            name="fk_investigation_update_registration"
        ),
        sa.ForeignKeyConstraint(
            ["order_id"], ["order.id"],
            name="fk_investigation_update_order"
        ),
        sa.ForeignKeyConstraint(
            ["laboratory_id"], ["laboratories.id"],
            name="fk_investigation_update_laboratory"
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"],
            name="fk_investigation_update_actor"
        ),
        sa.PrimaryKeyConstraint("id")
    )
    op.create_index(
        "ix_investigation_updates_registration_id",
        "investigation_updates",
        ["registration_id"]
    )
    op.create_index(
        "ix_investigation_updates_order_id",
        "investigation_updates",
        ["order_id"]
    )
    op.create_index(
        "ix_investigation_updates_laboratory_id",
        "investigation_updates",
        ["laboratory_id"]
    )


def downgrade():
    op.drop_index(
        "ix_investigation_updates_order_id",
        table_name="investigation_updates"
    )
    op.drop_index(
        "ix_investigation_updates_laboratory_id",
        table_name="investigation_updates"
    )
    op.drop_index(
        "ix_investigation_updates_registration_id",
        table_name="investigation_updates"
    )
    op.drop_table("investigation_updates")
    op.drop_index(
        "ix_quality_control_records_laboratory_id",
        table_name="quality_control_records"
    )
    op.drop_table("quality_control_records")
    op.drop_index(
        "ix_quality_control_configurations_laboratory_id",
        table_name="quality_control_configurations"
    )
    op.drop_table("quality_control_configurations")
    with op.batch_alter_table("registrations") as batch_op:
        batch_op.drop_column("final_conclusion")
        batch_op.drop_column("preliminary_findings")
        batch_op.drop_column("investigation_notes")
        batch_op.drop_column("suspected_diseases")
    with op.batch_alter_table("order") as batch_op:
        batch_op.drop_column("final_conclusion")
        batch_op.drop_column("preliminary_findings")
        batch_op.drop_column("investigation_notes")
        batch_op.drop_column("suspected_diseases")
    with op.batch_alter_table("result") as batch_op:
        batch_op.drop_constraint("fk_result_released_by_users", type_="foreignkey")
        batch_op.drop_constraint("fk_result_reviewed_by_users", type_="foreignkey")
        batch_op.drop_column("correction_reason")
        batch_op.drop_column("rejection_reason")
        batch_op.drop_column("released_at")
        batch_op.drop_column("released_by")
        batch_op.drop_column("reviewed_at")
        batch_op.drop_column("reviewed_by")
        batch_op.drop_column("qualitative_interpretations_snapshot")
        batch_op.drop_column("qualitative_values_snapshot")
        batch_op.drop_column("result_type_snapshot")
        batch_op.drop_column("method_snapshot")
        batch_op.drop_column("critical_max_snapshot")
        batch_op.drop_column("critical_min_snapshot")
        batch_op.drop_column("reference_max_snapshot")
        batch_op.drop_column("reference_min_snapshot")
        batch_op.drop_column("is_critical")
        batch_op.drop_column("interpretation")
        batch_op.drop_column("abnormal_flag")
    with op.batch_alter_table("test_catalogs") as batch_op:
        batch_op.drop_column("critical_max")
        batch_op.drop_column("critical_min")
        batch_op.drop_column("qualitative_interpretations")
        batch_op.drop_column("method")
