from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship

from app.core.database import Base


class OnCallStatus(str, PyEnum):
    scheduled = "scheduled"
    called_in = "called_in"
    released = "released"
    cancelled = "cancelled"


class OnCallRoster(Base):
    __tablename__ = "on_call_roster"

    id = Column(Integer, primary_key=True, index=True)
    staff_id = Column(Integer, ForeignKey("staff.id"), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    status = Column(String(50), nullable=False, default=OnCallStatus.scheduled)
    # Response window in minutes (pulled from dept config at creation time)
    response_window_minutes = Column(Integer, nullable=False, default=30)
    notes = Column(Text, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    staff = relationship("Staff", backref="on_call_slots")
    department = relationship("Department", backref="on_call_roster")
    creator = relationship("User", backref="created_on_call_slots")

    def __repr__(self):
        return f"<OnCallRoster staff={self.staff_id} dept={self.department_id}>"
