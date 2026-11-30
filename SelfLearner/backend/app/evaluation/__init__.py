"""Evaluation and Reflection module: structured post-task self-critique,
dedicated 'lessons' vector collection indexing, and longitudinal task improvement tracking.
"""
from app.evaluation.evaluator import BaseEvaluator, EvaluationResult, EvaluationScore
from app.evaluation.reflection import (
    LessonRecord,
    LessonsVectorStore,
    ReflectionModule,
    TaskAttempt,
    TaskImprovementMetric,
    TaskImprovementTracker,
    TaskReflection,
)

__all__ = [
    "BaseEvaluator",
    "EvaluationResult",
    "EvaluationScore",
    "TaskReflection",
    "LessonRecord",
    "TaskAttempt",
    "TaskImprovementMetric",
    "TaskImprovementTracker",
    "LessonsVectorStore",
    "ReflectionModule",
]
