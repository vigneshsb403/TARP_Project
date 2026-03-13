#!/usr/bin/env python3
"""
Seed database with synthetic data for development and testing.

Generates:
- Admin user
- Departments (all 8)
- Staff members
- Patients with vital signs
- Historical admission data (90 days)
"""
import asyncio
import sys
import os
from datetime import datetime, timedelta
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.core.config import settings
from app.core.security import get_password_hash
from app.models.user import User, UserRole
from app.models.department import Department
from app.models.staff import Staff, StaffRole
from app.models.patient import Patient, VitalSigns, AcuityScore
from app.services.simulation.patient_generator import PatientGenerator
from app.services.simulation.vitals_generator import VitalsGenerator, PatientState
from app.services.simulation.admission_generator import AdmissionGenerator
from app.services.ml.acuity import AcuityCalculator


# Department configurations
DEPARTMENTS = [
    {
        "name": "Intensive Care Unit",
        "abbreviation": "ICU",
        "type": "icu",
        "bed_count": 20,
        "nurse_ratio": 0.5,
        "doctor_ratio": 0.125,
        "min_nurses_day": 10,
        "min_nurses_night": 8,
        "min_doctors_day": 3,
        "min_doctors_night": 2,
        "required_certifications": ["CCRN", "BLS", "ACLS"],
    },
    {
        "name": "Emergency Department",
        "abbreviation": "ED",
        "type": "emergency",
        "bed_count": 30,
        "nurse_ratio": 0.25,
        "doctor_ratio": 0.1,
        "min_nurses_day": 8,
        "min_nurses_night": 6,
        "min_doctors_day": 4,
        "min_doctors_night": 3,
        "required_certifications": ["BLS", "ACLS", "TNCC"],
    },
    {
        "name": "Operating Room",
        "abbreviation": "OR",
        "type": "operating_room",
        "bed_count": 8,
        "nurse_ratio": 1.0,
        "doctor_ratio": 1.0,
        "min_nurses_day": 8,
        "min_nurses_night": 2,
        "min_doctors_day": 4,
        "min_doctors_night": 1,
        "required_certifications": ["CNOR", "BLS", "ACLS"],
    },
    {
        "name": "General Ward",
        "abbreviation": "GW",
        "type": "general_ward",
        "bed_count": 60,
        "nurse_ratio": 0.167,
        "doctor_ratio": 0.05,
        "min_nurses_day": 10,
        "min_nurses_night": 6,
        "min_doctors_day": 3,
        "min_doctors_night": 2,
        "required_certifications": ["BLS"],
    },
    {
        "name": "Neonatal ICU",
        "abbreviation": "NICU",
        "type": "nicu",
        "bed_count": 15,
        "nurse_ratio": 0.5,
        "doctor_ratio": 0.167,
        "min_nurses_day": 8,
        "min_nurses_night": 6,
        "min_doctors_day": 2,
        "min_doctors_night": 1,
        "required_certifications": ["RNC-NIC", "NRP", "BLS"],
    },
    {
        "name": "Labor & Delivery",
        "abbreviation": "L&D",
        "type": "labor_delivery",
        "bed_count": 12,
        "nurse_ratio": 0.5,
        "doctor_ratio": 0.25,
        "min_nurses_day": 6,
        "min_nurses_night": 4,
        "min_doctors_day": 2,
        "min_doctors_night": 1,
        "required_certifications": ["RNC-OB", "NRP", "BLS"],
    },
    {
        "name": "Outpatient Department",
        "abbreviation": "OPD",
        "type": "outpatient",
        "bed_count": 0,
        "nurse_ratio": 0.067,
        "doctor_ratio": 0.04,
        "min_nurses_day": 6,
        "min_nurses_night": 0,
        "min_doctors_day": 8,
        "min_doctors_night": 0,
        "required_certifications": ["BLS"],
    },
    {
        "name": "Radiology",
        "abbreviation": "RAD",
        "type": "radiology",
        "bed_count": 4,
        "nurse_ratio": 0.1,
        "doctor_ratio": 0.067,
        "min_nurses_day": 3,
        "min_nurses_night": 1,
        "min_doctors_day": 4,
        "min_doctors_night": 1,
        "required_certifications": ["BLS", "Radiation_Safety"],
    },
]


async def create_admin_user(session: AsyncSession) -> User:
    """Create admin user if not exists."""
    result = await session.execute(
        select(User).where(User.email == "admin@hospital.com")
    )
    admin = result.scalar_one_or_none()

    if admin:
        print("Admin user already exists")
        return admin

    admin = User(
        email="admin@hospital.com",
        password_hash=get_password_hash("admin123"),
        name="System Administrator",
        role=UserRole.ADMIN,
        is_active=True,
    )
    session.add(admin)
    await session.flush()
    print(f"Created admin user: {admin.email}")
    return admin


async def create_departments(session: AsyncSession) -> dict:
    """Create all departments."""
    dept_map = {}

    for dept_config in DEPARTMENTS:
        result = await session.execute(
            select(Department).where(Department.abbreviation == dept_config["abbreviation"])
        )
        existing = result.scalar_one_or_none()

        if existing:
            dept_map[dept_config["type"]] = existing
            continue

        dept = Department(
            name=dept_config["name"],
            abbreviation=dept_config["abbreviation"],
            type=dept_config["type"],
            bed_count=dept_config["bed_count"],
            nurse_ratio=dept_config["nurse_ratio"],
            doctor_ratio=dept_config["doctor_ratio"],
            min_nurses_day=dept_config["min_nurses_day"],
            min_nurses_night=dept_config["min_nurses_night"],
            min_doctors_day=dept_config["min_doctors_day"],
            min_doctors_night=dept_config["min_doctors_night"],
            required_certifications=dept_config["required_certifications"],
        )
        session.add(dept)
        await session.flush()
        dept_map[dept_config["type"]] = dept
        print(f"Created department: {dept.name}")

    return dept_map


async def create_staff(session: AsyncSession, departments: dict) -> list:
    """Create staff members for each department."""
    import random

    staff_list = []
    patient_gen = PatientGenerator()  # Reuse name generator

    # Staff counts per department
    staff_counts = {
        "icu": {"nurses": 25, "doctors": 8},
        "emergency": {"nurses": 30, "doctors": 10},
        "operating_room": {"nurses": 16, "doctors": 8},
        "general_ward": {"nurses": 35, "doctors": 8},
        "nicu": {"nurses": 15, "doctors": 5},
        "labor_delivery": {"nurses": 12, "doctors": 5},
        "outpatient": {"nurses": 10, "doctors": 12},
        "radiology": {"nurses": 6, "doctors": 6},
    }

    certifications = {
        "icu": ["CCRN", "BLS", "ACLS"],
        "emergency": ["BLS", "ACLS", "TNCC", "PALS"],
        "operating_room": ["CNOR", "BLS", "ACLS"],
        "general_ward": ["BLS"],
        "nicu": ["RNC-NIC", "NRP", "BLS"],
        "labor_delivery": ["RNC-OB", "NRP", "BLS"],
        "outpatient": ["BLS"],
        "radiology": ["BLS", "Radiation_Safety"],
    }

    skills = ["IV_insertion", "wound_care", "medication_admin", "patient_assessment",
              "vital_monitoring", "ECG_reading", "ventilator_management"]

    employee_counter = 1000

    for dept_type, dept in departments.items():
        counts = staff_counts.get(dept_type, {"nurses": 10, "doctors": 5})
        dept_certs = certifications.get(dept_type, ["BLS"])

        # Create nurses
        for i in range(counts["nurses"]):
            name, _ = patient_gen.generate_name()
            staff = Staff(
                employee_id=f"NUR{employee_counter:05d}",
                name=name,
                role=StaffRole.NURSE,
                department_id=dept.id,
                skills=random.sample(skills, random.randint(3, 5)),
                certifications=random.sample(dept_certs, min(len(dept_certs), random.randint(1, 3))),
                max_hours_weekly=48,
                preferences={
                    "shift_preferences": [
                        {"day": random.choice(["monday", "tuesday", "wednesday", "thursday", "friday"]),
                         "shift": random.choice(["day", "evening"]),
                         "priority": random.choice(["strong", "flexible"])}
                    ],
                    "day_off_preferences": random.sample(["saturday", "sunday"], random.randint(0, 2)),
                },
            )
            session.add(staff)
            staff_list.append(staff)
            employee_counter += 1

        # Create doctors
        for i in range(counts["doctors"]):
            name, _ = patient_gen.generate_name()
            staff = Staff(
                employee_id=f"DOC{employee_counter:05d}",
                name=f"Dr. {name}",
                role=StaffRole.DOCTOR,
                department_id=dept.id,
                skills=["diagnosis", "treatment_planning", "surgery"] if dept_type == "operating_room" else ["diagnosis", "treatment_planning"],
                certifications=dept_certs,
                max_hours_weekly=48,
                preferences={
                    "shift_preferences": [],
                    "day_off_preferences": random.sample(["saturday", "sunday"], random.randint(0, 1)),
                },
            )
            session.add(staff)
            staff_list.append(staff)
            employee_counter += 1

    await session.flush()
    print(f"Created {len(staff_list)} staff members")
    return staff_list


async def create_patients_and_vitals(
    session: AsyncSession,
    departments: dict,
    days_of_history: int = 90,
) -> None:
    """Create patients with historical vital signs and acuity scores."""
    patient_gen = PatientGenerator()
    vitals_gen = VitalsGenerator()
    acuity_calc = AcuityCalculator()

    end_time = datetime.utcnow()
    start_time = end_time - timedelta(days=days_of_history)

    # Patient counts per department (currently admitted)
    current_census = {
        "icu": 15,
        "emergency": 20,
        "general_ward": 45,
        "operating_room": 0,  # No overnight patients
        "nicu": 10,
        "labor_delivery": 6,
        "outpatient": 0,  # No overnight patients
        "radiology": 0,
    }

    total_patients = 0
    total_vitals = 0

    for dept_type, dept in departments.items():
        count = current_census.get(dept_type, 5)
        if count == 0:
            continue

        patients = patient_gen.generate_batch(
            department_type=dept_type,
            count=count,
            start_date=start_time,
            end_date=end_time,
            discharge_rate=0.0,  # All currently admitted
        )

        for p in patients:
            # Create patient record
            patient = Patient(
                mrn=p.mrn,
                name=p.name,
                department_id=dept.id,
                admission_date=p.admission_date,
                discharge_date=None,
                diagnosis_codes=p.diagnosis_codes,
            )
            session.add(patient)
            await session.flush()

            # Initialize vitals generator for this patient
            state = PatientState.STABLE
            if p.acuity_level > 0.7:
                state = PatientState.CRITICAL
            elif p.acuity_level > 0.5:
                state = PatientState.DETERIORATING

            vitals_gen.initialize_patient(patient.id, state=state, acuity_level=p.acuity_level)

            # Generate vital signs (every 4 hours for history, every hour for last 24h)
            current_time = p.admission_date
            while current_time < end_time:
                # Determine interval based on recency
                if current_time > end_time - timedelta(hours=24):
                    interval_hours = 1
                else:
                    interval_hours = 4

                vitals_data = vitals_gen.generate_vitals(patient.id, elapsed_minutes=interval_hours * 60)

                vitals = VitalSigns(
                    time=current_time,
                    patient_id=patient.id,
                    hr=vitals_data["hr"],
                    sbp=vitals_data["sbp"],
                    dbp=vitals_data["dbp"],
                    spo2=vitals_data["spo2"],
                    rr=vitals_data["rr"],
                    temp=vitals_data["temp"],
                    gcs=vitals_data["gcs"],
                )
                session.add(vitals)

                # Calculate acuity scores
                scores = acuity_calc.calculate_all(vitals_data)
                acuity = AcuityScore(
                    time=current_time,
                    patient_id=patient.id,
                    news=scores.get("news"),
                    mews=scores.get("mews"),
                    sofa=scores.get("sofa"),
                    apache=scores.get("apache"),
                )
                session.add(acuity)

                total_vitals += 1
                current_time += timedelta(hours=interval_hours)

            total_patients += 1

            # Commit periodically to avoid memory issues
            if total_patients % 10 == 0:
                await session.commit()
                print(f"  Created {total_patients} patients, {total_vitals} vital records...")

    await session.commit()
    print(f"Created {total_patients} patients with {total_vitals} vital sign records")


async def main():
    """Main seeding function."""
    print("=" * 60)
    print("Staffing Scheduler - Database Seeding")
    print("=" * 60)

    # Create engine and session
    engine = create_async_engine(settings.database_url, echo=False)
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        try:
            print("\n1. Creating admin user...")
            admin = await create_admin_user(session)

            print("\n2. Creating departments...")
            departments = await create_departments(session)

            print("\n3. Creating staff members...")
            staff = await create_staff(session, departments)

            print("\n4. Creating patients and vital signs (this may take a while)...")
            await create_patients_and_vitals(session, departments, days_of_history=90)

            await session.commit()
            print("\n" + "=" * 60)
            print("Seeding completed successfully!")
            print("=" * 60)
            print("\nAdmin login credentials:")
            print("  Email: admin@hospital.com")
            print("  Password: admin123")

        except Exception as e:
            print(f"\nError during seeding: {e}")
            await session.rollback()
            raise
        finally:
            await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
