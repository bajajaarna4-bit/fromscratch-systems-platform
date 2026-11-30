from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class EvaluationScore(BaseModel):
    metric: str
    score: float = Field(ge=0.0, le=1.0, description="Normalized score from 0.0 to 1.0")
    feedback: str
    passed: bool


class EvaluationResult(BaseModel):
    evaluation_id: str
    target_id: str
    overall_score: float = Field(ge=0.0, le=1.0)
    passed: bool
    scores: List[EvaluationScore] = Field(default_factory=list)
    criticisms: List[str] = Field(default_factory=list)
    suggested_improvements: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class BaseEvaluator(ABC):
    """Abstract interface for SelfLearner evaluation and self-reflection engine."""

    @abstractmethod
    async def evaluate_output(
        self,
        task: str,
        output: Any,
        expected_criteria: Optional[List[str]] = None,
    ) -> EvaluationResult:
        """Evaluate agent output against success criteria and produce improvement signals."""
        pass
