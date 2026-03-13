from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.staff import Staff
from app.schemas.staff import (
    StaffCreate,
    StaffUpdate,
    StaffResponse,
    StaffListResponse,
    StaffAvailabilityCreate,
    StaffAvailabilityResponse,
)

router = APIRouter()


@router.get("", response_model=StaffListResponse)
async def list_staff(
    department_id: Optional[int] = Query(None),
    role: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all staff members with optional filtering."""
    query = select(Staff).options(selectinload(Staff.department))

    if department_id:
        query = query.where(Staff.department_id == department_id)
    if role:
        query = query.where(Staff.role == role)

    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    staff_list = result.scalars().all()

    # Get total count
    count_query = select(Staff)
    if department_id:
        count_query = count_query.where(Staff.department_id == department_id)
    if role:
        count_query = count_query.where(Staff.role == role)

    count_result = await db.execute(count_query)
    total = len(count_result.scalars().all())

    return StaffListResponse(
        items=[StaffResponse.model_validate(s) for s in staff_list],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{staff_id}", response_model=StaffResponse)
async def get_staff(
    staff_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a specific staff member."""
    result = await db.execute(
        select(Staff)
        .options(selectinload(Staff.department))
        .where(Staff.id == staff_id)
    )
    staff = result.scalar_one_or_none()

    if not staff:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff member not found",
        )

    return StaffResponse.model_validate(staff)


@router.post("", response_model=StaffResponse, status_code=status.HTTP_201_CREATED)
async def create_staff(
    staff_data: StaffCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new staff member (admin only)."""
    from app.models.user import UserRole

    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    # Check for duplicate employee_id
    existing = await db.execute(
        select(Staff).where(Staff.employee_id == staff_data.employee_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Employee ID '{staff_data.employee_id}' already exists",
        )

    staff = Staff(
        user_id=staff_data.user_id,
        employee_id=staff_data.employee_id,
        name=staff_data.name,
        role=staff_data.role,
        department_id=staff_data.department_id,
        skills=staff_data.skills,
        certifications=staff_data.certifications,
        max_hours_weekly=staff_data.max_hours_weekly,
        preferences=staff_data.preferences,
    )
    db.add(staff)
    await db.flush()
    await db.refresh(staff)

    return StaffResponse.model_validate(staff)


@router.put("/{staff_id}", response_model=StaffResponse)
async def update_staff(
    staff_id: int,
    staff_data: StaffUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a staff member."""
    result = await db.execute(select(Staff).where(Staff.id == staff_id))
    staff = result.scalar_one_or_none()

    if not staff:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff member not found",
        )

    # Update fields
    update_data = staff_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(staff, field, value)

    await db.flush()
    await db.refresh(staff)

    return StaffResponse.model_validate(staff)


@router.delete("/{staff_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_staff(
    staff_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a staff member (admin only)."""
    from app.models.user import UserRole

    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    result = await db.execute(select(Staff).where(Staff.id == staff_id))
    staff = result.scalar_one_or_none()

    if not staff:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff member not found",
        )

    await db.delete(staff)


@router.post("/{staff_id}/availability", response_model=StaffAvailabilityResponse)
async def set_staff_availability(
    staff_id: int,
    availability: StaffAvailabilityCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Set staff availability for a date."""
    from app.models.staff import StaffAvailability

    result = await db.execute(select(Staff).where(Staff.id == staff_id))
    staff = result.scalar_one_or_none()

    if not staff:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff member not found",
        )

    # Check existing availability
    existing = await db.execute(
        select(StaffAvailability).where(
            StaffAvailability.staff_id == staff_id,
            StaffAvailability.date == availability.date,
        )
    )
    existing_record = existing.scalar_one_or_none()

    if existing_record:
        existing_record.is_available = availability.is_available
        existing_record.reason = availability.reason
        await db.flush()
        await db.refresh(existing_record)
        return StaffAvailabilityResponse.model_validate(existing_record)

    new_availability = StaffAvailability(
        staff_id=staff_id,
        date=availability.date,
        is_available=availability.is_available,
        reason=availability.reason,
    )
    db.add(new_availability)
    await db.flush()
    await db.refresh(new_availability)

    return StaffAvailabilityResponse.model_validate(new_availability)
