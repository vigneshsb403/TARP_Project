"""
Historical admission pattern generator.

Generates realistic admission patterns with:
- Seasonal effects (flu season, monsoon, festivals)
- Day-of-week patterns
- Time-of-day patterns
- Holiday surges
"""
import random
import math
from datetime import datetime, timedelta, date
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum


class Season(str, Enum):
    SUMMER = "summer"  # March-May
    MONSOON = "monsoon"  # June-September
    POST_MONSOON = "post_monsoon"  # October-November
    WINTER = "winter"  # December-February


# Indian holidays that affect hospital admissions
HOLIDAYS_2024 = [
    (date(2024, 1, 26), "Republic Day", 0.8),  # Less admissions
    (date(2024, 3, 25), "Holi", 1.2),  # More accidents
    (date(2024, 8, 15), "Independence Day", 0.8),
    (date(2024, 10, 12), "Dussehra", 0.9),
    (date(2024, 11, 1), "Diwali", 1.5),  # Firecracker injuries
    (date(2024, 12, 25), "Christmas", 0.7),
]


@dataclass
class AdmissionEvent:
    """A generated admission event."""
    timestamp: datetime
    department_type: str
    acuity: float
    is_emergency: bool
    diagnosis_category: str


class AdmissionGenerator:
    """
    Generates realistic hospital admission patterns.

    Models:
    - Hourly patterns (peaks during day, lower at night)
    - Day-of-week patterns (weekday vs weekend)
    - Seasonal effects (flu season, monsoon diseases)
    - Holiday effects
    - Random surges (accidents, outbreaks)
    """

    def __init__(self, base_daily_admissions: int = 50):
        self.base_rate = base_daily_admissions

        # Department distribution (percentage of total admissions)
        self.dept_distribution = {
            "emergency": 0.25,
            "general_ward": 0.35,
            "icu": 0.10,
            "operating_room": 0.08,
            "nicu": 0.05,
            "labor_delivery": 0.07,
            "outpatient": 0.08,
            "radiology": 0.02,
        }

        # Hourly pattern (24 hours, relative rate)
        self.hourly_pattern = [
            0.3, 0.2, 0.15, 0.15, 0.2, 0.3,  # 00:00 - 05:00
            0.5, 0.8, 1.2, 1.4, 1.5, 1.4,     # 06:00 - 11:00
            1.2, 1.3, 1.4, 1.3, 1.2, 1.1,     # 12:00 - 17:00
            1.0, 1.1, 1.0, 0.8, 0.6, 0.4,     # 18:00 - 23:00
        ]

        # Day of week pattern (Mon=0, Sun=6)
        self.day_pattern = [1.0, 1.0, 1.0, 0.95, 0.9, 0.75, 0.7]

    def get_season(self, dt: datetime) -> Season:
        """Determine season for a date (Indian climate)."""
        month = dt.month
        if month in [3, 4, 5]:
            return Season.SUMMER
        elif month in [6, 7, 8, 9]:
            return Season.MONSOON
        elif month in [10, 11]:
            return Season.POST_MONSOON
        else:
            return Season.WINTER

    def get_seasonal_multiplier(self, dt: datetime) -> float:
        """Get admission multiplier based on season."""
        season = self.get_season(dt)

        multipliers = {
            Season.SUMMER: 1.0,  # Baseline
            Season.MONSOON: 1.3,  # Waterborne diseases, dengue
            Season.POST_MONSOON: 1.1,  # Tail of monsoon diseases
            Season.WINTER: 1.2,  # Respiratory infections
        }

        return multipliers.get(season, 1.0)

    def get_holiday_multiplier(self, dt: date) -> float:
        """Check if date is near a holiday and return multiplier."""
        for holiday_date, name, multiplier in HOLIDAYS_2024:
            # Check if within 2 days of holiday
            days_diff = abs((dt - holiday_date).days)
            if days_diff <= 2:
                # Decay effect as we move away from holiday
                decay = 1.0 - (days_diff * 0.2)
                return 1.0 + (multiplier - 1.0) * decay

        return 1.0

    def get_hourly_rate(self, hour: int) -> float:
        """Get admission rate for a specific hour."""
        return self.hourly_pattern[hour]

    def get_day_rate(self, weekday: int) -> float:
        """Get admission rate for day of week."""
        return self.day_pattern[weekday]

    def calculate_admission_rate(self, dt: datetime) -> float:
        """
        Calculate expected admission rate for a specific datetime.

        Returns admissions per hour.
        """
        base_hourly = self.base_rate / 24

        # Apply all multipliers
        hourly_mult = self.get_hourly_rate(dt.hour)
        day_mult = self.get_day_rate(dt.weekday())
        seasonal_mult = self.get_seasonal_multiplier(dt)
        holiday_mult = self.get_holiday_multiplier(dt.date())

        return base_hourly * hourly_mult * day_mult * seasonal_mult * holiday_mult

    def generate_admissions(
        self,
        start_time: datetime,
        end_time: datetime,
        surge_probability: float = 0.05,
    ) -> List[AdmissionEvent]:
        """
        Generate admission events over a time period.

        Args:
            start_time: Start of period
            end_time: End of period
            surge_probability: Probability of surge event per hour

        Returns:
            List of admission events
        """
        admissions = []
        current_time = start_time

        while current_time < end_time:
            # Calculate rate for this hour
            rate = self.calculate_admission_rate(current_time)

            # Check for surge events
            if random.random() < surge_probability:
                surge_type = random.choice(["accident", "outbreak", "mass_casualty"])
                rate *= random.uniform(1.5, 3.0)

            # Generate Poisson-distributed admissions for this hour
            num_admissions = self._poisson_sample(rate)

            # Distribute within the hour
            for _ in range(num_admissions):
                # Random minute within hour
                minute_offset = random.randint(0, 59)
                admission_time = current_time + timedelta(minutes=minute_offset)

                if admission_time < end_time:
                    event = self._generate_single_admission(admission_time)
                    admissions.append(event)

            current_time += timedelta(hours=1)

        return sorted(admissions, key=lambda x: x.timestamp)

    def _poisson_sample(self, rate: float) -> int:
        """Sample from Poisson distribution."""
        if rate <= 0:
            return 0

        L = math.exp(-rate)
        k = 0
        p = 1.0

        while p > L:
            k += 1
            p *= random.random()

        return k - 1

    def _generate_single_admission(self, timestamp: datetime) -> AdmissionEvent:
        """Generate a single admission event."""
        # Select department
        dept_type = random.choices(
            list(self.dept_distribution.keys()),
            weights=list(self.dept_distribution.values()),
        )[0]

        # Determine if emergency (time of day affects this)
        hour = timestamp.hour
        emergency_prob = 0.4 if 0 <= hour < 6 else 0.25 if 6 <= hour < 22 else 0.35
        is_emergency = random.random() < emergency_prob

        # Generate acuity (emergencies tend to be higher)
        if is_emergency:
            acuity = random.betavariate(3, 2)  # Skewed toward higher values
        else:
            acuity = random.betavariate(2, 3)  # Skewed toward lower values

        # Diagnosis category
        diagnosis_categories = [
            "cardiac", "respiratory", "trauma", "neurological",
            "gastrointestinal", "infectious", "surgical", "other"
        ]
        diagnosis_category = random.choice(diagnosis_categories)

        return AdmissionEvent(
            timestamp=timestamp,
            department_type=dept_type,
            acuity=acuity,
            is_emergency=is_emergency,
            diagnosis_category=diagnosis_category,
        )

    def generate_historical_data(
        self,
        days: int = 90,
        end_date: Optional[datetime] = None,
    ) -> List[AdmissionEvent]:
        """
        Generate historical admission data for ML training.

        Args:
            days: Number of days of history to generate
            end_date: End date (defaults to now)

        Returns:
            List of historical admission events
        """
        if end_date is None:
            end_date = datetime.utcnow()

        start_date = end_date - timedelta(days=days)

        return self.generate_admissions(
            start_time=start_date,
            end_time=end_date,
            surge_probability=0.03,  # ~3% chance of surge per hour
        )

    def get_expected_admissions_by_hour(
        self,
        target_date: date,
    ) -> List[float]:
        """
        Get expected admissions by hour for a specific date.

        Useful for ML model training targets.
        """
        expected = []
        for hour in range(24):
            dt = datetime.combine(target_date, datetime.min.time().replace(hour=hour))
            rate = self.calculate_admission_rate(dt)
            expected.append(rate)
        return expected
