from datetime import datetime
from typing import List, Optional
from enum import Enum

from pydantic import BaseModel


class DifficultyLevel(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    CHAOS = "chaos"


class CustomEvent(BaseModel):
    type: str  # mass_casualty, surge, staff_shortage, equipment_failure
    time: str  # HH:MM format
    severity: str = "medium"  # low, medium, high
    description: Optional[str] = None


class ScenarioConfig(BaseModel):
    difficulty: DifficultyLevel = DifficultyLevel.MEDIUM
    duration_hours: int = 24
    departments: Optional[List[str]] = None  # None means all departments
    custom_events: List[CustomEvent] = []

    # Advanced configuration
    chaos_level: Optional[float] = None  # 0.0-1.0, overrides difficulty default
    surge_frequency: Optional[str] = None  # low, medium, high
    staff_availability_rate: Optional[float] = None  # 0.0-1.0
    acuity_variance: Optional[float] = None  # 0.0-1.0


class ScenarioEventResponse(BaseModel):
    time: datetime
    type: str
    description: str
    affected_departments: List[str]


class ScenarioResponse(BaseModel):
    scenario_id: str
    difficulty: DifficultyLevel
    duration_hours: int
    departments: List[str]
    generated_patients: int
    generated_staff: int
    events: List[ScenarioEventResponse]
    created_at: datetime


class ScenarioPlaybackRequest(BaseModel):
    scenario_id: str
    speed: int = 60  # 1 real second = N simulated seconds
    start_from: Optional[datetime] = None


class ScenarioStateResponse(BaseModel):
    scenario_id: Optional[str]
    status: str  # idle, running, paused
    simulated_time: Optional[datetime]
    speed: Optional[int]
