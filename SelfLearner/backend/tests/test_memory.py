import inspect
import sys
import unittest
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.memory.episodic import EpisodicMemory, EpisodicTask
from app.memory.manager import MemoryManager, RetrievalBundle, StoreResult
from app.memory.semantic import SemanticMemory, SemanticRecord, cosine_similarity, generate_deterministic_embedding
from app.memory.short_term import ShortTermMemory, estimate_tokens


def run_coroutine_sync(coro):
    """Reliable coroutine trampoline runner executing async functions synchronously.
    
    Prevents event-loop thread deadlocks on non-standard host Python runtimes while
    exercising full async execution paths and exception propagation.
    """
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


class TestShortTermMemory(unittest.TestCase):
    """Unit tests for Tier 1: Short-term conversation & task context memory."""

    def setUp(self) -> None:
        self.memory = ShortTermMemory(max_tokens=25, prune_ratio=0.5)

    def test_add_items(self) -> None:
        item = self.memory.add(role="user", content="Hello agent!")
        self.assertEqual(len(self.memory.items), 1)
        self.assertEqual(item.role, "user")
        self.assertEqual(item.content, "Hello agent!")
        self.assertGreater(item.tokens, 0)

    def test_token_limit_and_automatic_summarization(self) -> None:
        # Add a dialogue message
        self.memory.add(role="user", content="Initial task request")
        self.memory.add(role="assistant", content="Acknowledged request")
        self.assertIsNone(self.memory.summary_prefix)

        # Add a longer message that breaches max_tokens=25
        large_content = (
            "This is a longer message detailing specific instructions, requirements, "
            "and constraints that will exceed the remaining token capacity and trigger summarization."
        )
        self.memory.add(role="user", content=large_content)

        # Verify summarization was triggered
        self.assertIsNotNone(self.memory.summary_prefix)
        self.assertIn("Previous Context Summary", self.memory.summary_prefix)

        # Context output should include system summary followed by active items
        context = self.memory.get_context()
        self.assertTrue(any(c.get("is_summary") for c in context))

    def test_forget_item(self) -> None:
        item1 = self.memory.add(role="user", content="Note 1")
        item2 = self.memory.add(role="user", content="Note 2")
        self.assertEqual(len(self.memory.items), 2)

        deleted = self.memory.forget(item1.id)
        self.assertTrue(deleted)
        self.assertEqual(len(self.memory.items), 1)
        self.assertEqual(self.memory.items[0].id, item2.id)

    def test_clear(self) -> None:
        self.memory.add(role="user", content="Test clear")
        self.memory.clear()
        self.assertEqual(len(self.memory.items), 0)
        self.assertIsNone(self.memory.summary_prefix)
        self.assertEqual(self.memory.current_tokens, 0)


class TestSemanticMemory(AsyncTestMixin, unittest.TestCase):
    """Unit tests for Tier 2: Long-term semantic vector memory."""

    def setUp(self) -> None:
        self.memory = SemanticMemory(qdrant_url=None, vector_dim=128)

    def test_embedding_and_similarity(self) -> None:
        v1 = generate_deterministic_embedding("python fastapi backend agent", dim=128)
        v2 = generate_deterministic_embedding("python fastapi backend service", dim=128)
        v3 = generate_deterministic_embedding("delicious chocolate cake recipe", dim=128)

        sim_related = cosine_similarity(v1, v2)
        sim_unrelated = cosine_similarity(v1, v3)

        self.assertGreater(sim_related, 0.70)
        self.assertLess(sim_unrelated, 0.35)

    def test_add_and_retrieve_semantic_record(self) -> None:
        record = self.run_async(
            self.memory.add(
                content="FastAPI uses Pydantic for request validation.",
                source="documentation",
                confidence_score=0.98,
                metadata={"topic": "api_framework"},
            )
        )
        self.assertEqual(record.source, "documentation")
        self.assertEqual(record.confidence_score, 0.98)
        self.assertEqual(record.metadata["topic"], "api_framework")

        # Similarity search
        results = self.run_async(
            self.memory.search(query="Pydantic validation in FastAPI", limit=2)
        )
        self.assertGreaterEqual(len(results), 1)
        top = results[0]
        self.assertEqual(top.record.id, record.id)
        self.assertGreater(top.score, 0.60)

    def test_delete_record(self) -> None:
        record = self.run_async(
            self.memory.add(content="Temporary memory to delete")
        )
        self.assertEqual(self.run_async(self.memory.count()), 1)

        deleted = self.run_async(self.memory.delete(record.id))
        self.assertTrue(deleted)
        self.assertEqual(self.run_async(self.memory.count()), 0)


class TestEpisodicMemory(unittest.TestCase):
    """Unit tests for Tier 3: Episodic SQLite task execution logging."""

    def setUp(self) -> None:
        self.memory = EpisodicMemory(db_path=":memory:")

    def tearDown(self) -> None:
        self.memory.close()

    def test_log_and_get_task(self) -> None:
        task = self.memory.log_task(
            goal="Scaffold Docker compose",
            steps_taken=["Create Dockerfile", "Write compose file", "Test build"],
            outcome="success",
            duration=3.14,
            metadata={"environment": "test"},
        )
        self.assertIsNotNone(task.task_id)
        self.assertEqual(task.outcome, "success")
        self.assertEqual(task.duration, 3.14)

        fetched = self.memory.get_task(task.task_id)
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.goal, "Scaffold Docker compose")
        self.assertEqual(len(fetched.steps_taken), 3)

    def test_search_and_filter_tasks(self) -> None:
        self.memory.log_task(
            goal="Build backend Docker container",
            steps_taken=["pip install"],
            outcome="success",
            duration=2.0,
        )
        self.memory.log_task(
            goal="Build frontend Docker container",
            steps_taken=["npm build"],
            outcome="fail",
            error_messages="Node syntax error",
            duration=1.5,
        )

        # Search matching 'Docker'
        docker_tasks = self.memory.search_tasks("Docker")
        self.assertEqual(len(docker_tasks), 2)

        # Filter by outcome
        failed_tasks = self.memory.list_tasks(outcome="fail")
        self.assertEqual(len(failed_tasks), 1)
        self.assertEqual(failed_tasks[0].error_messages, "Node syntax error")

        # Success rate
        self.assertEqual(self.memory.get_success_rate(), 0.5)

    def test_delete_task(self) -> None:
        task = self.memory.log_task(
            goal="Task to delete",
            steps_taken=[],
            outcome="success",
            duration=0.5,
        )
        deleted = self.memory.delete_task(task.task_id)
        self.assertTrue(deleted)
        self.assertIsNone(self.memory.get_task(task.task_id))


class TestMemoryManager(AsyncTestMixin, unittest.TestCase):
    """Unit tests for MemoryManager coordinating all three tiers."""

    def setUp(self) -> None:
        self.short_term = ShortTermMemory(max_tokens=100)
        self.semantic = SemanticMemory(qdrant_url=None, vector_dim=128)
        self.episodic = EpisodicMemory(db_path=":memory:")
        self.manager = MemoryManager(
            short_term=self.short_term,
            semantic=self.semantic,
            episodic=self.episodic,
            data_dir=":memory:",
            qdrant_url=None,
        )

    def tearDown(self) -> None:
        self.episodic.close()

    def test_store_short_term(self) -> None:
        res = self.run_async(
            self.manager.store(
                content="User prompt for next action",
                tier="short_term",
                role="user",
            )
        )
        self.assertEqual(res.tier, "short_term")
        self.assertEqual(len(self.manager.short_term.items), 1)

    def test_store_semantic(self) -> None:
        res = self.run_async(
            self.manager.store(
                content="Autonomous agents require evaluation loops to self-improve.",
                tier="semantic",
                source="research_paper",
                confidence_score=0.95,
            )
        )
        self.assertEqual(res.tier, "semantic")
        self.assertEqual(self.run_async(self.manager.semantic.count()), 1)

    def test_store_episodic(self) -> None:
        res = self.run_async(
            self.manager.store(
                tier="episodic",
                goal="Run pytest suite",
                steps_taken=["Collect tests", "Execute 5 passed"],
                outcome="success",
                duration=1.85,
            )
        )
        self.assertEqual(res.tier, "episodic")
        self.assertEqual(self.manager.episodic.count(), 1)

    def test_retrieve_across_tiers(self) -> None:
        # Seed short-term
        self.run_async(self.manager.store(content="Focusing on FastAPI endpoints", tier="short_term"))

        # Seed semantic
        self.run_async(
            self.manager.store(
                content="FastAPI endpoints use async def for concurrent request handling.",
                tier="semantic",
                confidence_score=0.92,
            )
        )

        # Seed episodic
        self.run_async(
            self.manager.store(
                tier="episodic",
                goal="Configure FastAPI CORS middleware",
                steps_taken=["Add CORSMiddleware"],
                outcome="success",
                duration=0.8,
            )
        )

        # Retrieve with query 'FastAPI'
        bundle: RetrievalBundle = self.run_async(
            self.manager.retrieve(query="FastAPI", k=3)
        )
        self.assertGreaterEqual(len(bundle.semantic_results), 1)
        self.assertGreaterEqual(len(bundle.episodic_results), 1)
        self.assertGreaterEqual(len(bundle.short_term_context), 1)

    def test_forget_across_tiers(self) -> None:
        res_sem = self.run_async(
            self.manager.store(content="Target to forget in semantic", tier="semantic")
        )
        res_epi = self.run_async(
            self.manager.store(goal="Target to forget in episodic", tier="episodic", outcome="success")
        )

        # Forget semantic
        deleted_sem = self.run_async(self.manager.forget(res_sem.id, tier="semantic"))
        self.assertTrue(deleted_sem)
        self.assertEqual(self.run_async(self.manager.semantic.count()), 0)

        # Forget episodic
        deleted_epi = self.run_async(self.manager.forget(res_epi.id, tier="episodic"))
        self.assertTrue(deleted_epi)
        self.assertEqual(self.manager.episodic.count(), 0)

    def test_consolidate_merges_duplicates_and_promotes_episodic(self) -> None:
        # Store two near-duplicate semantic entries
        self.run_async(
            self.manager.store(
                content="FastAPI route handlers can be declared with async def.",
                tier="semantic",
                confidence_score=0.85,
            )
        )
        self.run_async(
            self.manager.store(
                content="FastAPI route handlers are declared with async def.",
                tier="semantic",
                confidence_score=0.95,
            )
        )
        self.assertEqual(self.run_async(self.manager.semantic.count()), 2)

        # Store an episodic task to be consolidated
        self.run_async(
            self.manager.store(
                tier="episodic",
                goal="Create SQLite episodic database",
                steps_taken=["Connect to sqlite3", "Execute CREATE TABLE"],
                outcome="success",
                duration=0.5,
            )
        )

        # Run consolidation with similarity threshold = 0.85
        report = self.run_async(
            self.manager.consolidate(similarity_threshold=0.85, episodic_to_semantic=True)
        )

        # Verify duplicate was merged
        self.assertGreaterEqual(report.duplicates_merged, 1)

        # Verify episodic task was promoted into semantic memory
        self.assertGreaterEqual(report.episodic_consolidated, 1)
        self.assertGreater(len(report.details), 0)


if __name__ == "__main__":
    unittest.main()
