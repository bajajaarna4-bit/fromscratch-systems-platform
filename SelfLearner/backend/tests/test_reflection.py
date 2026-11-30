import inspect
import sys
import unittest
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.agent.loop import AgentLoop, AgentLoopState, StepRecord
from app.agent.providers import LLMResponse, MockLLMProvider, ToolCall
from app.agent.tools import ToolRegistry, ToolResult
from app.evaluation.reflection import (
    LessonRecord,
    LessonsVectorStore,
    ReflectionModule,
    TaskImprovementMetric,
    TaskImprovementTracker,
    TaskReflection,
)
from app.memory.manager import MemoryManager


def run_coroutine_sync(coro):
    """Reliable coroutine trampoline runner executing async functions synchronously."""
    stack = [coro]
    val = None
    exc = None
    while stack:
        current = stack[-1]
        try:
            if exc is not None:
                to_raise = exc
                exc = None
                sub = current.throw(to_raise)
            else:
                sub = current.send(val)
            val = None
            if inspect.iscoroutine(sub):
                stack.append(sub)
            else:
                val = sub
        except StopIteration as e:
            stack.pop()
            val = e.value
            exc = None
        except Exception as e:
            stack.pop()
            exc = e
    if exc is not None:
        raise exc
    return val


class AsyncTestMixin:
    """Helper mixin to execute asynchronous coroutines synchronously in unittest."""

    def run_async(self, coro):
        return run_coroutine_sync(coro)


class TestTaskReflectionModel(unittest.TestCase):
    """Unit tests for TaskReflection generation and critique production."""

    def setUp(self) -> None:
        self.module = ReflectionModule()

    def test_produce_critique_for_successful_task(self) -> None:
        steps = [
            StepRecord(
                iteration=1,
                plan_thought="Search web for FastAPI documentation",
                action_tool="web_search",
                action_arguments={"query": "fastapi docs"},
                observation="Found FastAPI quickstart guide",
                reflection="Acquired API documentation",
                success=True,
                duration_ms=45.0,
            ),
            StepRecord(
                iteration=2,
                plan_thought="Synthesize final answer",
                action_tool=None,
                action_arguments={},
                observation="No further tool calls required.",
                reflection="Completed answer formulation",
                success=True,
                duration_ms=10.0,
            ),
        ]

        critique: TaskReflection = self.module.produce_critique(
            goal="Lookup FastAPI documentation",
            success=True,
            steps=steps,
            duration_seconds=0.055,
            final_answer="FastAPI documentation located.",
        )

        self.assertTrue(critique.success)
        self.assertEqual(critique.task_type, "information_retrieval")
        self.assertGreater(len(critique.what_worked), 0)
        self.assertEqual(len(critique.what_failed), 0)
        self.assertIsNone(critique.root_cause)
        self.assertIn("verified action", critique.concrete_lesson)
        self.assertIn("web", critique.tags)

    def test_produce_critique_for_failed_or_rejected_task(self) -> None:
        steps = [
            StepRecord(
                iteration=1,
                plan_thought="Attempting to write system file",
                action_tool="write_file",
                action_arguments={"path": "/etc/root.conf", "content": "malicious"},
                observation="Action rejected: Human operator denied execution permission.",
                reflection="Action blocked by policy.",
                success=False,
                rejected_by_human=True,
                duration_ms=5.0,
            )
        ]

        critique: TaskReflection = self.module.produce_critique(
            goal="Write to protected root configuration",
            success=False,
            steps=steps,
            duration_seconds=0.005,
            error_message="Human operator rejected write_file.",
        )

        self.assertFalse(critique.success)
        self.assertEqual(critique.task_type, "file_operations")
        self.assertGreater(len(critique.what_failed), 0)
        self.assertIsNotNone(critique.root_cause)
        self.assertIn("Action required elevated privileges", critique.root_cause)
        self.assertIn("avoid root cause", critique.concrete_lesson)
        self.assertIn("human_rejection", critique.tags)


class TestLessonsVectorStore(AsyncTestMixin, unittest.TestCase):
    """Unit tests for the dedicated 'lessons' vector DB collection."""

    def setUp(self) -> None:
        # Use local in-memory fallback for test isolation
        self.store = LessonsVectorStore(qdrant_url=None, vector_dim=128)

    def test_store_and_retrieve_lesson(self) -> None:
        reflection = TaskReflection(
            goal="Execute isolated Python math script",
            task_type="code_execution",
            success=True,
            what_worked=["Tool 'run_python_in_sandbox' executed cleanly"],
            what_failed=[],
            concrete_lesson="Math computations in sandbox run fast when code avoids heavy imports.",
            tags=["code", "python", "sandbox", "math"],
            iterations_taken=1,
            duration_seconds=0.12,
        )

        lesson_id = self.run_async(self.store.store_lesson(reflection))
        self.assertEqual(lesson_id, reflection.reflection_id)
        self.assertEqual(self.run_async(self.store.count()), 1)

        # Retrieve matching lesson by semantic query
        results: list[LessonRecord] = self.run_async(
            self.store.retrieve_top_lessons(
                query="Python math execution in sandbox",
                task_type="code_execution",
                limit=2,
            )
        )
        self.assertGreaterEqual(len(results), 1)
        top = results[0]
        self.assertEqual(top.lesson_id, reflection.reflection_id)
        self.assertIn("Math computations in sandbox", top.concrete_lesson)
        self.assertIn("sandbox", top.tags)
        self.assertGreater(top.score, 0.60)


class TestTaskImprovementTracker(unittest.TestCase):
    """Unit tests for tracking longitudinal improvement on repeated task types."""

    def setUp(self) -> None:
        self.tracker = TaskImprovementTracker()

    def test_single_attempt_baseline(self) -> None:
        self.tracker.record_attempt(
            task_type="code_execution",
            success=False,
            iterations=5,
            duration_seconds=10.0,
            goal="Write quicksort algorithm",
        )
        metric = self.tracker.compute_metric("code_execution")
        self.assertEqual(metric.total_attempts, 1)
        self.assertEqual(metric.overall_success_rate, 0.0)
        self.assertFalse(metric.has_improved)
        self.assertIn("1 baseline attempt", metric.summary)

    def test_repeated_attempts_show_verified_improvement(self) -> None:
        # Initial attempts (Half 1): Slower, more iterations, partial failure
        self.tracker.record_attempt("file_operations", success=False, iterations=4, duration_seconds=5.0)
        self.tracker.record_attempt("file_operations", success=True, iterations=3, duration_seconds=4.0)

        # Recent attempts (Half 2): Faster, fewer iterations, 100% success
        self.tracker.record_attempt("file_operations", success=True, iterations=1, duration_seconds=1.2)
        self.tracker.record_attempt("file_operations", success=True, iterations=1, duration_seconds=0.9)

        metric: TaskImprovementMetric = self.tracker.compute_metric("file_operations")

        self.assertEqual(metric.total_attempts, 4)
        # Success rate should have increased from 0.50 to 1.00
        self.assertGreater(metric.recent_success_rate, metric.initial_success_rate)
        self.assertGreater(metric.success_rate_delta, 0.0)

        # Iterations should have decreased from 3.5 to 1.0
        self.assertLess(metric.recent_avg_iterations, metric.initial_avg_iterations)
        self.assertLess(metric.iterations_delta, 0.0)

        # Duration should have decreased from 4.5s to ~1.05s
        self.assertLess(metric.recent_avg_duration, metric.initial_avg_duration)
        self.assertLess(metric.duration_delta, 0.0)

        # Has improved must be True
        self.assertTrue(metric.has_improved)
        self.assertIn("verified improvement", metric.summary)


class TestAgentLoopReflectionIntegration(AsyncTestMixin, unittest.TestCase):
    """Unit tests for AgentLoop pre-task lesson prompt injection and post-task self-critique."""

    def setUp(self) -> None:
        self.memory = MemoryManager(data_dir=":memory:", qdrant_url=None)
        self.tools = ToolRegistry()
        self.provider = MockLLMProvider()
        self.reflection_module = ReflectionModule(qdrant_url=None)

    def test_pre_task_lesson_retrieval_and_post_task_critique(self) -> None:
        # 1. Seed a lesson in the dedicated 'lessons' vector collection
        seed_reflection = TaskReflection(
            goal="Read sample file configuration",
            task_type="file_operations",
            success=True,
            what_worked=["Checked file existence before read"],
            what_failed=[],
            concrete_lesson="Always verify file existence before invoking read_file.",
            tags=["file", "read", "filesystem"],
            iterations_taken=1,
            duration_seconds=0.08,
        )
        self.run_async(self.reflection_module.lessons_store.store_lesson(seed_reflection))

        # 2. Queue agent response to finish task
        self.provider.queue_response(
            LLMResponse(
                thought="Applying past lesson to read file safely.",
                content="File configuration verified successfully.",
                finish_reason="stop",
            )
        )

        agent = AgentLoop(
            provider=self.provider,
            memory=self.memory,
            tools=self.tools,
            reflection_module=self.reflection_module,
            max_iterations=3,
        )

        state: AgentLoopState = self.run_async(
            agent.run(goal="Read sample file configuration")
        )

        # Verify pre-task lessons were retrieved from 'lessons' collection
        self.assertGreaterEqual(len(state.retrieved_lessons), 1)
        top_lesson = state.retrieved_lessons[0]
        self.assertEqual(top_lesson.task_type, "file_operations")
        self.assertIn("Always verify file existence", top_lesson.concrete_lesson)

        # Verify post-task structured self-critique was produced and attached
        self.assertIsNotNone(state.reflection)
        self.assertTrue(state.reflection.success)
        self.assertEqual(state.reflection.task_type, "file_operations")
        self.assertIn("verified action", state.reflection.concrete_lesson)

        # Verify improvement tracker was updated
        self.assertIsNotNone(state.improvement_metric)
        self.assertEqual(state.improvement_metric.task_type, "file_operations")
        self.assertGreaterEqual(state.improvement_metric.total_attempts, 1)

        # Verify lesson count in store increased to 2
        count = self.run_async(self.reflection_module.lessons_store.count())
        self.assertEqual(count, 2)


if __name__ == "__main__":
    unittest.main()
