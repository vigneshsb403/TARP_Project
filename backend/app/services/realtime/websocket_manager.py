"""
WebSocket connection manager with channel-based subscriptions.

Supports:
- Channel-based pub/sub
- User-specific connections
- Broadcast to channels
- Connection state management
"""
import asyncio
from datetime import datetime
from typing import Dict, Set, List, Any, Optional
from dataclasses import dataclass, field

from fastapi import WebSocket
from starlette.websockets import WebSocketState

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ConnectionInfo:
    """Information about a WebSocket connection."""
    websocket: WebSocket
    user_id: int
    connected_at: datetime
    subscribed_channels: Set[str] = field(default_factory=set)


class WebSocketManager:
    """
    Manages WebSocket connections with channel-based subscriptions.

    Channel patterns:
    - vitals:{department_id} - Real-time vital signs
    - schedules:{department_id} - Schedule changes
    - notifications:{user_id} - User notifications
    - department:{department_id} - General department updates
    - alerts - System-wide alerts
    """

    _instance: Optional["WebSocketManager"] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self._connections: Dict[WebSocket, ConnectionInfo] = {}
        self._channels: Dict[str, Set[WebSocket]] = {}
        self._user_connections: Dict[int, Set[WebSocket]] = {}
        self._lock = asyncio.Lock()
        self._initialized = True

    async def connect(self, websocket: WebSocket, user_id: int) -> None:
        """
        Accept a new WebSocket connection.

        Args:
            websocket: The WebSocket connection
            user_id: Authenticated user ID
        """
        await websocket.accept()

        async with self._lock:
            self._connections[websocket] = ConnectionInfo(
                websocket=websocket,
                user_id=user_id,
                connected_at=datetime.utcnow(),
            )

            if user_id not in self._user_connections:
                self._user_connections[user_id] = set()
            self._user_connections[user_id].add(websocket)

        logger.info("WebSocket connected", user_id=user_id, total_connections=len(self._connections))

    async def disconnect(self, websocket: WebSocket) -> None:
        """
        Handle WebSocket disconnection.

        Args:
            websocket: The disconnected WebSocket
        """
        async with self._lock:
            if websocket not in self._connections:
                return

            info = self._connections[websocket]

            # Remove from all subscribed channels
            for channel in info.subscribed_channels:
                if channel in self._channels:
                    self._channels[channel].discard(websocket)
                    if not self._channels[channel]:
                        del self._channels[channel]

            # Remove from user connections
            if info.user_id in self._user_connections:
                self._user_connections[info.user_id].discard(websocket)
                if not self._user_connections[info.user_id]:
                    del self._user_connections[info.user_id]

            del self._connections[websocket]

        logger.info("WebSocket disconnected", user_id=info.user_id, total_connections=len(self._connections))

    async def subscribe(self, websocket: WebSocket, channel: str) -> bool:
        """
        Subscribe a connection to a channel.

        Args:
            websocket: The WebSocket connection
            channel: Channel name (e.g., "vitals:1", "schedules:2")

        Returns:
            True if subscribed successfully
        """
        async with self._lock:
            if websocket not in self._connections:
                return False

            info = self._connections[websocket]

            # Add to channel
            if channel not in self._channels:
                self._channels[channel] = set()
            self._channels[channel].add(websocket)

            # Track subscription
            info.subscribed_channels.add(channel)

        logger.debug("Subscribed to channel", channel=channel, user_id=info.user_id)
        return True

    async def unsubscribe(self, websocket: WebSocket, channel: str) -> bool:
        """
        Unsubscribe a connection from a channel.

        Args:
            websocket: The WebSocket connection
            channel: Channel name

        Returns:
            True if unsubscribed successfully
        """
        async with self._lock:
            if websocket not in self._connections:
                return False

            info = self._connections[websocket]

            # Remove from channel
            if channel in self._channels:
                self._channels[channel].discard(websocket)
                if not self._channels[channel]:
                    del self._channels[channel]

            # Update tracking
            info.subscribed_channels.discard(channel)

        logger.debug("Unsubscribed from channel", channel=channel, user_id=info.user_id)
        return True

    async def broadcast_to_channel(self, channel: str, message: Dict[str, Any]) -> int:
        """
        Broadcast a message to all subscribers of a channel.

        Args:
            channel: Channel name
            message: Message to broadcast

        Returns:
            Number of connections that received the message
        """
        async with self._lock:
            if channel not in self._channels:
                return 0

            subscribers = list(self._channels[channel])

        sent_count = 0
        disconnected = []

        for websocket in subscribers:
            try:
                if websocket.client_state == WebSocketState.CONNECTED:
                    await websocket.send_json({
                        "channel": channel,
                        "data": message,
                        "timestamp": datetime.utcnow().isoformat(),
                    })
                    sent_count += 1
                else:
                    disconnected.append(websocket)
            except Exception as e:
                logger.warning("Failed to send to websocket", error=str(e))
                disconnected.append(websocket)

        # Clean up disconnected sockets
        for ws in disconnected:
            await self.disconnect(ws)

        return sent_count

    async def broadcast_to_user(self, user_id: int, message: Dict[str, Any]) -> int:
        """
        Send a message to all connections of a specific user.

        Args:
            user_id: Target user ID
            message: Message to send

        Returns:
            Number of connections that received the message
        """
        async with self._lock:
            if user_id not in self._user_connections:
                return 0

            connections = list(self._user_connections[user_id])

        sent_count = 0
        disconnected = []

        for websocket in connections:
            try:
                if websocket.client_state == WebSocketState.CONNECTED:
                    await websocket.send_json({
                        "type": "direct",
                        "data": message,
                        "timestamp": datetime.utcnow().isoformat(),
                    })
                    sent_count += 1
                else:
                    disconnected.append(websocket)
            except Exception as e:
                logger.warning("Failed to send to user", user_id=user_id, error=str(e))
                disconnected.append(websocket)

        for ws in disconnected:
            await self.disconnect(ws)

        return sent_count

    async def broadcast_to_all(self, message: Dict[str, Any]) -> int:
        """
        Broadcast a message to all connected clients.

        Args:
            message: Message to broadcast

        Returns:
            Number of connections that received the message
        """
        async with self._lock:
            connections = list(self._connections.keys())

        sent_count = 0
        disconnected = []

        for websocket in connections:
            try:
                if websocket.client_state == WebSocketState.CONNECTED:
                    await websocket.send_json({
                        "type": "broadcast",
                        "data": message,
                        "timestamp": datetime.utcnow().isoformat(),
                    })
                    sent_count += 1
                else:
                    disconnected.append(websocket)
            except Exception:
                disconnected.append(websocket)

        for ws in disconnected:
            await self.disconnect(ws)

        return sent_count

    def get_stats(self) -> Dict[str, Any]:
        """Get WebSocket connection statistics."""
        return {
            "total_connections": len(self._connections),
            "unique_users": len(self._user_connections),
            "active_channels": len(self._channels),
            "channels": {
                channel: len(subscribers)
                for channel, subscribers in self._channels.items()
            },
        }

    def get_user_subscriptions(self, user_id: int) -> List[str]:
        """Get all channels a user is subscribed to."""
        channels = set()
        if user_id in self._user_connections:
            for ws in self._user_connections[user_id]:
                if ws in self._connections:
                    channels.update(self._connections[ws].subscribed_channels)
        return list(channels)
