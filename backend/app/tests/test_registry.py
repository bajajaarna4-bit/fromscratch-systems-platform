from __future__ import annotations

import asyncio
import time
import pytest

from backend.app.adapters.base import (
    ToolExecutionError,
    ToolTimeoutError,
    ToolValidationError,
)
from backend.app.adapters.http_adapter import (
    HttpRestAdapter,
    SSRFSecurityError,
    validate_url_against_ssrf,
)
from backend.app.adapters.mcp_adapter import McpServerAdapter
from backend.app.adapters.python_adapter import PythonFunctionAdapter
from backend.app.adapters.sandbox_adapter import SubprocessSandboxAdapter
from backend.app.db.unit_of_work import UnitOfWork
from backend.app.domain.enums import AdapterType, CircuitBreakerState, RiskLevel
from backend.app.registry.health import CircuitBreaker, HealthMonitorService
from backend.app.registry.manifest import SemVer, ToolManifest
from backend.app.registry.semantic import SemanticCapabilityIndex
from backend.app.registry.service import ToolRegistryService


def test_semver_parsing_and_ordering() -> None:
    v1 = SemVer.parse("1.0.0")
    v2 = SemVer.parse("1.2.0")
    v3 = SemVer.parse("2.0.0-alpha.1")

    assert v1 < v2
    assert v2 < v3
    assert str(v1) == "1.0.0"
    assert str(v3) == "2.0.0-alpha.1"

    with pytest.raises(ValueError):
        SemVer.parse("invalid_version")


def test_manifest_validation_rules() -> None:
    # Valid manifest
    manifest = ToolManifest(
        id="web_search",
        name="Web Search",
        version="1.0.0",
        description="Search public web sources",
        capabilities=["web.search", "intel.query"],
        risk_level=RiskLevel.LOW,
        latency_p50=100.0,
        latency_p95=250.0,
    )
    assert manifest.id == "web_search"
    assert manifest.checksum != ""

    # Invalid capability naming (not dot-notation)
    with pytest.raises(ValueError):
        ToolManifest(
            id="bad_cap",
            name="Bad Cap",
            version="1.0.0",
            description="Bad cap",
            capabilities=["invalid_no_dots"],
        )

    # Prohibited dangerous scope
    with pytest.raises(ValueError):
        ToolManifest(
            id="bad_scope",
            name="Bad Scope",
            version="1.0.0",
            description="Tries to get admin:all",
            capabilities=["admin.op"],
            required_scopes=["admin:all"],
        )

    # Inverted latency p50 > p95
    with pytest.raises(ValueError):
        ToolManifest(
            id="bad_latency",
            name="Bad Latency",
            version="1.0.0",
            description="Latency inverted",
            capabilities=["data.op"],
            latency_p50=500.0,
            latency_p95=200.0,
        )


@pytest.mark.asyncio
async def test_python_adapter_execution() -> None:
    adapter = PythonFunctionAdapter()
    manifest = ToolManifest(
        id="calculator",
        name="Calculator",
        version="1.0.0",
        description="Math calculator",
        capabilities=["data.calc"],
        input_schema={"type": "object", "properties": {"expression": {"type": "string"}}, "required": ["expression"]},
        output_schema={"type": "object", "properties": {"result": {"type": "number"}}, "required": ["result"]},
    )

    # Valid execution
    res = await adapter.execute(manifest, {"expression": "(10 + 5) * 2"})
    assert res["result"] == 30.0

    # Schema validation failure
    with pytest.raises(ToolValidationError):
        await adapter.execute(manifest, {"wrong_key": 123})


@pytest.mark.asyncio
async def test_subprocess_sandbox_adapter() -> None:
    adapter = SubprocessSandboxAdapter()
    manifest = ToolManifest(
        id="script_runner",
        name="Python Sandbox Runner",
        version="1.0.0",
        description="Runs python script safely",
        capabilities=["code.sandbox"],
        adapter_type=AdapterType.SUBPROCESS,
        timeout=5.0,
    )

    script = """
x = inputs.get("a", 0)
y = inputs.get("b", 0)
return {"sum": x + y, "product": x * y}
"""
    res = await adapter.execute(manifest, {"code": script, "a": 7, "b": 6})
    assert res["sum"] == 13
    assert res["product"] == 42


def test_ssrf_protection() -> None:
    # Disallow localhost / 127.0.0.1
    with pytest.raises(SSRFSecurityError):
        validate_url_against_ssrf("http://127.0.0.1:8000/internal")

    with pytest.raises(SSRFSecurityError):
        validate_url_against_ssrf("http://localhost:8080/admin")

    # Disallow cloud metadata endpoint
    with pytest.raises(SSRFSecurityError):
        validate_url_against_ssrf("http://169.254.169.254/latest/meta-data/")


def test_openapi_manifest_import() -> None:
    spec = {
        "openapi": "3.0.0",
        "servers": [{"url": "https://api.example.com"}],
        "paths": {
            "/users/{id}": {
                "get": {
                    "operationId": "getUserById",
                    "summary": "Fetch user by identifier",
                    "tags": ["users"],
                }
            }
        },
    }
    manifests = HttpRestAdapter.import_from_openapi(spec)
    assert len(manifests) == 1
    assert manifests[0].id == "api_getuserbyid"
    assert manifests[0].capabilities == ["users.getuserbyid"]


@pytest.mark.asyncio
async def test_circuit_breaker_lifecycle() -> None:
    cb = CircuitBreaker(failure_threshold=3, reset_timeout_seconds=0.1, half_open_success_threshold=2)
    assert cb.state == CircuitBreakerState.CLOSED
    assert cb.can_execute() is True

    # Record 3 failures -> Trips to OPEN
    cb.record_failure()
    cb.record_failure()
    assert cb.state == CircuitBreakerState.CLOSED
    cb.record_failure()
    assert cb.state == CircuitBreakerState.OPEN
    assert cb.can_execute() is False

    # Wait for reset timeout
    await asyncio.sleep(0.15)
    # Transition to HALF_OPEN on next can_execute check
    assert cb.can_execute() is True
    assert cb.state == CircuitBreakerState.HALF_OPEN

    # In HALF_OPEN, 2 consecutive successes reset to CLOSED
    cb.record_success()
    assert cb.state == CircuitBreakerState.HALF_OPEN
    cb.record_success()
    assert cb.state == CircuitBreakerState.CLOSED


def test_semantic_capability_index() -> None:
    idx = SemanticCapabilityIndex()
    idx.index_tool("ddg_search", "DuckDuckGo", "Searches the public web for articles and facts", ["web.search"])
    idx.index_tool("db_query", "SQL Query Engine", "Queries relational and warehouse database tables", ["db.query"])
    idx.index_tool("calc", "Calculator", "Evaluates mathematical formulas and expressions", ["data.calc"])

    results = idx.search("search online articles and news", top_k=2)
    assert len(results) >= 1
    assert results[0][0] == "ddg_search"

    math_results = idx.search("evaluate math formula", top_k=2)
    assert len(math_results) >= 1
    assert math_results[0][0] == "calc"


@pytest.mark.asyncio
async def test_tool_registry_service_runtime_lifecycle(uow: UnitOfWork) -> None:
    service = ToolRegistryService(allow_private_http_for_test=True)

    manifest_v1 = ToolManifest(
        id="dynamic_math",
        name="Dynamic Math Engine",
        version="1.0.0",
        description="Math engine v1",
        capabilities=["data.calc"],
    )

    v1_record = await service.register_tool(uow, manifest_v1, actor_id="admin")
    assert v1_record.version == "1.0.0"

    manifest_v2 = ToolManifest(
        id="dynamic_math",
        name="Dynamic Math Engine",
        version="2.0.0",
        description="Math engine v2",
        capabilities=["data.calc"],
    )
    v2_record = await service.register_tool(uow, manifest_v2, actor_id="admin")
    assert v2_record.version == "2.0.0"

    # Rollback to v1.0.0
    rolled_back = await service.rollback_version(uow, "dynamic_math", "1.0.0", actor_id="admin")
    assert rolled_back.version == "1.0.0"
    assert rolled_back.is_active is True

    # Deprecate tool
    deprecated = await service.deprecate_tool(uow, "dynamic_math", actor_id="admin")
    assert deprecated.status == "deprecated"
