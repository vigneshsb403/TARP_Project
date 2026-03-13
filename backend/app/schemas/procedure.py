from datetime import datetime
from typing import Optional, Union

from pydantic import BaseModel, ConfigDict, field_validator


class ProcedureCreate(BaseModel):
    type: str
    name: str
    department_id: int
    scheduled_time: datetime
    duration_minutes: int = 60
    notes: Optional[str] = None

    @field_validator("scheduled_time", mode="before")
    @classmethod
    def parse_datetime(cls, v: Union[datetime, str]) -> datetime:
        if isinstance(v, datetime):
            return v
        if isinstance(v, str) and v.strip():
            try:
                return datetime.fromisoformat(v.replace("Z", "+00:00"))
            except ValueError:
                raise ValueError(f"Invalid datetime: {v}")
        raise ValueError("scheduled_time is required")
