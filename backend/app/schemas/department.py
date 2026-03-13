from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class DepartmentCreate(BaseModel):
    name: str
    abbreviation: str
    type: str
    bed_count: int = 0
    nurse_ratio: float = 0.2
    doctor_ratio: float = 0.1
    min_staff_day: int = 2
    min_staff_night: int = 1


class DepartmentUpdate(BaseModel):
    name: Optional[str] = None
    abbreviation: Optional[str] = None
    type: Optional[str] = None
    bed_count: Optional[int] = None
    nurse_ratio: Optional[float] = None
    doctor_ratio: Optional[float] = None
    min_staff_day: Optional[int] = None
    min_staff_night: Optional[int] = None


class DepartmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    abbreviation: str
    type: str
    bed_count: int
    nurse_ratio: float
    doctor_ratio: float
    min_staff_day: int
    min_staff_night: int
    created_at: datetime


class DepartmentListResponse(BaseModel):
    items: List[DepartmentResponse]
    total: int
    skip: int
    limit: int


class DepartmentStatsResponse(BaseModel):
    department_id: int
    current_patients: int
    total_beds: int
    occupancy_rate: float
    total_staff: int
    average_acuity: float
