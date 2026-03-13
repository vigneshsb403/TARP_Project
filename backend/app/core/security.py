import secrets
from datetime import datetime, timedelta
from typing import Optional

import redis.asyncio as redis
from fastapi import Depends, HTTPException, Request, status
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .database import get_db

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Redis connection pool
redis_pool: Optional[redis.ConnectionPool] = None


async def get_redis() -> redis.Redis:
    """Get Redis connection."""
    global redis_pool
    if redis_pool is None:
        redis_pool = redis.ConnectionPool.from_url(
            settings.redis_url,
            decode_responses=True,
        )
    return redis.Redis(connection_pool=redis_pool)


async def close_redis() -> None:
    """Close Redis connection pool."""
    global redis_pool
    if redis_pool is not None:
        await redis_pool.disconnect()
        redis_pool = None


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Generate password hash."""
    return pwd_context.hash(password)


def generate_session_token() -> str:
    """Generate a secure random session token."""
    return secrets.token_urlsafe(32)


async def create_session(
    user_id: int,
    redis_client: Optional[redis.Redis] = None,
) -> str:
    """Create a new session for a user."""
    if redis_client is None:
        redis_client = await get_redis()

    token = generate_session_token()
    session_key = f"session:{token}"
    expire_seconds = settings.session_expire_minutes * 60

    # Store session data
    await redis_client.hset(
        session_key,
        mapping={
            "user_id": str(user_id),
            "created_at": datetime.utcnow().isoformat(),
        },
    )
    await redis_client.expire(session_key, expire_seconds)

    return token


async def get_session_user_id(
    token: str,
    redis_client: Optional[redis.Redis] = None,
) -> Optional[int]:
    """Get user ID from session token."""
    if redis_client is None:
        redis_client = await get_redis()

    session_key = f"session:{token}"
    user_id = await redis_client.hget(session_key, "user_id")

    if user_id is None:
        return None

    # Extend session on activity
    expire_seconds = settings.session_expire_minutes * 60
    await redis_client.expire(session_key, expire_seconds)

    return int(user_id)


async def delete_session(
    token: str,
    redis_client: Optional[redis.Redis] = None,
) -> None:
    """Delete a session."""
    if redis_client is None:
        redis_client = await get_redis()

    session_key = f"session:{token}"
    await redis_client.delete(session_key)


async def delete_all_user_sessions(
    user_id: int,
    redis_client: Optional[redis.Redis] = None,
) -> None:
    """Delete all sessions for a user."""
    if redis_client is None:
        redis_client = await get_redis()

    # Scan for all sessions
    cursor = 0
    while True:
        cursor, keys = await redis_client.scan(
            cursor=cursor,
            match="session:*",
            count=100,
        )
        for key in keys:
            session_user_id = await redis_client.hget(key, "user_id")
            if session_user_id and int(session_user_id) == user_id:
                await redis_client.delete(key)
        if cursor == 0:
            break


def get_token_from_request(request: Request) -> Optional[str]:
    """Extract session token from request."""
    # Try Authorization header first
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header[7:]

    # Try cookie
    token = request.cookies.get("session_token")
    if token:
        return token

    return None


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Dependency to get current authenticated user."""
    # Import here to avoid circular imports
    from app.models.user import User

    token = get_token_from_request(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    user_id = await get_session_user_id(token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    return user


async def get_current_active_admin(
    current_user=Depends(get_current_user),
):
    """Dependency to get current admin user."""
    from app.models.user import UserRole

    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return current_user
