"""Add missing features: procedures, outbreaks, EWS config, on-call roster

Revision ID: 002
Revises: 001
Create Date: 2026-02-22 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers
revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── medical_procedures ─────────────────────────────────────────────────
    op.create_table(
        "medical_procedures",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("type", sa.String(50), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column(
            "department_id",
            sa.Integer(),
            sa.ForeignKey("departments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("scheduled_time", sa.DateTime(), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("status", sa.String(50), nullable=False, server_default="scheduled"),
        sa.Column("required_staff", JSONB(), server_default="[]"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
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
    op.create_index("ix_medical_procedures_department_id", "medical_procedures", ["department_id"])
    op.create_index("ix_medical_procedures_scheduled_time", "medical_procedures", ["scheduled_time"])
    op.create_index("ix_medical_procedures_status", "medical_procedures", ["status"])

    # ── infection_outbreaks ────────────────────────────────────────────────
    op.create_table(
        "infection_outbreaks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "department_id",
            sa.Integer(),
            sa.ForeignKey("departments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("pathogen", sa.String(200), nullable=False),
        sa.Column("severity", sa.String(50), nullable=False, server_default="low"),
        sa.Column("status", sa.String(50), nullable=False, server_default="active"),
        sa.Column("start_time", sa.DateTime(), nullable=False),
        sa.Column("end_time", sa.DateTime(), nullable=True),
        sa.Column("acuity_multiplier", sa.Float(), nullable=False, server_default="1.2"),
        sa.Column("staffing_floor_multiplier", sa.Float(), nullable=False, server_default="1.3"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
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
    op.create_index("ix_infection_outbreaks_department_id", "infection_outbreaks", ["department_id"])
    op.create_index("ix_infection_outbreaks_status", "infection_outbreaks", ["status"])

    # ── ews_configs ────────────────────────────────────────────────────────
    op.create_table(
        "ews_configs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("parameter", sa.String(50), unique=True, nullable=False),
        sa.Column("normal_min", sa.Float(), nullable=True),
        sa.Column("normal_max", sa.Float(), nullable=True),
        sa.Column("mild_low_min", sa.Float(), nullable=True),
        sa.Column("mild_low_max", sa.Float(), nullable=True),
        sa.Column("mild_high_min", sa.Float(), nullable=True),
        sa.Column("mild_high_max", sa.Float(), nullable=True),
        sa.Column("mild_points", sa.Integer(), server_default="1"),
        sa.Column("moderate_low_min", sa.Float(), nullable=True),
        sa.Column("moderate_low_max", sa.Float(), nullable=True),
        sa.Column("moderate_high_min", sa.Float(), nullable=True),
        sa.Column("moderate_high_max", sa.Float(), nullable=True),
        sa.Column("moderate_points", sa.Integer(), server_default="2"),
        sa.Column("severe_low_max", sa.Float(), nullable=True),
        sa.Column("severe_high_min", sa.Float(), nullable=True),
        sa.Column("severe_points", sa.Integer(), server_default="3"),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
        ),
    )

    # ── on_call_roster ─────────────────────────────────────────────────────
    op.create_table(
        "on_call_roster",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "staff_id",
            sa.Integer(),
            sa.ForeignKey("staff.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "department_id",
            sa.Integer(),
            sa.ForeignKey("departments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("start_time", sa.DateTime(), nullable=False),
        sa.Column("end_time", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="scheduled"),
        sa.Column("response_window_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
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
    op.create_index("ix_on_call_roster_staff_id", "on_call_roster", ["staff_id"])
    op.create_index("ix_on_call_roster_department_id", "on_call_roster", ["department_id"])
    op.create_index("ix_on_call_roster_start_time", "on_call_roster", ["start_time"])

    # ── departments: add on_call_response_window_minutes ──────────────────
    op.add_column(
        "departments",
        sa.Column(
            "on_call_response_window_minutes",
            sa.Integer(),
            nullable=False,
            server_default="30",
        ),
    )

    # ── Seed default EWS parameter rows ───────────────────────────────────
    # Standard clinical thresholds (NEWS2 based)
    op.execute("""
        INSERT INTO ews_configs
            (parameter, normal_min, normal_max,
             mild_low_min, mild_low_max, mild_high_min, mild_high_max, mild_points,
             moderate_low_min, moderate_low_max, moderate_high_min, moderate_high_max, moderate_points,
             severe_low_max, severe_high_min, severe_points,
             is_active)
        VALUES
            -- Heart rate (bpm)
            ('hr', 51, 90,
             41, 50, 91, 110, 1,
             NULL, NULL, 111, 130, 2,
             40, 131, 3,
             true),
            -- Systolic BP (mmHg)
            ('sbp', 111, 219,
             101, 110, NULL, NULL, 1,
             91, 100, NULL, NULL, 2,
             90, 220, 3,
             true),
            -- Respiratory rate (breaths/min)
            ('rr', 12, 20,
             9, 11, 21, 24, 1,
             NULL, NULL, 25, 29, 2,
             8, 30, 3,
             true),
            -- Temperature (°C)
            ('temp', 36.1, 38.0,
             35.1, 36.0, 38.1, 39.0, 1,
             NULL, NULL, 39.1, 40.0, 2,
             35.0, 40.1, 3,
             true),
            -- SpO2 (%)
            ('spo2', 96, 100,
             94, 95, NULL, NULL, 1,
             92, 93, NULL, NULL, 2,
             91, NULL, 3,
             true),
            -- Consciousness (AVPU mapped to numeric: alert=0, voice=1, pain=2, unresponsive=3)
            ('consciousness', 0, 0,
             NULL, NULL, NULL, NULL, 0,
             NULL, NULL, NULL, NULL, 0,
             NULL, 1, 3,
             true)
        ON CONFLICT (parameter) DO NOTHING;
    """)


def downgrade() -> None:
    op.drop_column("departments", "on_call_response_window_minutes")
    op.drop_table("on_call_roster")
    op.drop_table("ews_configs")
    op.drop_table("infection_outbreaks")
    op.drop_table("medical_procedures")
