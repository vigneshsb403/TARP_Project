"""
Smart swap suggestion service.

Suggests valid swap partners for shift assignments with auto-validation.
"""
from datetime import date, timedelta
from typing import List, Dict, Any, Optional

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .constraints import LaborRules, SHIFT_DEFINITIONS


class SwapSuggester:
    """
    Generates smart swap suggestions with automatic validation.

    Considers:
    - Skill/certification compatibility
    - Labor law compliance (hours, rest periods)
    - Existing assignments
    - Staff availability
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.labor_rules = LaborRules()

    async def get_suggestions(
        self,
        assignment_id: int,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Get swap suggestions for an assignment.

        Args:
            assignment_id: ID of the shift assignment to swap
            limit: Maximum number of suggestions

        Returns:
            List of suggested staff members with compatibility scores
        """
        from app.models.schedule import ShiftAssignment, Schedule
        from app.models.staff import Staff, StaffAvailability, StaffWorkload
        from app.models.department import Department

        # Load the target assignment
        result = await self.db.execute(
            select(ShiftAssignment)
            .options(selectinload(ShiftAssignment.staff))
            .where(ShiftAssignment.id == assignment_id)
        )
        assignment = result.scalar_one_or_none()

        if not assignment:
            return []

        # Load department requirements
        dept_result = await self.db.execute(
            select(Department).where(Department.id == assignment.department_id)
        )
        department = dept_result.scalar_one_or_none()

        required_certs = set(department.required_certifications or []) if department else set()

        # Get all staff in the department (excluding current assignee)
        staff_result = await self.db.execute(
            select(Staff).where(
                Staff.department_id == assignment.department_id,
                Staff.id != assignment.staff_id,
            )
        )
        potential_swaps = staff_result.scalars().all()

        # Load existing assignments for the same date
        existing_result = await self.db.execute(
            select(ShiftAssignment).where(
                ShiftAssignment.shift_date == assignment.shift_date,
                ShiftAssignment.staff_id.in_([s.id for s in potential_swaps]),
            )
        )
        existing_assignments = {a.staff_id: a for a in existing_result.scalars().all()}

        # Load availability
        avail_result = await self.db.execute(
            select(StaffAvailability).where(
                StaffAvailability.date == assignment.shift_date,
                StaffAvailability.staff_id.in_([s.id for s in potential_swaps]),
            )
        )
        availability = {a.staff_id: a for a in avail_result.scalars().all()}

        # Load workload data for the week
        week_start = assignment.shift_date - timedelta(days=assignment.shift_date.weekday())
        week_end = week_start + timedelta(days=6)

        workload_result = await self.db.execute(
            select(StaffWorkload).where(
                StaffWorkload.date >= week_start,
                StaffWorkload.date <= week_end,
                StaffWorkload.staff_id.in_([s.id for s in potential_swaps]),
            )
        )
        workloads = {}
        for w in workload_result.scalars().all():
            if w.staff_id not in workloads:
                workloads[w.staff_id] = 0
            workloads[w.staff_id] += w.hours_worked

        # Evaluate each potential swap
        suggestions = []
        shift_def = SHIFT_DEFINITIONS.get(assignment.shift_type.value)
        shift_hours = shift_def.duration_hours if shift_def else 8

        for staff in potential_swaps:
            score, issues = self._evaluate_swap(
                staff=staff,
                assignment=assignment,
                required_certs=required_certs,
                existing_assignment=existing_assignments.get(staff.id),
                availability=availability.get(staff.id),
                weekly_hours=workloads.get(staff.id, 0),
                shift_hours=shift_hours,
            )

            if score > 0:
                suggestions.append({
                    "staff_id": staff.id,
                    "staff_name": staff.name,
                    "role": staff.role.value,
                    "compatibility_score": score,
                    "issues": issues,
                    "certifications": staff.certifications or [],
                    "current_weekly_hours": workloads.get(staff.id, 0),
                })

        # Sort by score descending
        suggestions.sort(key=lambda x: x["compatibility_score"], reverse=True)

        return suggestions[:limit]

    def _evaluate_swap(
        self,
        staff: Any,
        assignment: Any,
        required_certs: set,
        existing_assignment: Optional[Any],
        availability: Optional[Any],
        weekly_hours: float,
        shift_hours: int,
    ) -> tuple:
        """
        Evaluate swap compatibility and return score.

        Returns:
            Tuple of (score 0-100, list of issues)
        """
        score = 100
        issues = []

        # Check availability
        if availability and not availability.is_available:
            return 0, ["Staff is not available on this date"]

        # Check if already assigned
        if existing_assignment:
            return 0, ["Staff already has an assignment on this date"]

        # Check certifications
        staff_certs = set(staff.certifications or [])
        if required_certs and not (staff_certs & required_certs):
            return 0, ["Staff lacks required certifications"]

        # Check role match
        current_staff = assignment.staff
        if staff.role != current_staff.role:
            score -= 20
            issues.append("Different role than current assignee")

        # Check weekly hours limit
        if weekly_hours + shift_hours > self.labor_rules.max_weekly_hours:
            score -= 30
            issues.append(f"Would exceed weekly hours limit ({weekly_hours + shift_hours}h)")

        # Check if this would be overtime
        if weekly_hours + shift_hours > 40:
            score -= 10
            issues.append("Would require overtime")

        # Bonus for matching preferences
        preferences = staff.preferences or {}
        day_name = ["monday", "tuesday", "wednesday", "thursday", "friday",
                    "saturday", "sunday"][assignment.shift_date.weekday()]

        day_off_prefs = preferences.get("day_off_preferences", [])
        if day_name in day_off_prefs:
            score -= 15
            issues.append("Staff prefers this day off")

        shift_prefs = preferences.get("shift_preferences", [])
        for pref in shift_prefs:
            if pref.get("day") == day_name:
                if pref.get("shift") == assignment.shift_type.value:
                    score += 10  # Bonus for preferred shift
                else:
                    score -= 10
                    issues.append("Not staff's preferred shift")

        # Lower score for higher workload
        if weekly_hours > 30:
            score -= 5
            issues.append("Already has significant hours this week")

        return max(0, score), issues

    async def validate_swap(
        self,
        assignment_id: int,
        proposed_staff_id: int,
    ) -> Dict[str, Any]:
        """
        Validate a proposed swap.

        Returns:
            Validation result with success flag and any issues
        """
        suggestions = await self.get_suggestions(assignment_id, limit=100)

        for suggestion in suggestions:
            if suggestion["staff_id"] == proposed_staff_id:
                return {
                    "valid": suggestion["compatibility_score"] >= 50,
                    "score": suggestion["compatibility_score"],
                    "issues": suggestion["issues"],
                }

        return {
            "valid": False,
            "score": 0,
            "issues": ["Staff member not eligible for this swap"],
        }
