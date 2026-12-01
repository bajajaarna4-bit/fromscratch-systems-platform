from __future__ import annotations

import random
from typing import Any, Dict, List, Optional, Set
from pydantic import BaseModel

from backend.app.db.unit_of_work import UnitOfWork
from backend.app.domain.enums import RoutingStrategyType
from backend.app.domain.models import RoutingDecision, ToolVersion
from backend.app.registry.service import ToolRegistryService
from backend.app.router.scoring import CandidateScore, CapabilityScorer, ScoringWeights
from backend.app.router.strategies import RoutingStrategyExecutor, StrategySelectionResult


class RouteResolution(BaseModel):
    decision_id: Optional[str] = None
    requested_capability: str
    strategy: RoutingStrategyType
    selected: CandidateScore
    redundancy_peers: List[CandidateScore] = []
    fallback_chain: List[CandidateScore] = []
    all_candidates: List[CandidateScore] = []
    explanation: str


class CapabilityRouterService:
    """Routes capability requests to optimal tool versions and learns from outcomes."""

    def __init__(self, registry: ToolRegistryService) -> None:
        self.registry = registry
        self.scorer = CapabilityScorer(health_monitor=registry.health_monitor)

    async def route(
        self,
        uow: UnitOfWork,
        requested_capability: str,
        inputs: Dict[str, Any],
        strategy: RoutingStrategyType = RoutingStrategyType.BEST_SCORE,
        available_scopes: Optional[Set[str]] = None,
        weights: Optional[ScoringWeights] = None,
        run_id: Optional[str] = None,
        task_node_id: Optional[str] = None,
        pinned_tool_id: Optional[str] = None,
        pinned_version: Optional[str] = None,
        canary_percentage: float = 0.1,
        redundancy_count: int = 2,
        rng: Optional[random.Random] = None,
    ) -> RouteResolution:
        """Resolves a capability to a ranked tool selection, persisting RoutingDecision if run_id is given."""
        versions: List[ToolVersion] = await uow.tool_versions.list_by_capability(requested_capability)

        # Fuzzy semantic fallback if no exact capability match
        if not versions:
            fuzzy_matches = self.registry.semantic_index.search(requested_capability, top_k=5)
            for tool_id, _ in fuzzy_matches:
                tool = await uow.tools.get_by_id_with_versions(tool_id)
                if tool:
                    versions.extend([v for v in tool.versions if v.is_active])

        if not versions:
            raise ValueError(f"No tools registered for capability '{requested_capability}'")

        # Optional pinning filter
        if pinned_tool_id:
            pinned = [
                v for v in versions
                if v.tool_id == pinned_tool_id and (pinned_version is None or v.version == pinned_version)
            ]
            if pinned:
                versions = pinned

        # Score all candidates
        evaluated: List[CandidateScore] = []
        for tv in versions:
            tool = tv.tool
            if not tool:
                tool = await uow.tools.get_by_id_with_versions(tv.tool_id)
            if not tool:
                continue
            score = self.scorer.score_candidate(
                tool=tool,
                tool_version=tv,
                requested_capability=requested_capability,
                inputs=inputs,
                available_scopes=available_scopes,
                weights=weights,
            )
            evaluated.append(score)

        selection: StrategySelectionResult = RoutingStrategyExecutor.select(
            candidates=evaluated,
            strategy=strategy,
            canary_percentage=canary_percentage,
            redundancy_count=redundancy_count,
            rng=rng,
        )

        decision_id: Optional[str] = None
        if run_id and task_node_id:
            decision = RoutingDecision(
                run_id=run_id,
                task_node_id=task_node_id,
                requested_capability=requested_capability,
                strategy=strategy.value,
                selected_tool_id=selection.selected.tool_id,
                selected_version=selection.selected.version,
                candidate_scores=[c.model_dump() for c in evaluated],
                fallback_chain=[f.model_dump() for f in selection.fallback_chain],
                explanation=selection.explanation,
            )
            await uow.routing_decisions.create(decision)
            decision_id = decision.id

        return RouteResolution(
            decision_id=decision_id,
            requested_capability=requested_capability,
            strategy=strategy,
            selected=selection.selected,
            redundancy_peers=selection.redundancy_peers,
            fallback_chain=selection.fallback_chain,
            all_candidates=evaluated,
            explanation=selection.explanation,
        )

    async def record_outcome(
        self,
        uow: UnitOfWork,
        tool_id: str,
        version: str,
        success: bool,
        latency_ms: float,
    ) -> None:
        """Learning loop: updates EMA reliability & latency and persists updated stats to Tool."""
        self.registry.health_monitor.record_call(
            tool_id=tool_id,
            version=version,
            success=success,
            latency_ms=latency_ms,
        )
        tracker = self.registry.health_monitor.get_or_create_tracker(tool_id, version)
        tool = await uow.tools.get_by_id_with_versions(tool_id)
        if tool:
            tool.success_rate = round(tracker.success_rate_ema, 4)
            tool.latency_p50 = round(tracker.latency_p50_ema, 2)
            tool.latency_p95 = round(tracker.latency_p95_ema, 2)
            await uow.tools.update(tool)
