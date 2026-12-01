from __future__ import annotations

import datetime
from typing import Any, Dict, List, Optional, Tuple

from backend.app.adapters.agent_adapter import SubAgentAdapter
from backend.app.adapters.base import ToolAdapter, ToolExecutionError
from backend.app.adapters.http_adapter import HttpRestAdapter
from backend.app.adapters.mcp_adapter import McpServerAdapter
from backend.app.adapters.python_adapter import PythonFunctionAdapter
from backend.app.adapters.sandbox_adapter import SubprocessSandboxAdapter
from backend.app.db.unit_of_work import UnitOfWork
from backend.app.domain.enums import AdapterType, ToolStatus
from backend.app.domain.models import Capability, Tool, ToolVersion
from backend.app.registry.health import HealthMonitorService
from backend.app.registry.manifest import SemVer, ToolManifest
from backend.app.registry.semantic import SemanticCapabilityIndex


class ToolRegistryService:
    """Enterprise Tool Registry managing runtime registration, versioning, health, and adapter dispatch."""

    def __init__(self, allow_private_http_for_test: bool = False) -> None:
        self.health_monitor = HealthMonitorService()
        self.semantic_index = SemanticCapabilityIndex()

        # Initialize concrete adapters
        self.python_adapter = PythonFunctionAdapter()
        self.http_adapter = HttpRestAdapter(allow_private_for_test=allow_private_http_for_test)
        self.mcp_adapter = McpServerAdapter()
        self.sandbox_adapter = SubprocessSandboxAdapter()
        self.agent_adapter = SubAgentAdapter()

    def get_adapter(self, adapter_type: str) -> ToolAdapter:
        atype = adapter_type.lower()
        if atype == AdapterType.PYTHON.value:
            return self.python_adapter
        elif atype == AdapterType.HTTP.value:
            return self.http_adapter
        elif atype == AdapterType.MCP.value:
            return self.mcp_adapter
        elif atype == AdapterType.SUBPROCESS.value:
            return self.sandbox_adapter
        elif atype == AdapterType.AGENT.value:
            return self.agent_adapter
        raise ValueError(f"Unknown tool adapter type: {adapter_type}")

    async def register_tool(
        self,
        uow: UnitOfWork,
        manifest: ToolManifest,
        actor_id: str = "system",
    ) -> ToolVersion:
        """Registers a new tool or creates a new version of an existing tool at runtime with no restart."""
        # 1. Fetch or create base Tool
        tool = await uow.tools.get_by_id_with_versions(manifest.id)
        if not tool:
            tool = Tool(
                id=manifest.id,
                name=manifest.name,
                description=manifest.description,
                owner=manifest.owner,
                status=manifest.status.value,
                risk_level=manifest.risk_level.value,
                cost_estimate=manifest.cost_estimate,
                latency_p50=manifest.latency_p50,
                latency_p95=manifest.latency_p95,
                rate_limit=manifest.rate_limit,
                timeout=manifest.timeout,
                idempotent=manifest.idempotent,
                side_effects=manifest.side_effects,
            )
            await uow.tools.create(tool)
        else:
            # Update metadata
            tool.name = manifest.name
            tool.description = manifest.description
            tool.cost_estimate = manifest.cost_estimate
            tool.latency_p50 = manifest.latency_p50
            tool.latency_p95 = manifest.latency_p95
            tool.status = manifest.status.value
            tool.updated_at = datetime.datetime.now(datetime.timezone.utc)
            await uow.tools.update(tool)

        # 2. Resolve capabilities
        resolved_caps: List[Capability] = []
        for cap_name in manifest.capabilities:
            cap = await uow.capabilities.get_by_name(cap_name)
            if not cap:
                cap = Capability(name=cap_name, description=f"Capability {cap_name}")
                await uow.capabilities.create(cap)
            resolved_caps.append(cap)

        # 3. Create or update ToolVersion
        existing_version = await uow.tool_versions.get_by_tool_and_version(manifest.id, manifest.version)
        if existing_version:
            existing_version.manifest = manifest.model_dump()
            existing_version.input_schema = manifest.input_schema
            existing_version.output_schema = manifest.output_schema
            existing_version.required_scopes = manifest.required_scopes
            existing_version.checksum = manifest.checksum
            existing_version.is_active = True
            existing_version.capabilities = resolved_caps
            version_record = await uow.tool_versions.update(existing_version)
        else:
            version_record = ToolVersion(
                tool_id=manifest.id,
                version=manifest.version,
                adapter_type=manifest.adapter_type.value,
                manifest=manifest.model_dump(),
                input_schema=manifest.input_schema,
                output_schema=manifest.output_schema,
                required_scopes=manifest.required_scopes,
                checksum=manifest.checksum,
                is_active=True,
                capabilities=resolved_caps,
            )
            await uow.tool_versions.create(version_record)

        # 4. Update semantic index
        self.semantic_index.index_tool(
            tool_id=manifest.id,
            name=manifest.name,
            description=manifest.description,
            capabilities=manifest.capabilities,
        )

        # 5. Audit log
        await uow.audit.record_event(
            actor_id=actor_id,
            actor_type="user",
            action="tool:register",
            resource_type="tool",
            resource_id=f"{manifest.id}:{manifest.version}",
            payload=manifest.model_dump(),
        )

        return version_record

    async def deprecate_tool(
        self,
        uow: UnitOfWork,
        tool_id: str,
        actor_id: str = "system",
    ) -> Tool:
        tool = await uow.tools.get_by_id_with_versions(tool_id)
        if not tool:
            raise ValueError(f"Tool '{tool_id}' not found")
        tool.status = ToolStatus.DEPRECATED.value
        await uow.tools.update(tool)
        await uow.audit.record_event(
            actor_id=actor_id,
            actor_type="user",
            action="tool:deprecate",
            resource_type="tool",
            resource_id=tool_id,
            payload={"status": ToolStatus.DEPRECATED.value},
        )
        return tool

    async def rollback_version(
        self,
        uow: UnitOfWork,
        tool_id: str,
        target_version: str,
        actor_id: str = "system",
    ) -> ToolVersion:
        """Rollback: activates target version and deactivates any newer versions."""
        target = await uow.tool_versions.get_by_tool_and_version(tool_id, target_version)
        if not target:
            raise ValueError(f"Target version '{target_version}' for tool '{tool_id}' does not exist")

        tool = await uow.tools.get_by_id_with_versions(tool_id)
        if not tool:
            raise ValueError(f"Tool '{tool_id}' not found")

        target_semver = SemVer.parse(target_version)
        for v in tool.versions:
            v_semver = SemVer.parse(v.version)
            if v_semver > target_semver:
                v.is_active = False
                await uow.tool_versions.update(v)

        target.is_active = True
        await uow.tool_versions.update(target)

        await uow.audit.record_event(
            actor_id=actor_id,
            actor_type="user",
            action="tool:rollback_version",
            resource_type="tool_version",
            resource_id=f"{tool_id}:{target_version}",
            payload={"target_version": target_version},
        )
        return target

    def resolve_version(self, versions: List[ToolVersion], version_pin: Optional[str] = None) -> ToolVersion:
        """Resolves the best active tool version matching an optional SemVer pin (e.g. '^1.0.0' or exact)."""
        active_versions = [v for v in versions if v.is_active]
        if not active_versions:
            raise ToolExecutionError("No active versions available for tool")

        if version_pin:
            clean_pin = version_pin.strip()
            # Exact match
            for v in active_versions:
                if v.version == clean_pin:
                    return v
            # Caret match: ^1.2.0 (same major)
            if clean_pin.startswith("^"):
                req = SemVer.parse(clean_pin[1:])
                compat = [
                    v for v in active_versions
                    if SemVer.parse(v.version).major == req.major and SemVer.parse(v.version) >= req
                ]
                if compat:
                    compat.sort(key=lambda x: SemVer.parse(x.version), reverse=True)
                    return compat[0]

        # Default to highest semver
        active_versions.sort(key=lambda x: SemVer.parse(x.version), reverse=True)
        return active_versions[0]

    async def execute_tool(
        self,
        manifest: ToolManifest,
        inputs: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Executes a tool version via its adapter, tracking health outcomes and updating metrics."""
        tool_id = manifest.id
        version = manifest.version

        if not self.health_monitor.is_available(tool_id, version):
            raise ToolExecutionError(
                f"Circuit breaker is OPEN for tool '{tool_id}' v{version}. Calls are temporarily rejected."
            )

        adapter = self.get_adapter(manifest.adapter_type.value)
        import time
        start = time.perf_counter()

        try:
            result = await adapter.execute(manifest, inputs, context)
            latency_ms = (time.perf_counter() - start) * 1000.0
            self.health_monitor.record_call(tool_id, version, success=True, latency_ms=latency_ms)
            return result
        except Exception as exc:
            latency_ms = (time.perf_counter() - start) * 1000.0
            self.health_monitor.record_call(tool_id, version, success=False, latency_ms=latency_ms)
            raise
