import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_workspace_crud_and_access(async_client: AsyncClient):
    # Register and get auth token
    reg_res = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "commander@aurarag.io",
            "password": "QuantumPassword42!",
            "full_name": "Commander Shepard",
        },
    )
    assert reg_res.status_code == 201

    login_res = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "commander@aurarag.io", "password": "QuantumPassword42!"},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. List user workspaces (should contain default workspace created on signup)
    list_res = await async_client.get("/api/v1/workspaces", headers=headers)
    assert list_res.status_code == 200
    workspaces = list_res.json()
    assert len(workspaces) >= 1

    # 2. Create custom workspace
    ws_payload = {
        "name": "Deep Space RAG Lab",
        "slug": "deep-space-lab",
        "description": "High-confidence workspace for interstellar telemetry",
        "confidence_threshold_high": 0.85,
        "confidence_threshold_medium": 0.60,
        "enable_web_fallback": True,
    }
    create_res = await async_client.post("/api/v1/workspaces", json=ws_payload, headers=headers)
    assert create_res.status_code == 201
    created_ws = create_res.json()
    assert created_ws["name"] == "Deep Space RAG Lab"
    assert created_ws["slug"] == "deep-space-lab"
    assert created_ws["confidence_threshold_high"] == 0.85

    # 3. Retrieve specific workspace details
    ws_id = created_ws["id"]
    get_res = await async_client.get(f"/api/v1/workspaces/{ws_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == ws_id

    # 4. Update workspace thresholds
    update_res = await async_client.patch(
        f"/api/v1/workspaces/{ws_id}",
        json={"confidence_threshold_high": 0.90, "description": "Updated telemetry lab"},
        headers=headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["confidence_threshold_high"] == 0.90
    assert update_res.json()["description"] == "Updated telemetry lab"

    # 5. Unauthorized access check (missing token)
    unauth_res = await async_client.get(f"/api/v1/workspaces/{ws_id}")
    assert unauth_res.status_code == 401
