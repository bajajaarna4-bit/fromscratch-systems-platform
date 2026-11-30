import sys
import asyncio
sys.path.append('apps/api')

from httpx import AsyncClient, ASGITransport
from app.main import app

async def run_tests():
    print("--- Running NEXUS Core Verification Tests ---")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Health check
        res = await client.get("/health")
        assert res.status_code == 200, f"Health check failed: {res.text}"
        print("✓ /health passed:", res.json())

        # 2. Agent seeding
        res = await client.get("/api/v1/agents")
        assert res.status_code == 200, f"Agents list failed: {res.text}"
        agents = res.json()
        assert len(agents) >= 5, f"Expected at least 5 default agents, got {len(agents)}"
        roles = [a["role"] for a in agents]
        assert "planner" in roles and "coder" in roles and "verifier" in roles
        print(f"✓ /api/v1/agents seeded {len(agents)} specialist agents:", roles)

        # 3. Create Goal Run
        payload = {"prompt": "Scaffold and deploy NEXUS production system", "mode": "autonomous"}
        res = await client.post("/api/v1/runs", json=payload)
        assert res.status_code == 200, f"Create run failed: {res.text}"
        run_data = res.json()
        run_id = run_data["id"]
        print(f"✓ /api/v1/runs created run {run_id} with status:", run_data["status"])

        # Allow execution loop to process steps
        print("Waiting for agent DAG execution, policy checks and verification...")
        await asyncio.sleep(4.0)

        # 4. Check completed run status
        res = await client.get(f"/api/v1/runs/{run_id}")
        assert res.status_code == 200
        run_final = res.json()
        print(f"✓ Run status after execution: {run_final['status']}, tasks: {len(run_final['tasks'])}, tokens: {run_final['total_tokens']}, cost: ${run_final['total_cost']}")
        assert len(run_final["tasks"]) > 0

        # 5. Check audit logs
        res = await client.get("/api/v1/audit")
        assert res.status_code == 200
        audit_entries = res.json()
        print(f"✓ /api/v1/audit captured {len(audit_entries)} immutable log entries")
        assert len(audit_entries) > 0

    print("ALL CORE BACKEND VERIFICATION TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    asyncio.run(run_tests())
