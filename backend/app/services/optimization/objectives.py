"""
Objective functions for schedule optimization.

Multi-objective optimization with weighted priorities:
1. Coverage (hard constraint, handled in constraints)
2. Compliance (hard constraint, handled in constraints)
3. Fairness - equal distribution of shifts/workload
4. Preferences - staff shift preferences
"""
from typing import Dict, List, Any, Optional
from datetime import date

from ortools.sat.python import cp_model

from .constraints import SHIFT_DEFINITIONS


class ObjectiveBuilder:
    """
    Builds objective functions for schedule optimization.

    Combines multiple objectives with configurable weights.
    """

    def __init__(
        self,
        model: cp_model.CpModel,
        staff_vars: Dict,
        staff_data: List[Dict],
        days: List[date],
        shifts: List[str],
        weights: Optional[Dict[str, int]] = None,
    ):
        self.model = model
        self.staff_vars = staff_vars
        self.staff_data = {s["id"]: s for s in staff_data}
        self.days = days
        self.shifts = shifts

        # Default weights (higher = more important)
        self.weights = weights or {
            "fairness": 10,
            "preferences": 5,
            "overtime_penalty": 20,
            "consecutive_penalty": 8,
            "weekend_balance": 6,
        }

        self.objective_terms = []

    def build_objective(self) -> None:
        """Build the complete objective function."""
        self._add_fairness_objective()
        self._add_preference_objective()
        self._add_overtime_penalty()
        self._add_weekend_balance()

        # Minimize total objective (penalties)
        if self.objective_terms:
            self.model.Minimize(sum(self.objective_terms))

    def _add_fairness_objective(self) -> None:
        """
        Minimize variance in shift distribution.

        Goal: All staff members get roughly equal shifts.
        """
        if not self.staff_data:
            return

        # Calculate total shifts per staff member
        staff_shift_counts = {}
        for staff_id in self.staff_data:
            shifts_for_staff = []
            for day_idx in range(len(self.days)):
                for shift in self.shifts:
                    if (staff_id, day_idx, shift) in self.staff_vars:
                        shifts_for_staff.append(self.staff_vars[(staff_id, day_idx, shift)])

            if shifts_for_staff:
                count_var = self.model.NewIntVar(0, len(self.days) * len(self.shifts),
                                                  f"shift_count_{staff_id}")
                self.model.Add(count_var == sum(shifts_for_staff))
                staff_shift_counts[staff_id] = count_var

        if len(staff_shift_counts) < 2:
            return

        # Minimize difference between max and min shifts
        all_counts = list(staff_shift_counts.values())

        max_shifts = self.model.NewIntVar(0, len(self.days) * len(self.shifts), "max_shifts")
        min_shifts = self.model.NewIntVar(0, len(self.days) * len(self.shifts), "min_shifts")

        self.model.AddMaxEquality(max_shifts, all_counts)
        self.model.AddMinEquality(min_shifts, all_counts)

        shift_variance = self.model.NewIntVar(0, len(self.days) * len(self.shifts), "shift_variance")
        self.model.Add(shift_variance == max_shifts - min_shifts)

        self.objective_terms.append(shift_variance * self.weights["fairness"])

    def _add_preference_objective(self) -> None:
        """
        Maximize preference satisfaction.

        Penalize assignments that violate staff preferences.
        """
        preference_violations = []

        for staff_id, staff in self.staff_data.items():
            preferences = staff.get("preferences", {})
            shift_prefs = preferences.get("shift_preferences", [])
            day_off_prefs = preferences.get("day_off_preferences", [])

            day_name_map = {
                0: "monday", 1: "tuesday", 2: "wednesday",
                3: "thursday", 4: "friday", 5: "saturday", 6: "sunday"
            }

            for day_idx, day in enumerate(self.days):
                day_name = day_name_map.get(day.weekday(), "")

                # Check day-off preferences
                if day_name in day_off_prefs:
                    for shift in self.shifts:
                        if (staff_id, day_idx, shift) in self.staff_vars:
                            # Penalize working on preferred day off
                            preference_violations.append(
                                self.staff_vars[(staff_id, day_idx, shift)] * 2
                            )

                # Check shift preferences
                for pref in shift_prefs:
                    if pref.get("day") == day_name:
                        preferred_shift = pref.get("shift")
                        priority = pref.get("priority", "flexible")
                        penalty = 3 if priority == "strong" else 1

                        # Penalize non-preferred shifts on this day
                        for shift in self.shifts:
                            if (staff_id, day_idx, shift) in self.staff_vars:
                                if shift != preferred_shift:
                                    preference_violations.append(
                                        self.staff_vars[(staff_id, day_idx, shift)] * penalty
                                    )

        if preference_violations:
            total_violations = self.model.NewIntVar(
                0, len(preference_violations) * 10,
                "preference_violations"
            )
            self.model.Add(total_violations == sum(preference_violations))
            self.objective_terms.append(total_violations * self.weights["preferences"])

    def _add_overtime_penalty(self) -> None:
        """
        Penalize overtime assignments.

        12-hour shifts and assignments beyond standard hours.
        """
        overtime_penalties = []

        for staff_id in self.staff_data:
            for day_idx in range(len(self.days)):
                for shift in self.shifts:
                    if (staff_id, day_idx, shift) in self.staff_vars:
                        shift_def = SHIFT_DEFINITIONS.get(shift)
                        if shift_def and shift_def.duration_hours > 8:
                            # Penalize 12-hour shifts
                            overtime_penalties.append(
                                self.staff_vars[(staff_id, day_idx, shift)] *
                                (shift_def.duration_hours - 8)
                            )

        if overtime_penalties:
            total_overtime = self.model.NewIntVar(0, 1000, "total_overtime")
            self.model.Add(total_overtime == sum(overtime_penalties))
            self.objective_terms.append(total_overtime * self.weights["overtime_penalty"])

    def _add_weekend_balance(self) -> None:
        """
        Balance weekend shifts fairly among staff.

        Count weekend shifts per staff and minimize variance.
        """
        weekend_counts = {}

        for staff_id in self.staff_data:
            weekend_shifts = []
            for day_idx, day in enumerate(self.days):
                if day.weekday() >= 5:  # Saturday or Sunday
                    for shift in self.shifts:
                        if (staff_id, day_idx, shift) in self.staff_vars:
                            weekend_shifts.append(self.staff_vars[(staff_id, day_idx, shift)])

            if weekend_shifts:
                count_var = self.model.NewIntVar(0, len(self.days), f"weekend_count_{staff_id}")
                self.model.Add(count_var == sum(weekend_shifts))
                weekend_counts[staff_id] = count_var

        if len(weekend_counts) < 2:
            return

        # Minimize max-min difference
        all_counts = list(weekend_counts.values())

        max_weekends = self.model.NewIntVar(0, len(self.days), "max_weekends")
        min_weekends = self.model.NewIntVar(0, len(self.days), "min_weekends")

        self.model.AddMaxEquality(max_weekends, all_counts)
        self.model.AddMinEquality(min_weekends, all_counts)

        weekend_variance = self.model.NewIntVar(0, len(self.days), "weekend_variance")
        self.model.Add(weekend_variance == max_weekends - min_weekends)

        self.objective_terms.append(weekend_variance * self.weights["weekend_balance"])
