"""
Notification service for push notifications.

Supports:
- FCM (Firebase Cloud Messaging) for mobile push
- WebSocket notifications for web
- Informational notifications (no action buttons)
"""
from datetime import datetime
from typing import Dict, List, Any, Optional
from enum import Enum

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class NotificationType(str, Enum):
    """Types of notifications."""
    SCHEDULE_PUBLISHED = "schedule_published"
    SHIFT_REMINDER = "shift_reminder"
    SWAP_REQUEST = "swap_request"
    SWAP_APPROVED = "swap_approved"
    SWAP_REJECTED = "swap_rejected"
    COVERAGE_ALERT = "coverage_alert"
    ACUITY_ALERT = "acuity_alert"
    SYSTEM_ALERT = "system_alert"


class NotificationService:
    """
    Service for sending notifications via FCM and WebSocket.

    All notifications are informational with deep links to the app.
    """

    def __init__(self):
        self._fcm_initialized = False
        self._initialize_fcm()

    def _initialize_fcm(self) -> None:
        """Initialize Firebase Cloud Messaging."""
        if not settings.firebase_project_id:
            logger.info("FCM not configured, push notifications disabled")
            return

        try:
            import firebase_admin
            from firebase_admin import credentials

            if not firebase_admin._apps:
                cred = credentials.Certificate({
                    "type": "service_account",
                    "project_id": settings.firebase_project_id,
                    "private_key_id": settings.firebase_private_key_id,
                    "private_key": settings.firebase_private_key.replace("\\n", "\n") if settings.firebase_private_key else "",
                    "client_email": settings.firebase_client_email,
                    "client_id": settings.firebase_client_id,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                })
                firebase_admin.initialize_app(cred)

            self._fcm_initialized = True
            logger.info("FCM initialized successfully")
        except Exception as e:
            logger.warning("Failed to initialize FCM", error=str(e))

    async def send_notification(
        self,
        user_id: int,
        notification_type: NotificationType,
        title: str,
        body: str,
        data: Optional[Dict[str, Any]] = None,
        fcm_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send a notification to a user.

        Args:
            user_id: Target user ID
            notification_type: Type of notification
            title: Notification title
            body: Notification body
            data: Additional data payload
            fcm_token: User's FCM token for push notification

        Returns:
            Result with success status
        """
        result = {
            "user_id": user_id,
            "type": notification_type.value,
            "websocket_sent": False,
            "push_sent": False,
        }

        # Prepare notification data
        notification_data = {
            "type": notification_type.value,
            "title": title,
            "body": body,
            "timestamp": datetime.utcnow().isoformat(),
            "deep_link": self._get_deep_link(notification_type, data),
            **(data or {}),
        }

        # Send via WebSocket
        try:
            from .websocket_manager import WebSocketManager

            ws_manager = WebSocketManager()
            sent = await ws_manager.broadcast_to_user(user_id, notification_data)
            result["websocket_sent"] = sent > 0
        except Exception as e:
            logger.warning("Failed to send WebSocket notification", error=str(e))

        # Send via FCM if token provided
        if fcm_token and self._fcm_initialized:
            try:
                result["push_sent"] = await self._send_fcm(
                    token=fcm_token,
                    title=title,
                    body=body,
                    data=notification_data,
                )
            except Exception as e:
                logger.warning("Failed to send FCM notification", error=str(e))

        return result

    async def send_bulk_notification(
        self,
        user_ids: List[int],
        notification_type: NotificationType,
        title: str,
        body: str,
        data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Send notification to multiple users.

        Args:
            user_ids: List of target user IDs
            notification_type: Type of notification
            title: Notification title
            body: Notification body
            data: Additional data payload

        Returns:
            Result with counts
        """
        results = {
            "total_users": len(user_ids),
            "websocket_sent": 0,
            "push_sent": 0,
        }

        for user_id in user_ids:
            result = await self.send_notification(
                user_id=user_id,
                notification_type=notification_type,
                title=title,
                body=body,
                data=data,
            )
            if result["websocket_sent"]:
                results["websocket_sent"] += 1
            if result["push_sent"]:
                results["push_sent"] += 1

        return results

    async def send_channel_notification(
        self,
        channel: str,
        notification_type: NotificationType,
        title: str,
        body: str,
        data: Optional[Dict[str, Any]] = None,
    ) -> int:
        """
        Send notification to all subscribers of a channel.

        Args:
            channel: Channel name
            notification_type: Type of notification
            title: Notification title
            body: Notification body
            data: Additional data payload

        Returns:
            Number of users notified
        """
        notification_data = {
            "type": notification_type.value,
            "title": title,
            "body": body,
            "timestamp": datetime.utcnow().isoformat(),
            "deep_link": self._get_deep_link(notification_type, data),
            **(data or {}),
        }

        try:
            from .websocket_manager import WebSocketManager

            ws_manager = WebSocketManager()
            return await ws_manager.broadcast_to_channel(channel, notification_data)
        except Exception as e:
            logger.warning("Failed to send channel notification", error=str(e))
            return 0

    async def _send_fcm(
        self,
        token: str,
        title: str,
        body: str,
        data: Dict[str, Any],
    ) -> bool:
        """Send FCM push notification."""
        if not self._fcm_initialized:
            return False

        try:
            from firebase_admin import messaging

            # Convert all data values to strings (FCM requirement)
            string_data = {k: str(v) for k, v in data.items()}

            message = messaging.Message(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                data=string_data,
                token=token,
                android=messaging.AndroidConfig(
                    priority="high",
                    notification=messaging.AndroidNotification(
                        click_action="FLUTTER_NOTIFICATION_CLICK",
                    ),
                ),
                apns=messaging.APNSConfig(
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(
                            sound="default",
                        ),
                    ),
                ),
            )

            response = messaging.send(message)
            logger.debug("FCM sent", message_id=response)
            return True

        except Exception as e:
            logger.warning("FCM send failed", error=str(e))
            return False

    def _get_deep_link(
        self,
        notification_type: NotificationType,
        data: Optional[Dict[str, Any]],
    ) -> str:
        """Generate deep link for notification type."""
        base = "staffingscheduler://"
        data = data or {}

        links = {
            NotificationType.SCHEDULE_PUBLISHED: f"schedules/{data.get('schedule_id', '')}",
            NotificationType.SHIFT_REMINDER: f"schedules/shift/{data.get('assignment_id', '')}",
            NotificationType.SWAP_REQUEST: f"swaps/{data.get('swap_id', '')}",
            NotificationType.SWAP_APPROVED: f"swaps/{data.get('swap_id', '')}",
            NotificationType.SWAP_REJECTED: f"swaps/{data.get('swap_id', '')}",
            NotificationType.COVERAGE_ALERT: f"dashboard",
            NotificationType.ACUITY_ALERT: f"patients/{data.get('patient_id', '')}",
            NotificationType.SYSTEM_ALERT: "notifications",
        }

        return base + links.get(notification_type, "")


# Convenience functions for common notifications
async def notify_schedule_published(
    department_id: int,
    schedule_id: int,
    start_date: str,
    end_date: str,
) -> int:
    """Notify all staff when a schedule is published."""
    service = NotificationService()
    return await service.send_channel_notification(
        channel=f"schedules:{department_id}",
        notification_type=NotificationType.SCHEDULE_PUBLISHED,
        title="New Schedule Published",
        body=f"Schedule for {start_date} to {end_date} is now available",
        data={"schedule_id": schedule_id},
    )


async def notify_swap_request(
    target_user_id: int,
    requester_name: str,
    shift_date: str,
    swap_id: int,
) -> Dict[str, Any]:
    """Notify user of a swap request."""
    service = NotificationService()
    return await service.send_notification(
        user_id=target_user_id,
        notification_type=NotificationType.SWAP_REQUEST,
        title="Swap Request",
        body=f"{requester_name} requested to swap shifts on {shift_date}",
        data={"swap_id": swap_id},
    )


async def notify_coverage_alert(
    department_id: int,
    shift_date: str,
    shortage_type: str,
) -> int:
    """Notify department of coverage shortage."""
    service = NotificationService()
    return await service.send_channel_notification(
        channel=f"department:{department_id}",
        notification_type=NotificationType.COVERAGE_ALERT,
        title="Coverage Alert",
        body=f"{shortage_type} shortage for {shift_date}",
        data={"department_id": department_id, "date": shift_date},
    )
