import os
import shutil
from typing import Dict, Any
from packages.plugin-sdk.nexus_sdk import BaseNexusPlugin, PluginManifest, ToolDefinition, ToolParameter

class FilesystemPlugin(BaseNexusPlugin):
    def __init__(self, base_dir: str = "./workspace"):
        self.base_dir = os.path.abspath(base_dir)
        os.makedirs(self.base_dir, exist_ok=True)
        manifest = PluginManifest(
            id="nexus.filesystem",
            name="Filesystem Manager",
            version="1.0.0",
            description="Sandboxed filesystem reading, writing, and directory management.",
            author="NEXUS Core Team",
            permissions=["fs:read", "fs:write"],
            tools=[
                ToolDefinition(
                    name="read_file",
                    description="Read file contents within the sandboxed workspace",
                    parameters=[ToolParameter(name="path", type="string", description="Relative file path")],
                    risk_level="READ_ONLY"
                ),
                ToolDefinition(
                    name="write_file",
                    description="Write content to a file with automatic parent directories",
                    parameters=[
                        ToolParameter(name="path", type="string", description="Relative file path"),
                        ToolParameter(name="content", type="string", description="Text content to write")
                    ],
                    risk_level="REVERSIBLE"
                ),
                ToolDefinition(
                    name="list_dir",
                    description="List directory entries",
                    parameters=[ToolParameter(name="path", type="string", description="Relative path", required=False)],
                    risk_level="READ_ONLY"
                )
            ]
        )
        super().__init__(manifest)

    def _resolve_safe_path(self, rel_path: str) -> str:
        safe_path = os.path.abspath(os.path.join(self.base_dir, rel_path.lstrip("/\\")))
        if not safe_path.startswith(self.base_dir):
            raise PermissionError(f"Access denied: path escapes sandboxed workspace: {rel_path}")
        return safe_path

    async def execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        if tool_name == "read_file":
            full_path = self._resolve_safe_path(arguments["path"])
            if not os.path.exists(full_path):
                return {"error": f"File not found: {arguments['path']}"}
            with open(full_path, "r", encoding="utf-8") as f:
                return {"content": f.read()}

        elif tool_name == "write_file":
            full_path = self._resolve_safe_path(arguments["path"])
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            with open(full_path, "w", encoding="utf-8") as f:
                f.write(arguments["content"])
            return {"status": "success", "bytes_written": len(arguments["content"])}

        elif tool_name == "list_dir":
            rel_path = arguments.get("path", "")
            full_path = self._resolve_safe_path(rel_path)
            if not os.path.exists(full_path):
                return {"entries": []}
            return {"entries": os.listdir(full_path)}

        return {"error": f"Unknown tool: {tool_name}"}
