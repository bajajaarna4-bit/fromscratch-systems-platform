import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app

@pytest.mark.asyncio
async def test_health_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "online"
        assert "NEXUS" in data["service"]

@pytest.mark.asyncio
async def test_list_agents_seeding():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/agents")
        assert response.status_code == 200
        agents = response.json()
        assert len(agents) >= 5
        roles = [a["role"] for a in agents]
        assert "planner" in roles
        assert "coder" in roles
        assert "verifier" in roles

@pytest.mark.asyncio
async def test_create_and_query_goal_run():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {"prompt": "Deploy landing page for NEXUS", "mode": "autonomous"}
        create_res = await client.post("/api/v1/runs", json=payload)
        assert create_res.status_code == 200
        run_data = create_res.json()
        assert run_data["id"] is not None
        assert run_data["user_prompt"] == payload["prompt"]

        get_res = await client.get(f"/api/v1/runs/{run_data['id']}")
        assert get_res.status_code == 200
