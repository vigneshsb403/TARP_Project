"""
Constraint definitions for schedule optimization.

Implements Indian labor law constraints and hospital staffing requirements.
"""
from datetime import date, time, timedelta
from typing import Dict, List, Any, Optional
from dataclasses import dataclass

from ortools.sat.python import cp_model


@dataclass
class LaborRules:
    """Indian labor law constraints."""
    max_daily_hours: int = 9
    max_daily_hours_overtime: int = 12
    max_weekly_hours: int = 48
    overtime_limit_quarter: int = 50
    min_rest_between_shifts: int = 11  # hours
    weekly_off_per_days: int = 7  # 1 day off per 7 days
    max_consecutive_night_weeks: int = 2
    break_after_hours: int = 5
    break_duration_minutes: int = 30
    max_consecutive_days: int = 6


@dataclass
class ShiftDefinition:
    """Definition of a shift type."""
    name: str
    start_hour: int
    end_hour: int
    duration_hours: int
    is_night: bool = False


# Standard shift definitions
SHIFT_DEFINITIONS = {
    "day": ShiftDefinition("Day", 7, 15, 8, False),
    "evening": ShiftDefinition("Evening", 15, 23, 8, False),
    "night": ShiftDefinition("Night", 23, 7, 8, True),
    "day_12": ShiftDefinition("Day 12h", 7, 19, 12, False),
    "night_12": ShiftDefinition("Night 12h", 19, 7, 12, True),
}


class ConstraintBuilder:
    """
    Builds constraints for the schedule optimization model.

    Priority order: Coverage > Compliance > Fairness > Preferences
    """

    def __init__(
        self,
        model: cp_model.CpModel,
        staff_vars: Dict,
        staff_data: List[Dict],
        days: List[date],
        shifts: List[str],
        department_data: Dict,
    ):
        self.model = model
        self.staff_vars = staff_vars  # {(staff_id, day, shift): BoolVar}
        self.staff_data = {s["id"]: s for s in staff_data}
        self.days = days
        self.shifts = shifts
        self.department = department_data
        self.labor_rules = LaborRules()

    def add_all_constraints(self) -> None:
        """Add all constraints to the model."""
        self.add_coverage_constraints()
        self.add_one_shift_per_day()
        self.add_max_hours_weekly()
        self.add_rest_between_shifts()
        self.add_max_consecutive_days()
        self.add_skill_requirements()
        self.add_availability_constraints()

    def add_coverage_constraints(self) -> None:
        """
        Ensure minimum staffing levels are met.

        This is the highest priority constraint.
        """
        for day_idx, day in enumerate(self.days):
            is_weekend = day.weekday() >= 5

            for shift in self.shifts:
                shift_def = SHIFT_DEFINITIONS.get(shift)
                is_night = shift_def.is_night if shift_def else shift in ["night", "night_12"]

                # Determine minimum requirements
                if is_night:
                    min_nurses = self.department.get("min_nurses_night", 2)
                    min_doctors = self.department.get("min_doctors_night", 1)
                else:
                    min_nurses = self.department.get("min_nurses_day", 4)
                    min_doctors = self.department.get("min_doctors_day", 2)

                # Weekend reduction
                if is_weekend:
                    min_nurses = max(1, int(min_nurses * 0.8))
                    min_doctors = max(1, int(min_doctors * 0.8))

                # Count nurses assigned
                nurse_vars = [
                    self.staff_vars[(s_id, day_idx, shift)]
                    for s_id, s_data in self.staff_data.items()
                    if s_data["role"] == "nurse"
                    and (s_id, day_idx, shift) in self.staff_vars
                ]
                if nurse_vars:
                    self.model.Add(sum(nurse_vars) >= min_nurses)

                # Count doctors assigned
                doctor_vars = [
                    self.staff_vars[(s_id, day_idx, shift)]
                    for s_id, s_data in self.staff_data.items()
                    if s_data["role"] == "doctor"
                    and (s_id, day_idx, shift) in self.staff_vars
                ]
                if doctor_vars:
                    self.model.Add(sum(doctor_vars) >= min_doctors)

    def add_one_shift_per_day(self) -> None:
        """Each staff member works at most one shift per day."""
        for staff_id in self.staff_data:
            for day_idx in range(len(self.days)):
                day_shifts = [
                    self.staff_vars[(staff_id, day_idx, shift)]
                    for shift in self.shifts
                    if (staff_id, day_idx, shift) in self.staff_vars
                ]
                if day_shifts:
                    self.model.Add(sum(day_shifts) <= 1)

    def add_max_hours_weekly(self) -> None:
        """Enforce maximum weekly hours per labor law."""
        week_starts = self._get_week_boundaries()

        for staff_id, staff in self.staff_data.items():
            max_hours = min(
                staff.get("max_hours_weekly", 48),
                self.labor_rules.max_weekly_hours
            )

            for week_start, week_end in week_starts:
                week_hours = []
                for day_idx, day in enumerate(self.days):
                    if week_start <= day <= week_end:
                        for shift in self.shifts:
                            if (staff_id, day_idx, shift) in self.staff_vars:
                                shift_def = SHIFT_DEFINITIONS.get(shift)
                                hours = shift_def.duration_hours if shift_def else 8
                                week_hours.append(
                                    self.staff_vars[(staff_id, day_idx, shift)] * hours
                                )

                if week_hours:
                    self.model.Add(sum(week_hours) <= max_hours)

    def add_rest_between_shifts(self) -> None:
        """Ensure minimum rest period between shifts (11 hours)."""
        min_rest = self.labor_rules.min_rest_between_shifts

        for staff_id in self.staff_data:
            for day_idx in range(len(self.days) - 1):
                for shift1 in self.shifts:
                    if (staff_id, day_idx, shift1) not in self.staff_vars:
                        continue

                    shift1_def = SHIFT_DEFINITIONS.get(shift1)
                    if not shift1_def:
                        continue

                    # Calculate rest required
                    shift1_end = shift1_def.end_hour
                    if shift1_end < shift1_def.start_hour:
                        shift1_end += 24  # Overnight shift

                    for shift2 in self.shifts:
                        if (staff_id, day_idx + 1, shift2) not in self.staff_vars:
                            continue

                        shift2_def = SHIFT_DEFINITIONS.get(shift2)
                        if not shift2_def:
                            continue

                        # Calculate hours between shifts
                        shift2_start = shift2_def.start_hour + 24  # Next day
                        hours_between = shift2_start - shift1_end

                        if hours_between < min_rest:
                            # These shifts conflict - can't both be worked
                            self.model.Add(
                                self.staff_vars[(staff_id, day_idx, shift1)] +
                                self.staff_vars[(staff_id, day_idx + 1, shift2)] <= 1
                            )

    def add_max_consecutive_days(self) -> None:
        """Enforce maximum consecutive working days."""
        max_consecutive = self.labor_rules.max_consecutive_days

        for staff_id in self.staff_data:
            for start_idx in range(len(self.days) - max_consecutive):
                consecutive_days = []
                for day_offset in range(max_consecutive + 1):
                    day_idx = start_idx + day_offset
                    day_worked = []
                    for shift in self.shifts:
                        if (staff_id, day_idx, shift) in self.staff_vars:
                            day_worked.append(self.staff_vars[(staff_id, day_idx, shift)])

                    if day_worked:
                        # Create a helper variable: 1 if any shift worked that day
                        worked_var = self.model.NewBoolVar(f"worked_{staff_id}_{day_idx}")
                        self.model.AddMaxEquality(worked_var, day_worked)
                        consecutive_days.append(worked_var)

                if len(consecutive_days) > max_consecutive:
                    # At most max_consecutive can be true in any window of max_consecutive+1 days
                    self.model.Add(sum(consecutive_days) <= max_consecutive)

    def add_skill_requirements(self) -> None:
        """Ensure staff have required certifications for department."""
        required_certs = self.department.get("required_certifications", [])

        if not required_certs:
            return

        for staff_id, staff in self.staff_data.items():
            staff_certs = set(staff.get("certifications", []))

            # Check if staff has at least one required certification
            has_required = bool(staff_certs & set(required_certs))

            if not has_required:
                # Staff cannot work in this department
                for day_idx in range(len(self.days)):
                    for shift in self.shifts:
                        if (staff_id, day_idx, shift) in self.staff_vars:
                            self.model.Add(self.staff_vars[(staff_id, day_idx, shift)] == 0)

    def add_availability_constraints(self) -> None:
        """Respect staff availability (leave, unavailable days)."""
        for staff_id, staff in self.staff_data.items():
            unavailable_dates = staff.get("unavailable_dates", [])

            for day_idx, day in enumerate(self.days):
                if day in unavailable_dates:
                    for shift in self.shifts:
                        if (staff_id, day_idx, shift) in self.staff_vars:
                            self.model.Add(self.staff_vars[(staff_id, day_idx, shift)] == 0)

    def _get_week_boundaries(self) -> List[tuple]:
        """Get list of (week_start, week_end) date tuples."""
        if not self.days:
            return []

        weeks = []
        current_week_start = self.days[0]

        # Align to Monday
        days_since_monday = current_week_start.weekday()
        if days_since_monday > 0:
            current_week_start = current_week_start - timedelta(days=days_since_monday)

        while current_week_start <= self.days[-1]:
            week_end = current_week_start + timedelta(days=6)
            weeks.append((current_week_start, week_end))
            current_week_start = week_end + timedelta(days=1)

        return weeks
