from datetime import datetime
from typing import Optional, Union

from pydantic import BaseModel, ConfigDict, field_validator


class OnCallSlotCreate(BaseModel):
    staff_id: int
    department_id: int
    start_time: datetime
    end_time: datetime
    response_window_minutes: int = 30
    notes: Optional[str] = None

    @field_validator("start_time", "end_time", mode="before")
    @classmethod
    def parse_datetime(cls, v: Union[datetime, str]) -> datetime:
        if isinstance(v, datetime):
            return v
        if isinstance(v, str) and v.strip():
            try:
                return datetime.fromisoformat(v.replace("Z", "+00:00"))
            except ValueError:
                raise ValueError(f"Invalid datetime: {v}")
        raise ValueError("start_time and end_time are required")
