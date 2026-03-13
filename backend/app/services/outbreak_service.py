"""
Service layer for infection outbreak management.
"""
from datetime import datetime
from typing import List, Optional, Dict, Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.outbreak import InfectionOutbreak, OutbreakStatus


# ---------------------------------------------------------------------------
# CRUD helpers
# ---------------------------------------------------------------------------

async def create_outbreak(db: AsyncSession, data: Dict[str, Any]) -> InfectionOutbreak:
    outbreak = InfectionOutbreak(**data)
    if "start_time" not in data or data["start_time"] is None:
        outbreak.start_time = datetime.utcnow()
    db.add(outbreak)
    await db.flush()
    await db.refresh(outbreak)
    return outbreak


async def get_outbreak(db: AsyncSession, outbreak_id: int) -> Optional[InfectionOutbreak]:
    result = await db.execute(
        select(InfectionOutbreak).where(InfectionOutbreak.id == outbreak_id)
    )
    return result.scalar_one_or_none()


async def list_outbreaks(
    db: AsyncSession,
    department_id: Optional[int] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> List[InfectionOutbreak]:
    query = select(InfectionOutbreak)
    if department_id is not None:
        query = query.where(InfectionOutbreak.department_id == department_id)
    if status is not None:
        query = query.where(InfectionOutbreak.status == status)
    query = query.order_by(InfectionOutbreak.start_time.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def update_outbreak(
    db: AsyncSession, outbreak_id: int, updates: Dict[str, Any]
) -> Optional[InfectionOutbreak]:
    outbreak = await get_outbreak(db, outbreak_id)
    if outbreak is None:
        return None
    for field, value in updates.items():
        setattr(outbreak, field, value)
    outbreak.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(outbreak)
    return outbreak


async def resolve_outbreak(db: AsyncSession, outbreak_id: int) -> Optional[InfectionOutbreak]:
    """Set outbreak status to resolved and record end time."""
    outbreak = await get_outbreak(db, outbreak_id)
    if outbreak is None:
        return None
    outbreak.status = OutbreakStatus.resolved
    outbreak.end_time = datetime.utcnow()
    outbreak.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(outbreak)
    return outbreak


async def get_active_outbreaks(
    db: AsyncSession, department_id: Optional[int] = None
) -> List[InfectionOutbreak]:
    """Return all outbreaks with status=active (or monitoring)."""
    query = select(InfectionOutbreak).where(
        InfectionOutbreak.status.in_([OutbreakStatus.active, OutbreakStatus.monitoring])
    )
    if department_id is not None:
        query = query.where(InfectionOutbreak.department_id == department_id)
    result = await db.execute(query)
    return list(result.scalars().all())


# ---------------------------------------------------------------------------
# Multiplier helpers used by predictor / scheduler
# ---------------------------------------------------------------------------

async def get_acuity_multiplier(db: AsyncSession, department_id: int) -> float:
    """
    Return the highest acuity_multiplier among active outbreaks for a dept.
    Returns 1.0 if no active outbreak.
    """
    outbreaks = await get_active_outbreaks(db, department_id=department_id)
    if not outbreaks:
        return 1.0
    return max(o.acuity_multiplier for o in outbreaks)


async def get_staffing_floor_multiplier(db: AsyncSession, department_id: int) -> float:
    """
    Return the highest staffing_floor_multiplier among active outbreaks for a dept.
    Returns 1.0 if no active outbreak.
    """
    outbreaks = await get_active_outbreaks(db, department_id=department_id)
    if not outbreaks:
        return 1.0
    return max(o.staffing_floor_multiplier for o in outbreaks)
