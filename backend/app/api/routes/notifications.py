from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User, UserRole
from app.models.notification import (
    Notification,
    NotificationType,
    NotificationResponse as NotifResponseEnum,
)

router = APIRouter()


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: NotificationType
    title: str
    message: str
    is_read: bool
    requires_response: bool
    response: Optional[str] = None
    responded_at: Optional[datetime] = None
    created_at: datetime


class NotificationListOut(BaseModel):
    items: List[NotificationOut]
    unread_count: int


class AdminNotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    user_name: Optional[str] = None
    user_role: Optional[str] = None
    type: NotificationType
    title: str
    message: str
    requires_response: bool
    response: Optional[str] = None
    responded_at: Optional[datetime] = None
    created_at: datetime


@router.get("", response_model=NotificationListOut)
async def get_notifications(
    unread_only: bool = Query(False),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get notifications for the current user."""
    query = select(Notification).where(Notification.user_id == current_user.id)

    if unread_only:
        query = query.where(Notification.is_read == False)

    query = query.order_by(Notification.created_at.desc()).limit(limit)
    result = await db.execute(query)
    notifications = result.scalars().all()

    count_query = select(func.count()).select_from(Notification).where(
        Notification.user_id == current_user.id,
        Notification.is_read == False,
    )
    count_result = await db.execute(count_query)
    unread_count = count_result.scalar() or 0

    return NotificationListOut(
        items=[NotificationOut.model_validate(n) for n in notifications],
        unread_count=unread_count,
    )


@router.post("/{notification_id}/read")
async def mark_notification_read(
    notification_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Mark a single notification as read."""
    await db.execute(
        update(Notification)
        .where(Notification.id == notification_id, Notification.user_id == current_user.id)
        .values(is_read=True)
    )
    return {"status": "ok"}


@router.post("/read-all")
async def mark_all_read(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Mark all notifications as read for the current user."""
    await db.execute(
        update(Notification)
        .where(Notification.user_id == current_user.id, Notification.is_read == False)
        .values(is_read=True)
    )
    return {"status": "ok"}


@router.post("/{notification_id}/accept")
async def accept_notification(
    notification_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Accept an assignment notification."""
    result = await db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,
        )
    )
    notif = result.scalar_one_or_none()
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    if not notif.requires_response:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This notification does not require a response")
    if notif.response is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Already responded")

    notif.response = NotifResponseEnum.ACCEPTED
    notif.responded_at = datetime.utcnow()
    notif.is_read = True
    return {"status": "accepted"}


@router.post("/{notification_id}/reject")
async def reject_notification(
    notification_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Reject an assignment notification and auto-reassign to next best candidate."""
    result = await db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,
        )
    )
    notif = result.scalar_one_or_none()
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    if not notif.requires_response:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This notification does not require a response")
    if notif.response is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Already responded")

    notif.response = NotifResponseEnum.REJECTED
    notif.responded_at = datetime.utcnow()
    notif.is_read = True

    # Auto-reassign to next best candidate
    from app.services.reassignment import handle_schedule_rejection, handle_bed_rejection

    reassigned_to = None
    if notif.entity_type == "schedule":
        new_notif = await handle_schedule_rejection(db, notif)
        if new_notif and new_notif.staff:
            reassigned_to = new_notif.staff.name
        elif new_notif and new_notif.staff_id:
            from app.models.staff import Staff
            s = await db.execute(select(Staff).where(Staff.id == new_notif.staff_id))
            staff = s.scalar_one_or_none()
            reassigned_to = staff.name if staff else None
    elif notif.entity_type == "bed":
        new_notif = await handle_bed_rejection(db, notif)
        if new_notif and new_notif.staff_id:
            from app.models.staff import Staff
            s = await db.execute(select(Staff).where(Staff.id == new_notif.staff_id))
            staff = s.scalar_one_or_none()
            reassigned_to = staff.name if staff else None

    return {
        "status": "rejected",
        "reassigned_to": reassigned_to,
        "message": f"Auto-reassigned to {reassigned_to}" if reassigned_to else "No available candidates — admin notified",
    }


@router.get("/responses", response_model=List[AdminNotificationOut])
async def get_notification_responses(
    pending_only: bool = Query(False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all actionable notifications with their responses (admin only)."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")

    query = (
        select(Notification)
        .options(selectinload(Notification.user))
        .where(Notification.requires_response == True)
        .order_by(Notification.created_at.desc())
        .limit(100)
    )

    if pending_only:
        query = query.where(Notification.response.is_(None))

    result = await db.execute(query)
    notifications = result.scalars().all()

    items = []
    for n in notifications:
        items.append(AdminNotificationOut(
            id=n.id,
            user_id=n.user_id,
            user_name=n.user.name if n.user else None,
            user_role=n.user.role.value if n.user and hasattr(n.user.role, "value") else None,
            type=n.type,
            title=n.title,
            message=n.message,
            requires_response=n.requires_response,
            response=n.response.value if n.response else None,
            responded_at=n.responded_at,
            created_at=n.created_at,
        ))

    return items
