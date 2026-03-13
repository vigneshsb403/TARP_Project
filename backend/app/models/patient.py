from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Float
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import relationship

from app.core.database import Base


class Patient(Base):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True)
    mrn = Column(String(50), unique=True, index=True, nullable=False)  # Medical Record Number
    name = Column(String(255), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    admission_date = Column(DateTime, default=datetime.utcnow)
    discharge_date = Column(DateTime, nullable=True)
    diagnosis_codes = Column(ARRAY(String), default=[])  # ICD codes

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    department = relationship("Department", back_populates="patients")
    vital_signs = relationship("VitalSigns", back_populates="patient")
    acuity_scores = relationship("AcuityScore", back_populates="patient")

    def __repr__(self):
        return f"<Patient {self.mrn}: {self.name}>"


class VitalSigns(Base):
    """
    Vital signs time-series data.
    This table will be converted to a TimescaleDB hypertable.
    """
    __tablename__ = "vital_signs"

    # TimescaleDB requires a time column as part of the primary key
    time = Column(DateTime, primary_key=True, default=datetime.utcnow)
    patient_id = Column(Integer, ForeignKey("patients.id"), primary_key=True)

    # Vital signs
    hr = Column(Float, nullable=True)  # Heart rate (bpm)
    sbp = Column(Float, nullable=True)  # Systolic blood pressure (mmHg)
    dbp = Column(Float, nullable=True)  # Diastolic blood pressure (mmHg)
    spo2 = Column(Float, nullable=True)  # Oxygen saturation (%)
    rr = Column(Float, nullable=True)  # Respiratory rate (breaths/min)
    temp = Column(Float, nullable=True)  # Temperature (Celsius)
    gcs = Column(Integer, nullable=True)  # Glasgow Coma Scale (3-15)

    # Additional fields
    on_oxygen = Column(Integer, default=0)  # 0 = room air, 1 = supplemental O2
    consciousness = Column(String(20), default="alert")  # alert, voice, pain, unresponsive

    # Relationships
    patient = relationship("Patient", back_populates="vital_signs")


class AcuityScore(Base):
    """
    Calculated acuity scores time-series data.
    This table will be converted to a TimescaleDB hypertable.
    """
    __tablename__ = "acuity_scores"

    time = Column(DateTime, primary_key=True, default=datetime.utcnow)
    patient_id = Column(Integer, ForeignKey("patients.id"), primary_key=True)

    # Acuity scores
    news = Column(Integer, nullable=True)  # National Early Warning Score (0-20)
    mews = Column(Integer, nullable=True)  # Modified Early Warning Score (0-14)
    sofa = Column(Integer, nullable=True)  # Sequential Organ Failure Assessment (0-24)
    apache = Column(Integer, nullable=True)  # APACHE II (0-71)

    # Relationships
    patient = relationship("Patient", back_populates="acuity_scores")
