from __future__ import annotations

import datetime
from typing import Any, Dict, List, Optional, Set
from pydantic import BaseModel, Field

from backend.app.domain.enums import CircuitBreakerState, ToolStatus
from backend.app.domain.models import Tool, ToolVersion
from backend.app.registry.health import HealthMonitorService
from backend.app.registry.manifest import SemVer


class ScoringWeights(BaseModel):
    capability_match: float = Field(default=0.25, ge=0.0)
    schema_compatibility: float = Field(default=0.15, ge=0.0)
    reliability: float = Field(default=0.20, ge=0.0)
    latency: float = Field(default=0.15, ge=0.0)
    cost: float = Field(default=0.10, ge=0.0)
    permission_fit: float = Field(default=0.08, ge=0.0)
    data_locality: float = Field(default=0.04, ge=0.0)
    freshness: float = Field(default=0.03, ge=0.0)

    def normalized(self) -> "ScoringWeights":
        total = (
            self.capability_match
            + self.schema_compatibility
            + self.reliability
            + self.latency
            + self.cost
            + self.permission_fit
            + self.data_locality
            + self.freshness
        )
        if total <= 0:
            return ScoringWeights()
        return ScoringWeights(
            capability_match=self.capability_match / total,
            schema_compatibility=self.schema_compatibility / total,
            reliability=self.reliability / total,
            latency=self.latency / total,
            cost=self.cost / total,
            permission_fit=self.permission_fit / total,
            data_locality=self.data_locality / total,
            freshness=self.freshness / total,
        )


class CandidateScore(BaseModel):
    tool_id: str
    version: str
    tool_version_id: str
    total_score: float
    score_breakdown: Dict[str, float]
    cost_estimate: float
    latency_p95: float
    reliability: float
    eligible: bool = True
    disqualification_reason: Optional[str] = None


class CapabilityScorer:
    """Multi-objective scoring engine for capability-to-tool resolution."""

    def __init__(
        self,
        health_monitor: HealthMonitorService,
        max_latency_ms: float = 5000.0,
        max_cost_usd: float = 1.0,
    ) -> None:
        self.health_monitor = health_monitor
        self.max_latency_ms = max_latency_ms
        self.max_cost_usd = max_cost_usd

    def score_candidate(
        self,
        tool: Tool,
        tool_version: ToolVersion,
        requested_capability: str,
        inputs: Dict[str, Any],
        available_scopes: Optional[Set[str]] = None,
        preferred_locality: str = "global",
        weights: Optional[ScoringWeights] = None,
    ) -> CandidateScore:
        w = (weights or ScoringWeights()).normalized()
        disqualification: Optional[str] = None
        eligible = True

        # 0. Status & Circuit Breaker check
        if tool.status == ToolStatus.REMOVED.value or not tool_version.is_active:
            eligible = False
            disqualification = "Tool or version is inactive/removed"
        elif not self.health_monitor.is_available(tool.id, tool_version.version):
            eligible = False
            disqualification = "Circuit breaker is OPEN"

        # 1. Capability match
        cap_names = [c.name for c in tool_version.capabilities]
        if requested_capability in cap_names:
            s_cap = 1.0
        elif any(c.split(".")[0] == requested_capability.split(".")[0] for c in cap_names):
            s_cap = 0.5
        else:
            s_cap = 0.0
            eligible = False
            disqualification = disqualification or f"Missing capability '{requested_capability}'"

        # 2. Schema compatibility
        s_schema = self._score_schema_compatibility(tool_version.input_schema, inputs)
        if s_schema == 0.0 and eligible:
            eligible = False
            disqualification = "Input keys do not satisfy required schema fields"

        # 3. Permission fit
        req_scopes = set(tool_version.required_scopes or [])
        if available_scopes is not None and req_scopes:
            # Wildcard or exact match
            has_all = all(
                (s in available_scopes or "*" in available_scopes or "admin:all" in available_scopes)
                for s in req_scopes
            )
            if has_all:
                s_perm = 1.0
            else:
                s_perm = 0.0
                eligible = False
                disqualification = f"Missing required scopes: {sorted(req_scopes - available_scopes)}"
        else:
            s_perm = 1.0

        # 4. Reliability (EMA from health monitor with cold-start prior from tool.success_rate)
        tracker = self.health_monitor.get_or_create_tracker(tool.id, tool_version.version)
        if tracker.total_calls == 0:
            # Cold-start Bayesian prior
            s_rel = max(0.0, min(1.0, tool.success_rate))
            lat_p95 = tool.latency_p95
        else:
            s_rel = max(0.0, min(1.0, tracker.success_rate_ema))
            lat_p95 = tracker.latency_p95_ema

        # 5. Latency (lower is better)
        s_lat = max(0.0, 1.0 - min(1.0, lat_p95 / self.max_latency_ms))

        # 6. Cost (lower is better)
        s_cost = max(0.0, 1.0 - min(1.0, tool.cost_estimate / self.max_cost_usd))

        # 7. Data locality
        manifest_locality = (tool_version.manifest or {}).get("data_locality", "global")
        if manifest_locality == preferred_locality or manifest_locality == "global":
            s_loc = 1.0
        else:
            s_loc = 0.5

        # 8. Freshness (newer version / recently updated)
        try:
            sv = SemVer.parse(tool_version.version)
            # Small bonus for higher major/minor version
            s_fresh = min(1.0, 0.7 + (sv.major * 0.1) + (sv.minor * 0.02))
        except Exception:
            s_fresh = 0.7

        breakdown = {
            "capability_match": round(s_cap, 4),
            "schema_compatibility": round(s_schema, 4),
            "reliability": round(s_rel, 4),
            "latency": round(s_lat, 4),
            "cost": round(s_cost, 4),
            "permission_fit": round(s_perm, 4),
            "data_locality": round(s_loc, 4),
            "freshness": round(s_fresh, 4),
        }

        total = (
            w.capability_match * s_cap
            + w.schema_compatibility * s_schema
            + w.reliability * s_rel
            + w.latency * s_lat
            + w.cost * s_cost
            + w.permission_fit * s_perm
            + w.data_locality * s_loc
            + w.freshness * s_fresh
        )

        # Deprecation penalty
        if tool.status == ToolStatus.DEPRECATED.value:
            total *= 0.6

        return CandidateScore(
            tool_id=tool.id,
            version=tool_version.version,
            tool_version_id=tool_version.id,
            total_score=round(total if eligible else 0.0, 4),
            score_breakdown=breakdown,
            cost_estimate=tool.cost_estimate,
            latency_p95=round(lat_p95, 2),
            reliability=round(s_rel, 4),
            eligible=eligible,
            disqualification_reason=disqualification,
        )

    @staticmethod
    def _score_schema_compatibility(input_schema: Dict[str, Any], inputs: Dict[str, Any]) -> float:
        if not input_schema:
            return 1.0
        required = input_schema.get("required", [])
        properties = input_schema.get("properties", {})

        if required:
            missing = [r for r in required if r not in inputs]
            if missing:
                return 0.0

        if not properties:
            return 1.0

        matched = sum(1 for k in inputs if k in properties)
        ratio = matched / max(1, len(inputs))
        return round(0.5 + 0.5 * ratio, 4)
