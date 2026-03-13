"""Add beds table

Revision ID: 003
Revises: 002
Create Date: 2026-02-23 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "beds",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "department_id",
            sa.Integer(),
            sa.ForeignKey("departments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("label", sa.String(20), nullable=False),
        sa.Column(
            "staff_id",
            sa.Integer(),
            sa.ForeignKey("staff.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "patient_id",
            sa.Integer(),
            sa.ForeignKey("patients.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
        ),
    )
    op.create_index("ix_beds_department_id", "beds", ["department_id"])
    op.create_index("ix_beds_staff_id", "beds", ["staff_id"])
    op.create_index("ix_beds_patient_id", "beds", ["patient_id"])


def downgrade() -> None:
    op.drop_index("ix_beds_patient_id", table_name="beds")
    op.drop_index("ix_beds_staff_id", table_name="beds")
    op.drop_index("ix_beds_department_id", table_name="beds")
    op.drop_table("beds")
