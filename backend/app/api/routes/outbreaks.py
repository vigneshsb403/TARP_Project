from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.services.outbreak_service import (
    create_outbreak,
    get_outbreak,
    list_outbreaks,
    update_outbreak,
    resolve_outbreak,
    get_active_outbreaks,
)

router = APIRouter()


# ─── Active (placed before /{id} to avoid route shadowing) ────────────────────

@router.get("/active", response_model=dict)
async def list_active_outbreaks(
    department_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    outbreaks = await get_active_outbreaks(db, department_id=department_id)
    serialized = [_serialize(o) for o in outbreaks]
    return {"items": serialized, "total": len(serialized)}


# ─── List ────────────────────────────────────────────────────────────────────

@router.get("/", response_model=dict)
async def list_outbreaks_route(
    department_id: Optional[int] = Query(None),
    outbreak_status: Optional[str] = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    outbreaks = await list_outbreaks(
        db, department_id=department_id, status=outbreak_status, skip=skip, limit=limit
    )
    serialized = [_serialize(o) for o in outbreaks]
    return {"items": serialized, "total": len(serialized)}


# ─── Detail ───────────────────────────────────────────────────────────────────

@router.get("/{outbreak_id}", response_model=dict)
async def get_outbreak_route(
    outbreak_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    outbreak = await get_outbreak(db, outbreak_id)
    if outbreak is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Outbreak not found")
    return _serialize(outbreak)


# ─── Create ───────────────────────────────────────────────────────────────────

@router.post("/", response_model=dict, status_code=status.HTTP_201_CREATED)
async def create_outbreak_route(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    body.setdefault("created_by", current_user.id)
    outbreak = await create_outbreak(db, body)
    await db.commit()
    return _serialize(outbreak)


# ─── Update ───────────────────────────────────────────────────────────────────

@router.put("/{outbreak_id}", response_model=dict)
async def update_outbreak_route(
    outbreak_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    outbreak = await update_outbreak(db, outbreak_id, body)
    if outbreak is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Outbreak not found")
    await db.commit()
    return _serialize(outbreak)


# ─── Resolve ──────────────────────────────────────────────────────────────────

@router.post("/{outbreak_id}/resolve", response_model=dict)
async def resolve_outbreak_route(
    outbreak_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    outbreak = await resolve_outbreak(db, outbreak_id)
    if outbreak is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Outbreak not found")
    await db.commit()
    return _serialize(outbreak)


# ─── Helper ───────────────────────────────────────────────────────────────────

def _serialize(o) -> dict:
    return {
        "id": o.id,
        "department_id": o.department_id,
        "pathogen": o.pathogen,
        "severity": o.severity,
        "status": o.status,
        "start_time": o.start_time.isoformat() if o.start_time else None,
        "end_time": o.end_time.isoformat() if o.end_time else None,
        "acuity_multiplier": o.acuity_multiplier,
        "staffing_floor_multiplier": o.staffing_floor_multiplier,
        "notes": o.notes,
        "created_by": o.created_by,
        "created_at": o.created_at.isoformat() if o.created_at else None,
    }
