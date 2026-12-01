from __future__ import annotations

import random
from typing import List, Tuple
from pydantic import BaseModel

from backend.app.domain.enums import RoutingStrategyType
from backend.app.registry.manifest import SemVer
from backend.app.router.scoring import CandidateScore


class StrategySelectionResult(BaseModel):
    selected: CandidateScore
    redundancy_peers: List[CandidateScore] = []
    fallback_chain: List[CandidateScore] = []
    explanation: str


class RoutingStrategyExecutor:
    """Applies a routing strategy to a list of evaluated candidates."""

    @staticmethod
    def select(
        candidates: List[CandidateScore],
        strategy: RoutingStrategyType,
        canary_percentage: float = 0.1,
        redundancy_count: int = 2,
        rng: random.Random | None = None,
    ) -> StrategySelectionResult:
        eligible = [c for c in candidates if c.eligible]
        if not eligible:
            reasons = "; ".join(
                f"{c.tool_id}@{c.version}: {c.disqualification_reason}" for c in candidates
            )
            raise ValueError(f"No eligible tools available. Disqualifications: {reasons or 'none found'}")

        if strategy == RoutingStrategyType.BEST_SCORE:
            # Deterministic tie-breaker: total_score desc, reliability desc, latency asc, tool_id asc
            ranked = sorted(
                eligible,
                key=lambda c: (-c.total_score, -c.reliability, c.latency_p95, c.tool_id, c.version),
            )
            winner = ranked[0]
            return StrategySelectionResult(
                selected=winner,
                fallback_chain=ranked[1:],
                explanation=(
                    f"Selected '{winner.tool_id}' v{winner.version} via BEST_SCORE "
                    f"(score={winner.total_score:.3f}, reliability={winner.reliability:.2f}, "
                    f"p95={winner.latency_p95:.1f}ms)."
                ),
            )

        elif strategy == RoutingStrategyType.CHEAPEST:
            ranked = sorted(
                eligible,
                key=lambda c: (c.cost_estimate, -c.total_score, c.latency_p95, c.tool_id),
            )
            winner = ranked[0]
            return StrategySelectionResult(
                selected=winner,
                fallback_chain=ranked[1:],
                explanation=(
                    f"Selected '{winner.tool_id}' v{winner.version} via CHEAPEST "
                    f"(cost=${winner.cost_estimate:.4f}, score={winner.total_score:.3f})."
                ),
            )

        elif strategy == RoutingStrategyType.FASTEST:
            ranked = sorted(
                eligible,
                key=lambda c: (c.latency_p95, -c.total_score, c.cost_estimate, c.tool_id),
            )
            winner = ranked[0]
            return StrategySelectionResult(
                selected=winner,
                fallback_chain=ranked[1:],
                explanation=(
                    f"Selected '{winner.tool_id}' v{winner.version} via FASTEST "
                    f"(p95={winner.latency_p95:.1f}ms, score={winner.total_score:.3f})."
                ),
            )

        elif strategy == RoutingStrategyType.REDUNDANCY:
            ranked = sorted(
                eligible,
                key=lambda c: (-c.total_score, -c.reliability, c.latency_p95, c.tool_id),
            )
            winner = ranked[0]
            peers = ranked[1:redundancy_count]
            fallbacks = ranked[redundancy_count:]
            peer_names = ", ".join(f"{p.tool_id}@{p.version}" for p in peers) or "none"
            return StrategySelectionResult(
                selected=winner,
                redundancy_peers=peers,
                fallback_chain=fallbacks,
                explanation=(
                    f"Selected '{winner.tool_id}' v{winner.version} with REDUNDANCY peers [{peer_names}] "
                    f"for quorum comparison."
                ),
            )

        elif strategy == RoutingStrategyType.CANARY:
            # Sort by SemVer descending to identify newest version, and by score for stable baseline
            by_version = sorted(eligible, key=lambda c: SemVer.parse(c.version), reverse=True)
            newest = by_version[0]
            by_score = sorted(eligible, key=lambda c: (-c.total_score, c.tool_id))
            baseline = by_score[0]

            r = (rng or random).random()
            if newest.tool_version_id != baseline.tool_version_id and r < canary_percentage:
                fallbacks = [c for c in by_score if c.tool_version_id != newest.tool_version_id]
                return StrategySelectionResult(
                    selected=newest,
                    fallback_chain=fallbacks,
                    explanation=(
                        f"Canary route triggered ({canary_percentage*100:.0f}%): "
                        f"selected newest '{newest.tool_id}' v{newest.version} over baseline v{baseline.version}."
                    ),
                )
            fallbacks = [c for c in by_score if c.tool_version_id != baseline.tool_version_id]
            return StrategySelectionResult(
                selected=baseline,
                fallback_chain=fallbacks,
                explanation=(
                    f"Canary baseline route: selected '{baseline.tool_id}' v{baseline.version} "
                    f"(score={baseline.total_score:.3f})."
                ),
            )

        raise ValueError(f"Unsupported routing strategy: {strategy}")
