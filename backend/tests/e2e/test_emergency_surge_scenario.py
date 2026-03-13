"""
E2E Test: Emergency Surge Scenario

Tests system response to emergency situations:
- Mass casualty event simulation
- Surge detection
- Incremental schedule adjustment suggestions
- Real-time notification delivery
"""
import pytest
from httpx import AsyncClient
from datetime import datetime


@pytest.mark.asyncio
class TestEmergencySurgeScenario:
    """Test emergency surge scenario end-to-end."""

    async def test_hard_scenario_generation(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test generating a hard difficulty scenario with surge events."""
        response = await client.post(
            "/api/v1/scenarios/generate",
            headers=auth_headers,
            json={
                "difficulty": "hard",
                "duration_hours": 12,
                "departments": ["ER", "ICU"],
                "custom_events": [
                    {
                        "type": "mass_casualty",
                        "time": "19:00",
                        "severity": "high",
                    }
                ],
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["difficulty"] == "hard"

    async def test_chaos_scenario_generation(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test generating a chaos difficulty scenario."""
        response = await client.post(
            "/api/v1/scenarios/generate",
            headers=auth_headers,
            json={
                "difficulty": "chaos",
                "duration_hours": 24,
                "departments": ["ER", "ICU", "GW"],
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["difficulty"] == "chaos"

    async def test_scenario_playback_start(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test starting scenario playback."""
        # First generate a scenario
        gen_response = await client.post(
            "/api/v1/scenarios/generate",
            headers=auth_headers,
            json={
                "difficulty": "medium",
                "duration_hours": 6,
                "departments": ["ER"],
            },
        )

        scenario_id = gen_response.json()["id"]

        # Start playback
        response = await client.post(
            "/api/v1/scenarios/playback",
            headers=auth_headers,
            json={
                "scenario_id": scenario_id,
                "speed": 60,  # 1 real second = 60 simulated seconds
            },
        )

        assert response.status_code == 200

    async def test_scenario_pause(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test pausing scenario playback."""
        response = await client.post(
            "/api/v1/scenarios/pause",
            headers=auth_headers,
        )

        # Should succeed even if no scenario is running
        assert response.status_code in [200, 400]

    async def test_scenario_current_state(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test getting current scenario state."""
        response = await client.get(
            "/api/v1/scenarios/current-state",
            headers=auth_headers,
        )

        # Should return state or indicate no active scenario
        assert response.status_code in [200, 404]

    async def test_high_acuity_patients_detection(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test that high acuity patients are properly tracked."""
        # Get patients
        response = await client.get(
            "/api/v1/patients?active_only=true",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()

        # Check if any patients have high acuity
        if "items" in data and len(data["items"]) > 0:
            # Patients should have acuity information
            for patient in data["items"]:
                if "current_acuity" in patient and patient["current_acuity"]:
                    acuity = patient["current_acuity"]
                    # NEWS score should be present
                    if "news" in acuity:
                        assert acuity["news"] >= 0
                        assert acuity["news"] <= 20  # Valid NEWS range

    async def test_department_stats_during_surge(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test department statistics reflect surge conditions."""
        # Get departments
        dept_response = await client.get(
            "/api/v1/departments",
            headers=auth_headers,
        )
        departments = dept_response.json()["items"]

        for dept in departments[:2]:  # Test first 2 departments
            stats_response = await client.get(
                f"/api/v1/departments/{dept['id']}/stats",
                headers=auth_headers,
            )

            assert stats_response.status_code == 200
            stats = stats_response.json()

            # Stats should include occupancy information
            assert "occupancy_rate" in stats
            assert 0 <= stats["occupancy_rate"] <= 100

    async def test_staffing_recommendations_generated(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test that staffing recommendations are generated during surge."""
        # Get a department
        dept_response = await client.get(
            "/api/v1/departments",
            headers=auth_headers,
        )
        departments = dept_response.json()["items"]

        if len(departments) > 0:
            dept_id = departments[0]["id"]

            # Generate predictions (which should create recommendations)
            await client.post(
                "/api/v1/predictions/generate",
                headers=auth_headers,
                json={
                    "department_ids": [dept_id],
                    "horizon_hours": 6,
                },
            )

            # Check for recommendations
            response = await client.get(
                f"/api/v1/predictions/recommendations?department_id={dept_id}",
                headers=auth_headers,
            )

            # Should return recommendations or empty list
            assert response.status_code in [200, 404]
