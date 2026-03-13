from datetime import datetime, date, time
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, model_validator

from app.models.schedule import ScheduleStatus, ShiftType

# For overtime display: 12h is standard for ICU/ER/NICU, 8h otherwise
_SHIFT_HOURS = {"day": 8, "evening": 8, "night": 8, "day_12": 12, "night_12": 12}


def _compute_is_overtime(shift_type, dept_type: str) -> bool:
    duration = _SHIFT_HOURS.get(shift_type if isinstance(shift_type, str) else getattr(shift_type, "value", ""), 8)
    standard = 12 if dept_type in ["icu", "emergency", "nicu"] else 8
    return duration > standard


class ScheduleCreate(BaseModel):
    department_id: int
    start_date: date
    end_date: date


class ShiftAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    schedule_id: int
    staff_id: int
    shift_date: date
    shift_type: ShiftType
    start_time: time
    end_time: time
    department_id: int
    is_overtime: int
    preference_satisfied: int
    staff_name: Optional[str] = None
    staff_role: Optional[str] = None

    @model_validator(mode="wrap")
    @classmethod
    def extract_staff_info_and_overtime(cls, data, handler):
        obj = handler(data)
        if hasattr(data, "staff") and data.staff is not None:
            obj.staff_name = data.staff.name
            obj.staff_role = data.staff.role.value if hasattr(data.staff.role, "value") else str(data.staff.role)
        if hasattr(data, "schedule") and data.schedule is not None:
            dept = getattr(data.schedule, "department", None)
            if dept is not None:
                dept_type = getattr(dept, "type", "") or ""
                shift_val = data.shift_type.value if hasattr(data.shift_type, "value") else str(data.shift_type)
                obj.is_overtime = 1 if _compute_is_overtime(shift_val, dept_type) else 0
        return obj


class ScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    department_id: int
    start_date: date
    end_date: date
    status: ScheduleStatus
    created_by: int
    published_at: Optional[datetime]
    created_at: datetime
    assignments: List[ShiftAssignmentResponse] = []


class ScheduleListResponse(BaseModel):
    items: List[ScheduleResponse]
    total: int
    skip: int
    limit: int


class SwapRequestCreate(BaseModel):
    target_assignment_id: int
    proposed_staff_id: Optional[int] = None
    notes: Optional[str] = None


class SwapRequestUpdate(BaseModel):
    status: str  # approved, rejected


class SwapRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    requester_id: int
    target_assignment_id: int
    proposed_staff_id: Optional[int]
    status: str
    reviewed_by: Optional[int]
    reviewed_at: Optional[datetime]
    notes: Optional[str]
    created_at: datetime


class GenerateScheduleRequest(BaseModel):
    department_id: int
    start_date: date
    end_date: date
    use_predictions: bool = True


class ScheduleOptimizationResult(BaseModel):
    staff_id: int
    staff_name: str
    date: date
    shift_type: str
    start_time: time
    end_time: time
    is_overtime: bool
    preference_satisfied: bool


class GenerateScheduleResponse(BaseModel):
    success: bool
    schedule_id: Optional[int] = None
    assignments: List[ScheduleOptimizationResult] = []
    warnings: List[str] = []
    suggestions: List[str] = []
    stats: dict = {}
