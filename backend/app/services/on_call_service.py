"""
Service layer for on-call roster management.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Dict, Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.on_call import OnCallRoster, OnCallStatus


@dataclass
class OnCallCoverageResult:
    on_site_count: int = 0
    on_call_count: int = 0
    on_call_staff_list: List[Dict[str, Any]] = field(default_factory=list)
    response_window_minutes: int = 30


# ---------------------------------------------------------------------------
# CRUD helpers
# ---------------------------------------------------------------------------

async def create_slot(db: AsyncSession, data: Dict[str, Any]) -> OnCallRoster:
    slot = OnCallRoster(**data)
    db.add(slot)
    await db.flush()
    await db.refresh(slot)
    return slot


async def get_slot(db: AsyncSession, slot_id: int) -> Optional[OnCallRoster]:
    result = await db.execute(
        select(OnCallRoster)
        .options(selectinload(OnCallRoster.staff))
        .where(OnCallRoster.id == slot_id)
    )
    return result.scalar_one_or_none()


async def list_slots(
    db: AsyncSession,
    department_id: Optional[int] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> List[OnCallRoster]:
    query = select(OnCallRoster).options(selectinload(OnCallRoster.staff))
    if department_id is not None:
        query = query.where(OnCallRoster.department_id == department_id)
    if date_from is not None:
        query = query.where(OnCallRoster.start_time >= date_from)
    if date_to is not None:
        query = query.where(OnCallRoster.end_time <= date_to)
    if status is not None:
        query = query.where(OnCallRoster.status == status)
    query = query.order_by(OnCallRoster.start_time).offset(skip).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def update_slot(
    db: AsyncSession, slot_id: int, updates: Dict[str, Any]
) -> Optional[OnCallRoster]:
    slot = await get_slot(db, slot_id)
    if slot is None:
        return None
    for field_name, value in updates.items():
        setattr(slot, field_name, value)
    slot.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(slot)
    return slot


async def delete_slot(db: AsyncSession, slot_id: int) -> bool:
    slot = await get_slot(db, slot_id)
    if slot is None:
        return False
    await db.delete(slot)
    await db.flush()
    return True


async def call_in(db: AsyncSession, slot_id: int) -> Optional[OnCallRoster]:
    """Transition status to called_in."""
    slot = await get_slot(db, slot_id)
    if slot is None:
        return None
    slot.status = OnCallStatus.called_in
    slot.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(slot)
    return slot


async def release(db: AsyncSession, slot_id: int) -> Optional[OnCallRoster]:
    """Transition status to released."""
    slot = await get_slot(db, slot_id)
    if slot is None:
        return None
    slot.status = OnCallStatus.released
    slot.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(slot)
    return slot


# ---------------------------------------------------------------------------
# Coverage query
# ---------------------------------------------------------------------------

async def get_coverage(
    db: AsyncSession,
    department_id: int,
    window_start: datetime,
    window_end: datetime,
) -> OnCallCoverageResult:
    """
    Return dual-layer coverage for a department within a time window:
    - on_call_count: staff with status=scheduled (not yet called in)
    - on_call_staff_list: those staff members
    - response_window_minutes: from the department config
    """
    from app.models.department import Department
    from app.models.schedule import ShiftAssignment

    # Get department response window
    dept_result = await db.execute(
        select(Department).where(Department.id == department_id)
    )
    dept = dept_result.scalar_one_or_none()
    response_window = dept.on_call_response_window_minutes if dept else 30

    # Count on-site shifts overlapping the window (shift_date is Date, start/end_time are Time)
    from sqlalchemy import func as sa_func
    on_site_result = await db.execute(
        select(sa_func.count(ShiftAssignment.id)).where(
            ShiftAssignment.department_id == department_id,
            ShiftAssignment.shift_date >= window_start.date(),
            ShiftAssignment.shift_date <= window_end.date(),
        )
    )
    on_site_count = on_site_result.scalar() or 0

    # Get on-call slots overlapping the window
    on_call_result = await db.execute(
        select(OnCallRoster)
        .options(selectinload(OnCallRoster.staff))
        .where(
            OnCallRoster.department_id == department_id,
            OnCallRoster.start_time < window_end,
            OnCallRoster.end_time > window_start,
            OnCallRoster.status.in_([OnCallStatus.scheduled, OnCallStatus.called_in]),
        )
    )
    on_call_slots = on_call_result.scalars().all()

    staff_list = []
    for slot in on_call_slots:
        staff_list.append({
            "slot_id": slot.id,
            "staff_id": slot.staff_id,
            "staff_name": slot.staff.name if slot.staff else str(slot.staff_id),
            "status": slot.status,
            "response_window_minutes": slot.response_window_minutes,
        })

    return OnCallCoverageResult(
        on_site_count=on_site_count,
        on_call_count=len(on_call_slots),
        on_call_staff_list=staff_list,
        response_window_minutes=response_window,
    )
