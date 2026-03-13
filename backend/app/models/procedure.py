from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from app.core.database import Base


class ProcedureType(str, PyEnum):
    surgery = "surgery"
    dialysis = "dialysis"
    chemotherapy = "chemotherapy"
    cath_lab = "cath_lab"
    clinic = "clinic"
    endoscopy = "endoscopy"


class ProcedureStatus(str, PyEnum):
    scheduled = "scheduled"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"


class MedicalProcedure(Base):
    __tablename__ = "medical_procedures"

    id = Column(Integer, primary_key=True, index=True)
    type = Column(String(50), nullable=False)
    name = Column(String(200), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    scheduled_time = Column(DateTime, nullable=False)
    duration_minutes = Column(Integer, nullable=False, default=60)
    status = Column(String(50), nullable=False, default=ProcedureStatus.scheduled)
    # Array of {role, count, certifications}
    required_staff = Column(JSONB, default=[])
    notes = Column(Text, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    department = relationship("Department", backref="procedures")
    creator = relationship("User", backref="created_procedures")

    def __repr__(self):
        return f"<MedicalProcedure {self.type}: {self.name}>"
