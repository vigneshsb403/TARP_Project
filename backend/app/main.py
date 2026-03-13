from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import close_db, init_db
from app.core.logging import get_logger, setup_logging
from app.core.security import close_redis
from app.api.routes import (
    auth,
    staff,
    schedules,
    patients,
    departments,
    predictions,
    websocket,
    scenarios,
    procedures,
    outbreaks,
    on_call,
    ews,
    beds,
    notifications,
)

# Setup logging
setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting application", app_name=settings.app_name)
    await init_db()
    logger.info("Database initialized")

    yield

    # Shutdown
    logger.info("Shutting down application")
    await close_db()
    await close_redis()
    logger.info("Connections closed")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    description="Healthcare staffing scheduler with ML-powered demand prediction",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Include API routers
app.include_router(
    auth.router,
    prefix=f"{settings.api_v1_prefix}/auth",
    tags=["Authentication"],
)
app.include_router(
    staff.router,
    prefix=f"{settings.api_v1_prefix}/staff",
    tags=["Staff"],
)
app.include_router(
    schedules.router,
    prefix=f"{settings.api_v1_prefix}/schedules",
    tags=["Schedules"],
)
app.include_router(
    patients.router,
    prefix=f"{settings.api_v1_prefix}/patients",
    tags=["Patients"],
)
app.include_router(
    departments.router,
    prefix=f"{settings.api_v1_prefix}/departments",
    tags=["Departments"],
)
app.include_router(
    predictions.router,
    prefix=f"{settings.api_v1_prefix}/predictions",
    tags=["Predictions"],
)
app.include_router(
    scenarios.router,
    prefix=f"{settings.api_v1_prefix}/scenarios",
    tags=["Scenarios"],
)
app.include_router(
    websocket.router,
    prefix=f"{settings.api_v1_prefix}/ws",
    tags=["WebSocket"],
)
app.include_router(
    procedures.router,
    prefix=f"{settings.api_v1_prefix}/procedures",
    tags=["Procedures"],
)
app.include_router(
    outbreaks.router,
    prefix=f"{settings.api_v1_prefix}/outbreaks",
    tags=["Outbreaks"],
)
app.include_router(
    on_call.router,
    prefix=f"{settings.api_v1_prefix}/on-call",
    tags=["On-Call"],
)
app.include_router(
    ews.router,
    prefix=f"{settings.api_v1_prefix}/ews",
    tags=["EWS"],
)
app.include_router(
    beds.router,
    prefix=f"{settings.api_v1_prefix}/beds",
    tags=["Beds"],
)
app.include_router(
    notifications.router,
    prefix=f"{settings.api_v1_prefix}/notifications",
    tags=["Notifications"],
)


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": settings.app_name,
        "version": "1.0.0",
        "status": "running",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}
