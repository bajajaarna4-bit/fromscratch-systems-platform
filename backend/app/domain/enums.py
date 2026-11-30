from __future__ import annotations

import enum


class RiskLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ToolStatus(str, enum.Enum):
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    REMOVED = "removed"


class AdapterType(str, enum.Enum):
    PYTHON = "python"
    HTTP = "http"
    MCP = "mcp"
    SUBPROCESS = "subprocess"
    AGENT = "agent"


class CircuitBreakerState(str, enum.Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class WorkflowStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    SCHEDULED = "scheduled"
    WAITING_APPROVAL = "waiting_approval"
    WAITING_LOCK = "waiting_lock"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"
    COMPENSATED = "compensated"


class ApprovalStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


class ConflictType(str, enum.Enum):
    RESOURCE = "resource"
    WRITE = "write"
    RESULT = "result"
    POLICY = "policy"
    ROUTING = "routing"


class ConflictStatus(str, enum.Enum):
    DETECTED = "detected"
    RESOLVING = "resolving"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class RoutingStrategyType(str, enum.Enum):
    BEST_SCORE = "best_score"
    CHEAPEST = "cheapest"
    FASTEST = "fastest"
    REDUNDANCY = "redundancy"
    CANARY = "canary"


class PartialFailurePolicy(str, enum.Enum):
    FAIL_FAST = "fail_fast"
    CONTINUE = "continue"
    BEST_EFFORT = "best_effort"


class PolicyEffect(str, enum.Enum):
    ALLOW = "allow"
    DENY = "deny"
