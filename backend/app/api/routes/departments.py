from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User, UserRole
from app.models.department import Department
from app.models.patient import Patient
from app.models.staff import Staff
from app.schemas.department import (
    DepartmentCreate,
    DepartmentUpdate,
    DepartmentResponse,
    DepartmentListResponse,
    DepartmentStatsResponse,
)

router = APIRouter()


@router.get("", response_model=DepartmentListResponse)
async def list_departments(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all departments."""
    result = await db.execute(
        select(Department).offset(skip).limit(limit)
    )
    departments = result.scalars().all()

    return DepartmentListResponse(
        items=[DepartmentResponse.model_validate(d) for d in departments],
        total=len(departments),
        skip=skip,
        limit=limit,
    )


@router.get("/{department_id}", response_model=DepartmentResponse)
async def get_department(
    department_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a specific department."""
    result = await db.execute(
        select(Department).where(Department.id == department_id)
    )
    department = result.scalar_one_or_none()

    if not department:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found",
        )

    return DepartmentResponse.model_validate(department)


@router.post("", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
async def create_department(
    dept_data: DepartmentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new department (admin only)."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    department = Department(
        name=dept_data.name,
        abbreviation=dept_data.abbreviation,
        type=dept_data.type,
        bed_count=dept_data.bed_count,
        nurse_ratio=dept_data.nurse_ratio,
        doctor_ratio=dept_data.doctor_ratio,
        min_staff_day=dept_data.min_staff_day,
        min_staff_night=dept_data.min_staff_night,
    )
    db.add(department)
    await db.flush()
    await db.refresh(department)

    return DepartmentResponse.model_validate(department)


@router.put("/{department_id}", response_model=DepartmentResponse)
async def update_department(
    department_id: int,
    dept_data: DepartmentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a department (admin only)."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    result = await db.execute(
        select(Department).where(Department.id == department_id)
    )
    department = result.scalar_one_or_none()

    if not department:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found",
        )

    update_data = dept_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(department, field, value)

    await db.flush()
    await db.refresh(department)

    return DepartmentResponse.model_validate(department)


@router.get("/{department_id}/stats", response_model=DepartmentStatsResponse)
async def get_department_stats(
    department_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get current stats for a department."""
    result = await db.execute(
        select(Department).where(Department.id == department_id)
    )
    department = result.scalar_one_or_none()

    if not department:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found",
        )

    # Count current patients
    patient_count_result = await db.execute(
        select(func.count(Patient.id)).where(
            Patient.department_id == department_id,
            Patient.discharge_date.is_(None),
        )
    )
    current_patients = patient_count_result.scalar()

    # Count staff
    staff_count_result = await db.execute(
        select(func.count(Staff.id)).where(Staff.department_id == department_id)
    )
    total_staff = staff_count_result.scalar()

    # Calculate bed occupancy
    occupancy_rate = (current_patients / department.bed_count * 100) if department.bed_count > 0 else 0

    # Get average acuity (simplified - would need to join with acuity scores)
    avg_acuity = 0.0  # Placeholder

    return DepartmentStatsResponse(
        department_id=department_id,
        current_patients=current_patients,
        total_beds=department.bed_count,
        occupancy_rate=round(occupancy_rate, 1),
        total_staff=total_staff,
        average_acuity=avg_acuity,
    )


@router.get("/{department_id}/staff", response_model=List[dict])
async def get_department_staff(
    department_id: int,
    role: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all staff assigned to a department."""
    query = select(Staff).where(Staff.department_id == department_id)

    if role:
        query = query.where(Staff.role == role)

    result = await db.execute(query)
    staff_list = result.scalars().all()

    from app.schemas.staff import StaffResponse
    return [StaffResponse.model_validate(s).model_dump() for s in staff_list]
