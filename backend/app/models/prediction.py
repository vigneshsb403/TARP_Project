from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Float, Text
from sqlalchemy.orm import relationship

from app.core.database import Base


class DemandForecast(Base):
    """
    Demand forecasts time-series data.
    This table will be converted to a TimescaleDB hypertable.
    """
    __tablename__ = "demand_forecasts"

    time = Column(DateTime, primary_key=True, default=datetime.utcnow)
    department_id = Column(Integer, ForeignKey("departments.id"), primary_key=True)

    # Predictions
    predicted_admissions = Column(Float, nullable=False)
    predicted_acuity_avg = Column(Float, nullable=False)

    # Confidence intervals (fan chart data)
    confidence_lower = Column(Float, nullable=False)  # Lower bound (e.g., 5th percentile)
    confidence_upper = Column(Float, nullable=False)  # Upper bound (e.g., 95th percentile)

    # Additional confidence levels for fan chart
    confidence_25 = Column(Float, nullable=True)  # 25th percentile
    confidence_75 = Column(Float, nullable=True)  # 75th percentile

    # Relationships
    department = relationship("Department", back_populates="demand_forecasts")


class StaffingRecommendation(Base):
    __tablename__ = "staffing_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

    # Recommendations
    recommended_nurses = Column(Integer, nullable=False)
    recommended_doctors = Column(Integer, nullable=False)
    current_nurses = Column(Integer, nullable=True)
    current_doctors = Column(Integer, nullable=True)

    # Gap analysis
    nurse_gap = Column(Integer, nullable=True)  # positive = need more, negative = overstaffed
    doctor_gap = Column(Integer, nullable=True)

    # Reason for recommendation
    reason = Column(Text, nullable=True)

    # Confidence
    confidence_score = Column(Float, nullable=True)

    # Relationships
    department = relationship("Department", back_populates="staffing_recommendations")

    def __repr__(self):
        return f"<StaffingRecommendation {self.department_id} at {self.timestamp}>"
