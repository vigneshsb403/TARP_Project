"""
Service layer for medical procedures and downstream cascade demand calculation.
"""
import json
import os
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.procedure import MedicalProcedure, ProcedureStatus

# Load cascade config once at module level
_CASCADE_CONFIG_PATH = os.path.join(
    os.path.dirname(__file__), "../../../shared/data/procedure_cascade_config.json"
)
_CASCADE_CONFIG_PATH = os.path.normpath(_CASCADE_CONFIG_PATH)

try:
    with open(_CASCADE_CONFIG_PATH) as f:
        _CASCADE_CONFIG: Dict[str, Any] = json.load(f)["cascade_rules"]
except FileNotFoundError:
    _CASCADE_CONFIG = {}


# ---------------------------------------------------------------------------
# CRUD helpers
# ---------------------------------------------------------------------------

async def create_procedure(db: AsyncSession, data: Dict[str, Any]) -> MedicalProcedure:
    procedure = MedicalProcedure(**data)
    db.add(procedure)
    await db.flush()
    await db.refresh(procedure)
    return procedure


async def get_procedure(db: AsyncSession, procedure_id: int) -> Optional[MedicalProcedure]:
    result = await db.execute(
        select(MedicalProcedure).where(MedicalProcedure.id == procedure_id)
    )
    return result.scalar_one_or_none()


async def list_procedures(
    db: AsyncSession,
    department_id: Optional[int] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> List[MedicalProcedure]:
    query = select(MedicalProcedure)
    if department_id is not None:
        query = query.where(MedicalProcedure.department_id == department_id)
    if date_from is not None:
        query = query.where(MedicalProcedure.scheduled_time >= date_from)
    if date_to is not None:
        query = query.where(MedicalProcedure.scheduled_time <= date_to)
    if status is not None:
        query = query.where(MedicalProcedure.status == status)
    query = query.order_by(MedicalProcedure.scheduled_time).offset(skip).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def update_procedure(
    db: AsyncSession, procedure_id: int, updates: Dict[str, Any]
) -> Optional[MedicalProcedure]:
    procedure = await get_procedure(db, procedure_id)
    if procedure is None:
        return None
    for field, value in updates.items():
        setattr(procedure, field, value)
    procedure.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(procedure)
    return procedure


async def delete_procedure(db: AsyncSession, procedure_id: int) -> bool:
    procedure = await get_procedure(db, procedure_id)
    if procedure is None:
        return False
    await db.delete(procedure)
    await db.flush()
    return True


# ---------------------------------------------------------------------------
# Cascade demand calculation
# ---------------------------------------------------------------------------

def calculate_cascade_demand(procedure: MedicalProcedure) -> List[Dict[str, Any]]:
    """
    Calculate downstream department demand events for a scheduled procedure.

    Returns a list of DemandEvent dicts:
      {department_type, start_time, end_time, intensity_multiplier}
    """
    rule = _CASCADE_CONFIG.get(procedure.type)
    if not rule or rule.get("downstream_department_type") is None:
        return []

    lag_h = rule["lag_hours"]
    window_h = rule["window_hours"]
    start = procedure.scheduled_time + timedelta(hours=lag_h)
    end = start + timedelta(hours=window_h)

    return [
        {
            "department_type": rule["downstream_department_type"],
            "start_time": start,
            "end_time": end,
            "intensity_multiplier": rule["intensity_multiplier"],
            "source_procedure_id": procedure.id,
            "source_procedure_type": procedure.type,
        }
    ]


async def get_demand_events_for_window(
    db: AsyncSession,
    department_type: str,
    window_start: datetime,
    window_end: datetime,
) -> List[Dict[str, Any]]:
    """
    Aggregate all cascade demand events that affect a department type
    within a given time window.
    """
    # Fetch procedures whose cascades could overlap the window
    # A procedure with max possible lag+window (6+4=10h) before window_end
    earliest_scheduled = window_start - timedelta(hours=10)
    result = await db.execute(
        select(MedicalProcedure).where(
            MedicalProcedure.scheduled_time >= earliest_scheduled,
            MedicalProcedure.scheduled_time <= window_end,
            MedicalProcedure.status.notin_(
                [ProcedureStatus.cancelled, ProcedureStatus.completed]
            ),
        )
    )
    procedures = result.scalars().all()

    events = []
    for proc in procedures:
        for event in calculate_cascade_demand(proc):
            if (
                event["department_type"] == department_type
                and event["start_time"] < window_end
                and event["end_time"] > window_start
            ):
                events.append(event)

    return events
