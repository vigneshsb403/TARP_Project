from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class DemandForecastResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    time: datetime
    department_id: int
    predicted_admissions: float
    predicted_acuity_avg: float
    confidence_lower: float
    confidence_upper: float
    confidence_25: Optional[float] = None
    confidence_75: Optional[float] = None


class StaffingRecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    department_id: int
    timestamp: datetime
    recommended_nurses: int
    recommended_doctors: int
    current_nurses: Optional[int]
    current_doctors: Optional[int]
    nurse_gap: Optional[int]
    doctor_gap: Optional[int]
    reason: Optional[str]
    confidence_score: Optional[float]


class PredictionRequest(BaseModel):
    department_ids: Optional[List[int]] = None  # None means all departments
    horizon_hours: int = 12  # Prediction horizon


class PredictionResponse(BaseModel):
    success: bool
    message: str
    predictions: List[dict] = []
