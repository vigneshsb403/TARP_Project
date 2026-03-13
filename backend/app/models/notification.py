from datetime import datetime
from enum import Enum

from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Enum as SQLEnum, Text
from sqlalchemy.orm import relationship

from app.core.database import Base


class NotificationType(str, Enum):
    SHIFT_ASSIGNED = "shift_assigned"
    SCHEDULE_PUBLISHED = "schedule_published"
    SWAP_REQUEST = "swap_request"
    SWAP_APPROVED = "swap_approved"
    SWAP_REJECTED = "swap_rejected"
    COVERAGE_ALERT = "coverage_alert"
    SYSTEM = "system"


class NotificationResponse(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    type = Column(SQLEnum(NotificationType), nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False, index=True)
    requires_response = Column(Boolean, default=False)
    response = Column(SQLEnum(NotificationResponse), nullable=True)
    responded_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Tracking for auto-reassignment chain
    entity_type = Column(String(50), nullable=True)   # "schedule" or "bed"
    entity_id = Column(Integer, nullable=True)         # schedule_id or bed_id
    staff_id = Column(Integer, ForeignKey("staff.id"), nullable=True)
    department_id = Column(Integer, nullable=True)

    user = relationship("User")
    staff = relationship("Staff", foreign_keys=[staff_id])

    def __repr__(self):
        return f"<Notification {self.id}: {self.type} for user {self.user_id}>"
