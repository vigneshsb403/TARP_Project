"""Initial schema with TimescaleDB hypertables

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enum types
    op.execute("CREATE TYPE userrole AS ENUM ('admin', 'doctor', 'nurse')")
    op.execute("CREATE TYPE staffrole AS ENUM ('doctor', 'nurse', 'technician')")
    op.execute("CREATE TYPE schedulestatus AS ENUM ('draft', 'published', 'archived')")
    op.execute("CREATE TYPE shifttype AS ENUM ('day', 'evening', 'night', 'day_12', 'night_12')")
    op.execute("CREATE TYPE swaprequeststatus AS ENUM ('pending', 'approved', 'rejected', 'cancelled')")

    # Users table
    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('email', sa.String(255), nullable=False),
        sa.Column('password_hash', sa.String(255), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('role', postgresql.ENUM('admin', 'doctor', 'nurse', name='userrole', create_type=False), nullable=False),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True)

    # Departments table
    op.create_table(
        'departments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('abbreviation', sa.String(10), nullable=False),
        sa.Column('type', sa.String(50), nullable=False),
        sa.Column('bed_count', sa.Integer(), default=0),
        sa.Column('nurse_ratio', sa.Float(), default=0.2),
        sa.Column('doctor_ratio', sa.Float(), default=0.1),
        sa.Column('min_staff_day', sa.Integer(), default=2),
        sa.Column('min_staff_night', sa.Integer(), default=1),
        sa.Column('min_nurses_day', sa.Integer(), default=2),
        sa.Column('min_nurses_night', sa.Integer(), default=1),
        sa.Column('min_doctors_day', sa.Integer(), default=1),
        sa.Column('min_doctors_night', sa.Integer(), default=1),
        sa.Column('required_certifications', postgresql.ARRAY(sa.String()), default=[]),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_departments_name', 'departments', ['name'], unique=True)
    op.create_index('ix_departments_abbreviation', 'departments', ['abbreviation'], unique=True)

    # Staff table
    op.create_table(
        'staff',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('employee_id', sa.String(50), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('role', postgresql.ENUM('doctor', 'nurse', 'technician', name='staffrole', create_type=False), nullable=False),
        sa.Column('department_id', sa.Integer(), nullable=False),
        sa.Column('skills', postgresql.ARRAY(sa.String()), default=[]),
        sa.Column('certifications', postgresql.ARRAY(sa.String()), default=[]),
        sa.Column('max_hours_weekly', sa.Integer(), default=48),
        sa.Column('preferences', postgresql.JSONB(), default={}),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.ForeignKeyConstraint(['department_id'], ['departments.id']),
    )
    op.create_index('ix_staff_employee_id', 'staff', ['employee_id'], unique=True)

    # Staff availability table
    op.create_table(
        'staff_availability',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('staff_id', sa.Integer(), nullable=False),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('is_available', sa.Boolean(), default=True),
        sa.Column('reason', sa.String(255), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['staff_id'], ['staff.id']),
    )
    op.create_index('ix_staff_availability_staff_date', 'staff_availability', ['staff_id', 'date'], unique=True)

    # Staff workload table
    op.create_table(
        'staff_workload',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('staff_id', sa.Integer(), nullable=False),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('hours_worked', sa.Float(), default=0),
        sa.Column('shift_intensity', sa.Float(), default=1.0),
        sa.Column('cumulative_hours_7d', sa.Float(), default=0),
        sa.Column('consecutive_days', sa.Integer(), default=0),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['staff_id'], ['staff.id']),
    )

    # Patients table
    op.create_table(
        'patients',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('mrn', sa.String(50), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('department_id', sa.Integer(), nullable=False),
        sa.Column('admission_date', sa.DateTime(), default=sa.func.now()),
        sa.Column('discharge_date', sa.DateTime(), nullable=True),
        sa.Column('diagnosis_codes', postgresql.ARRAY(sa.String()), default=[]),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['department_id'], ['departments.id']),
    )
    op.create_index('ix_patients_mrn', 'patients', ['mrn'], unique=True)

    # Vital signs table (TimescaleDB hypertable)
    op.create_table(
        'vital_signs',
        sa.Column('time', sa.DateTime(), nullable=False),
        sa.Column('patient_id', sa.Integer(), nullable=False),
        sa.Column('hr', sa.Float(), nullable=True),
        sa.Column('sbp', sa.Float(), nullable=True),
        sa.Column('dbp', sa.Float(), nullable=True),
        sa.Column('spo2', sa.Float(), nullable=True),
        sa.Column('rr', sa.Float(), nullable=True),
        sa.Column('temp', sa.Float(), nullable=True),
        sa.Column('gcs', sa.Integer(), nullable=True),
        sa.Column('on_oxygen', sa.Integer(), default=0),
        sa.Column('consciousness', sa.String(20), default='alert'),
        sa.PrimaryKeyConstraint('time', 'patient_id'),
        sa.ForeignKeyConstraint(['patient_id'], ['patients.id']),
    )

    # Convert to TimescaleDB hypertable
    op.execute("SELECT create_hypertable('vital_signs', 'time', if_not_exists => TRUE)")

    # Add compression policy (compress data older than 7 days)
    op.execute("""
        ALTER TABLE vital_signs SET (
            timescaledb.compress,
            timescaledb.compress_segmentby = 'patient_id'
        )
    """)
    op.execute("SELECT add_compression_policy('vital_signs', INTERVAL '7 days', if_not_exists => TRUE)")

    # Add retention policy (drop data older than 90 days)
    op.execute("SELECT add_retention_policy('vital_signs', INTERVAL '90 days', if_not_exists => TRUE)")

    # Acuity scores table (TimescaleDB hypertable)
    op.create_table(
        'acuity_scores',
        sa.Column('time', sa.DateTime(), nullable=False),
        sa.Column('patient_id', sa.Integer(), nullable=False),
        sa.Column('news', sa.Integer(), nullable=True),
        sa.Column('mews', sa.Integer(), nullable=True),
        sa.Column('sofa', sa.Integer(), nullable=True),
        sa.Column('apache', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('time', 'patient_id'),
        sa.ForeignKeyConstraint(['patient_id'], ['patients.id']),
    )

    # Convert to TimescaleDB hypertable
    op.execute("SELECT create_hypertable('acuity_scores', 'time', if_not_exists => TRUE)")
    op.execute("""
        ALTER TABLE acuity_scores SET (
            timescaledb.compress,
            timescaledb.compress_segmentby = 'patient_id'
        )
    """)
    op.execute("SELECT add_compression_policy('acuity_scores', INTERVAL '7 days', if_not_exists => TRUE)")
    op.execute("SELECT add_retention_policy('acuity_scores', INTERVAL '90 days', if_not_exists => TRUE)")

    # Schedules table
    op.create_table(
        'schedules',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('department_id', sa.Integer(), nullable=False),
        sa.Column('start_date', sa.Date(), nullable=False),
        sa.Column('end_date', sa.Date(), nullable=False),
        sa.Column('status', postgresql.ENUM('draft', 'published', 'archived', name='schedulestatus', create_type=False), default='draft'),
        sa.Column('created_by', sa.Integer(), nullable=False),
        sa.Column('published_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['department_id'], ['departments.id']),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
    )

    # Shift assignments table
    op.create_table(
        'shift_assignments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('schedule_id', sa.Integer(), nullable=False),
        sa.Column('staff_id', sa.Integer(), nullable=False),
        sa.Column('shift_date', sa.Date(), nullable=False),
        sa.Column('shift_type', postgresql.ENUM('day', 'evening', 'night', 'day_12', 'night_12', name='shifttype', create_type=False), nullable=False),
        sa.Column('start_time', sa.Time(), nullable=False),
        sa.Column('end_time', sa.Time(), nullable=False),
        sa.Column('department_id', sa.Integer(), nullable=False),
        sa.Column('is_overtime', sa.Integer(), default=0),
        sa.Column('preference_satisfied', sa.Integer(), default=1),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['schedule_id'], ['schedules.id']),
        sa.ForeignKeyConstraint(['staff_id'], ['staff.id']),
        sa.ForeignKeyConstraint(['department_id'], ['departments.id']),
    )
    op.create_index('ix_shift_assignments_schedule_date', 'shift_assignments', ['schedule_id', 'shift_date'])
    op.create_index('ix_shift_assignments_staff_date', 'shift_assignments', ['staff_id', 'shift_date'])

    # Swap requests table
    op.create_table(
        'swap_requests',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('requester_id', sa.Integer(), nullable=False),
        sa.Column('target_assignment_id', sa.Integer(), nullable=False),
        sa.Column('proposed_staff_id', sa.Integer(), nullable=True),
        sa.Column('status', postgresql.ENUM('pending', 'approved', 'rejected', 'cancelled', name='swaprequeststatus', create_type=False), default='pending'),
        sa.Column('reviewed_by', sa.Integer(), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(), nullable=True),
        sa.Column('notes', sa.String(500), nullable=True),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['requester_id'], ['staff.id']),
        sa.ForeignKeyConstraint(['target_assignment_id'], ['shift_assignments.id']),
        sa.ForeignKeyConstraint(['proposed_staff_id'], ['staff.id']),
        sa.ForeignKeyConstraint(['reviewed_by'], ['users.id']),
    )

    # Demand forecasts table (TimescaleDB hypertable)
    op.create_table(
        'demand_forecasts',
        sa.Column('time', sa.DateTime(), nullable=False),
        sa.Column('department_id', sa.Integer(), nullable=False),
        sa.Column('predicted_admissions', sa.Float(), nullable=False),
        sa.Column('predicted_acuity_avg', sa.Float(), nullable=False),
        sa.Column('confidence_lower', sa.Float(), nullable=False),
        sa.Column('confidence_upper', sa.Float(), nullable=False),
        sa.Column('confidence_25', sa.Float(), nullable=True),
        sa.Column('confidence_75', sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint('time', 'department_id'),
        sa.ForeignKeyConstraint(['department_id'], ['departments.id']),
    )

    op.execute("SELECT create_hypertable('demand_forecasts', 'time', if_not_exists => TRUE)")

    # Staffing recommendations table
    op.create_table(
        'staffing_recommendations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('department_id', sa.Integer(), nullable=False),
        sa.Column('timestamp', sa.DateTime(), default=sa.func.now()),
        sa.Column('recommended_nurses', sa.Integer(), nullable=False),
        sa.Column('recommended_doctors', sa.Integer(), nullable=False),
        sa.Column('current_nurses', sa.Integer(), nullable=True),
        sa.Column('current_doctors', sa.Integer(), nullable=True),
        sa.Column('nurse_gap', sa.Integer(), nullable=True),
        sa.Column('doctor_gap', sa.Integer(), nullable=True),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('confidence_score', sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['department_id'], ['departments.id']),
    )


def downgrade() -> None:
    # Drop all tables in reverse order
    op.drop_table('staffing_recommendations')
    op.drop_table('demand_forecasts')
    op.drop_table('swap_requests')
    op.drop_table('shift_assignments')
    op.drop_table('schedules')
    op.drop_table('acuity_scores')
    op.drop_table('vital_signs')
    op.drop_table('patients')
    op.drop_table('staff_workload')
    op.drop_table('staff_availability')
    op.drop_table('staff')
    op.drop_table('departments')
    op.drop_table('users')

    # Drop enum types
    op.execute("DROP TYPE IF EXISTS swaprequeststatus")
    op.execute("DROP TYPE IF EXISTS shifttype")
    op.execute("DROP TYPE IF EXISTS schedulestatus")
    op.execute("DROP TYPE IF EXISTS staffrole")
    op.execute("DROP TYPE IF EXISTS userrole")
