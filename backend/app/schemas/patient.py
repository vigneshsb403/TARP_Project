from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class PatientCreate(BaseModel):
    mrn: str
    name: str
    department_id: int
    admission_date: Optional[datetime] = None
    diagnosis_codes: List[str] = []


class PatientUpdate(BaseModel):
    name: Optional[str] = None
    department_id: Optional[int] = None
    diagnosis_codes: Optional[List[str]] = None
    discharge_date: Optional[datetime] = None


class PatientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    mrn: str
    name: str
    department_id: int
    admission_date: datetime
    discharge_date: Optional[datetime]
    diagnosis_codes: List[str]
    created_at: datetime


class PatientListResponse(BaseModel):
    items: List[PatientResponse]
    total: int
    skip: int
    limit: int


class VitalSignsCreate(BaseModel):
    time: Optional[datetime] = None
    hr: Optional[float] = None  # Heart rate
    sbp: Optional[float] = None  # Systolic BP
    dbp: Optional[float] = None  # Diastolic BP
    spo2: Optional[float] = None  # Oxygen saturation
    rr: Optional[float] = None  # Respiratory rate
    temp: Optional[float] = None  # Temperature
    gcs: Optional[int] = None  # Glasgow Coma Scale
    on_oxygen: int = 0
    consciousness: str = "alert"


class VitalSignsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    time: datetime
    patient_id: int
    hr: Optional[float]
    sbp: Optional[float]
    dbp: Optional[float]
    spo2: Optional[float]
    rr: Optional[float]
    temp: Optional[float]
    gcs: Optional[int]
    on_oxygen: int
    consciousness: str


class AcuityScoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    time: datetime
    patient_id: int
    news: Optional[int]
    mews: Optional[int]
    sofa: Optional[int]
    apache: Optional[int]
