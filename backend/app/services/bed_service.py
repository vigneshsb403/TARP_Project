"""
Service layer for bed management.
"""
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bed import Bed
from app.models.schedule import ShiftAssignment


async def auto_assign_staff(db: AsyncSession, bed: Bed) -> Optional[int]:
    """
    Find the staff member on today's shift in the bed's department with the
    fewest existing bed assignments and assign them.  Returns the staff_id
    chosen, or None if no one is on shift today.
    """
    today = date.today()

    # Staff on shift in this department today
    result = await db.execute(
        select(ShiftAssignment.staff_id)
        .where(
            ShiftAssignment.department_id == bed.department_id,
            ShiftAssignment.shift_date == today,
        )
        .distinct()
    )
    staff_ids = [row[0] for row in result.all()]

    if not staff_ids:
        return None

    # Count existing bed assignments per staff member
    counts_result = await db.execute(
        select(Bed.staff_id, func.count(Bed.id).label("cnt"))
        .where(Bed.staff_id.in_(staff_ids))
        .group_by(Bed.staff_id)
    )
    counts: Dict[int, int] = {row[0]: row[1] for row in counts_result.all()}

    # Choose staff_id with the minimum count (defaulting to 0 for those with none)
    chosen = min(staff_ids, key=lambda sid: counts.get(sid, 0))
    return chosen


async def create_bed(db: AsyncSession, data: Dict[str, Any]) -> Bed:
    bed = Bed(**data)
    db.add(bed)
    await db.flush()

    staff_id = await auto_assign_staff(db, bed)
    if staff_id is not None:
        bed.staff_id = staff_id
        await db.flush()

    await db.refresh(bed)
    return bed


async def get_bed(db: AsyncSession, bed_id: int) -> Optional[Bed]:
    result = await db.execute(select(Bed).where(Bed.id == bed_id))
    return result.scalar_one_or_none()


async def list_beds(
    db: AsyncSession, department_id: Optional[int] = None
) -> List[Bed]:
    query = select(Bed)
    if department_id is not None:
        query = query.where(Bed.department_id == department_id)
    query = query.order_by(Bed.department_id, Bed.id)
    result = await db.execute(query)
    return list(result.scalars().all())


async def update_bed(
    db: AsyncSession, bed_id: int, updates: Dict[str, Any]
) -> Optional[Bed]:
    bed = await get_bed(db, bed_id)
    if bed is None:
        return None
    for field, value in updates.items():
        setattr(bed, field, value)
    bed.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(bed)
    return bed


async def delete_bed(db: AsyncSession, bed_id: int) -> bool:
    bed = await get_bed(db, bed_id)
    if bed is None:
        return False
    await db.delete(bed)
    await db.flush()
    return True


async def discharge_bed(db: AsyncSession, bed_id: int) -> Optional[Bed]:
    """Clear the patient from a bed (patient discharged or transferred)."""
    bed = await get_bed(db, bed_id)
    if bed is None:
        return None
    bed.patient_id = None
    bed.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(bed)
    return bed


async def auto_assign_bed_for_patient(
    db: AsyncSession, patient_id: int, department_id: int
) -> Optional[Bed]:
    """
    Place a newly admitted patient into the first available bed in the
    department.  Returns the bed record, or None if no free bed exists.
    """
    result = await db.execute(
        select(Bed)
        .where(Bed.department_id == department_id, Bed.patient_id.is_(None))
        .order_by(Bed.id)
        .limit(1)
    )
    bed = result.scalar_one_or_none()
    if bed is None:
        return None
    bed.patient_id = patient_id
    bed.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(bed)
    return bed


async def clear_patient_from_beds(db: AsyncSession, patient_id: int) -> None:
    """Remove a patient from any bed they occupy (used on discharge)."""
    result = await db.execute(
        select(Bed).where(Bed.patient_id == patient_id)
    )
    beds = result.scalars().all()
    for bed in beds:
        bed.patient_id = None
        bed.updated_at = datetime.utcnow()
    if beds:
        await db.flush()
