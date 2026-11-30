import asyncio
import json
import uuid
from typing import List, Dict, Any
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from app.core.database import db, utc_now_iso
from app.schemas.nexus import (
    GoalRunCreate, GoalRunResponse, AgentCreate, AgentResponse,
    ApprovalDecision, ApprovalResponse, AuditLogResponse
)
from app.services.orchestrator import OrchestratorService
from app.websockets.hub import ws_manager

router = APIRouter()
orchestrator = OrchestratorService()

@router.post("/runs", response_model=GoalRunResponse)
async def create_goal_run(payload: GoalRunCreate):
    orchestrator.initialize_default_agents()
    run_id = str(uuid.uuid4())
    now = utc_now_iso()

    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO goal_runs (id, user_prompt, status, total_tokens, total_cost, created_at, updated_at)
            VALUES (?, ?, 'pending', 0, 0.0, ?, ?)
            """,
            (run_id, payload.prompt, now, now)
        )
        conn.commit()

    asyncio.create_task(orchestrator.plan_and_execute_run(run_id))

    return {
        "id": run_id,
        "user_prompt": payload.prompt,
        "status": "pending",
        "total_tokens": 0,
        "total_cost": 0.0,
        "created_at": now,
        "tasks": []
    }

@router.get("/runs", response_model=List[GoalRunResponse])
async def list_goal_runs():
    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM goal_runs ORDER BY created_at DESC")
        runs = cursor.fetchall()
        result = []
        for r in runs:
            cursor.execute("SELECT * FROM tasks WHERE run_id = ?", (r["id"],))
            tasks_rows = cursor.fetchall()
            tasks = [
                {
                    "id": t["id"],
                    "run_id": t["run_id"],
                    "title": t["title"],
                    "description": t["description"],
                    "status": t["status"],
                    "dependencies": json.loads(t["dependencies"]) if t["dependencies"] else [],
                    "risk_level": t["risk_level"],
                    "output_result": json.loads(t["output_result"]) if t["output_result"] else None,
                    "created_at": t["created_at"]
                }
                for t in tasks_rows
            ]
            result.append({
                "id": r["id"],
                "user_prompt": r["user_prompt"],
                "status": r["status"],
                "total_tokens": r["total_tokens"],
                "total_cost": r["total_cost"],
                "created_at": r["created_at"],
                "tasks": tasks
            })
        return result

@router.get("/runs/{run_id}", response_model=GoalRunResponse)
async def get_goal_run(run_id: str):
    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM goal_runs WHERE id = ?", (run_id,))
        r = cursor.fetchone()
        if not r:
            raise HTTPException(status_code=404, detail="Run not found")
        cursor.execute("SELECT * FROM tasks WHERE run_id = ?", (run_id,))
        tasks_rows = cursor.fetchall()
        tasks = [
            {
                "id": t["id"],
                "run_id": t["run_id"],
                "title": t["title"],
                "description": t["description"],
                "status": t["status"],
                "dependencies": json.loads(t["dependencies"]) if t["dependencies"] else [],
                "risk_level": t["risk_level"],
                "output_result": json.loads(t["output_result"]) if t["output_result"] else None,
                "created_at": t["created_at"]
            }
            for t in tasks_rows
        ]
        return {
            "id": r["id"],
            "user_prompt": r["user_prompt"],
            "status": r["status"],
            "total_tokens": r["total_tokens"],
            "total_cost": r["total_cost"],
            "created_at": r["created_at"],
            "tasks": tasks
        }

@router.get("/agents", response_model=List[AgentResponse])
async def list_agents():
    orchestrator.initialize_default_agents()
    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM agents")
        rows = cursor.fetchall()
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "role": r["role"],
                "system_prompt": r["system_prompt"],
                "model": r["model"],
                "permissions": json.loads(r["permissions"]) if r["permissions"] else [],
                "created_at": r["created_at"]
            }
            for r in rows
        ]

@router.post("/agents", response_model=AgentResponse)
async def create_agent(payload: AgentCreate):
    agent_id = str(uuid.uuid4())
    now = utc_now_iso()
    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO agents (id, name, role, system_prompt, model, permissions, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (agent_id, payload.name, payload.role, payload.system_prompt, payload.model, json.dumps(payload.permissions), now)
        )
        conn.commit()
    return {
        "id": agent_id,
        "name": payload.name,
        "role": payload.role,
        "system_prompt": payload.system_prompt,
        "model": payload.model,
        "permissions": payload.permissions,
        "created_at": now
    }

@router.get("/approvals", response_model=List[ApprovalResponse])
async def list_pending_approvals():
    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM pending_approvals WHERE status = 'pending'")
        rows = cursor.fetchall()
        return [
            {
                "id": r["id"],
                "run_id": r["run_id"],
                "task_id": r["task_id"],
                "action_type": r["action_type"],
                "command": r["command"],
                "risk_level": r["risk_level"],
                "reason": r["reason"],
                "status": r["status"],
                "created_at": r["created_at"]
            }
            for r in rows
        ]

@router.post("/approvals/decision")
async def decide_approval(payload: ApprovalDecision):
    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM pending_approvals WHERE id = ?", (payload.approval_id,))
        approval = cursor.fetchone()
        if not approval:
            raise HTTPException(status_code=404, detail="Approval request not found")

        status = "approved" if payload.approved else "rejected"
        cursor.execute("UPDATE pending_approvals SET status = ? WHERE id = ?", (status, payload.approval_id))
        conn.commit()

    await ws_manager.broadcast_to_run(approval["run_id"], {
        "type": "approval_resolved",
        "approval_id": payload.approval_id,
        "status": status,
        "notes": payload.reviewer_notes
    })
    return {"status": "success", "decision": status}

@router.get("/audit", response_model=List[AuditLogResponse])
async def get_audit_trail():
    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT 100")
        rows = cursor.fetchall()
        return [
            {
                "id": r["id"],
                "run_id": r["run_id"],
                "agent_name": r["agent_name"],
                "action": r["action"],
                "risk_level": r["risk_level"],
                "details": json.loads(r["details"]) if r["details"] else {},
                "timestamp": r["timestamp"]
            }
            for r in rows
        ]

@router.websocket("/ws/{run_id}")
async def websocket_telemetry(websocket: WebSocket, run_id: str):
    await ws_manager.connect(websocket, run_id)
    try:
        while True:
            data = await websocket.receive_text()
            await websocket.send_text(f'{{"type": "pong", "payload": {data}}}')
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, run_id)
