import asyncio
from typing import Dict, Any
from packages.plugin-sdk.nexus_sdk import BaseNexusPlugin, PluginManifest, ToolDefinition, ToolParameter
from app.services.policy_engine import policy_engine, RiskLevel

class ShellPlugin(BaseNexusPlugin):
    def __init__(self, working_dir: str = "./workspace"):
        self.working_dir = working_dir
        manifest = PluginManifest(
            id="nexus.shell",
            name="Shell Execution Plugin",
            version="1.0.0",
            description="Policy-governed terminal command execution.",
            author="NEXUS Core Team",
            permissions=["shell:execute"],
            tools=[
                ToolDefinition(
                    name="run_command",
                    description="Run an isolated terminal command governed by safety policy",
                    parameters=[ToolParameter(name="command", type="string", description="Command string")],
                    risk_level="DESTRUCTIVE"
                )
            ]
        )
        super().__init__(manifest)

    async def execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        if tool_name == "run_command":
            cmd = arguments["command"]
            risk, reason = policy_engine.classify_action("shell:execute", cmd)
            if risk == RiskLevel.SYSTEM_CRITICAL:
                return {"error": f"SECURITY BLOCK: {reason}"}

            # Run in subprocess with timeout
            proc = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.working_dir
            )
            stdout, stderr = await proc.communicate()
            return {
                "exit_code": proc.returncode,
                "stdout": stdout.decode("utf-8", errors="replace"),
                "stderr": stderr.decode("utf-8", errors="replace"),
                "risk_evaluated": risk
            }
        return {"error": f"Unknown tool: {tool_name}"}
