from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.bed import Bed
from app.models.staff import Staff
from app.models.user import User
from app.models.notification import Notification, NotificationType
from app.services import bed_service
from app.services.realtime.websocket_manager import WebSocketManager

router = APIRouter()
_ws = WebSocketManager()


def _state(bed: Bed) -> str:
    if bed.patient_id is None:
        return "available"
    return "occupied_with_staff" if bed.staff_id else "occupied_no_staff"


async def _load(db: AsyncSession, bed_id: int) -> Bed:
    result = await db.execute(
        select(Bed)
        .options(selectinload(Bed.staff), selectinload(Bed.patient))
        .where(Bed.id == bed_id)
    )
    bed = result.scalar_one_or_none()
    if bed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found")
    return bed


def _serialize(bed: Bed) -> Dict[str, Any]:
    return {
        "id": bed.id,
        "department_id": bed.department_id,
        "label": bed.label,
        "staff_id": bed.staff_id,
        "staff_name": bed.staff.name if bed.staff else None,
        "patient_id": bed.patient_id,
        "patient_name": bed.patient.name if bed.patient else None,
        "state": _state(bed),
        "created_at": bed.created_at.isoformat() if bed.created_at else None,
        "updated_at": bed.updated_at.isoformat() if bed.updated_at else None,
    }


async def _maybe_notify_assignment(serialized: Dict[str, Any]) -> None:
    """Broadcast a staff-assignment event to the alerts channel if staff is set."""
    if serialized.get("staff_name"):
        await _ws.broadcast_to_channel("alerts", {
            "type": "bed_staff_assigned",
            "bed_label": serialized["label"],
            "staff_name": serialized["staff_name"],
            "department_id": serialized["department_id"],
        })


async def _notify_staff_bed_assignment(
    db: AsyncSession, staff_id: int, bed_id: int, bed_label: str, patient_name: Optional[str],
) -> None:
    """Create a persistent notification for the staff member assigned to a bed."""
    result = await db.execute(
        select(Staff).where(Staff.id == staff_id, Staff.user_id.isnot(None))
    )
    staff = result.scalar_one_or_none()
    if not staff:
        return

    message = f"You have been assigned to bed {bed_label}."
    if patient_name:
        message = f"You have been assigned to bed {bed_label} (patient: {patient_name})."

    notification = Notification(
        user_id=staff.user_id,
        type=NotificationType.SHIFT_ASSIGNED,
        title="Bed Assignment",
        message=message,
        requires_response=True,
        entity_type="bed",
        entity_id=bed_id,
        staff_id=staff_id,
        department_id=staff.department_id,
    )
    db.add(notification)
    await db.flush()


@router.get("/")
async def list_beds(
    department_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Bed)
        .options(selectinload(Bed.staff), selectinload(Bed.patient))
        .where(*([] if department_id is None else [Bed.department_id == department_id]))
        .order_by(Bed.department_id, Bed.id)
    )
    beds = result.scalars().all()
    return {"items": [_serialize(b) for b in beds], "total": len(beds)}


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_bed(
    data: Dict[str, Any],
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    allowed = {"department_id", "label"}
    payload = {k: v for k, v in data.items() if k in allowed}
    if "department_id" not in payload or "label" not in payload:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="department_id and label are required",
        )
    bed = await bed_service.create_bed(db, payload)
    await db.commit()
    result = await _load_and_serialize(db, bed.id)
    await _maybe_notify_assignment(result)
    return result


@router.get("/{bed_id}")
async def get_bed(
    bed_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    bed = await _load(db, bed_id)
    return _serialize(bed)


@router.put("/{bed_id}")
async def update_bed(
    bed_id: int,
    data: Dict[str, Any],
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    allowed = {"label", "staff_id", "patient_id"}
    updates = {k: v for k, v in data.items() if k in allowed}

    # Track whether the caller is explicitly setting a staff_id
    staff_being_assigned = "staff_id" in updates and updates["staff_id"] is not None

    bed = await bed_service.update_bed(db, bed_id, updates)
    if bed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found")

    if staff_being_assigned:
        loaded = await _load(db, bed.id)
        patient_name = loaded.patient.name if loaded.patient else None
        await _notify_staff_bed_assignment(db, updates["staff_id"], bed_id, loaded.label, patient_name)

    await db.commit()
    result = await _load_and_serialize(db, bed.id)

    if staff_being_assigned:
        await _maybe_notify_assignment(result)

    return result


@router.delete("/{bed_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bed(
    bed_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await bed_service.delete_bed(db, bed_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found")
    await db.commit()


@router.post("/{bed_id}/discharge")
async def discharge_bed(
    bed_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    bed = await bed_service.discharge_bed(db, bed_id)
    if bed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found")
    await db.commit()
    return await _load_and_serialize(db, bed.id)


async def _load_and_serialize(db: AsyncSession, bed_id: int) -> Dict[str, Any]:
    bed = await _load(db, bed_id)
    return _serialize(bed)
