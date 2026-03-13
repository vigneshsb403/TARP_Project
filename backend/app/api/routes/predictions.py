from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.prediction import DemandForecast, StaffingRecommendation
from app.schemas.prediction import (
    DemandForecastResponse,
    StaffingRecommendationResponse,
    PredictionRequest,
    PredictionResponse,
)

router = APIRouter()


@router.get("/demand", response_model=List[DemandForecastResponse])
async def get_demand_forecasts(
    department_id: Optional[int] = Query(None),
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get demand forecasts."""
    query = select(DemandForecast)

    if department_id:
        query = query.where(DemandForecast.department_id == department_id)
    if start_time:
        query = query.where(DemandForecast.time >= start_time)
    if end_time:
        query = query.where(DemandForecast.time <= end_time)

    query = query.order_by(DemandForecast.time)
    result = await db.execute(query)
    forecasts = result.scalars().all()

    return [DemandForecastResponse.model_validate(f) for f in forecasts]


@router.get("/staffing", response_model=List[StaffingRecommendationResponse])
async def get_staffing_recommendations(
    department_id: Optional[int] = Query(None),
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get staffing recommendations."""
    query = select(StaffingRecommendation)

    if department_id:
        query = query.where(StaffingRecommendation.department_id == department_id)
    if start_time:
        query = query.where(StaffingRecommendation.timestamp >= start_time)
    if end_time:
        query = query.where(StaffingRecommendation.timestamp <= end_time)

    query = query.order_by(StaffingRecommendation.timestamp)
    result = await db.execute(query)
    recommendations = result.scalars().all()

    return [StaffingRecommendationResponse.model_validate(r) for r in recommendations]


@router.post("/generate", response_model=PredictionResponse)
async def generate_predictions(
    request: PredictionRequest,
    horizon_hours: int = Query(12, ge=6, le=24, description="Forecast horizon in hours (6, 12, or 24)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate new demand predictions using ML model."""
    from app.services.ml.predictor import DemandPredictor

    predictor = DemandPredictor()

    # Query param overrides body if explicitly provided
    effective_horizon = horizon_hours if horizon_hours != 12 else request.horizon_hours

    try:
        predictions = await predictor.predict(
            department_ids=request.department_ids,
            horizon_hours=effective_horizon,
            db=db,
        )

        # Store predictions in database
        for pred in predictions:
            forecast = DemandForecast(
                time=pred["time"],
                department_id=pred["department_id"],
                predicted_admissions=pred["predicted_admissions"],
                predicted_acuity_avg=pred["predicted_acuity_avg"],
                confidence_lower=pred["confidence_lower"],
                confidence_upper=pred["confidence_upper"],
            )
            db.add(forecast)

        await db.flush()

        return PredictionResponse(
            success=True,
            message=f"Generated {len(predictions)} predictions",
            predictions=predictions,
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Prediction failed: {str(e)}",
        )


@router.get("/latest/{department_id}", response_model=DemandForecastResponse)
async def get_latest_forecast(
    department_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the latest demand forecast for a department."""
    result = await db.execute(
        select(DemandForecast)
        .where(DemandForecast.department_id == department_id)
        .order_by(DemandForecast.time.desc())
        .limit(1)
    )
    forecast = result.scalar_one_or_none()

    if not forecast:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No forecasts found for this department",
        )

    return DemandForecastResponse.model_validate(forecast)


@router.get("/history/{department_id}", response_model=dict)
async def get_prediction_history(
    department_id: int,
    days: int = Query(7, ge=1, le=30),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get prediction history with actual values for accuracy comparison."""
    from datetime import datetime, timedelta

    start_time = datetime.utcnow() - timedelta(days=days)

    result = await db.execute(
        select(DemandForecast)
        .where(
            DemandForecast.department_id == department_id,
            DemandForecast.time >= start_time,
        )
        .order_by(DemandForecast.time)
    )
    forecasts = result.scalars().all()

    # TODO: Compare with actual admissions for accuracy metrics
    return {
        "department_id": department_id,
        "period_days": days,
        "forecasts": [DemandForecastResponse.model_validate(f).model_dump() for f in forecasts],
        "accuracy_metrics": {
            "mae": None,  # Would calculate from actual data
            "rmse": None,
            "mape": None,
        },
    }
