from __future__ import annotations

import random
import pytest

from backend.app.db.unit_of_work import UnitOfWork
from backend.app.domain.enums import RiskLevel, RoutingStrategyType
from backend.app.domain.models import Workflow, WorkflowRun
from backend.app.registry.manifest import ToolManifest
from backend.app.registry.service import ToolRegistryService
from backend.app.router.scoring import ScoringWeights
from backend.app.router.service import CapabilityRouterService


async def _register_sample_search_tools(registry: ToolRegistryService, uow: UnitOfWork) -> None:
    t1 = ToolManifest(
        id="fast_expensive_search",
        name="Fast Expensive Search",
        version="1.0.0",
        description="Ultra low latency enterprise search",
        capabilities=["web.search"],
        risk_level=RiskLevel.LOW,
        cost_estimate=0.50,
        latency_p50=30.0,
        latency_p95=60.0,
        input_schema={"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    )
    t2 = ToolManifest(
        id="cheap_slow_search",
        name="Cheap Slow Search",
        version="1.0.0",
        description="Low cost community web search",
        capabilities=["web.search"],
        risk_level=RiskLevel.LOW,
        cost_estimate=0.001,
        latency_p50=800.0,
        latency_p95=1500.0,
        input_schema={"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    )
    t3 = ToolManifest(
        id="canary_search",
        name="Fast Expensive Search",
        version="2.0.0",
        description="Next-gen search v2",
        capabilities=["web.search"],
        risk_level=RiskLevel.LOW,
        cost_estimate=0.10,
        latency_p50=50.0,
        latency_p95=100.0,
        required_scopes=["search:premium"],
        input_schema={"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    )
    await registry.register_tool(uow, t1)
    await registry.register_tool(uow, t2)
    await registry.register_tool(uow, t3)
    await uow.commit()


@pytest.mark.asyncio
async def test_routing_strategies_best_cheapest_fastest(uow: UnitOfWork) -> None:
    registry = ToolRegistryService()
    await _register_sample_search_tools(registry, uow)
    router = CapabilityRouterService(registry)

    # 1. CHEAPEST -> cheap_slow_search
    res_cheap = await router.route(
        uow,
        requested_capability="web.search",
        inputs={"query": "nexus"},
        strategy=RoutingStrategyType.CHEAPEST,
        available_scopes={"search:premium"},
    )
    assert res_cheap.selected.tool_id == "cheap_slow_search"
    assert len(res_cheap.fallback_chain) == 2

    # 2. FASTEST -> fast_expensive_search (p95=60ms)
    res_fast = await router.route(
        uow,
        requested_capability="web.search",
        inputs={"query": "nexus"},
        strategy=RoutingStrategyType.FASTEST,
        available_scopes={"search:premium"},
    )
    assert res_fast.selected.tool_id == "fast_expensive_search"

    # 3. BEST_SCORE -> canary_search v2.0.0 (good latency, moderate cost, high freshness)
    res_best = await router.route(
        uow,
        requested_capability="web.search",
        inputs={"query": "nexus"},
        strategy=RoutingStrategyType.BEST_SCORE,
        available_scopes={"search:premium"},
    )
    assert res_best.selected.tool_id == "canary_search"
    assert res_best.selected.version == "2.0.0"


@pytest.mark.asyncio
async def test_permission_fit_disqualification(uow: UnitOfWork) -> None:
    registry = ToolRegistryService()
    await _register_sample_search_tools(registry, uow)
    router = CapabilityRouterService(registry)

    # Without 'search:premium', canary_search is disqualified
    res = await router.route(
        uow,
        requested_capability="web.search",
        inputs={"query": "nexus"},
        strategy=RoutingStrategyType.BEST_SCORE,
        available_scopes={"basic:read"},
    )
    assert res.selected.tool_id != "canary_search"
    disqualified = [c for c in res.all_candidates if not c.eligible]
    assert any(c.tool_id == "canary_search" and "Missing required scopes" in (c.disqualification_reason or "") for c in disqualified)


@pytest.mark.asyncio
async def test_redundancy_and_canary_strategies(uow: UnitOfWork) -> None:
    registry = ToolRegistryService()
    await _register_sample_search_tools(registry, uow)
    router = CapabilityRouterService(registry)

    # REDUNDANCY
    res_red = await router.route(
        uow,
        requested_capability="web.search",
        inputs={"query": "nexus"},
        strategy=RoutingStrategyType.REDUNDANCY,
        available_scopes={"search:premium"},
        redundancy_count=2,
    )
    assert len(res_red.redundancy_peers) == 1
    assert res_red.selected.tool_id != res_red.redundancy_peers[0].tool_id

    # CANARY deterministic RNG
    # Make canary_percentage=1.0 to guarantee canary selection
    res_canary = await router.route(
        uow,
        requested_capability="web.search",
        inputs={"query": "nexus"},
        strategy=RoutingStrategyType.CANARY,
        available_scopes={"search:premium"},
        canary_percentage=1.0,
        rng=random.Random(42),
    )
    assert res_canary.selected.version == "2.0.0"


@pytest.mark.asyncio
async def test_routing_decision_persistence_and_ema_learning(uow: UnitOfWork) -> None:
    registry = ToolRegistryService()
    await _register_sample_search_tools(registry, uow)
    router = CapabilityRouterService(registry)

    wf = Workflow(id="wf-route-1", name="Route WF", definition={"nodes": [], "edges": []})
    await uow.workflows.create(wf)
    run = WorkflowRun(id="run-route-1", workflow_id="wf-route-1", status="running")
    await uow.workflow_runs.create(run)
    await uow.commit()

    # Initial route persisted
    res1 = await router.route(
        uow,
        requested_capability="web.search",
        inputs={"query": "nexus"},
        strategy=RoutingStrategyType.BEST_SCORE,
        available_scopes={"search:premium"},
        run_id="run-route-1",
        task_node_id="node-1",
    )
    await uow.commit()
    assert res1.decision_id is not None

    decisions = await uow.routing_decisions.list_for_run("run-route-1")
    assert len(decisions) == 1
    assert decisions[0].selected_tool_id == res1.selected.tool_id
    assert "score=" in decisions[0].explanation

    # Learning loop: record 5 failures for the winning tool -> trips circuit breaker & drops EMA
    winner_id = res1.selected.tool_id
    winner_ver = res1.selected.version
    for _ in range(5):
        await router.record_outcome(uow, winner_id, winner_ver, success=False, latency_ms=4000.0)
    await uow.commit()

    # Subsequent route automatically avoids the failed tool
    res2 = await router.route(
        uow,
        requested_capability="web.search",
        inputs={"query": "nexus"},
        strategy=RoutingStrategyType.BEST_SCORE,
        available_scopes={"search:premium"},
    )
    assert res2.selected.tool_id != winner_id
