from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User, UserRole
from app.models.schedule import Schedule, ShiftAssignment, SwapRequest, ScheduleStatus
from app.schemas.schedule import (
    ScheduleCreate,
    ScheduleResponse,
    ScheduleListResponse,
    ShiftAssignmentResponse,
    SwapRequestCreate,
    SwapRequestResponse,
    SwapRequestUpdate,
    GenerateScheduleRequest,
    GenerateScheduleResponse,
)

router = APIRouter()


@router.get("", response_model=ScheduleListResponse)
async def list_schedules(
    department_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List schedules with optional filtering."""
    query = select(Schedule).options(
        selectinload(Schedule.department),
        selectinload(Schedule.assignments).selectinload(ShiftAssignment.staff),
    )

    if department_id:
        query = query.where(Schedule.department_id == department_id)
    if status:
        query = query.where(Schedule.status == status)
    if start_date:
        query = query.where(Schedule.start_date >= start_date)
    if end_date:
        query = query.where(Schedule.end_date <= end_date)

    query = query.order_by(Schedule.start_date.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    schedules = result.scalars().all()

    return ScheduleListResponse(
        items=[ScheduleResponse.model_validate(s) for s in schedules],
        total=len(schedules),
        skip=skip,
        limit=limit,
    )


@router.get("/{schedule_id}", response_model=ScheduleResponse)
async def get_schedule(
    schedule_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a specific schedule with all shift assignments."""
    result = await db.execute(
        select(Schedule)
        .options(
            selectinload(Schedule.department),
            selectinload(Schedule.assignments).selectinload(ShiftAssignment.staff),
        )
        .where(Schedule.id == schedule_id)
    )
    schedule = result.scalar_one_or_none()

    if not schedule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Schedule not found",
        )

    return ScheduleResponse.model_validate(schedule)


@router.post("", response_model=ScheduleResponse, status_code=status.HTTP_201_CREATED)
async def create_schedule(
    schedule_data: ScheduleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new schedule (admin only)."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    schedule = Schedule(
        department_id=schedule_data.department_id,
        start_date=schedule_data.start_date,
        end_date=schedule_data.end_date,
        status=ScheduleStatus.DRAFT,
        created_by=current_user.id,
    )
    db.add(schedule)
    await db.flush()
    await db.refresh(schedule, attribute_names=["id", "department_id", "start_date", "end_date", "status", "created_by", "published_at", "created_at"])

    result = await db.execute(
        select(Schedule)
        .options(selectinload(Schedule.assignments).selectinload(ShiftAssignment.staff))
        .where(Schedule.id == schedule.id)
    )
    schedule = result.scalar_one()

    return ScheduleResponse.model_validate(schedule)


@router.post("/{schedule_id}/publish", response_model=ScheduleResponse)
async def publish_schedule(
    schedule_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Publish a draft schedule."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    result = await db.execute(select(Schedule).where(Schedule.id == schedule_id))
    schedule = result.scalar_one_or_none()

    if not schedule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Schedule not found",
        )

    if schedule.status != ScheduleStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only draft schedules can be published",
        )

    from datetime import datetime

    schedule.status = ScheduleStatus.PUBLISHED
    schedule.published_at = datetime.utcnow()

    await db.flush()

    result = await db.execute(
        select(Schedule)
        .options(selectinload(Schedule.assignments).selectinload(ShiftAssignment.staff))
        .where(Schedule.id == schedule.id)
    )
    schedule = result.scalar_one()

    return ScheduleResponse.model_validate(schedule)


@router.post("/generate", response_model=GenerateScheduleResponse)
async def generate_schedule(
    request: GenerateScheduleRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate an optimized schedule using OR-Tools."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    # Import scheduler service
    from app.services.optimization.scheduler import ScheduleOptimizer

    optimizer = ScheduleOptimizer(db)
    result = await optimizer.generate_schedule(
        department_id=request.department_id,
        start_date=request.start_date,
        end_date=request.end_date,
        use_predictions=request.use_predictions,
    )

    return result


@router.get("/{schedule_id}/assignments", response_model=List[ShiftAssignmentResponse])
async def get_schedule_assignments(
    schedule_id: int,
    staff_id: Optional[int] = Query(None),
    shift_date: Optional[date] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get shift assignments for a schedule."""
    query = (
        select(ShiftAssignment)
        .options(
            selectinload(ShiftAssignment.staff),
            selectinload(ShiftAssignment.schedule).selectinload(Schedule.department),
        )
        .where(ShiftAssignment.schedule_id == schedule_id)
    )

    if staff_id:
        query = query.where(ShiftAssignment.staff_id == staff_id)
    if shift_date:
        query = query.where(ShiftAssignment.shift_date == shift_date)

    result = await db.execute(query)
    assignments = result.scalars().all()

    return [ShiftAssignmentResponse.model_validate(a) for a in assignments]


# Swap Requests
@router.post("/swaps", response_model=SwapRequestResponse, status_code=status.HTTP_201_CREATED)
async def create_swap_request(
    swap_data: SwapRequestCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a shift swap request."""
    from app.models.staff import Staff

    # Get requester's staff record
    result = await db.execute(
        select(Staff).where(Staff.user_id == current_user.id)
    )
    requester_staff = result.scalar_one_or_none()

    if not requester_staff:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not a staff member",
        )

    # Verify target assignment exists
    result = await db.execute(
        select(ShiftAssignment).where(ShiftAssignment.id == swap_data.target_assignment_id)
    )
    target_assignment = result.scalar_one_or_none()

    if not target_assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target assignment not found",
        )

    swap_request = SwapRequest(
        requester_id=requester_staff.id,
        target_assignment_id=swap_data.target_assignment_id,
        proposed_staff_id=swap_data.proposed_staff_id,
        status="pending",
    )
    db.add(swap_request)
    await db.flush()
    await db.refresh(swap_request)

    return SwapRequestResponse.model_validate(swap_request)


@router.put("/swaps/{swap_id}", response_model=SwapRequestResponse)
async def update_swap_request(
    swap_id: int,
    update_data: SwapRequestUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Approve or reject a swap request (admin only)."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    result = await db.execute(
        select(SwapRequest).where(SwapRequest.id == swap_id)
    )
    swap_request = result.scalar_one_or_none()

    if not swap_request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Swap request not found",
        )

    if swap_request.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Can only update pending swap requests",
        )

    from datetime import datetime

    swap_request.status = update_data.status
    swap_request.reviewed_by = current_user.id
    swap_request.reviewed_at = datetime.utcnow()

    # If approved, swap the assignments
    if update_data.status == "approved":
        # Implementation for actually swapping shifts would go here
        pass

    await db.flush()
    await db.refresh(swap_request)

    return SwapRequestResponse.model_validate(swap_request)


@router.get("/swaps/suggestions/{assignment_id}", response_model=List[dict])
async def get_swap_suggestions(
    assignment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get smart swap suggestions for an assignment."""
    from app.services.optimization.swap_suggester import SwapSuggester

    suggester = SwapSuggester(db)
    suggestions = await suggester.get_suggestions(assignment_id)

    return suggestions
