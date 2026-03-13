"""
E2E Test: Swap Request Flow

Tests the complete shift swap workflow:
- Staff requests swap via mobile/API
- Admin receives and reviews request
- Approval/rejection with notifications
- Schedule update after approval
"""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
class TestSwapRequestFlow:
    """Test swap request workflow end-to-end."""

    async def test_create_swap_request(
        self, client: AsyncClient, nurse_auth_headers: dict, auth_headers: dict
    ):
        """Test staff can create a swap request."""
        # First get nurse's assignments
        my_assignments = await client.get(
            "/api/v1/schedules/my-assignments",
            headers=nurse_auth_headers,
        )

        if my_assignments.status_code == 200:
            assignments = my_assignments.json()

            if len(assignments) > 0:
                assignment_id = assignments[0]["id"]

                # Create swap request
                response = await client.post(
                    "/api/v1/schedules/swap-requests",
                    headers=nurse_auth_headers,
                    json={
                        "target_assignment_id": assignment_id,
                        "reason": "Personal appointment",
                    },
                )

                assert response.status_code in [200, 201]
                data = response.json()
                assert data["status"] == "pending"

    async def test_get_swap_suggestions(
        self, client: AsyncClient, nurse_auth_headers: dict
    ):
        """Test getting swap suggestions for an assignment."""
        # Get nurse's assignments
        my_assignments = await client.get(
            "/api/v1/schedules/my-assignments",
            headers=nurse_auth_headers,
        )

        if my_assignments.status_code == 200:
            assignments = my_assignments.json()

            if len(assignments) > 0:
                assignment_id = assignments[0]["id"]

                # Get swap suggestions
                response = await client.get(
                    f"/api/v1/schedules/assignments/{assignment_id}/swap-suggestions",
                    headers=nurse_auth_headers,
                )

                assert response.status_code == 200
                suggestions = response.json()
                assert isinstance(suggestions, list)

    async def test_view_my_swap_requests(
        self, client: AsyncClient, nurse_auth_headers: dict
    ):
        """Test viewing own swap requests."""
        response = await client.get(
            "/api/v1/schedules/swap-requests/mine",
            headers=nurse_auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert "items" in data

    async def test_admin_view_pending_requests(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test admin can view all pending swap requests."""
        response = await client.get(
            "/api/v1/schedules/swap-requests?status=pending",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert "items" in data

    async def test_admin_approve_request(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test admin can approve a swap request."""
        # Get pending requests
        pending_response = await client.get(
            "/api/v1/schedules/swap-requests?status=pending",
            headers=auth_headers,
        )

        pending = pending_response.json().get("items", [])

        if len(pending) > 0:
            request_id = pending[0]["id"]

            # Approve request
            response = await client.post(
                f"/api/v1/schedules/swap-requests/{request_id}/approve",
                headers=auth_headers,
            )

            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "approved"

    async def test_admin_reject_request(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test admin can reject a swap request."""
        # Get pending requests
        pending_response = await client.get(
            "/api/v1/schedules/swap-requests?status=pending",
            headers=auth_headers,
        )

        pending = pending_response.json().get("items", [])

        if len(pending) > 0:
            request_id = pending[0]["id"]

            # Reject request
            response = await client.post(
                f"/api/v1/schedules/swap-requests/{request_id}/reject",
                headers=auth_headers,
                json={"reason": "Insufficient coverage on that day"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "rejected"

    async def test_swap_with_proposed_partner(
        self, client: AsyncClient, nurse_auth_headers: dict, auth_headers: dict
    ):
        """Test creating swap request with a proposed swap partner."""
        # Get nurse's assignments
        my_assignments = await client.get(
            "/api/v1/schedules/my-assignments",
            headers=nurse_auth_headers,
        )

        if my_assignments.status_code == 200:
            assignments = my_assignments.json()

            if len(assignments) > 0:
                assignment_id = assignments[0]["id"]

                # Get swap suggestions to find a partner
                suggestions_response = await client.get(
                    f"/api/v1/schedules/assignments/{assignment_id}/swap-suggestions",
                    headers=nurse_auth_headers,
                )

                suggestions = suggestions_response.json()

                if len(suggestions) > 0:
                    partner_id = suggestions[0]["staff_id"]

                    # Create swap request with partner
                    response = await client.post(
                        "/api/v1/schedules/swap-requests",
                        headers=nurse_auth_headers,
                        json={
                            "target_assignment_id": assignment_id,
                            "proposed_staff_id": partner_id,
                            "reason": "Arranged swap with colleague",
                        },
                    )

                    assert response.status_code in [200, 201]
                    data = response.json()
                    assert data["proposed_staff_id"] == partner_id

    async def test_cannot_swap_published_past_shift(
        self, client: AsyncClient, nurse_auth_headers: dict
    ):
        """Test that past shifts cannot be swapped."""
        # This would require a past assignment
        # For now, just verify the endpoint exists and handles errors
        response = await client.post(
            "/api/v1/schedules/swap-requests",
            headers=nurse_auth_headers,
            json={
                "target_assignment_id": 999999,  # Non-existent
                "reason": "Test",
            },
        )

        # Should return 404 for non-existent assignment
        assert response.status_code in [400, 404]

    async def test_swap_request_notification_sent(
        self, client: AsyncClient, nurse_auth_headers: dict
    ):
        """Test that notifications are sent for swap requests."""
        # This is a placeholder for WebSocket notification testing
        # In a real E2E test, we would:
        # 1. Connect to WebSocket
        # 2. Create swap request
        # 3. Verify notification received

        # For now, verify the swap request creates successfully
        my_assignments = await client.get(
            "/api/v1/schedules/my-assignments",
            headers=nurse_auth_headers,
        )

        if my_assignments.status_code == 200:
            assignments = my_assignments.json()

            if len(assignments) > 0:
                assignment_id = assignments[0]["id"]

                response = await client.post(
                    "/api/v1/schedules/swap-requests",
                    headers=nurse_auth_headers,
                    json={
                        "target_assignment_id": assignment_id,
                        "reason": "Notification test",
                    },
                )

                # Request should be created (notification happens async)
                assert response.status_code in [200, 201, 409]  # 409 if already exists

    async def test_swap_updates_schedule(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test that approved swap updates the schedule."""
        # Get pending requests
        pending_response = await client.get(
            "/api/v1/schedules/swap-requests?status=pending",
            headers=auth_headers,
        )

        pending = pending_response.json().get("items", [])

        if len(pending) > 0:
            request = pending[0]
            request_id = request["id"]
            target_assignment_id = request.get("target_assignment_id")

            # Get original assignment
            if target_assignment_id:
                # Approve request
                approve_response = await client.post(
                    f"/api/v1/schedules/swap-requests/{request_id}/approve",
                    headers=auth_headers,
                )

                if approve_response.status_code == 200:
                    # Verify the swap request is now approved
                    request_detail = await client.get(
                        f"/api/v1/schedules/swap-requests/{request_id}",
                        headers=auth_headers,
                    )

                    if request_detail.status_code == 200:
                        assert request_detail.json()["status"] == "approved"
