from __future__ import annotations

import fnmatch
from typing import Any, Dict, List, Optional

from backend.app.db.unit_of_work import UnitOfWork
from backend.app.domain.enums import PolicyEffect
from backend.app.domain.models import Policy
from backend.app.domain.schemas import PolicyEvaluationResult


class PolicyEngine:
    """RBAC + ABAC Policy Evaluation Engine with Deny-by-Default and explicit precedence."""

    @staticmethod
    def _matches_pattern(value: str, patterns: List[str]) -> bool:
        for pat in patterns:
            if pat == "*" or fnmatch.fnmatch(value, pat):
                return True
        return False

    @staticmethod
    def _matches_subject(subject: str, roles: List[str], policy_subjects: List[str]) -> bool:
        candidates = [subject] + [f"role:{r}" for r in roles]
        for cand in candidates:
            if PolicyEngine._matches_pattern(cand, policy_subjects):
                return True
        return False

    @staticmethod
    def _evaluate_conditions(conditions: Dict[str, Any], context: Dict[str, Any]) -> bool:
        if not conditions:
            return True
        for key, expected in conditions.items():
            actual = context.get(key)
            if isinstance(expected, dict):
                if "eq" in expected and actual != expected["eq"]:
                    return False
                if "neq" in expected and actual == expected["neq"]:
                    return False
                if "in" in expected and actual not in expected["in"]:
                    return False
                if "not_in" in expected and actual in expected["not_in"]:
                    return False
                if "lt" in expected and not (actual is not None and actual < expected["lt"]):
                    return False
                if "gt" in expected and not (actual is not None and actual > expected["gt"]):
                    return False
            else:
                if actual != expected:
                    return False
        return True

    async def evaluate(
        self,
        uow: UnitOfWork,
        subject: str,
        action: str,
        resource: str,
        roles: Optional[List[str]] = None,
        context: Optional[Dict[str, Any]] = None,
        log_decision: bool = True,
    ) -> PolicyEvaluationResult:
        """Evaluates (subject, action, resource, context). Deny by default. DENY > ALLOW."""
        ctx = context or {}
        role_list = roles or []
        policies: List[Policy] = await uow.policies.list_active_policies()

        matched_allow: Optional[Policy] = None
        matched_deny: Optional[Policy] = None

        for pol in policies:
            if not self._matches_subject(subject, role_list, pol.subjects):
                continue
            if not self._matches_pattern(action, pol.actions):
                continue
            if not self._matches_pattern(resource, pol.resources):
                continue
            if not self._evaluate_conditions(pol.conditions, ctx):
                continue

            if pol.effect == PolicyEffect.DENY.value:
                matched_deny = pol
                break  # Explicit DENY wins immediately
            elif pol.effect == PolicyEffect.ALLOW.value and matched_allow is None:
                matched_allow = pol

        if matched_deny:
            result = PolicyEvaluationResult(
                allowed=False,
                matched_policy_id=matched_deny.id,
                effect=PolicyEffect.DENY,
                reason=f"Explicitly denied by policy '{matched_deny.name}' (v{matched_deny.version})",
            )
        elif matched_allow:
            result = PolicyEvaluationResult(
                allowed=True,
                matched_policy_id=matched_allow.id,
                effect=PolicyEffect.ALLOW,
                reason=f"Allowed by policy '{matched_allow.name}' (v{matched_allow.version})",
            )
        else:
            result = PolicyEvaluationResult(
                allowed=False,
                matched_policy_id=None,
                effect=PolicyEffect.DENY,
                reason="Deny by default: no matching ALLOW policy found",
            )

        if log_decision:
            await uow.audit.record_event(
                actor_id=subject,
                actor_type="user",
                action="policy:evaluate",
                resource_type="policy",
                resource_id=result.matched_policy_id or "default_deny",
                payload={
                    "target_action": action,
                    "target_resource": resource,
                    "allowed": result.allowed,
                    "effect": result.effect.value,
                    "reason": result.reason,
                },
            )

        return result
