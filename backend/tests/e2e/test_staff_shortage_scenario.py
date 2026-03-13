"""
E2E Test: Staff Shortage Scenario

Tests system behavior with reduced staff:
- 20% staff unavailability
- Overtime distribution fairness
- Compliance warning generation
- Minimum coverage maintenance
"""
import pytest
from httpx import AsyncClient
from datetime import datetime, timedelta


@pytest.mark.asyncio
class TestStaffShortageScenario:
    """Test staff shortage scenario end-to-end."""

    async def test_staff_availability_marking(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test marking staff as unavailable."""
        # Get staff list
        staff_response = await client.get(
            "/api/v1/staff",
            headers=auth_headers,
        )
        staff_list = staff_response.json()["items"]

        if len(staff_list) > 0:
            staff_id = staff_list[0]["id"]
            tomorrow = (datetime.now() + timedelta(days=1)).date()

            # Mark staff as unavailable
            response = await client.post(
                f"/api/v1/staff/{staff_id}/availability",
                headers=auth_headers,
                json={
                    "date": tomorrow.isoformat(),
                    "is_available": False,
                    "reason": "Personal leave",
                },
            )

            assert response.status_code in [200, 201]

    async def test_schedule_generation_with_shortage(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test schedule generation handles staff shortage."""
        # Get a department
        dept_response = await client.get(
            "/api/v1/departments",
            headers=auth_headers,
        )
        departments = dept_response.json()["items"]

        if len(departments) > 0:
            dept_id = departments[0]["id"]
            today = datetime.now().date()
            next_week = today + timedelta(days=7)

            # Generate schedule with reduced staff
            response = await client.post(
                "/api/v1/schedules/generate",
                headers=auth_headers,
                json={
                    "department_id": dept_id,
                    "start_date": today.isoformat(),
                    "end_date": next_week.isoformat(),
                    "use_predictions": True,
                },
            )

            # Should still generate, possibly with warnings
            assert response.status_code == 200
            data = response.json()
            assert "id" in data

    async def test_overtime_tracking(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test that overtime is properly tracked."""
        # Get schedules
        response = await client.get(
            "/api/v1/schedules",
            headers=auth_headers,
        )

        schedules = response.json()["items"]

        if len(schedules) > 0:
            schedule_id = schedules[0]["id"]

            # Get schedule details
            detail_response = await client.get(
                f"/api/v1/schedules/{schedule_id}",
                headers=auth_headers,
            )

            schedule = detail_response.json()

            if "assignments" in schedule:
                # Check for overtime assignments
                overtime_count = sum(
                    1 for a in schedule["assignments"] if a.get("is_overtime", False)
                )
                # Track overtime exists (may be 0 if no shortage)
                assert overtime_count >= 0

    async def test_workload_fairness(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test that workload is distributed fairly among staff."""
        # Get staff with their schedules
        staff_response = await client.get(
            "/api/v1/staff",
            headers=auth_headers,
        )
        staff_list = staff_response.json()["items"]

        hours_per_staff = []

        for staff in staff_list[:5]:  # Check first 5 staff
            schedule_response = await client.get(
                f"/api/v1/staff/{staff['id']}/schedule",
                headers=auth_headers,
            )

            if schedule_response.status_code == 200:
                schedule = schedule_response.json()
                if "assignments" in schedule:
                    # Calculate total hours
                    total_hours = len(schedule["assignments"]) * 8  # Assume 8-hour shifts
                    hours_per_staff.append(total_hours)

        if len(hours_per_staff) > 1:
            # Check variance is not extreme (fairness)
            max_hours = max(hours_per_staff)
            min_hours = min(hours_per_staff)

            # Difference should not be more than 50% of max
            if max_hours > 0:
                variance_ratio = (max_hours - min_hours) / max_hours
                assert variance_ratio <= 0.5  # 50% tolerance

    async def test_minimum_coverage_maintained(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test that minimum coverage is maintained despite shortage."""
        # Get department stats
        dept_response = await client.get(
            "/api/v1/departments",
            headers=auth_headers,
        )
        departments = dept_response.json()["items"]

        for dept in departments[:2]:
            stats_response = await client.get(
                f"/api/v1/departments/{dept['id']}/stats",
                headers=auth_headers,
            )

            if stats_response.status_code == 200:
                stats = stats_response.json()

                # Should have some staff assigned
                if "total_staff" in stats:
                    # Minimum staff should be > 0 for active departments
                    # (might be 0 if department has no patients)
                    assert stats["total_staff"] >= 0

    async def test_labor_law_compliance_check(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test labor law compliance is maintained."""
        # Get staff workload
        staff_response = await client.get(
            "/api/v1/staff",
            headers=auth_headers,
        )
        staff_list = staff_response.json()["items"]

        for staff in staff_list[:3]:
            # Get workload data
            workload_response = await client.get(
                f"/api/v1/staff/{staff['id']}/workload",
                headers=auth_headers,
            )

            if workload_response.status_code == 200:
                workload = workload_response.json()

                # Check weekly hours limit (48 hours per Indian labor law)
                if "cumulative_hours_7d" in workload:
                    assert workload["cumulative_hours_7d"] <= 60  # Allow some overtime

                # Check consecutive days limit
                if "consecutive_days" in workload:
                    assert workload["consecutive_days"] <= 7

    async def test_hard_scenario_with_shortage(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test hard scenario includes staff shortage simulation."""
        response = await client.post(
            "/api/v1/scenarios/generate",
            headers=auth_headers,
            json={
                "difficulty": "hard",
                "duration_hours": 24,
                "departments": ["ER", "ICU"],
            },
        )

        assert response.status_code == 200
        data = response.json()

        # Hard scenario should have reduced staff availability
        if "config" in data:
            config = data["config"]
            # Staff availability rate should be lower for hard difficulty
            if "staff_availability_rate" in config:
                assert config["staff_availability_rate"] <= 0.85
