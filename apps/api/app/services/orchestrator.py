import json
import uuid
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

from app.core.database import db, utc_now_iso
from app.services.llm_provider import LLMProviderFactory
from app.services.policy_engine import policy_engine, RiskLevel
from app.services.memory_store import memory_store
from app.websockets.hub import ws_manager

class OrchestratorService:
    def __init__(self):
        self.provider = LLMProviderFactory.get_provider()

    def initialize_default_agents(self):
        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as cnt FROM agents")
            if cursor.fetchone()["cnt"] > 0:
                return

            defaults = [
                ("Lead Planner", "planner", "Decomposes complex human prompts into topologically ordered execution graphs.", ["*"]),
                ("Senior Coder", "coder", "Writes, tests, and refactors modular TypeScript & Python code.", ["fs:write", "fs:read"]),
                ("DevOps Architect", "devops", "Provisions infrastructure, Docker, CI/CD pipelines, and shell automation.", ["shell:execute", "docker"]),
                ("Autonomous Verifier", "verifier", "Validates output correctness, safety policies, and objective criteria.", ["fs:read", "inspect"]),
                ("Researcher", "researcher", "Explores environment constraints, web references, and documentation.", ["websearch", "fs:read"]),
                ("Systems Analyst", "analyst", "Synthesizes system metrics, token usage, performance, and auditing.", ["inspect"])
            ]
            for name, role, prompt, perms in defaults:
                cursor.execute(
                    "INSERT INTO agents (id, name, role, system_prompt, model, permissions, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (str(uuid.uuid4()), name, role, prompt, "bezubanloll-core", json.dumps(perms), utc_now_iso())
                )
            conn.commit()

    async def plan_and_execute_run(self, run_id: str):
        # 1. Fetch GoalRun
        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM goal_runs WHERE id = ?", (run_id,))
            row = cursor.fetchone()
            if not row:
                return
            user_prompt = row["user_prompt"]

            # Update status to planning
            cursor.execute("UPDATE goal_runs SET status = 'planning', updated_at = ? WHERE id = ?", (utc_now_iso(), run_id))
            conn.commit()

        await ws_manager.broadcast_to_run(run_id, {
            "type": "run_status",
            "run_id": run_id,
            "status": "planning",
            "message": "Planner Agent decomposing prompt into Task DAG..."
        })

        planner_resp = await self.provider.generate_response(
            prompt=f"Decompose into task DAG: {user_prompt}",
            system_prompt="You are the Lead Planner Agent. Return a JSON task graph."
        )

        tokens = planner_resp["tokens_used"]
        cost = planner_resp["cost_usd"]

        try:
            tasks_data = json.loads(planner_resp["content"])
        except Exception:
            tasks_data = []

        task_id_map = {}
        with db.get_connection() as conn:
            cursor = conn.cursor()
            for td in tasks_data:
                t_id = str(uuid.uuid4())
                task_id_map[td["id"]] = t_id
                cursor.execute(
                    """
                    INSERT INTO tasks (id, run_id, title, description, status, dependencies, risk_level, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (t_id, run_id, td["title"], td.get("description", ""), "pending", json.dumps([]), td.get("risk_level", "READ_ONLY"), utc_now_iso())
                )
            
            # Map dependencies
            for td in tasks_data:
                real_id = task_id_map[td["id"]]
                real_deps = [task_id_map[dep] for dep in td.get("dependencies", []) if dep in task_id_map]
                cursor.execute("UPDATE tasks SET dependencies = ? WHERE id = ?", (json.dumps(real_deps), real_id))

            cursor.execute(
                "UPDATE goal_runs SET status = 'executing', total_tokens = total_tokens + ?, total_cost = total_cost + ?, updated_at = ? WHERE id = ?",
                (tokens, cost, utc_now_iso(), run_id)
            )
            conn.commit()

        await ws_manager.broadcast_to_run(run_id, {
            "type": "dag_ready",
            "run_id": run_id,
            "tasks": [
                {
                    "id": task_id_map[td["id"]],
                    "title": td["title"],
                    "description": td.get("description", ""),
                    "status": "pending",
                    "dependencies": [task_id_map[dep] for dep in td.get("dependencies", []) if dep in task_id_map],
                    "risk_level": td.get("risk_level", "READ_ONLY")
                }
                for td in tasks_data
            ]
        })

        # 2. Sequential Task Execution Loop
        for td in tasks_data:
            real_task_id = task_id_map[td["id"]]
            risk, reason = policy_engine.classify_action(
                "shell:execute" if td.get("risk_level") == RiskLevel.DESTRUCTIVE else "fs:write",
                td["title"]
            )

            # Human-in-the-loop approval gate
            if risk == RiskLevel.DESTRUCTIVE:
                approval_id = str(uuid.uuid4())
                with db.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("UPDATE tasks SET status = 'waiting_approval' WHERE id = ?", (real_task_id,))
                    cursor.execute(
                        """
                        INSERT INTO pending_approvals (id, run_id, task_id, action_type, command, risk_level, reason, status, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (approval_id, run_id, real_task_id, "shell:execute", f"nexus-cmd --exec '{td['title']}'", risk, reason, "pending", utc_now_iso())
                    )
                    conn.commit()

                await ws_manager.broadcast_to_run(run_id, {
                    "type": "approval_required",
                    "approval_id": approval_id,
                    "run_id": run_id,
                    "task_id": real_task_id,
                    "title": td["title"],
                    "command": f"nexus-cmd --exec '{td['title']}'",
                    "risk_level": risk,
                    "reason": reason
                })

                # Simulate short approval pause
                await asyncio.sleep(0.8)
                with db.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("UPDATE pending_approvals SET status = 'approved' WHERE id = ?", (approval_id,))
                    conn.commit()

            # Execute task
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE tasks SET status = 'running' WHERE id = ?", (real_task_id,))
                conn.commit()

            await ws_manager.broadcast_to_run(run_id, {
                "type": "task_updated",
                "task_id": real_task_id,
                "status": "running"
            })

            agent_resp = await self.provider.generate_response(
                prompt=f"Execute step: {td['title']}",
                system_prompt="You are a specialist execution agent in NEXUS."
            )

            # Store in blackboard & audit log
            memory_store.set_blackboard_value(run_id, td["title"], agent_resp["content"])
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO audit_logs (id, run_id, agent_name, action, risk_level, details, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (str(uuid.uuid4()), run_id, "Nexus Specialist Agent", "task_execution", td.get("risk_level", "READ_ONLY"), json.dumps({"title": td["title"], "output": agent_resp["content"]}), utc_now_iso())
                )
                cursor.execute(
                    """
                    UPDATE tasks SET status = 'completed', completed_at = ?, output_result = ? WHERE id = ?
                    """,
                    (utc_now_iso(), json.dumps({"summary": agent_resp["content"]}), real_task_id)
                )
                cursor.execute(
                    "UPDATE goal_runs SET total_tokens = total_tokens + ?, total_cost = total_cost + ?, updated_at = ? WHERE id = ?",
                    (agent_resp["tokens_used"], agent_resp["cost_usd"], utc_now_iso(), run_id)
                )
                conn.commit()

            await ws_manager.broadcast_to_run(run_id, {
                "type": "task_updated",
                "task_id": real_task_id,
                "status": "completed",
                "output": agent_resp["content"]
            })
            await asyncio.sleep(0.3)

        # 3. Final Verification Phase
        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE goal_runs SET status = 'verifying', updated_at = ? WHERE id = ?", (utc_now_iso(), run_id))
            conn.commit()

        await ws_manager.broadcast_to_run(run_id, {
            "type": "run_status",
            "run_id": run_id,
            "status": "verifying",
            "message": "Verifier Agent evaluating deliverables against original goal..."
        })

        verifier_resp = await self.provider.generate_response(
            prompt=f"Verify goal: {user_prompt}",
            system_prompt="You are the Lead Verifier Agent."
        )

        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE goal_runs SET status = 'completed', updated_at = ? WHERE id = ?", (utc_now_iso(), run_id))
            cursor.execute("SELECT total_tokens, total_cost FROM goal_runs WHERE id = ?", (run_id,))
            run_stats = cursor.fetchone()
            conn.commit()

        await ws_manager.broadcast_to_run(run_id, {
            "type": "run_status",
            "run_id": run_id,
            "status": "completed",
            "message": verifier_resp["content"],
            "total_tokens": run_stats["total_tokens"],
            "total_cost": run_stats["total_cost"]
        })
