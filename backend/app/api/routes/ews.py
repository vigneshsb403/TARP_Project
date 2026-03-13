from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.ews_config import EWSConfig

router = APIRouter()

# Clinical defaults to seed / reset to
_CLINICAL_DEFAULTS = [
    {
        "parameter": "hr",
        "normal_min": 51.0, "normal_max": 90.0,
        "mild_low_min": 41.0, "mild_low_max": 50.0,
        "mild_high_min": 91.0, "mild_high_max": 110.0, "mild_points": 1,
        "moderate_low_min": None, "moderate_low_max": None,
        "moderate_high_min": 111.0, "moderate_high_max": 130.0, "moderate_points": 2,
        "severe_low_max": 40.0, "severe_high_min": 131.0, "severe_points": 3,
    },
    {
        "parameter": "sbp",
        "normal_min": 111.0, "normal_max": 219.0,
        "mild_low_min": 101.0, "mild_low_max": 110.0,
        "mild_high_min": None, "mild_high_max": None, "mild_points": 1,
        "moderate_low_min": 91.0, "moderate_low_max": 100.0,
        "moderate_high_min": None, "moderate_high_max": None, "moderate_points": 2,
        "severe_low_max": 90.0, "severe_high_min": 220.0, "severe_points": 3,
    },
    {
        "parameter": "rr",
        "normal_min": 12.0, "normal_max": 20.0,
        "mild_low_min": 9.0, "mild_low_max": 11.0,
        "mild_high_min": 21.0, "mild_high_max": 24.0, "mild_points": 1,
        "moderate_low_min": None, "moderate_low_max": None,
        "moderate_high_min": 25.0, "moderate_high_max": 29.0, "moderate_points": 2,
        "severe_low_max": 8.0, "severe_high_min": 30.0, "severe_points": 3,
    },
    {
        "parameter": "temp",
        "normal_min": 36.1, "normal_max": 38.0,
        "mild_low_min": 35.1, "mild_low_max": 36.0,
        "mild_high_min": 38.1, "mild_high_max": 39.0, "mild_points": 1,
        "moderate_low_min": None, "moderate_low_max": None,
        "moderate_high_min": 39.1, "moderate_high_max": 40.0, "moderate_points": 2,
        "severe_low_max": 35.0, "severe_high_min": 40.1, "severe_points": 3,
    },
    {
        "parameter": "spo2",
        "normal_min": 96.0, "normal_max": 100.0,
        "mild_low_min": 94.0, "mild_low_max": 95.0,
        "mild_high_min": None, "mild_high_max": None, "mild_points": 1,
        "moderate_low_min": 92.0, "moderate_low_max": 93.0,
        "moderate_high_min": None, "moderate_high_max": None, "moderate_points": 2,
        "severe_low_max": 91.0, "severe_high_min": None, "severe_points": 3,
    },
    {
        "parameter": "consciousness",
        "normal_min": 0.0, "normal_max": 0.0,
        "mild_low_min": None, "mild_low_max": None,
        "mild_high_min": None, "mild_high_max": None, "mild_points": 0,
        "moderate_low_min": None, "moderate_low_max": None,
        "moderate_high_min": None, "moderate_high_max": None, "moderate_points": 0,
        "severe_low_max": None, "severe_high_min": 1.0, "severe_points": 3,
    },
]


@router.get("/config", response_model=List[dict])
async def get_ews_config(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all EWS parameter configurations."""
    result = await db.execute(select(EWSConfig).order_by(EWSConfig.id))
    configs = result.scalars().all()
    return [_serialize(c) for c in configs]


@router.put("/config/{parameter}", response_model=dict)
async def update_ews_config(
    parameter: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update thresholds for a single EWS parameter."""
    result = await db.execute(
        select(EWSConfig).where(EWSConfig.parameter == parameter)
    )
    cfg = result.scalar_one_or_none()
    if cfg is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"EWS config for parameter '{parameter}' not found",
        )

    allowed_fields = {
        "normal_min", "normal_max",
        "mild_low_min", "mild_low_max", "mild_high_min", "mild_high_max", "mild_points",
        "moderate_low_min", "moderate_low_max", "moderate_high_min", "moderate_high_max",
        "moderate_points",
        "severe_low_max", "severe_high_min", "severe_points",
        "is_active",
    }
    for field, value in body.items():
        if field in allowed_fields:
            setattr(cfg, field, value)

    await db.flush()
    await db.commit()
    await db.refresh(cfg)
    return _serialize(cfg)


@router.post("/config/reset", response_model=List[dict])
async def reset_ews_config(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Reset all EWS parameters to clinical defaults."""
    result = await db.execute(select(EWSConfig))
    existing = {c.parameter: c for c in result.scalars().all()}

    for defaults in _CLINICAL_DEFAULTS:
        param = defaults["parameter"]
        if param in existing:
            cfg = existing[param]
            for field, value in defaults.items():
                if field != "parameter":
                    setattr(cfg, field, value)
            cfg.is_active = True
        else:
            cfg = EWSConfig(**defaults)
            db.add(cfg)

    await db.flush()
    await db.commit()

    result2 = await db.execute(select(EWSConfig).order_by(EWSConfig.id))
    return [_serialize(c) for c in result2.scalars().all()]


def _serialize(c) -> dict:
    return {
        "id": c.id,
        "parameter": c.parameter,
        "normal_min": c.normal_min,
        "normal_max": c.normal_max,
        "mild_low_min": c.mild_low_min,
        "mild_low_max": c.mild_low_max,
        "mild_high_min": c.mild_high_min,
        "mild_high_max": c.mild_high_max,
        "mild_points": c.mild_points,
        "moderate_low_min": c.moderate_low_min,
        "moderate_low_max": c.moderate_low_max,
        "moderate_high_min": c.moderate_high_min,
        "moderate_high_max": c.moderate_high_max,
        "moderate_points": c.moderate_points,
        "severe_low_max": c.severe_low_max,
        "severe_high_min": c.severe_high_min,
        "severe_points": c.severe_points,
        "is_active": c.is_active,
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
    }
