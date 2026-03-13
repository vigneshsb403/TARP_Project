from datetime import datetime

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime

from app.core.database import Base


class EWSConfig(Base):
    """
    EWS (Early Warning Score) configuration per vital sign parameter.

    Each row defines the scoring thresholds for one parameter
    (hr, sbp, rr, temp, consciousness, spo2).
    """
    __tablename__ = "ews_configs"

    id = Column(Integer, primary_key=True, index=True)
    parameter = Column(String(50), unique=True, nullable=False)

    # Normal range (0 points)
    normal_min = Column(Float, nullable=True)
    normal_max = Column(Float, nullable=True)

    # Mild deviation (1 point)
    mild_low_min = Column(Float, nullable=True)
    mild_low_max = Column(Float, nullable=True)
    mild_high_min = Column(Float, nullable=True)
    mild_high_max = Column(Float, nullable=True)
    mild_points = Column(Integer, default=1)

    # Moderate deviation (2 points)
    moderate_low_min = Column(Float, nullable=True)
    moderate_low_max = Column(Float, nullable=True)
    moderate_high_min = Column(Float, nullable=True)
    moderate_high_max = Column(Float, nullable=True)
    moderate_points = Column(Integer, default=2)

    # Severe deviation (3 points)
    severe_low_max = Column(Float, nullable=True)   # below this = severe
    severe_high_min = Column(Float, nullable=True)  # above this = severe
    severe_points = Column(Integer, default=3)

    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<EWSConfig parameter={self.parameter}>"
