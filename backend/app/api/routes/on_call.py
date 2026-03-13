from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.on_call import OnCallSlotCreate
from app.services.on_call_service import (
    create_slot,
    get_slot,
    list_slots,
    update_slot,
    delete_slot,
    call_in,
    release,
    get_coverage,
)

router = APIRouter()


# ─── Coverage (placed before /{id} to avoid route shadowing) ─────────────────

@router.get("/coverage/{department_id}", response_model=dict)
async def get_coverage_route(
    department_id: int,
    window_start: Optional[datetime] = Query(None),
    window_end: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    now = datetime.utcnow()
    start = window_start or now
    end = window_end or datetime(now.year, now.month, now.day, 23, 59, 59)
    result = await get_coverage(db, department_id, start, end)
    return {
        "department_id": department_id,
        "on_site_count": result.on_site_count,
        "on_call_count": result.on_call_count,
        "on_call_staff_list": result.on_call_staff_list,
        "response_window_minutes": result.response_window_minutes,
    }


# ─── List ────────────────────────────────────────────────────────────────────

@router.get("/", response_model=dict)
async def list_slots_route(
    department_id: Optional[int] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    slot_status: Optional[str] = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    slots = await list_slots(
        db,
        department_id=department_id,
        date_from=date_from,
        date_to=date_to,
        status=slot_status,
        skip=skip,
        limit=limit,
    )
    serialized = [_serialize(s) for s in slots]
    return {"items": serialized, "total": len(serialized)}


# ─── Create ───────────────────────────────────────────────────────────────────

@router.post("/", response_model=dict, status_code=status.HTTP_201_CREATED)
async def create_slot_route(
    body: OnCallSlotCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = body.model_dump()
    data["created_by"] = current_user.id
    try:
        slot = await create_slot(db, data)
        await db.commit()
        return _serialize(slot)
    except IntegrityError as e:
        await db.rollback()
        err = str(e.orig) if hasattr(e, "orig") else str(e)
        if "staff" in err.lower() or "staff_id" in err.lower():
            raise HTTPException(status_code=400, detail="Invalid staff_id or staff not found")
        if "department" in err.lower() or "department_id" in err.lower():
            raise HTTPException(status_code=400, detail="Invalid department_id or department not found")
        raise HTTPException(status_code=400, detail=f"Invalid data: {err}")


# ─── Get detail ───────────────────────────────────────────────────────────────

@router.get("/{slot_id}", response_model=dict)
async def get_slot_route(
    slot_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    slot = await get_slot(db, slot_id)
    if slot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="On-call slot not found")
    return _serialize(slot)


# ─── Update ───────────────────────────────────────────────────────────────────

@router.put("/{slot_id}", response_model=dict)
async def update_slot_route(
    slot_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    for field in ("start_time", "end_time"):
        if field in body and isinstance(body[field], str):
            body[field] = datetime.fromisoformat(body[field])
    slot = await update_slot(db, slot_id, body)
    if slot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="On-call slot not found")
    await db.commit()
    return _serialize(slot)


# ─── Delete / Cancel ──────────────────────────────────────────────────────────

@router.delete("/{slot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_slot_route(
    slot_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await delete_slot(db, slot_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="On-call slot not found")
    await db.commit()


# ─── Call in ──────────────────────────────────────────────────────────────────

@router.post("/{slot_id}/call-in", response_model=dict)
async def call_in_route(
    slot_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    slot = await call_in(db, slot_id)
    if slot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="On-call slot not found")
    await db.commit()
    return _serialize(slot)


# ─── Release ──────────────────────────────────────────────────────────────────

@router.post("/{slot_id}/release", response_model=dict)
async def release_route(
    slot_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    slot = await release(db, slot_id)
    if slot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="On-call slot not found")
    await db.commit()
    return _serialize(slot)


# ─── Helper ───────────────────────────────────────────────────────────────────

def _serialize(s) -> dict:
    return {
        "id": s.id,
        "staff_id": s.staff_id,
        "staff_name": s.staff.name if s.staff else None,
        "department_id": s.department_id,
        "start_time": s.start_time.isoformat() if s.start_time else None,
        "end_time": s.end_time.isoformat() if s.end_time else None,
        "status": s.status,
        "response_window_minutes": s.response_window_minutes,
        "notes": s.notes,
        "created_by": s.created_by,
        "created_at": s.created_at.isoformat() if s.created_at else None,
    }
