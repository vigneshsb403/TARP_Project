from datetime import datetime, date, time
from enum import Enum

from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    Date,
    Time,
    ForeignKey,
    Enum as SQLEnum,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class ScheduleStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class ShiftType(str, Enum):
    DAY = "day"
    EVENING = "evening"
    NIGHT = "night"
    DAY_12 = "day_12"
    NIGHT_12 = "night_12"


class SwapRequestStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class Schedule(Base):
    __tablename__ = "schedules"

    id = Column(Integer, primary_key=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    status = Column(SQLEnum(ScheduleStatus), default=ScheduleStatus.DRAFT)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    published_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    department = relationship("Department", back_populates="schedules")
    assignments = relationship("ShiftAssignment", back_populates="schedule")

    def __repr__(self):
        return f"<Schedule {self.id}: {self.start_date} to {self.end_date}>"


class ShiftAssignment(Base):
    __tablename__ = "shift_assignments"

    id = Column(Integer, primary_key=True, index=True)
    schedule_id = Column(Integer, ForeignKey("schedules.id"), nullable=False)
    staff_id = Column(Integer, ForeignKey("staff.id"), nullable=False)
    shift_date = Column(Date, nullable=False)
    shift_type = Column(SQLEnum(ShiftType), nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)

    # Optimization metadata
    is_overtime = Column(Integer, default=0)
    preference_satisfied = Column(Integer, default=1)  # 1 = yes, 0 = no

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    schedule = relationship("Schedule", back_populates="assignments")
    staff = relationship("Staff", back_populates="shift_assignments")
    swap_requests = relationship("SwapRequest", back_populates="target_assignment")

    def __repr__(self):
        return f"<ShiftAssignment {self.staff_id} on {self.shift_date} {self.shift_type}>"


class SwapRequest(Base):
    __tablename__ = "swap_requests"

    id = Column(Integer, primary_key=True, index=True)
    requester_id = Column(Integer, ForeignKey("staff.id"), nullable=False)
    target_assignment_id = Column(Integer, ForeignKey("shift_assignments.id"), nullable=False)
    proposed_staff_id = Column(Integer, ForeignKey("staff.id"), nullable=True)
    status = Column(SQLEnum(SwapRequestStatus), default=SwapRequestStatus.PENDING)
    reviewed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    notes = Column(String(500), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    target_assignment = relationship("ShiftAssignment", back_populates="swap_requests")

    def __repr__(self):
        return f"<SwapRequest {self.id}: {self.status}>"
