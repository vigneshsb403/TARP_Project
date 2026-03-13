from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User, UserRole
from app.schemas.scenario import (
    ScenarioConfig,
    ScenarioResponse,
    ScenarioPlaybackRequest,
    ScenarioStateResponse,
    DifficultyLevel,
)

router = APIRouter()

# In-memory scenario state (would use Redis in production)
current_scenario: Optional[dict] = None


@router.post("/generate", response_model=ScenarioResponse)
async def generate_scenario(
    config: ScenarioConfig,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate a new scenario with synthetic data."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    from app.services.simulation.scenario_engine import ScenarioEngine

    engine = ScenarioEngine(db)

    try:
        scenario = await engine.generate(
            difficulty=config.difficulty,
            duration_hours=config.duration_hours,
            departments=config.departments,
            custom_events=config.custom_events,
        )

        return ScenarioResponse(
            scenario_id=scenario["id"],
            difficulty=config.difficulty,
            duration_hours=config.duration_hours,
            departments=config.departments,
            generated_patients=scenario["patient_count"],
            generated_staff=scenario["staff_count"],
            events=scenario["events"],
            created_at=datetime.utcnow(),
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Scenario generation failed: {str(e)}",
        )


@router.post("/playback", response_model=dict)
async def start_playback(
    request: ScenarioPlaybackRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Start scenario playback at specified speed."""
    global current_scenario

    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    from app.services.simulation.scenario_engine import ScenarioEngine

    engine = ScenarioEngine(db)

    # Start playback in background
    current_scenario = {
        "scenario_id": request.scenario_id,
        "speed": request.speed,
        "start_from": request.start_from,
        "status": "running",
        "started_at": datetime.utcnow(),
    }

    background_tasks.add_task(
        engine.run_playback,
        request.scenario_id,
        request.speed,
        request.start_from,
    )

    return {
        "message": "Playback started",
        "scenario_id": request.scenario_id,
        "speed": request.speed,
        "status": "running",
    }


@router.post("/pause", response_model=dict)
async def pause_playback(
    current_user: User = Depends(get_current_user),
):
    """Pause current scenario playback."""
    global current_scenario

    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    if not current_scenario:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No scenario is currently running",
        )

    current_scenario["status"] = "paused"

    return {
        "message": "Playback paused",
        "scenario_id": current_scenario["scenario_id"],
        "status": "paused",
    }


@router.post("/resume", response_model=dict)
async def resume_playback(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Resume paused scenario playback."""
    global current_scenario

    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    if not current_scenario:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No scenario is currently paused",
        )

    if current_scenario["status"] != "paused":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Scenario is not paused",
        )

    current_scenario["status"] = "running"

    from app.services.simulation.scenario_engine import ScenarioEngine

    engine = ScenarioEngine(db)
    background_tasks.add_task(engine.resume_playback)

    return {
        "message": "Playback resumed",
        "scenario_id": current_scenario["scenario_id"],
        "status": "running",
    }


@router.post("/reset", response_model=dict)
async def reset_scenario(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Reset current scenario to initial state."""
    global current_scenario

    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    from app.services.simulation.scenario_engine import ScenarioEngine

    engine = ScenarioEngine(db)
    await engine.reset()

    current_scenario = None

    return {"message": "Scenario reset", "status": "idle"}


@router.get("/current-state", response_model=ScenarioStateResponse)
async def get_current_state(
    current_user: User = Depends(get_current_user),
):
    """Get current scenario state."""
    global current_scenario

    if not current_scenario:
        return ScenarioStateResponse(
            scenario_id=None,
            status="idle",
            simulated_time=None,
            speed=None,
        )

    return ScenarioStateResponse(
        scenario_id=current_scenario["scenario_id"],
        status=current_scenario["status"],
        simulated_time=current_scenario.get("simulated_time"),
        speed=current_scenario["speed"],
    )


@router.get("/difficulties", response_model=List[dict])
async def list_difficulties():
    """List available difficulty levels with descriptions."""
    return [
        {
            "level": "easy",
            "chaos_level": 0.2,
            "surge_frequency": "low",
            "staff_availability": 0.95,
            "description": "Predictable day, full staff, minimal surprises",
        },
        {
            "level": "medium",
            "chaos_level": 0.5,
            "surge_frequency": "medium",
            "staff_availability": 0.85,
            "description": "Typical hospital day with occasional surges",
        },
        {
            "level": "hard",
            "chaos_level": 0.8,
            "surge_frequency": "high",
            "staff_availability": 0.70,
            "description": "Multiple emergencies, staff shortages, high acuity",
        },
        {
            "level": "chaos",
            "chaos_level": 1.0,
            "surge_frequency": "high",
            "staff_availability": 0.60,
            "description": "Stress test - mass casualty + understaffed (realistic extremes)",
        },
    ]
