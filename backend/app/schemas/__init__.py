from .auth import LoginRequest, LoginResponse, UserCreate, UserResponse
from .staff import (
    StaffCreate,
    StaffUpdate,
    StaffResponse,
    StaffListResponse,
    StaffAvailabilityCreate,
    StaffAvailabilityResponse,
)
from .patient import (
    PatientCreate,
    PatientUpdate,
    PatientResponse,
    PatientListResponse,
    VitalSignsCreate,
    VitalSignsResponse,
    AcuityScoreResponse,
)
from .department import (
    DepartmentCreate,
    DepartmentUpdate,
    DepartmentResponse,
    DepartmentListResponse,
    DepartmentStatsResponse,
)
from .schedule import (
    ScheduleCreate,
    ScheduleResponse,
    ScheduleListResponse,
    ShiftAssignmentResponse,
    SwapRequestCreate,
    SwapRequestResponse,
    SwapRequestUpdate,
    GenerateScheduleRequest,
    GenerateScheduleResponse,
)
from .prediction import (
    DemandForecastResponse,
    StaffingRecommendationResponse,
    PredictionRequest,
    PredictionResponse,
)
from .scenario import (
    ScenarioConfig,
    ScenarioResponse,
    ScenarioPlaybackRequest,
    ScenarioStateResponse,
    DifficultyLevel,
)

__all__ = [
    # Auth
    "LoginRequest",
    "LoginResponse",
    "UserCreate",
    "UserResponse",
    # Staff
    "StaffCreate",
    "StaffUpdate",
    "StaffResponse",
    "StaffListResponse",
    "StaffAvailabilityCreate",
    "StaffAvailabilityResponse",
    # Patient
    "PatientCreate",
    "PatientUpdate",
    "PatientResponse",
    "PatientListResponse",
    "VitalSignsCreate",
    "VitalSignsResponse",
    "AcuityScoreResponse",
    # Department
    "DepartmentCreate",
    "DepartmentUpdate",
    "DepartmentResponse",
    "DepartmentListResponse",
    "DepartmentStatsResponse",
    # Schedule
    "ScheduleCreate",
    "ScheduleResponse",
    "ScheduleListResponse",
    "ShiftAssignmentResponse",
    "SwapRequestCreate",
    "SwapRequestResponse",
    "SwapRequestUpdate",
    "GenerateScheduleRequest",
    "GenerateScheduleResponse",
    # Prediction
    "DemandForecastResponse",
    "StaffingRecommendationResponse",
    "PredictionRequest",
    "PredictionResponse",
    # Scenario
    "ScenarioConfig",
    "ScenarioResponse",
    "ScenarioPlaybackRequest",
    "ScenarioStateResponse",
    "DifficultyLevel",
]
