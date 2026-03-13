"""
OR-Tools MIP Schedule Optimizer.

Generates optimal nurse/doctor schedules with:
- Incremental updates with warm starts
- Auto-suggestion of solutions for infeasible schedules
- Indian labor law compliance
"""
from datetime import date, time, datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field

from ortools.sat.python import cp_model
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .constraints import ConstraintBuilder, SHIFT_DEFINITIONS
from .objectives import ObjectiveBuilder


@dataclass
class OptimizationResult:
    """Result of schedule optimization."""
    success: bool
    schedule_id: Optional[int] = None
    assignments: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    stats: Dict[str, Any] = field(default_factory=dict)


class ScheduleOptimizer:
    """
    OR-Tools based schedule optimizer.

    Features:
    - MIP (Mixed Integer Programming) optimization
    - Incremental updates with warm starts
    - Auto-suggestions for infeasible schedules
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self._previous_solution: Optional[Dict] = None

    async def generate_schedule(
        self,
        department_id: int,
        start_date: date,
        end_date: date,
        use_predictions: bool = True,
        existing_schedule_id: Optional[int] = None,
    ) -> OptimizationResult:
        """
        Generate an optimized schedule.

        Args:
            department_id: Target department
            start_date: Schedule start date
            end_date: Schedule end date
            use_predictions: Whether to use ML demand predictions
            existing_schedule_id: For incremental updates

        Returns:
            OptimizationResult with assignments or suggestions
        """
        from app.models.department import Department
        from app.models.staff import Staff, StaffAvailability
        from app.models.schedule import Schedule, ShiftAssignment, ScheduleStatus

        # Load department data
        dept_result = await self.db.execute(
            select(Department).where(Department.id == department_id)
        )
        department = dept_result.scalar_one_or_none()
        if not department:
            return OptimizationResult(
                success=False,
                warnings=["Department not found"],
            )

        # Load staff for department
        staff_result = await self.db.execute(
            select(Staff).where(Staff.department_id == department_id)
        )
        staff_list = staff_result.scalars().all()

        if not staff_list:
            return OptimizationResult(
                success=False,
                warnings=["No staff assigned to department"],
                suggestions=["Add staff members to the department before generating schedule"],
            )

        # Load availability data
        avail_result = await self.db.execute(
            select(StaffAvailability).where(
                StaffAvailability.staff_id.in_([s.id for s in staff_list]),
                StaffAvailability.date >= start_date,
                StaffAvailability.date <= end_date,
            )
        )
        availability = avail_result.scalars().all()

        # Build staff data with availability
        staff_data = []
        for staff in staff_list:
            unavailable_dates = [
                a.date for a in availability
                if a.staff_id == staff.id and not a.is_available
            ]
            staff_data.append({
                "id": staff.id,
                "name": staff.name,
                "role": staff.role.value,
                "certifications": staff.certifications or [],
                "max_hours_weekly": staff.max_hours_weekly,
                "preferences": staff.preferences or {},
                "unavailable_dates": unavailable_dates,
            })

        # Generate days list
        days = []
        current = start_date
        while current <= end_date:
            days.append(current)
            current += timedelta(days=1)

        # Determine shifts based on department type
        shifts = self._get_shifts_for_department(department.type)

        # Build department data
        dept_data = {
            "id": department.id,
            "type": department.type,
            "min_nurses_day": department.min_nurses_day,
            "min_nurses_night": department.min_nurses_night,
            "min_doctors_day": department.min_doctors_day,
            "min_doctors_night": department.min_doctors_night,
            "required_certifications": department.required_certifications or [],
        }

        # Adjust requirements based on predictions
        if use_predictions:
            dept_data = await self._adjust_for_predictions(dept_data, start_date, end_date)

        # Apply procedure cascade demand adjustments
        dept_data = await self._get_procedure_adjustments(dept_data, start_date, end_date)

        # Apply outbreak staffing floor
        dept_data = await self._apply_outbreak_floor(department_id, dept_data)

        # Run optimization
        result = self._optimize(
            staff_data=staff_data,
            days=days,
            shifts=shifts,
            department_data=dept_data,
            use_warm_start=existing_schedule_id is not None,
        )

        if result.success:
            # Create schedule in database
            schedule = Schedule(
                department_id=department_id,
                start_date=start_date,
                end_date=end_date,
                status=ScheduleStatus.DRAFT,
                created_by=1,  # TODO: Get from current user
            )
            self.db.add(schedule)
            await self.db.flush()

            # Standard hours for this department (12h is normal for ICU/ER/NICU)
            standard_hours = 12 if department.type in ["icu", "emergency", "nicu"] else 8
            for assignment in result.assignments:
                shift_def = SHIFT_DEFINITIONS.get(assignment["shift_type"])
                duration = shift_def.duration_hours if shift_def else 8
                is_overtime = duration > standard_hours
                shift_assignment = ShiftAssignment(
                    schedule_id=schedule.id,
                    staff_id=assignment["staff_id"],
                    shift_date=assignment["date"],
                    shift_type=assignment["shift_type"],
                    start_time=time(shift_def.start_hour % 24, 0) if shift_def else time(7, 0),
                    end_time=time(shift_def.end_hour % 24, 0) if shift_def else time(15, 0),
                    department_id=department_id,
                    is_overtime=1 if is_overtime else 0,
                    preference_satisfied=1 if assignment.get("preference_satisfied", True) else 0,
                )
                self.db.add(shift_assignment)

            await self.db.flush()
            result.schedule_id = schedule.id

            # Create notifications for assigned staff who have linked user accounts
            await self._create_assignment_notifications(
                result.assignments, department, start_date, end_date, schedule.id
            )

        return result

    async def _create_assignment_notifications(
        self,
        assignments: List[Dict[str, Any]],
        department,
        start_date: date,
        end_date: date,
        schedule_id: int,
    ):
        """Create notifications for staff members with linked user accounts."""
        from app.models.staff import Staff
        from app.models.notification import Notification, NotificationType

        assigned_staff_ids = list({a["staff_id"] for a in assignments})

        staff_result = await self.db.execute(
            select(Staff).where(
                Staff.id.in_(assigned_staff_ids),
                Staff.user_id.isnot(None),
            )
        )
        linked_staff = staff_result.scalars().all()

        for staff in linked_staff:
            staff_shifts = [a for a in assignments if a["staff_id"] == staff.id]
            shift_count = len(staff_shifts)

            notification = Notification(
                user_id=staff.user_id,
                type=NotificationType.SHIFT_ASSIGNED,
                title="New Schedule Assignment",
                message=(
                    f"You have been assigned {shift_count} shift{'s' if shift_count != 1 else ''} "
                    f"in {department.name} from {start_date.strftime('%b %d')} to {end_date.strftime('%b %d, %Y')}."
                ),
                requires_response=True,
                entity_type="schedule",
                entity_id=schedule_id,
                staff_id=staff.id,
                department_id=department.id,
            )
            self.db.add(notification)

    def _optimize(
        self,
        staff_data: List[Dict],
        days: List[date],
        shifts: List[str],
        department_data: Dict,
        use_warm_start: bool = False,
    ) -> OptimizationResult:
        """Run the OR-Tools optimization."""

        # Create model
        model = cp_model.CpModel()

        # Create decision variables
        # x[staff_id, day_idx, shift] = 1 if staff works that shift
        staff_vars = {}
        for staff in staff_data:
            for day_idx, day in enumerate(days):
                for shift in shifts:
                    var_name = f"x_{staff['id']}_{day_idx}_{shift}"
                    staff_vars[(staff["id"], day_idx, shift)] = model.NewBoolVar(var_name)

        # Add constraints
        constraint_builder = ConstraintBuilder(
            model=model,
            staff_vars=staff_vars,
            staff_data=staff_data,
            days=days,
            shifts=shifts,
            department_data=department_data,
        )
        constraint_builder.add_all_constraints()

        # Add objectives
        objective_builder = ObjectiveBuilder(
            model=model,
            staff_vars=staff_vars,
            staff_data=staff_data,
            days=days,
            shifts=shifts,
        )
        objective_builder.build_objective()

        # Apply warm start if available
        if use_warm_start and self._previous_solution:
            self._apply_warm_start(model, staff_vars)

        # Solve
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 60.0
        solver.parameters.num_search_workers = 4

        status = solver.Solve(model)

        # Process results
        if status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
            assignments = self._extract_assignments(solver, staff_vars, staff_data, days, shifts)
            stats = {
                "status": "optimal" if status == cp_model.OPTIMAL else "feasible",
                "objective_value": solver.ObjectiveValue(),
                "solve_time_seconds": solver.WallTime(),
                "branches": solver.NumBranches(),
                "conflicts": solver.NumConflicts(),
            }

            # Store for warm start
            self._previous_solution = {
                (k[0], k[1], k[2]): solver.Value(v)
                for k, v in staff_vars.items()
            }

            return OptimizationResult(
                success=True,
                assignments=assignments,
                stats=stats,
            )
        else:
            # Infeasible - generate suggestions
            suggestions = self._generate_suggestions(
                staff_data, days, shifts, department_data, status
            )
            return OptimizationResult(
                success=False,
                warnings=["Could not find feasible schedule"],
                suggestions=suggestions,
                stats={"status": "infeasible", "solve_time_seconds": solver.WallTime()},
            )

    def _extract_assignments(
        self,
        solver: cp_model.CpSolver,
        staff_vars: Dict,
        staff_data: List[Dict],
        days: List[date],
        shifts: List[str],
    ) -> List[Dict[str, Any]]:
        """Extract assignments from solved model."""
        staff_map = {s["id"]: s for s in staff_data}
        assignments = []

        for (staff_id, day_idx, shift), var in staff_vars.items():
            if solver.Value(var) == 1:
                staff = staff_map[staff_id]
                shift_def = SHIFT_DEFINITIONS.get(shift)

                assignments.append({
                    "staff_id": staff_id,
                    "staff_name": staff["name"],
                    "date": days[day_idx],
                    "shift_type": shift,
                    "start_time": time(shift_def.start_hour % 24, 0) if shift_def else time(7, 0),
                    "end_time": time(shift_def.end_hour % 24, 0) if shift_def else time(15, 0),
                    "is_overtime": shift_def.duration_hours > 8 if shift_def else False,
                    "preference_satisfied": self._check_preference(staff, days[day_idx], shift),
                })

        return assignments

    def _check_preference(self, staff: Dict, day: date, shift: str) -> bool:
        """Check if assignment satisfies staff preference."""
        preferences = staff.get("preferences", {})
        shift_prefs = preferences.get("shift_preferences", [])
        day_off_prefs = preferences.get("day_off_preferences", [])

        day_name = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"][day.weekday()]

        # Check day-off preference
        if day_name in day_off_prefs:
            return False

        # Check shift preference
        for pref in shift_prefs:
            if pref.get("day") == day_name:
                if pref.get("shift") != shift:
                    return False

        return True

    def _generate_suggestions(
        self,
        staff_data: List[Dict],
        days: List[date],
        shifts: List[str],
        department_data: Dict,
        status: int,
    ) -> List[str]:
        """Generate actionable suggestions for infeasible schedule."""
        suggestions = []

        # Calculate required staff
        total_shifts = len(days) * len(shifts)
        nurse_count = sum(1 for s in staff_data if s["role"] == "nurse")
        doctor_count = sum(1 for s in staff_data if s["role"] == "doctor")

        min_nurses_needed = max(
            department_data.get("min_nurses_day", 2),
            department_data.get("min_nurses_night", 1)
        )
        min_doctors_needed = max(
            department_data.get("min_doctors_day", 1),
            department_data.get("min_doctors_night", 1)
        )

        # Estimate required staff (rough calculation)
        shifts_per_staff_per_week = 5
        weeks = len(days) / 7

        nurses_needed = int(min_nurses_needed * len(shifts) * weeks / shifts_per_staff_per_week)
        doctors_needed = int(min_doctors_needed * len(shifts) * weeks / shifts_per_staff_per_week)

        if nurse_count < nurses_needed:
            suggestions.append(
                f"Increase nursing staff: need approximately {nurses_needed} nurses, "
                f"but only {nurse_count} available"
            )

        if doctor_count < doctors_needed:
            suggestions.append(
                f"Increase medical staff: need approximately {doctors_needed} doctors, "
                f"but only {doctor_count} available"
            )

        # Check for availability issues
        total_unavailable = sum(len(s.get("unavailable_dates", [])) for s in staff_data)
        if total_unavailable > len(days) * 0.3:
            suggestions.append(
                "High staff unavailability detected. Consider approving overtime "
                "or requesting additional temporary staff."
            )

        # Suggest reducing minimum requirements
        suggestions.append(
            f"Consider temporarily reducing minimum staffing ratios: "
            f"current minimums are {min_nurses_needed} nurses and {min_doctors_needed} doctors per shift"
        )

        return suggestions

    def _apply_warm_start(self, model: cp_model.CpModel, staff_vars: Dict) -> None:
        """Apply previous solution as warm start hint."""
        if not self._previous_solution:
            return

        for key, var in staff_vars.items():
            if key in self._previous_solution:
                model.AddHint(var, self._previous_solution[key])

    def _get_shifts_for_department(self, dept_type: str) -> List[str]:
        """Get appropriate shifts for department type."""
        if dept_type == "outpatient":
            return ["day"]  # Only day shifts
        elif dept_type in ["icu", "emergency", "nicu"]:
            return ["day_12", "night_12"]  # 12-hour shifts
        else:
            return ["day", "evening", "night"]  # Standard 8-hour shifts

    async def _get_procedure_adjustments(
        self,
        dept_data: Dict,
        start_date: date,
        end_date: date,
    ) -> Dict:
        """
        Increase staffing requirements based on scheduled procedure cascade demand.
        """
        from app.services.procedure_service import get_demand_events_for_window
        from datetime import datetime, time as dt_time

        dept_type = dept_data.get("type", "")
        start_dt = datetime.combine(start_date, dt_time.min)
        end_dt = datetime.combine(end_date, dt_time.max)

        events = await get_demand_events_for_window(self.db, dept_type, start_dt, end_dt)

        if not events:
            return dept_data

        max_multiplier = max(e["intensity_multiplier"] for e in events)
        adjusted = dept_data.copy()
        adjusted["min_nurses_day"] = int(dept_data["min_nurses_day"] * max_multiplier)
        adjusted["min_nurses_night"] = int(dept_data["min_nurses_night"] * max_multiplier)
        adjusted["min_doctors_day"] = int(dept_data["min_doctors_day"] * max_multiplier)
        adjusted["min_doctors_night"] = int(dept_data["min_doctors_night"] * max_multiplier)
        return adjusted

    async def _apply_outbreak_floor(
        self,
        department_id: int,
        dept_data: Dict,
    ) -> Dict:
        """
        Apply outbreak staffing floor multiplier if any active outbreaks exist.
        """
        from app.services.outbreak_service import get_staffing_floor_multiplier

        multiplier = await get_staffing_floor_multiplier(self.db, department_id)
        if multiplier == 1.0:
            return dept_data

        adjusted = dept_data.copy()
        adjusted["min_nurses_day"] = int(dept_data["min_nurses_day"] * multiplier)
        adjusted["min_nurses_night"] = int(dept_data["min_nurses_night"] * multiplier)
        adjusted["min_doctors_day"] = int(dept_data["min_doctors_day"] * multiplier)
        adjusted["min_doctors_night"] = int(dept_data["min_doctors_night"] * multiplier)
        return adjusted

    async def _adjust_for_predictions(
        self,
        dept_data: Dict,
        start_date: date,
        end_date: date,
    ) -> Dict:
        """Adjust staffing requirements based on ML predictions."""
        from app.models.prediction import DemandForecast

        # Query predictions for this period
        result = await self.db.execute(
            select(DemandForecast).where(
                DemandForecast.department_id == dept_data["id"],
                DemandForecast.time >= datetime.combine(start_date, time.min),
                DemandForecast.time <= datetime.combine(end_date, time.max),
            )
        )
        forecasts = result.scalars().all()

        if not forecasts:
            return dept_data

        # Calculate average predicted demand
        avg_admissions = sum(f.predicted_admissions for f in forecasts) / len(forecasts)
        avg_acuity = sum(f.predicted_acuity_avg for f in forecasts) / len(forecasts)

        # Adjust requirements based on predictions
        # Higher acuity = more staff needed
        acuity_multiplier = 1.0 + (avg_acuity - 0.5) * 0.4  # +/- 20%

        adjusted_data = dept_data.copy()
        adjusted_data["min_nurses_day"] = int(dept_data["min_nurses_day"] * acuity_multiplier)
        adjusted_data["min_nurses_night"] = int(dept_data["min_nurses_night"] * acuity_multiplier)

        return adjusted_data
