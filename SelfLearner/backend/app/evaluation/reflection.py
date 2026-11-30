import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
from pydantic import BaseModel, Field

from app.core.logging import get_logger
from app.memory.semantic import SemanticMemory, SemanticRecord, cosine_similarity

logger = get_logger("selflearner.evaluation.reflection")


class TaskReflection(BaseModel):
    """Structured self-critique produced after every agent task."""
    reflection_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    goal: str
    task_type: str = "general_reasoning"
    success: bool
    what_worked: List[str] = Field(default_factory=list)
    what_failed: List[str] = Field(default_factory=list)
    root_cause: Optional[str] = None
    concrete_lesson: str
    tags: List[str] = Field(default_factory=list)
    iterations_taken: int = 1
    duration_seconds: float = 0.0
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class LessonRecord(BaseModel):
    """A lesson retrieved from the dedicated vector DB 'lessons' collection."""
    lesson_id: str
    concrete_lesson: str
    task_goal: str
    task_type: str
    what_worked: List[str] = Field(default_factory=list)
    what_failed: List[str] = Field(default_factory=list)
    root_cause: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    score: float = 0.0
    confidence_score: float = 1.0


class TaskAttempt(BaseModel):
    """An individual historical run attempt of a specific task type."""
    attempt_number: int
    task_id: str
    goal: str
    success: bool
    iterations: int
    duration_seconds: float
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TaskImprovementMetric(BaseModel):
    """Tracks whether repeated task types improve over sequential attempts."""
    task_type: str
    total_attempts: int
    overall_success_rate: float
    initial_avg_iterations: float
    recent_avg_iterations: float
    iterations_delta: float  # Negative delta indicates efficiency improvement (fewer steps)
    initial_avg_duration: float
    recent_avg_duration: float
    duration_delta: float  # Negative delta indicates speedup (fewer seconds)
    initial_success_rate: float
    recent_success_rate: float
    success_rate_delta: float  # Positive delta indicates higher reliability
    has_improved: bool
    summary: str


class TaskImprovementTracker:
    """Maintains sequential execution history and tracks performance evolution per task type."""

    def __init__(self) -> None:
        self._history: Dict[str, List[TaskAttempt]] = {}

    def record_attempt(
        self,
        task_type: str,
        success: bool,
        iterations: int,
        duration_seconds: float,
        goal: str = "",
        task_id: Optional[str] = None,
    ) -> TaskAttempt:
        """Record an execution attempt for a specific task category."""
        clean_type = task_type.lower().strip() or "general_reasoning"
        if clean_type not in self._history:
            self._history[clean_type] = []

        attempt_num = len(self._history[clean_type]) + 1
        attempt = TaskAttempt(
            attempt_number=attempt_num,
            task_id=task_id or str(uuid.uuid4()),
            goal=goal,
            success=success,
            iterations=iterations,
            duration_seconds=round(max(0.001, duration_seconds), 3),
        )
        self._history[clean_type].append(attempt)
        logger.debug(f"Recorded attempt #{attempt_num} for task type '{clean_type}' (success={success})")
        return attempt

    def compute_metric(self, task_type: str) -> TaskImprovementMetric:
        """Compute whether performance for a task type has improved over time."""
        clean_type = task_type.lower().strip() or "general_reasoning"
        attempts = self._history.get(clean_type, [])

        if not attempts:
            return TaskImprovementMetric(
                task_type=clean_type,
                total_attempts=0,
                overall_success_rate=0.0,
                initial_avg_iterations=0.0,
                recent_avg_iterations=0.0,
                iterations_delta=0.0,
                initial_avg_duration=0.0,
                recent_avg_duration=0.0,
                duration_delta=0.0,
                initial_success_rate=0.0,
                recent_success_rate=0.0,
                success_rate_delta=0.0,
                has_improved=False,
                summary=f"No recorded attempts for task type '{clean_type}'.",
            )

        n = len(attempts)
        successes = sum(1 for a in attempts if a.success)
        overall_sr = round(successes / n, 4)

        if n == 1:
            return TaskImprovementMetric(
                task_type=clean_type,
                total_attempts=1,
                overall_success_rate=overall_sr,
                initial_avg_iterations=float(attempts[0].iterations),
                recent_avg_iterations=float(attempts[0].iterations),
                iterations_delta=0.0,
                initial_avg_duration=attempts[0].duration_seconds,
                recent_avg_duration=attempts[0].duration_seconds,
                duration_delta=0.0,
                initial_success_rate=1.0 if attempts[0].success else 0.0,
                recent_success_rate=1.0 if attempts[0].success else 0.0,
                success_rate_delta=0.0,
                has_improved=False,
                summary=f"Task type '{clean_type}' has 1 baseline attempt recorded.",
            )

        # Split into earlier half vs recent half
        mid = n // 2
        initial_slice = attempts[:mid]
        recent_slice = attempts[mid:]

        init_iter = round(sum(a.iterations for a in initial_slice) / len(initial_slice), 2)
        rec_iter = round(sum(a.iterations for a in recent_slice) / len(recent_slice), 2)
        iter_delta = round(rec_iter - init_iter, 2)

        init_dur = round(sum(a.duration_seconds for a in initial_slice) / len(initial_slice), 3)
        rec_dur = round(sum(a.duration_seconds for a in recent_slice) / len(recent_slice), 3)
        dur_delta = round(rec_dur - init_dur, 3)

        init_sr = round(sum(1 for a in initial_slice if a.success) / len(initial_slice), 4)
        rec_sr = round(sum(1 for a in recent_slice if a.success) / len(recent_slice), 4)
        sr_delta = round(rec_sr - init_sr, 4)

        # Improvement criteria: success rate improved OR (success maintained AND fewer iterations or duration)
        has_improved = (
            (sr_delta > 0.0) or
            (rec_sr >= init_sr and rec_sr > 0.0 and (iter_delta < 0.0 or dur_delta < 0.0))
        )

        improvements = []
        if sr_delta > 0.0:
            improvements.append(f"success rate rose by {round(sr_delta * 100, 1)}%")
        if iter_delta < 0.0:
            improvements.append(f"iterations reduced by {abs(iter_delta)} steps")
        if dur_delta < 0.0:
            improvements.append(f"duration sped up by {abs(dur_delta)}s")

        if has_improved:
            detail_str = ", ".join(improvements) if improvements else "positive trends"
            summary = f"Task type '{clean_type}' shows verified improvement ({detail_str}) across {n} runs."
        else:
            summary = f"Task type '{clean_type}' performance is stable/unimproved across {n} runs."

        return TaskImprovementMetric(
            task_type=clean_type,
            total_attempts=n,
            overall_success_rate=overall_sr,
            initial_avg_iterations=init_iter,
            recent_avg_iterations=rec_iter,
            iterations_delta=iter_delta,
            initial_avg_duration=init_dur,
            recent_avg_duration=rec_dur,
            duration_delta=dur_delta,
            initial_success_rate=init_sr,
            recent_success_rate=rec_sr,
            success_rate_delta=sr_delta,
            has_improved=has_improved,
            summary=summary,
        )

    def get_all_metrics(self) -> Dict[str, TaskImprovementMetric]:
        """Return metrics for all tracked task types."""
        return {tt: self.compute_metric(tt) for tt in self._history}


class LessonsVectorStore:
    """Dedicated vector database collection ('lessons') indexing concrete lessons with tags and cosine similarity."""

    def __init__(
        self,
        qdrant_url: Optional[str] = "http://localhost:6333",
        vector_dim: int = 128,
    ) -> None:
        self.semantic_memory = SemanticMemory(
            qdrant_url=qdrant_url,
            collection_name="lessons",
            vector_dim=vector_dim,
        )

    async def store_lesson(self, reflection: TaskReflection) -> str:
        """Store a structured self-critique lesson into the 'lessons' vector collection."""
        tags_str = ", ".join(reflection.tags) if reflection.tags else "general"
        searchable_content = (
            f"[{reflection.task_type.upper()}] Lesson: {reflection.concrete_lesson} "
            f"Goal: {reflection.goal} Tags: {tags_str}"
        )

        metadata = {
            "reflection_id": reflection.reflection_id,
            "task_id": reflection.task_id,
            "task_goal": reflection.goal,
            "task_type": reflection.task_type,
            "concrete_lesson": reflection.concrete_lesson,
            "what_worked": reflection.what_worked,
            "what_failed": reflection.what_failed,
            "root_cause": reflection.root_cause,
            "tags": reflection.tags,
            "success": reflection.success,
            "iterations_taken": reflection.iterations_taken,
            "duration_seconds": reflection.duration_seconds,
        }

        record: SemanticRecord = await self.semantic_memory.add(
            content=searchable_content,
            source=f"reflection:{reflection.task_type}",
            confidence_score=0.98 if reflection.success else 0.90,
            metadata=metadata,
            record_id=reflection.reflection_id,
        )

        logger.info(f"Stored lesson '{reflection.reflection_id}' in 'lessons' collection with tags: {reflection.tags}")
        return record.id

    async def retrieve_top_lessons(
        self,
        query: str,
        task_type: Optional[str] = None,
        limit: int = 4,
    ) -> List[LessonRecord]:
        """Retrieve top relevant lessons from the 'lessons' collection."""
        search_query = query
        if task_type:
            search_query = f"[{task_type}] {query}"

        results = await self.semantic_memory.search(query=search_query, limit=limit)
        lessons: List[LessonRecord] = []

        for res in results:
            m = res.record.metadata
            lessons.append(
                LessonRecord(
                    lesson_id=res.record.id,
                    concrete_lesson=m.get("concrete_lesson", res.record.content),
                    task_goal=m.get("task_goal", ""),
                    task_type=m.get("task_type", "general"),
                    what_worked=m.get("what_worked", []),
                    what_failed=m.get("what_failed", []),
                    root_cause=m.get("root_cause"),
                    tags=m.get("tags", []),
                    score=res.score,
                    confidence_score=res.record.confidence_score,
                )
            )

        return lessons

    async def count(self) -> int:
        return await self.semantic_memory.count()

    async def clear(self) -> None:
        await self.semantic_memory.clear()


class ReflectionModule:
    """Orchestrates structured post-task reflection, lesson vectorization, and task improvement tracking."""

    def __init__(
        self,
        lessons_store: Optional[LessonsVectorStore] = None,
        tracker: Optional[TaskImprovementTracker] = None,
        qdrant_url: Optional[str] = None,
    ) -> None:
        self.lessons_store = lessons_store or LessonsVectorStore(qdrant_url=qdrant_url)
        self.tracker = tracker or TaskImprovementTracker()

    def infer_task_type(self, goal: str, steps: Optional[List[Any]] = None) -> Tuple[str, List[str]]:
        """Infer task category and relevant tags from goal text and executed tools."""
        text = goal.lower()
        tags = set()

        if any(w in text for w in ("python", "code", "execute", "run", "script", "sandbox", "calc")):
            task_type = "code_execution"
            tags.update(["code", "python", "sandbox"])
        elif any(w in text for w in ("file", "read", "write", "directory", "save", "disk")):
            task_type = "file_operations"
            tags.update(["filesystem", "io", "storage"])
        elif any(w in text for w in ("search", "find", "lookup", "documentation", "web", "http")):
            task_type = "information_retrieval"
            tags.update(["web", "search", "docs"])
        elif any(w in text for w in ("api", "endpoint", "fastapi", "route", "server", "middleware")):
            task_type = "api_configuration"
            tags.update(["api", "backend", "fastapi"])
        else:
            task_type = "general_reasoning"
            tags.update(["planning", "logic"])

        if steps:
            for s in steps:
                tool_name = getattr(s, "action_tool", None) or (s.get("action_tool") if isinstance(s, dict) else None)
                if tool_name:
                    tags.add(tool_name)

        return task_type, sorted(list(tags))

    def produce_critique(
        self,
        goal: str,
        success: bool,
        steps: List[Any],
        duration_seconds: float,
        final_answer: Optional[str] = None,
        error_message: Optional[str] = None,
        task_id: Optional[str] = None,
    ) -> TaskReflection:
        """Produce a structured self-critique analyzing what worked, what failed, root cause, and concrete lesson."""
        task_type, tags = self.infer_task_type(goal, steps)
        what_worked: List[str] = []
        what_failed: List[str] = []
        root_cause: Optional[str] = None

        # Analyze steps
        for s in steps:
            action = getattr(s, "action_tool", None) or (s.get("action_tool") if isinstance(s, dict) else None)
            is_success = getattr(s, "success", True) if hasattr(s, "success") else s.get("success", True)
            obs = getattr(s, "observation", "") or (s.get("observation", "") if isinstance(s, dict) else "")
            rejected = getattr(s, "rejected_by_human", False) if hasattr(s, "rejected_by_human") else s.get("rejected_by_human", False)

            if rejected:
                what_failed.append(f"Tool '{action}' was rejected by human operator.")
                root_cause = "Action required elevated privileges or was restricted by human-in-the-loop policy."
                tags.append("human_rejection")
            elif is_success:
                if action:
                    what_worked.append(f"Tool '{action}' executed successfully and yielded required observations.")
                else:
                    what_worked.append("Formulated direct logical resolution without auxiliary tools.")
            else:
                what_failed.append(f"Tool '{action}' failed: {obs[:120]}")
                if not root_cause:
                    root_cause = obs[:200]
                tags.append("tool_failure")

        # Formulate concrete lesson
        if success:
            if not what_worked:
                what_worked.append("Successfully satisfied task constraints directly.")
            concrete_lesson = (
                f"For '{task_type}' tasks like '{goal[:60]}', executing "
                f"{len(what_worked)} verified action(s) yielded successful outcome in {round(duration_seconds, 2)}s."
            )
        else:
            if not what_failed:
                what_failed.append("Execution exceeded iteration budget or encountered unhandled state.")
            if not root_cause:
                root_cause = error_message or "Iteration budget exhausted before achieving conclusive result."
            concrete_lesson = (
                f"When attempting '{task_type}' tasks, avoid root cause: '{root_cause[:80]}'. "
                f"Pre-validate arguments and handle environmental boundaries beforehand."
            )

        reflection = TaskReflection(
            task_id=task_id or str(uuid.uuid4()),
            goal=goal,
            task_type=task_type,
            success=success,
            what_worked=what_worked,
            what_failed=what_failed,
            root_cause=root_cause,
            concrete_lesson=concrete_lesson,
            tags=tags,
            iterations_taken=len(steps),
            duration_seconds=round(max(0.001, duration_seconds), 3),
        )

        return reflection

    async def reflect_and_store(
        self,
        goal: str,
        success: bool,
        steps: List[Any],
        duration_seconds: float,
        final_answer: Optional[str] = None,
        error_message: Optional[str] = None,
        task_id: Optional[str] = None,
    ) -> TaskReflection:
        """Produce critique, store in the 'lessons' vector collection, and record improvement attempt."""
        reflection = self.produce_critique(
            goal=goal,
            success=success,
            steps=steps,
            duration_seconds=duration_seconds,
            final_answer=final_answer,
            error_message=error_message,
            task_id=task_id,
        )

        # 1. Store in dedicated lessons vector collection
        await self.lessons_store.store_lesson(reflection)

        # 2. Record attempt in improvement tracker
        self.tracker.record_attempt(
            task_type=reflection.task_type,
            success=reflection.success,
            iterations=reflection.iterations_taken,
            duration_seconds=reflection.duration_seconds,
            goal=reflection.goal,
            task_id=reflection.task_id,
        )

        return reflection
