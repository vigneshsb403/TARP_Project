"""
Auto-reassignment service.

When a staff member rejects an assignment (schedule shifts or bed),
this service finds the next best candidate and reassigns automatically.
Candidates are scored by workload (fewer shifts = higher priority),
and the system avoids re-asking staff who already rejected.
"""
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification, NotificationType, NotificationResponse
from app.models.staff import Staff
from app.models.schedule import ShiftAssignment
from app.models.bed import Bed


async def handle_schedule_rejection(
    db: AsyncSession,
    notification: Notification,
) -> Optional[Notification]:
    """
    When a staff member rejects a schedule assignment:
    1. Reassign their shifts to the next best candidate
    2. Send the new candidate a notification
    Returns the new notification if a candidate was found, else None.
    """
    if not notification.entity_id or notification.entity_type != "schedule":
        return None

    schedule_id = notification.entity_id
    rejected_staff_id = notification.staff_id
    department_id = notification.department_id

    if not rejected_staff_id or not department_id:
        return None

    # Get the role of the staff who rejected
    rejector = await db.execute(select(Staff).where(Staff.id == rejected_staff_id))
    rejector_staff = rejector.scalar_one_or_none()
    if not rejector_staff:
        return None

    target_role = rejector_staff.role

    # Find all staff who already rejected this same schedule assignment
    already_asked_result = await db.execute(
        select(Notification.staff_id).where(
            Notification.entity_type == "schedule",
            Notification.entity_id == schedule_id,
            Notification.staff_id.isnot(None),
        )
    )
    already_asked_ids = {row[0] for row in already_asked_result.all()}

    # Find the next best candidate: same department, same role, not already asked, has a user account
    # Score by workload: count their existing shift assignments in this schedule
    candidates = await db.execute(
        select(
            Staff,
            func.count(ShiftAssignment.id).label("shift_count"),
        )
        .outerjoin(
            ShiftAssignment,
            and_(
                ShiftAssignment.staff_id == Staff.id,
                ShiftAssignment.schedule_id == schedule_id,
            ),
        )
        .where(
            Staff.department_id == department_id,
            Staff.role == target_role,
            Staff.user_id.isnot(None),
            Staff.id.notin_(already_asked_ids),
        )
        .group_by(Staff.id)
        .order_by(func.count(ShiftAssignment.id).asc())
    )
    candidate_rows = candidates.all()

    if not candidate_rows:
        # No more candidates - notify admin
        await _notify_admin_no_candidates(db, notification, target_role.value)
        return None

    # Pick the best candidate (lowest workload)
    best_staff = candidate_rows[0][0]

    # Reassign the rejected staff's shifts to the new candidate
    shifts_result = await db.execute(
        select(ShiftAssignment).where(
            ShiftAssignment.schedule_id == schedule_id,
            ShiftAssignment.staff_id == rejected_staff_id,
        )
    )
    shifts = shifts_result.scalars().all()

    for shift in shifts:
        shift.staff_id = best_staff.id

    shift_count = len(shifts)

    # Determine date range from the shifts
    if shifts:
        dates = [s.shift_date for s in shifts]
        start_str = min(dates).strftime("%b %d")
        end_str = max(dates).strftime("%b %d, %Y")
    else:
        start_str = "upcoming"
        end_str = "period"

    # Get department name
    from app.models.department import Department
    dept_result = await db.execute(select(Department).where(Department.id == department_id))
    dept = dept_result.scalar_one_or_none()
    dept_name = dept.name if dept else f"Department {department_id}"

    # Create notification for the new candidate
    new_notification = Notification(
        user_id=best_staff.user_id,
        type=NotificationType.SHIFT_ASSIGNED,
        title="New Schedule Assignment",
        message=(
            f"You have been assigned {shift_count} shift{'s' if shift_count != 1 else ''} "
            f"in {dept_name} from {start_str} to {end_str}."
        ),
        requires_response=True,
        entity_type="schedule",
        entity_id=schedule_id,
        staff_id=best_staff.id,
        department_id=department_id,
    )
    db.add(new_notification)
    await db.flush()

    return new_notification


async def handle_bed_rejection(
    db: AsyncSession,
    notification: Notification,
) -> Optional[Notification]:
    """
    When a staff member rejects a bed assignment:
    1. Find the next best candidate for that bed
    2. Reassign the bed
    3. Send the new candidate a notification
    """
    if not notification.entity_id or notification.entity_type != "bed":
        return None

    bed_id = notification.entity_id
    rejected_staff_id = notification.staff_id
    department_id = notification.department_id

    if not rejected_staff_id or not department_id:
        return None

    rejector = await db.execute(select(Staff).where(Staff.id == rejected_staff_id))
    rejector_staff = rejector.scalar_one_or_none()
    if not rejector_staff:
        return None

    target_role = rejector_staff.role

    # Find staff who already were asked about this bed
    already_asked_result = await db.execute(
        select(Notification.staff_id).where(
            Notification.entity_type == "bed",
            Notification.entity_id == bed_id,
            Notification.staff_id.isnot(None),
        )
    )
    already_asked_ids = {row[0] for row in already_asked_result.all()}

    # Find candidates: same department, same role, has user account, not already asked
    # Score by number of beds currently assigned (fewer = better)
    candidates = await db.execute(
        select(
            Staff,
            func.count(Bed.id).label("bed_count"),
        )
        .outerjoin(Bed, Bed.staff_id == Staff.id)
        .where(
            Staff.department_id == department_id,
            Staff.role == target_role,
            Staff.user_id.isnot(None),
            Staff.id.notin_(already_asked_ids),
        )
        .group_by(Staff.id)
        .order_by(func.count(Bed.id).asc())
    )
    candidate_rows = candidates.all()

    if not candidate_rows:
        await _notify_admin_no_candidates(db, notification, target_role.value)
        # Unassign the bed since nobody is available
        bed_result = await db.execute(select(Bed).where(Bed.id == bed_id))
        bed = bed_result.scalar_one_or_none()
        if bed:
            bed.staff_id = None
        return None

    best_staff = candidate_rows[0][0]

    # Reassign the bed
    bed_result = await db.execute(select(Bed).where(Bed.id == bed_id))
    bed = bed_result.scalar_one_or_none()
    if not bed:
        return None

    bed.staff_id = best_staff.id
    patient_name = None
    if bed.patient_id:
        from app.models.patient import Patient
        pat_result = await db.execute(select(Patient).where(Patient.id == bed.patient_id))
        patient = pat_result.scalar_one_or_none()
        patient_name = patient.name if patient else None

    message = f"You have been assigned to bed {bed.label}."
    if patient_name:
        message = f"You have been assigned to bed {bed.label} (patient: {patient_name})."

    new_notification = Notification(
        user_id=best_staff.user_id,
        type=NotificationType.SHIFT_ASSIGNED,
        title="Bed Assignment",
        message=message,
        requires_response=True,
        entity_type="bed",
        entity_id=bed_id,
        staff_id=best_staff.id,
        department_id=department_id,
    )
    db.add(new_notification)
    await db.flush()

    return new_notification


async def _notify_admin_no_candidates(
    db: AsyncSession,
    original_notification: Notification,
    role: str,
) -> None:
    """Notify admin that no more candidates are available for reassignment."""
    from app.models.user import User, UserRole

    admin_result = await db.execute(
        select(User).where(User.role == UserRole.ADMIN, User.is_active == True).limit(1)
    )
    admin = admin_result.scalar_one_or_none()
    if not admin:
        return

    entity_desc = original_notification.entity_type or "assignment"

    notification = Notification(
        user_id=admin.id,
        type=NotificationType.COVERAGE_ALERT,
        title="No Staff Available - Manual Action Required",
        message=(
            f"All available {role}s have rejected the {entity_desc} assignment. "
            f"Original: {original_notification.message}. "
            f"Please manually assign staff or adjust the schedule."
        ),
        requires_response=False,
    )
    db.add(notification)
