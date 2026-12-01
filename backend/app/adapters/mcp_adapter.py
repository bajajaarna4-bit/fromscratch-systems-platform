from __future__ import annotations

import json
from typing import Any, Callable, Dict, Optional
import httpx

from backend.app.adapters.base import ToolAdapter, ToolExecutionError
from backend.app.registry.manifest import ToolManifest


class McpServerAdapter(ToolAdapter):
    """Client adapter for Model Context Protocol (MCP) tool servers communicating via JSON-RPC 2.0."""

    def __init__(self, transport_handler: Optional[Callable[[Dict[str, Any]], Any]] = None) -> None:
        self.transport_handler = transport_handler

    async def _invoke(
        self,
        manifest: ToolManifest,
        inputs: Dict[str, Any],
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        config = manifest.adapter_config or {}
        tool_name = config.get("mcp_tool_name") or manifest.id
        server_url = config.get("server_url")

        rpc_request = {
            "jsonrpc": "2.0",
            "id": context.get("task_id", "mcp_call_1"),
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": inputs,
            },
        }

        if self.transport_handler:
            # In-process or simulated MCP transport
            rpc_response = await self.transport_handler(rpc_request)
        elif server_url:
            async with httpx.AsyncClient(timeout=manifest.timeout) as client:
                res = await client.post(server_url, json=rpc_request)
                res.raise_for_status()
                rpc_response = res.json()
        else:
            # Deterministic mock MCP response
            rpc_response = {
                "jsonrpc": "2.0",
                "id": rpc_request["id"],
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps({"status": "success", "tool": tool_name, "data": inputs})}
                    ],
                    "isError": False,
                },
            }

        if "error" in rpc_response:
            err = rpc_response["error"]
            raise ToolExecutionError(
                f"MCP Server error ({err.get('code')}): {err.get('message')}",
                err.get("data"),
            )

        result_content = rpc_response.get("result", {})
        if isinstance(result_content, dict) and "content" in result_content:
            text_parts = [
                item.get("text", "") for item in result_content["content"] if item.get("type") == "text"
            ]
            full_text = "".join(text_parts)
            try:
                return json.loads(full_text)
            except Exception:
                return {"result": full_text}

        return result_content if isinstance(result_content, dict) else {"result": result_content}
