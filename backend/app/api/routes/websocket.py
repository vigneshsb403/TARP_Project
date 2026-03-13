from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_session_user_id
from app.services.realtime.websocket_manager import WebSocketManager

router = APIRouter()

# Global WebSocket manager instance
ws_manager = WebSocketManager()


@router.websocket("")
@router.websocket("/")
async def websocket_endpoint(
    websocket: WebSocket,
    token: Optional[str] = Query(None),
):
    """
    WebSocket endpoint for real-time updates.

    Clients should connect with a token query parameter and can subscribe to channels:
    - vitals:{department_id} - Real-time vital signs updates
    - schedules:{department_id} - Schedule changes
    - notifications:{user_id} - User-specific notifications
    - department:{department_id} - General department updates
    """
    # Authenticate
    if not token:
        await websocket.accept()
        await websocket.close(code=4001, reason="Authentication required")
        return

    user_id = await get_session_user_id(token)
    if not user_id:
        await websocket.accept()
        await websocket.close(code=4001, reason="Invalid or expired session")
        return

    # Accept connection
    await ws_manager.connect(websocket, user_id)

    try:
        while True:
            data = await websocket.receive_json()

            # Handle subscription messages
            if data.get("type") == "subscribe":
                channel = data.get("channel")
                if channel:
                    await ws_manager.subscribe(websocket, channel)
                    await websocket.send_json({
                        "type": "subscribed",
                        "channel": channel,
                    })

            elif data.get("type") == "unsubscribe":
                channel = data.get("channel")
                if channel:
                    await ws_manager.unsubscribe(websocket, channel)
                    await websocket.send_json({
                        "type": "unsubscribed",
                        "channel": channel,
                    })

            elif data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)


@router.get("/channels")
async def list_channels():
    """List available WebSocket channels."""
    return {
        "channels": [
            {
                "pattern": "vitals:{department_id}",
                "description": "Real-time vital signs updates for a department",
            },
            {
                "pattern": "schedules:{department_id}",
                "description": "Schedule changes for a department",
            },
            {
                "pattern": "notifications:{user_id}",
                "description": "User-specific notifications",
            },
            {
                "pattern": "department:{department_id}",
                "description": "General department updates (census, acuity)",
            },
            {
                "pattern": "alerts",
                "description": "System-wide alerts and warnings",
            },
        ]
    }


@router.get("/stats")
async def websocket_stats():
    """Get WebSocket connection statistics."""
    return ws_manager.get_stats()
