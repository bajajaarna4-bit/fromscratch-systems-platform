from __future__ import annotations

import datetime
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.sqlite import JSON as SQLITE_JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from backend.app.domain.enums import (
    AdapterType,
    ApprovalStatus,
    ConflictStatus,
    ConflictType,
    PolicyEffect,
    RiskLevel,
    RoutingStrategyType,
    TaskStatus,
    ToolStatus,
    WorkflowStatus,
)


class Base(DeclarativeBase):
    pass


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


# =====================================================================
# Auth, Roles, Scopes, Policies
# =====================================================================

class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    totp_secret: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    # Relationships
    roles: Mapped[List["Role"]] = relationship("Role", secondary="user_roles", back_populates="users", lazy="selectin")
    api_keys: Mapped[List["ApiKey"]] = relationship("ApiKey", back_populates="user", cascade="all, delete-orphan")
    workflow_runs: Mapped[List["WorkflowRun"]] = relationship("WorkflowRun", back_populates="user")


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    users: Mapped[List["User"]] = relationship("User", secondary="user_roles", back_populates="roles")
    scopes: Mapped[List["Scope"]] = relationship("Scope", secondary="role_scopes", back_populates="roles", lazy="selectin")


class Scope(Base):
    __tablename__ = "scopes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), default=RiskLevel.LOW.value, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    roles: Mapped[List["Role"]] = relationship("Role", secondary="role_scopes", back_populates="scopes")


class UserRole(Base):
    __tablename__ = "user_roles"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[str] = mapped_column(String(36), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)


class RoleScope(Base):
    __tablename__ = "role_scopes"

    role_id: Mapped[str] = mapped_column(String(36), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    scope_id: Mapped[str] = mapped_column(String(36), ForeignKey("scopes.id", ondelete="CASCADE"), primary_key=True)


class Policy(Base):
    __tablename__ = "policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    effect: Mapped[str] = mapped_column(String(10), default=PolicyEffect.DENY.value, nullable=False)
    subjects: Mapped[List[str]] = mapped_column(SQLITE_JSON, default=list, nullable=False)  # role/user IDs or ["*"]
    actions: Mapped[List[str]] = mapped_column(SQLITE_JSON, default=list, nullable=False)   # e.g. ["tool:execute", "workflow:create"]
    resources: Mapped[List[str]] = mapped_column(SQLITE_JSON, default=list, nullable=False) # e.g. ["tool:*", "workflow:123"]
    conditions: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False) # ABAC conditions
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    prefix: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    key_hash: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    scopes: Mapped[List[str]] = mapped_column(SQLITE_JSON, default=list, nullable=False)
    expires_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="api_keys")


# =====================================================================
# Tools, Versions, Capabilities
# =====================================================================

class Capability(Base):
    __tablename__ = "capabilities"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)  # e.g. "web.search"
    description: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    category: Mapped[str] = mapped_column(String(100), default="general", nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    tool_versions: Mapped[List["ToolVersion"]] = relationship(
        "ToolVersion", secondary="tool_capabilities", back_populates="capabilities"
    )


class Tool(Base):
    __tablename__ = "tools"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)  # unique tool slug, e.g. "web_search_duckduckgo"
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    owner: Mapped[str] = mapped_column(String(100), default="system", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=ToolStatus.ACTIVE.value, nullable=False, index=True)
    risk_level: Mapped[str] = mapped_column(String(20), default=RiskLevel.LOW.value, nullable=False, index=True)
    cost_estimate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    latency_p50: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    latency_p95: Mapped[float] = mapped_column(Float, default=300.0, nullable=False)
    success_rate: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    rate_limit: Mapped[int] = mapped_column(Integer, default=60, nullable=False)  # calls per min
    timeout: Mapped[float] = mapped_column(Float, default=30.0, nullable=False)
    idempotent: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    side_effects: Mapped[List[str]] = mapped_column(SQLITE_JSON, default=list, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    versions: Mapped[List["ToolVersion"]] = relationship(
        "ToolVersion", back_populates="tool", cascade="all, delete-orphan", lazy="selectin"
    )


class ToolVersion(Base):
    __tablename__ = "tool_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tool_id: Mapped[str] = mapped_column(String(100), ForeignKey("tools.id", ondelete="CASCADE"), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(50), nullable=False)  # semver, e.g. "1.0.0"
    adapter_type: Mapped[str] = mapped_column(String(50), default=AdapterType.PYTHON.value, nullable=False)
    manifest: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    input_schema: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    output_schema: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    required_scopes: Mapped[List[str]] = mapped_column(SQLITE_JSON, default=list, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("tool_id", "version", name="uq_tool_version"),
    )

    tool: Mapped["Tool"] = relationship("Tool", back_populates="versions")
    capabilities: Mapped[List["Capability"]] = relationship(
        "Capability", secondary="tool_capabilities", back_populates="tool_versions", lazy="selectin"
    )


class ToolCapability(Base):
    __tablename__ = "tool_capabilities"

    tool_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tool_versions.id", ondelete="CASCADE"), primary_key=True
    )
    capability_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("capabilities.id", ondelete="CASCADE"), primary_key=True
    )


# =====================================================================
# Workflows, Runs, TaskNodes, TaskAttempts
# =====================================================================

class Workflow(Base):
    __tablename__ = "workflows"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    owner_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    definition: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)  # DAG nodes & edges
    input_schema: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    output_schema: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    runs: Mapped[List["WorkflowRun"]] = relationship("WorkflowRun", back_populates="workflow", cascade="all, delete-orphan")


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default=WorkflowStatus.PENDING.value, nullable=False, index=True)
    inputs: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    outputs: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    scope_ceiling: Mapped[List[str]] = mapped_column(SQLITE_JSON, default=list, nullable=False)
    started_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    workflow: Mapped["Workflow"] = relationship("Workflow", back_populates="runs")
    user: Mapped[Optional["User"]] = relationship("User", back_populates="workflow_runs")
    task_nodes: Mapped[List["TaskNode"]] = relationship("TaskNode", back_populates="run", cascade="all, delete-orphan", lazy="selectin")
    checkpoints: Mapped[List["Checkpoint"]] = relationship("Checkpoint", back_populates="run", cascade="all, delete-orphan")
    conflicts: Mapped[List["Conflict"]] = relationship("Conflict", back_populates="run", cascade="all, delete-orphan")
    approvals: Mapped[List["Approval"]] = relationship("Approval", back_populates="run", cascade="all, delete-orphan")


class TaskNode(Base):
    __tablename__ = "task_nodes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    node_id: Mapped[str] = mapped_column(String(100), nullable=False)  # identifier in DAG, e.g. "search_step"
    capability: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    tool_version_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("tool_versions.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default=TaskStatus.PENDING.value, nullable=False, index=True)
    inputs: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    outputs: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    risk_level: Mapped[str] = mapped_column(String(20), default=RiskLevel.LOW.value, nullable=False)
    dependencies: Mapped[List[str]] = mapped_column(SQLITE_JSON, default=list, nullable=False)  # list of node_ids
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    compensation_node_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("run_id", "node_id", name="uq_run_node"),
    )

    run: Mapped["WorkflowRun"] = relationship("WorkflowRun", back_populates="task_nodes")
    attempts: Mapped[List["TaskAttempt"]] = relationship("TaskAttempt", back_populates="task_node", cascade="all, delete-orphan", lazy="selectin")
    tool_version: Mapped[Optional["ToolVersion"]] = relationship("ToolVersion")


class TaskAttempt(Base):
    __tablename__ = "task_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    task_node_id: Mapped[str] = mapped_column(String(36), ForeignKey("task_nodes.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    tool_version_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    started_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    raw_input: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    raw_output: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)

    task_node: Mapped["TaskNode"] = relationship("TaskNode", back_populates="attempts")


# =====================================================================
# Locks, Approvals, Conflicts, Checkpoints, Secrets, AuditLog
# =====================================================================

class Lock(Base):
    __tablename__ = "locks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    resource_id: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    owner_id: Mapped[str] = mapped_column(String(100), nullable=False)
    fencing_token: Mapped[int] = mapped_column(Integer, nullable=False)
    lease_duration_ms: Mapped[int] = mapped_column(Integer, default=30000, nullable=False)
    expires_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    task_node_id: Mapped[str] = mapped_column(String(36), ForeignKey("task_nodes.id", ondelete="CASCADE"), nullable=False, index=True)
    requester_id: Mapped[str] = mapped_column(String(36), nullable=False)
    approver_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default=ApprovalStatus.PENDING.value, nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), default=RiskLevel.HIGH.value, nullable=False)
    expires_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    run: Mapped["WorkflowRun"] = relationship("WorkflowRun", back_populates="approvals")


class Conflict(Base):
    __tablename__ = "conflicts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    task_node_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    conflict_type: Mapped[str] = mapped_column(String(20), default=ConflictType.RESOURCE.value, nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(20), default=RiskLevel.MEDIUM.value, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=ConflictStatus.DETECTED.value, nullable=False, index=True)
    candidate_a: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    candidate_b: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    resolution_strategy: Mapped[str] = mapped_column(String(50), default="serialize", nullable=False)
    resolution_outcome: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    resolved_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    run: Mapped["WorkflowRun"] = relationship("WorkflowRun", back_populates="conflicts")


class Checkpoint(Base):
    __tablename__ = "checkpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    node_id: Mapped[str] = mapped_column(String(100), nullable=False)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    state_snapshot: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("run_id", "sequence_number", name="uq_run_checkpoint_seq"),
    )

    run: Mapped["WorkflowRun"] = relationship("WorkflowRun", back_populates="checkpoints")


class Secret(Base):
    __tablename__ = "secrets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    encrypted_dek: Mapped[str] = mapped_column(Text, nullable=False)  # DEK encrypted with master KEK
    encrypted_value: Mapped[str] = mapped_column(Text, nullable=False)  # secret encrypted with DEK
    nonce: Mapped[str] = mapped_column(String(64), nullable=False)
    key_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    owner_id: Mapped[str] = mapped_column(String(36), default="system", nullable=False)
    tags: Mapped[List[str]] = mapped_column(SQLITE_JSON, default=list, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    sequence_number: Mapped[int] = mapped_column(Integer, unique=True, index=True, nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    current_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    actor_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    actor_type: Mapped[str] = mapped_column(String(50), default="user", nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(SQLITE_JSON, default=dict, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RoutingDecision(Base):
    __tablename__ = "routing_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    task_node_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    requested_capability: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    strategy: Mapped[str] = mapped_column(String(50), default=RoutingStrategyType.BEST_SCORE.value, nullable=False)
    selected_tool_id: Mapped[str] = mapped_column(String(100), nullable=False)
    selected_version: Mapped[str] = mapped_column(String(50), nullable=False)
    candidate_scores: Mapped[List[Dict[str, Any]]] = mapped_column(SQLITE_JSON, default=list, nullable=False)
    fallback_chain: Mapped[List[Dict[str, Any]]] = mapped_column(SQLITE_JSON, default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
