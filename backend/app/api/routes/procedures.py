from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.procedure import ProcedureCreate
from app.services.procedure_service import (
    create_procedure,
    get_procedure,
    list_procedures,
    update_procedure,
    delete_procedure,
    calculate_cascade_demand,
)

router = APIRouter()


# ─── List ────────────────────────────────────────────────────────────────────

@router.get("/", response_model=dict)
async def list_procedures_route(
    department_id: Optional[int] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    proc_status: Optional[str] = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    procedures = await list_procedures(
        db,
        department_id=department_id,
        date_from=date_from,
        date_to=date_to,
        status=proc_status,
        skip=skip,
        limit=limit,
    )
    serialized = [_serialize(p) for p in procedures]
    return {"items": serialized, "total": len(serialized)}


# ─── Detail ───────────────────────────────────────────────────────────────────

@router.get("/{procedure_id}", response_model=dict)
async def get_procedure_route(
    procedure_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    procedure = await get_procedure(db, procedure_id)
    if procedure is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Procedure not found")
    return _serialize(procedure)


# ─── Create ───────────────────────────────────────────────────────────────────

@router.post("/", response_model=dict, status_code=status.HTTP_201_CREATED)
async def create_procedure_route(
    body: ProcedureCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = body.model_dump()
    data["created_by"] = current_user.id
    try:
        procedure = await create_procedure(db, data)
        await db.commit()
        return _serialize(procedure)
    except IntegrityError as e:
        await db.rollback()
        err = str(e.orig) if hasattr(e, "orig") else str(e)
        if "department" in err.lower():
            raise HTTPException(status_code=400, detail="Invalid department_id or department not found")
        raise HTTPException(status_code=400, detail=f"Invalid data: {err}")


# ─── Update ───────────────────────────────────────────────────────────────────

@router.put("/{procedure_id}", response_model=dict)
async def update_procedure_route(
    procedure_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    procedure = await update_procedure(db, procedure_id, body)
    if procedure is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Procedure not found")
    await db.commit()
    return _serialize(procedure)


# ─── Delete ───────────────────────────────────────────────────────────────────

@router.delete("/{procedure_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_procedure_route(
    procedure_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await delete_procedure(db, procedure_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Procedure not found")
    await db.commit()


# ─── Cascade preview ──────────────────────────────────────────────────────────

@router.get("/{procedure_id}/cascade", response_model=dict)
async def get_cascade_route(
    procedure_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    procedure = await get_procedure(db, procedure_id)
    if procedure is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Procedure not found")
    events = calculate_cascade_demand(procedure)
    # Convert datetime objects to ISO strings for JSON serialisation
    for e in events:
        if hasattr(e.get("start_time"), "isoformat"):
            e["start_time"] = e["start_time"].isoformat()
        if hasattr(e.get("end_time"), "isoformat"):
            e["end_time"] = e["end_time"].isoformat()
    return {"procedure_id": procedure_id, "cascade_events": events}


# ─── Helper ───────────────────────────────────────────────────────────────────

def _serialize(p) -> dict:
    return {
        "id": p.id,
        "type": p.type,
        "name": p.name,
        "department_id": p.department_id,
        "scheduled_time": p.scheduled_time.isoformat() if p.scheduled_time else None,
        "duration_minutes": p.duration_minutes,
        "status": p.status,
        "required_staff": p.required_staff,
        "notes": p.notes,
        "created_by": p.created_by,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }
