from datetime import datetime, date
from enum import Enum

from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    Date,
    ForeignKey,
    Float,
    Text,
    Enum as SQLEnum,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import relationship

from app.core.database import Base


class StaffRole(str, Enum):
    DOCTOR = "doctor"
    NURSE = "nurse"
    TECHNICIAN = "technician"


class Staff(Base):
    __tablename__ = "staff"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, unique=True)
    employee_id = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    role = Column(SQLEnum(StaffRole), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)

    # Skills and certifications stored as arrays
    skills = Column(ARRAY(String), default=[])
    certifications = Column(ARRAY(String), default=[])

    # Work constraints
    max_hours_weekly = Column(Integer, default=48)

    # Preferences stored as JSONB
    # Structure: {
    #   "shift_preferences": [{"day": "monday", "shift": "day", "priority": "strong"}],
    #   "day_off_preferences": ["saturday", "sunday"],
    #   "notes": "..."
    # }
    preferences = Column(JSONB, default={})

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="staff")
    department = relationship("Department", back_populates="staff")
    availabilities = relationship("StaffAvailability", back_populates="staff")
    shift_assignments = relationship("ShiftAssignment", back_populates="staff")
    workload_records = relationship("StaffWorkload", back_populates="staff")

    def __repr__(self):
        return f"<Staff {self.employee_id}: {self.name}>"


class StaffAvailability(Base):
    __tablename__ = "staff_availability"

    id = Column(Integer, primary_key=True, index=True)
    staff_id = Column(Integer, ForeignKey("staff.id"), nullable=False)
    date = Column(Date, nullable=False)
    is_available = Column(Boolean, default=True)
    reason = Column(String(255), nullable=True)

    # Relationships
    staff = relationship("Staff", back_populates="availabilities")

    __table_args__ = (
        # Unique constraint on staff_id + date
        {"sqlite_autoincrement": True},
    )


class StaffWorkload(Base):
    __tablename__ = "staff_workload"

    id = Column(Integer, primary_key=True, index=True)
    staff_id = Column(Integer, ForeignKey("staff.id"), nullable=False)
    date = Column(Date, nullable=False)
    hours_worked = Column(Float, default=0)
    shift_intensity = Column(Float, default=1.0)  # Multiplier based on department/acuity
    cumulative_hours_7d = Column(Float, default=0)  # Rolling 7-day total
    consecutive_days = Column(Integer, default=0)

    # Relationships
    staff = relationship("Staff", back_populates="workload_records")
