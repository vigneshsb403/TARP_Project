"""
Synthetic patient data generator.

Generates realistic patient records with demographics, diagnoses,
and admission data matching Indian hospital patterns.
"""
import random
import string
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from dataclasses import dataclass


# Common Indian first names
FIRST_NAMES_MALE = [
    "Raj", "Amit", "Vikram", "Suresh", "Ramesh", "Arun", "Vijay", "Sanjay",
    "Rahul", "Pradeep", "Manoj", "Anand", "Ravi", "Krishna", "Deepak",
    "Ajay", "Nitin", "Sandeep", "Rakesh", "Ashok", "Praveen", "Naveen",
]

FIRST_NAMES_FEMALE = [
    "Priya", "Anita", "Sunita", "Kavitha", "Lakshmi", "Meera", "Deepa",
    "Anjali", "Pooja", "Neha", "Swati", "Divya", "Shweta", "Rashmi",
    "Sneha", "Nisha", "Rekha", "Geeta", "Padma", "Radha", "Sita",
]

LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Singh", "Kumar", "Patel", "Reddy",
    "Rao", "Nair", "Menon", "Pillai", "Iyer", "Mukherjee", "Banerjee",
    "Chatterjee", "Das", "Ghosh", "Sen", "Bose", "Chakraborty",
    "Agarwal", "Jain", "Shah", "Mehta", "Desai", "Patil", "Kulkarni",
]

# Common diagnosis codes by department
DIAGNOSIS_CODES = {
    "icu": [
        ("J96.0", "Acute respiratory failure"),
        ("I21.9", "Acute myocardial infarction"),
        ("A41.9", "Sepsis"),
        ("J18.9", "Pneumonia"),
        ("N17.9", "Acute kidney injury"),
        ("I63.9", "Cerebral infarction"),
        ("K72.0", "Acute hepatic failure"),
        ("T79.4", "Traumatic shock"),
    ],
    "emergency": [
        ("S06.9", "Head injury"),
        ("S72.0", "Femoral fracture"),
        ("T14.9", "Injury, unspecified"),
        ("R55", "Syncope"),
        ("R07.9", "Chest pain"),
        ("K35.9", "Acute appendicitis"),
        ("I10", "Hypertension"),
        ("E11.9", "Diabetes mellitus"),
    ],
    "general_ward": [
        ("J44.1", "COPD with exacerbation"),
        ("E11.9", "Diabetes mellitus"),
        ("I10", "Hypertension"),
        ("K29.9", "Gastritis"),
        ("N39.0", "Urinary tract infection"),
        ("J06.9", "Upper respiratory infection"),
        ("K59.0", "Constipation"),
        ("D64.9", "Anemia"),
    ],
    "nicu": [
        ("P07.3", "Preterm birth"),
        ("P22.0", "Respiratory distress syndrome"),
        ("P59.9", "Neonatal jaundice"),
        ("P36.9", "Neonatal sepsis"),
        ("P28.5", "Respiratory failure of newborn"),
    ],
    "labor_delivery": [
        ("O80", "Normal delivery"),
        ("O82", "Cesarean section"),
        ("O42.9", "Premature rupture of membranes"),
        ("O14.9", "Pre-eclampsia"),
        ("O72.1", "Postpartum hemorrhage"),
    ],
    "operating_room": [
        ("K80.2", "Cholecystectomy"),
        ("K40.9", "Hernia repair"),
        ("M17.1", "Knee replacement"),
        ("K35.8", "Appendectomy"),
        ("C50.9", "Mastectomy"),
    ],
    "outpatient": [
        ("J06.9", "Upper respiratory infection"),
        ("M54.5", "Low back pain"),
        ("K30", "Dyspepsia"),
        ("J30.9", "Allergic rhinitis"),
        ("L30.9", "Dermatitis"),
    ],
    "radiology": [
        ("R93.1", "Abnormal findings on imaging"),
        ("Z12.3", "Screening mammography"),
        ("R91", "Abnormal lung findings"),
    ],
}


@dataclass
class GeneratedPatient:
    """Generated patient data."""
    mrn: str
    name: str
    age: int
    gender: str
    department_type: str
    diagnosis_codes: List[str]
    admission_date: datetime
    discharge_date: Optional[datetime]
    acuity_level: float


class PatientGenerator:
    """
    Generates synthetic patient records.

    Supports different department types and acuity distributions.
    """

    def __init__(self):
        self._mrn_counter = 100000
        self._used_mrns = set()

    def generate_mrn(self) -> str:
        """Generate a unique Medical Record Number."""
        while True:
            # Format: HOS-YYMMDD-NNNNN
            mrn = f"HOS-{self._mrn_counter}"
            self._mrn_counter += 1
            if mrn not in self._used_mrns:
                self._used_mrns.add(mrn)
                return mrn

    def generate_name(self, gender: Optional[str] = None) -> tuple:
        """Generate a random Indian name."""
        if gender is None:
            gender = random.choice(["M", "F"])

        if gender == "M":
            first_name = random.choice(FIRST_NAMES_MALE)
        else:
            first_name = random.choice(FIRST_NAMES_FEMALE)

        last_name = random.choice(LAST_NAMES)
        return f"{first_name} {last_name}", gender

    def generate_age(self, department_type: str) -> int:
        """Generate age appropriate for department."""
        if department_type == "nicu":
            return 0  # Newborns
        elif department_type == "labor_delivery":
            return random.randint(18, 45)  # Childbearing age
        elif department_type == "icu":
            # ICU patients tend to be older
            return random.choices(
                [random.randint(1, 18), random.randint(19, 60), random.randint(61, 95)],
                weights=[0.1, 0.4, 0.5]
            )[0]
        else:
            # General distribution
            return random.choices(
                [random.randint(1, 18), random.randint(19, 45), random.randint(46, 65), random.randint(66, 95)],
                weights=[0.15, 0.3, 0.3, 0.25]
            )[0]

    def generate_diagnosis(self, department_type: str, count: int = 2) -> List[str]:
        """Generate appropriate diagnosis codes for department."""
        dept_codes = DIAGNOSIS_CODES.get(department_type, DIAGNOSIS_CODES["general_ward"])
        selected = random.sample(dept_codes, min(count, len(dept_codes)))
        return [code for code, _ in selected]

    def generate_acuity(self, department_type: str) -> float:
        """Generate acuity level (0-1) based on department."""
        if department_type == "icu":
            return random.uniform(0.6, 1.0)
        elif department_type == "emergency":
            return random.uniform(0.3, 0.9)
        elif department_type == "nicu":
            return random.uniform(0.5, 0.95)
        elif department_type == "operating_room":
            return random.uniform(0.4, 0.8)
        elif department_type == "general_ward":
            return random.uniform(0.1, 0.5)
        else:
            return random.uniform(0.1, 0.4)

    def generate_patient(
        self,
        department_type: str,
        admission_date: Optional[datetime] = None,
        is_discharged: bool = False,
    ) -> GeneratedPatient:
        """
        Generate a single patient record.

        Args:
            department_type: Type of department
            admission_date: Admission date (defaults to now)
            is_discharged: Whether patient has been discharged
        """
        if admission_date is None:
            admission_date = datetime.utcnow()

        name, gender = self.generate_name()
        age = self.generate_age(department_type)
        acuity = self.generate_acuity(department_type)

        # Generate discharge date if applicable
        discharge_date = None
        if is_discharged:
            # Length of stay depends on department
            if department_type == "icu":
                los_days = random.expovariate(1 / 5)  # Mean 5 days
            elif department_type == "general_ward":
                los_days = random.expovariate(1 / 4)  # Mean 4 days
            elif department_type == "outpatient":
                los_days = 0  # Same day
            else:
                los_days = random.expovariate(1 / 3)  # Mean 3 days

            los_days = max(0.5, los_days)  # Minimum half day
            discharge_date = admission_date + timedelta(days=los_days)

        return GeneratedPatient(
            mrn=self.generate_mrn(),
            name=name,
            age=age,
            gender=gender,
            department_type=department_type,
            diagnosis_codes=self.generate_diagnosis(department_type),
            admission_date=admission_date,
            discharge_date=discharge_date,
            acuity_level=acuity,
        )

    def generate_batch(
        self,
        department_type: str,
        count: int,
        start_date: datetime,
        end_date: datetime,
        discharge_rate: float = 0.7,
    ) -> List[GeneratedPatient]:
        """
        Generate a batch of patients over a time period.

        Args:
            department_type: Type of department
            count: Number of patients to generate
            start_date: Start of admission period
            end_date: End of admission period
            discharge_rate: Proportion of patients that are discharged
        """
        patients = []
        time_range = (end_date - start_date).total_seconds()

        for _ in range(count):
            # Random admission time
            random_seconds = random.uniform(0, time_range)
            admission_date = start_date + timedelta(seconds=random_seconds)

            is_discharged = random.random() < discharge_rate

            patient = self.generate_patient(
                department_type=department_type,
                admission_date=admission_date,
                is_discharged=is_discharged,
            )
            patients.append(patient)

        return patients

    def generate_census_snapshot(
        self,
        departments: Dict[str, int],
        target_date: datetime,
    ) -> List[GeneratedPatient]:
        """
        Generate a census snapshot for multiple departments.

        Args:
            departments: Dict of department_type -> patient count
            target_date: Date for the census

        Returns:
            List of currently admitted patients
        """
        all_patients = []

        for dept_type, count in departments.items():
            for _ in range(count):
                # Admission within last 1-14 days
                days_ago = random.expovariate(1 / 3)  # Mean 3 days ago
                days_ago = min(14, max(0.5, days_ago))
                admission_date = target_date - timedelta(days=days_ago)

                patient = self.generate_patient(
                    department_type=dept_type,
                    admission_date=admission_date,
                    is_discharged=False,
                )
                all_patients.append(patient)

        return all_patients
