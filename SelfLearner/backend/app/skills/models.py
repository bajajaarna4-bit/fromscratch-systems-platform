"""Data models for SelfLearner Skill Library: versioning, execution, test results, and rollbacks."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class SkillTestResult(BaseModel):
    """Execution outcome of running a skill's unit tests in the sandbox."""
    passed: bool
    exit_code: int
    stdout: str = ""
    stderr: str = ""
    duration_ms: float = 0.0
    error_message: Optional[str] = None


class SkillExecutionResult(BaseModel):
    """Runtime execution outcome when invoking a skill with arguments."""
    success: bool
    output: Any = None
    error: Optional[str] = None
    duration_ms: float = 0.0
    version_used: int = 1
    rolled_back: bool = False
    rollback_reason: Optional[str] = None


class RollbackRecord(BaseModel):
    """Audit log record of an automatic or manual version rollback."""
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    from_version: int
    to_version: int
    reason: str
    trigger: Literal["test_failure", "success_rate_drop", "manual"]


class SkillVersion(BaseModel):
    """Individual immutable version of an extracted code skill."""
    version: int
    code: str
    tests: str
    input_schema: Dict[str, Any] = Field(default_factory=lambda: {"type": "object", "properties": {}})
    output_schema: Dict[str, Any] = Field(default_factory=lambda: {"type": "object", "properties": {}})
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    invocations_count: int = 0
    success_count: int = 0
    failure_count: int = 0
    success_rate: float = 1.0
    status: Literal["active", "tested", "rejected", "rolled_back", "deprecated"] = "active"
    test_results: Optional[SkillTestResult] = None
    changelog: Optional[str] = None

    def record_run(self, success: bool) -> float:
        """Update invocation counters and recalculate success rate."""
        self.invocations_count += 1
        if success:
            self.success_count += 1
        else:
            self.failure_count += 1
        self.success_rate = round(self.success_count / self.invocations_count, 4)
        return self.success_rate


class Skill(BaseModel):
    """Reusable skill entity containing version history, schemas, embeddings, and metrics."""
    id: str
    name: str
    description: str
    active_version: int = 1
    versions: Dict[int, SkillVersion] = Field(default_factory=dict)
    tags: List[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    rollback_history: List[RollbackRecord] = Field(default_factory=list)

    @property
    def current(self) -> SkillVersion:
        """Returns the currently active version of this skill."""
        if self.active_version in self.versions:
            return self.versions[self.active_version]
        if self.versions:
            # Fallback to the latest available active version
            return self.versions[max(self.versions.keys())]
        raise ValueError(f"Skill '{self.name}' has no available versions.")

    @property
    def total_invocations(self) -> int:
        """Sum of all invocations across all versions."""
        return sum(v.invocations_count for v in self.versions.values())

    @property
    def overall_success_rate(self) -> float:
        """Combined success rate across all versions."""
        total = self.total_invocations
        if total == 0:
            return 1.0
        successes = sum(v.success_count for v in self.versions.values())
        return round(successes / total, 4)


class ExtractedSkillCandidate(BaseModel):
    """Extracted solution candidate prior to sandbox validation and storage."""
    name: str
    description: str
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    code: str
    tests: str
    tags: List[str] = Field(default_factory=list)
    changelog: Optional[str] = None
