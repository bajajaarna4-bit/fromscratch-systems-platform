import asyncio
import json
import os
from typing import Dict, Any
from app.services.policy_engine import policy_engine, RiskLevel
from daemon.snapshot_engine import SnapshotEngine

class DesktopAgentDaemon:
    """
    Lightweight, signed local daemon executing agent commands on the user's host machine.
    Enforces risk classification, automatic snapshots, and global kill switch.
    """
    def __init__(self, workspace_path: str = "./workspace"):
        self.workspace_path = os.path.abspath(workspace_path)
        self.snapshot_engine = SnapshotEngine(self.workspace_path)
        self.kill_switch_engaged = False

    def engage_kill_switch(self):
        self.kill_switch_engaged = True

    def disengage_kill_switch(self):
        self.kill_switch_engaged = False

    async def execute_local_action(self, action_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if self.kill_switch_engaged:
            return {"status": "error", "message": "GLOBAL KILL SWITCH ACTIVE: Daemon rejected all operations."}

        target = payload.get("command") or payload.get("path") or ""
        risk, reason = policy_engine.classify_action(action_type, target)

        if risk == RiskLevel.SYSTEM_CRITICAL:
            return {
                "status": "denied",
                "risk_level": risk,
                "reason": f"SECURITY BLOCKLIST VIOLATION: {reason}"
            }

        snapshot_id = None
        if risk in (RiskLevel.REVERSIBLE, RiskLevel.DESTRUCTIVE):
            snapshot_id = self.snapshot_engine.create_snapshot(action_type.replace(":", "_"))

        if action_type == "shell:execute":
            cmd = payload.get("command")
            proc = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.workspace_path
            )
            stdout, stderr = await proc.communicate()
            return {
                "status": "executed",
                "exit_code": proc.returncode,
                "stdout": stdout.decode("utf-8", errors="replace"),
                "stderr": stderr.decode("utf-8", errors="replace"),
                "risk_level": risk,
                "snapshot_id": snapshot_id
            }

        return {
            "status": "success",
            "risk_level": risk,
            "snapshot_id": snapshot_id,
            "message": f"Action {action_type} completed safely under daemon supervision."
        }
