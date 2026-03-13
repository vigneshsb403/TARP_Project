from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.patient import Patient, VitalSigns, AcuityScore
from app.schemas.patient import (
    PatientCreate,
    PatientUpdate,
    PatientResponse,
    PatientListResponse,
    VitalSignsCreate,
    VitalSignsResponse,
    AcuityScoreResponse,
)

router = APIRouter()


@router.get("", response_model=PatientListResponse)
async def list_patients(
    department_id: Optional[int] = Query(None),
    active_only: bool = Query(True),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List patients with optional filtering."""
    query = select(Patient).options(selectinload(Patient.department))

    if department_id:
        query = query.where(Patient.department_id == department_id)
    if active_only:
        query = query.where(Patient.discharge_date.is_(None))

    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    patients = result.scalars().all()

    return PatientListResponse(
        items=[PatientResponse.model_validate(p) for p in patients],
        total=len(patients),
        skip=skip,
        limit=limit,
    )


@router.get("/{patient_id}", response_model=PatientResponse)
async def get_patient(
    patient_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a specific patient."""
    result = await db.execute(
        select(Patient)
        .options(selectinload(Patient.department))
        .where(Patient.id == patient_id)
    )
    patient = result.scalar_one_or_none()

    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found",
        )

    return PatientResponse.model_validate(patient)


@router.post("", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
async def create_patient(
    patient_data: PatientCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new patient."""
    from app.services.bed_service import auto_assign_bed_for_patient

    patient = Patient(
        mrn=patient_data.mrn,
        name=patient_data.name,
        department_id=patient_data.department_id,
        admission_date=patient_data.admission_date or datetime.utcnow(),
        diagnosis_codes=patient_data.diagnosis_codes,
    )
    db.add(patient)
    await db.flush()
    await db.refresh(patient)

    await auto_assign_bed_for_patient(db, patient.id, patient.department_id)

    return PatientResponse.model_validate(patient)


@router.put("/{patient_id}", response_model=PatientResponse)
async def update_patient(
    patient_id: int,
    patient_data: PatientUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a patient."""
    result = await db.execute(select(Patient).where(Patient.id == patient_id))
    patient = result.scalar_one_or_none()

    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found",
        )

    update_data = patient_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(patient, field, value)

    await db.flush()
    await db.refresh(patient)

    return PatientResponse.model_validate(patient)


@router.post("/{patient_id}/discharge", response_model=PatientResponse)
async def discharge_patient(
    patient_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Discharge a patient."""
    from app.services.bed_service import clear_patient_from_beds

    result = await db.execute(select(Patient).where(Patient.id == patient_id))
    patient = result.scalar_one_or_none()

    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found",
        )

    if patient.discharge_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patient already discharged",
        )

    patient.discharge_date = datetime.utcnow()
    await db.flush()

    await clear_patient_from_beds(db, patient_id)

    await db.refresh(patient)

    return PatientResponse.model_validate(patient)


@router.get("/{patient_id}/vitals", response_model=List[VitalSignsResponse])
async def get_patient_vitals(
    patient_id: int,
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get vital signs for a patient."""
    query = select(VitalSigns).where(VitalSigns.patient_id == patient_id)

    if start_time:
        query = query.where(VitalSigns.time >= start_time)
    if end_time:
        query = query.where(VitalSigns.time <= end_time)

    query = query.order_by(VitalSigns.time.desc()).limit(limit)
    result = await db.execute(query)
    vitals = result.scalars().all()

    return [VitalSignsResponse.model_validate(v) for v in vitals]


@router.post("/{patient_id}/vitals", response_model=dict)
async def record_vitals(
    patient_id: int,
    vitals_data: VitalSignsCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record vital signs for a patient."""
    # Verify patient exists
    result = await db.execute(select(Patient).where(Patient.id == patient_id))
    patient = result.scalar_one_or_none()

    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found",
        )

    vitals = VitalSigns(
        patient_id=patient_id,
        time=vitals_data.time or datetime.utcnow(),
        hr=vitals_data.hr,
        sbp=vitals_data.sbp,
        dbp=vitals_data.dbp,
        spo2=vitals_data.spo2,
        rr=vitals_data.rr,
        temp=vitals_data.temp,
        gcs=vitals_data.gcs,
    )
    db.add(vitals)
    await db.flush()
    await db.refresh(vitals)

    # Calculate and store acuity scores (including configurable EWS)
    from app.services.ml.acuity import AcuityCalculator
    from app.models.ews_config import EWSConfig
    from sqlalchemy import select as sa_select

    calculator = AcuityCalculator()

    # Load EWS config from DB
    ews_result = await db.execute(
        sa_select(EWSConfig).where(EWSConfig.is_active == True)
    )
    ews_configs = ews_result.scalars().all()

    vitals_dict = {
        "hr": vitals.hr, "sbp": vitals.sbp, "dbp": vitals.dbp,
        "spo2": vitals.spo2, "rr": vitals.rr, "temp": vitals.temp,
        "gcs": vitals.gcs, "on_oxygen": vitals.on_oxygen,
        "consciousness": vitals.consciousness,
    }

    scores = calculator.calculate_all(vitals_dict, ews_configs=ews_configs)

    acuity = AcuityScore(
        patient_id=patient_id,
        time=vitals.time,
        news=scores.get("news"),
        mews=scores.get("mews"),
        sofa=scores.get("sofa"),
        apache=scores.get("apache"),
    )
    db.add(acuity)
    await db.flush()

    vitals_response = VitalSignsResponse.model_validate(vitals)
    # Include EWS in the response as extra field
    response_dict = vitals_response.model_dump()
    response_dict["ews"] = scores.get("ews")
    return response_dict


@router.get("/{patient_id}/acuity", response_model=List[AcuityScoreResponse])
async def get_patient_acuity(
    patient_id: int,
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get acuity scores for a patient."""
    query = select(AcuityScore).where(AcuityScore.patient_id == patient_id)

    if start_time:
        query = query.where(AcuityScore.time >= start_time)
    if end_time:
        query = query.where(AcuityScore.time <= end_time)

    query = query.order_by(AcuityScore.time.desc()).limit(limit)
    result = await db.execute(query)
    scores = result.scalars().all()

    return [AcuityScoreResponse.model_validate(s) for s in scores]


@router.get("/{patient_id}/acuity/latest", response_model=AcuityScoreResponse)
async def get_latest_acuity(
    patient_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the latest acuity score for a patient."""
    result = await db.execute(
        select(AcuityScore)
        .where(AcuityScore.patient_id == patient_id)
        .order_by(AcuityScore.time.desc())
        .limit(1)
    )
    score = result.scalar_one_or_none()

    if not score:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No acuity scores found",
        )

    return AcuityScoreResponse.model_validate(score)
