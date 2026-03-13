from datetime import datetime, date
from typing import List, Optional, Dict, Any

from pydantic import BaseModel, ConfigDict

from app.models.staff import StaffRole


class StaffCreate(BaseModel):
    user_id: Optional[int] = None
    employee_id: str
    name: str
    role: StaffRole
    department_id: int
    skills: List[str] = []
    certifications: List[str] = []
    max_hours_weekly: int = 48
    preferences: Dict[str, Any] = {}


class StaffUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[StaffRole] = None
    department_id: Optional[int] = None
    skills: Optional[List[str]] = None
    certifications: Optional[List[str]] = None
    max_hours_weekly: Optional[int] = None
    preferences: Optional[Dict[str, Any]] = None


class StaffResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: Optional[int]
    employee_id: str
    name: str
    role: StaffRole
    department_id: int
    skills: List[str]
    certifications: List[str]
    max_hours_weekly: int
    preferences: Dict[str, Any]
    created_at: datetime


class StaffListResponse(BaseModel):
    items: List[StaffResponse]
    total: int
    skip: int
    limit: int


class StaffAvailabilityCreate(BaseModel):
    date: date
    is_available: bool
    reason: Optional[str] = None


class StaffAvailabilityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    staff_id: int
    date: date
    is_available: bool
    reason: Optional[str]
