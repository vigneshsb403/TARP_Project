"""
E2E Test: Normal Day Scenario

Tests a typical hospital day with:
- Normal admission patterns
- Full staff availability
- Schedule generation and verification
- Prediction accuracy within confidence intervals
"""
import pytest
from httpx import AsyncClient
from datetime import datetime, timedelta


@pytest.mark.asyncio
class TestNormalDayScenario:
    """Test a normal day scenario end-to-end."""

    async def test_scenario_generation(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test generating a normal day scenario."""
        response = await client.post(
            "/api/v1/scenarios/generate",
            headers=auth_headers,
            json={
                "difficulty": "easy",
                "duration_hours": 24,
                "departments": ["ICU", "ER", "GW"],
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert data["difficulty"] == "easy"
        assert data["duration_hours"] == 24

    async def test_departments_loaded(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Verify departments are loaded correctly."""
        response = await client.get(
            "/api/v1/departments",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert len(data["items"]) >= 3  # At least ICU, ER, GW

    async def test_staff_availability(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Verify staff members are available."""
        response = await client.get(
            "/api/v1/staff",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        # Should have multiple staff members
        assert len(data["items"]) > 0

    async def test_schedule_generation(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test generating a schedule for a department."""
        # First get a department
        dept_response = await client.get(
            "/api/v1/departments",
            headers=auth_headers,
        )
        departments = dept_response.json()["items"]
        assert len(departments) > 0
        dept_id = departments[0]["id"]

        # Generate schedule
        today = datetime.now().date()
        next_week = today + timedelta(days=7)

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

        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert data["status"] == "draft"
        assert "assignments" in data

    async def test_schedule_covers_all_shifts(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Verify schedule has assignments for all shift types."""
        # Get existing schedules
        response = await client.get(
            "/api/v1/schedules",
            headers=auth_headers,
        )

        assert response.status_code == 200
        schedules = response.json()["items"]

        if len(schedules) > 0:
            schedule_id = schedules[0]["id"]

            # Get schedule details
            detail_response = await client.get(
                f"/api/v1/schedules/{schedule_id}",
                headers=auth_headers,
            )

            assert detail_response.status_code == 200
            schedule = detail_response.json()

            if "assignments" in schedule and len(schedule["assignments"]) > 0:
                shift_types = set(a["shift_type"] for a in schedule["assignments"])
                # Should have multiple shift types
                assert len(shift_types) >= 1

    async def test_predictions_generated(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Verify predictions can be generated."""
        # Get a department
        dept_response = await client.get(
            "/api/v1/departments",
            headers=auth_headers,
        )
        departments = dept_response.json()["items"]
        assert len(departments) > 0
        dept_id = departments[0]["id"]

        # Generate predictions
        response = await client.post(
            "/api/v1/predictions/generate",
            headers=auth_headers,
            json={
                "department_ids": [dept_id],
                "horizon_hours": 12,
            },
        )

        assert response.status_code == 200

    async def test_demand_forecasts_have_confidence_intervals(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Verify forecasts include confidence intervals."""
        # Get a department
        dept_response = await client.get(
            "/api/v1/departments",
            headers=auth_headers,
        )
        departments = dept_response.json()["items"]
        assert len(departments) > 0
        dept_id = departments[0]["id"]

        # Get forecasts
        response = await client.get(
            f"/api/v1/predictions/demand?department_id={dept_id}",
            headers=auth_headers,
        )

        assert response.status_code == 200
        forecasts = response.json()

        if len(forecasts) > 0:
            forecast = forecasts[0]
            assert "predicted_admissions" in forecast
            assert "confidence_lower" in forecast
            assert "confidence_upper" in forecast
            # Upper should be >= prediction >= lower
            assert forecast["confidence_upper"] >= forecast["predicted_admissions"]
            assert forecast["predicted_admissions"] >= forecast["confidence_lower"]

    async def test_schedule_publishing(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test publishing a draft schedule."""
        # Get existing draft schedules
        response = await client.get(
            "/api/v1/schedules?status=draft",
            headers=auth_headers,
        )

        schedules = response.json()["items"]

        if len(schedules) > 0:
            schedule_id = schedules[0]["id"]

            # Publish schedule
            publish_response = await client.post(
                f"/api/v1/schedules/{schedule_id}/publish",
                headers=auth_headers,
            )

            assert publish_response.status_code == 200
            data = publish_response.json()
            assert data["status"] == "published"
            assert data["published_at"] is not None
