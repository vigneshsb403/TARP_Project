from datetime import datetime

from sqlalchemy import Column, Integer, String, Float, DateTime
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import relationship

from app.core.database import Base


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    abbreviation = Column(String(10), unique=True, nullable=False)
    type = Column(String(50), nullable=False)  # icu, emergency, general_ward, etc.

    # Capacity
    bed_count = Column(Integer, default=0)

    # Staffing ratios (staff per patient)
    nurse_ratio = Column(Float, default=0.2)  # 1:5 = 0.2
    doctor_ratio = Column(Float, default=0.1)  # 1:10 = 0.1

    # Minimum staffing requirements
    min_staff_day = Column(Integer, default=2)
    min_staff_night = Column(Integer, default=1)
    min_nurses_day = Column(Integer, default=2)
    min_nurses_night = Column(Integer, default=1)
    min_doctors_day = Column(Integer, default=1)
    min_doctors_night = Column(Integer, default=1)

    # Required certifications for this department
    required_certifications = Column(ARRAY(String), default=[])

    # On-call response window in minutes (per department)
    on_call_response_window_minutes = Column(Integer, default=30)

    # On-call response window (minutes) for this department
    on_call_response_window_minutes = Column(Integer, default=30)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    staff = relationship("Staff", back_populates="department")
    patients = relationship("Patient", back_populates="department")
    schedules = relationship("Schedule", back_populates="department")
    demand_forecasts = relationship("DemandForecast", back_populates="department")
    staffing_recommendations = relationship("StaffingRecommendation", back_populates="department")
    beds = relationship("Bed", back_populates="department")

    def __repr__(self):
        return f"<Department {self.abbreviation}: {self.name}>"
