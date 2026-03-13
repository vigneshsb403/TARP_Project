from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Float, Text
from sqlalchemy.orm import relationship

from app.core.database import Base


class OutbreakSeverity(str, PyEnum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class OutbreakStatus(str, PyEnum):
    active = "active"
    monitoring = "monitoring"
    resolved = "resolved"


class InfectionOutbreak(Base):
    __tablename__ = "infection_outbreaks"

    id = Column(Integer, primary_key=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    pathogen = Column(String(200), nullable=False)
    severity = Column(String(50), nullable=False, default=OutbreakSeverity.low)
    status = Column(String(50), nullable=False, default=OutbreakStatus.active)
    start_time = Column(DateTime, nullable=False, default=datetime.utcnow)
    end_time = Column(DateTime, nullable=True)
    acuity_multiplier = Column(Float, nullable=False, default=1.2)
    staffing_floor_multiplier = Column(Float, nullable=False, default=1.3)
    notes = Column(Text, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    department = relationship("Department", backref="outbreaks")
    creator = relationship("User", backref="created_outbreaks")

    def __repr__(self):
        return f"<InfectionOutbreak {self.pathogen} @ dept {self.department_id}>"
