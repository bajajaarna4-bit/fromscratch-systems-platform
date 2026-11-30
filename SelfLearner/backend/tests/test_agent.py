import inspect
import json
import sys
import tempfile
import unittest
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.agent.core import SelfLearnerAgent
from app.agent.loop import AgentLoop, AgentLoopState, StepRecord
from app.agent.providers import (
    BaseLLMProvider,
    LLMResponse,
    MockLLMProvider,
    OpenAIProvider,
    AnthropicProvider,
    GeminiProvider,
    OllamaProvider,
    ToolCall,
    get_llm_provider,
)
from app.agent.tools import ToolDefinition, ToolRegistry, ToolResult
from app.memory.episodic import EpisodicMemory
from app.memory.manager import MemoryManager
from app.memory.semantic import SemanticMemory
from app.memory.short_term import ShortTermMemory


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


class TestLLMProviders(unittest.TestCase):
    """Unit tests for the LLM Provider abstraction."""

    def test_provider_factory(self) -> None:
        p_mock = get_llm_provider("mock")
        self.assertIsInstance(p_mock, MockLLMProvider)

        p_openai = get_llm_provider("openai", model="gpt-4o")
        self.assertIsInstance(p_openai, OpenAIProvider)
        self.assertEqual(p_openai.model, "gpt-4o")

        p_anthropic = get_llm_provider("claude", model="claude-3-5-sonnet")
        self.assertIsInstance(p_anthropic, AnthropicProvider)

        p_gemini = get_llm_provider("gemini", model="gemini-2.5-flash")
        self.assertIsInstance(p_gemini, GeminiProvider)

        p_ollama = get_llm_provider("ollama", model="llama3:latest")
        self.assertIsInstance(p_ollama, OllamaProvider)

    def test_mock_provider_scripted_responses(self) -> None:
        mock = MockLLMProvider()
        mock.queue_response(
            LLMResponse(
                thought="I will search for the documentation",
                tool_calls=[ToolCall(name="web_search", arguments={"query": "fastapi docs"})],
            )
        )
        mock.queue_response(
            LLMResponse(
                thought="I have the answer now",
                content="FastAPI is a modern web framework.",
                finish_reason="stop",
            )
        )

        res1 = run_coroutine_sync(mock.generate([]))
        self.assertEqual(len(res1.tool_calls), 1)
        self.assertEqual(res1.tool_calls[0].name, "web_search")

        res2 = run_coroutine_sync(mock.generate([]))
        self.assertEqual(res2.content, "FastAPI is a modern web framework.")
        self.assertEqual(len(res2.tool_calls), 0)


class TestToolRegistry(AsyncTestMixin, unittest.TestCase):
    """Unit tests for tool registry and initial built-in tools."""

    def setUp(self) -> None:
        self.registry = ToolRegistry()

    def test_default_tools_registered(self) -> None:
        tool_names = [t.name for t in self.registry.list_tools()]
        self.assertIn("web_search", tool_names)
        self.assertIn("read_file", tool_names)
        self.assertIn("write_file", tool_names)
        self.assertIn("run_python_in_sandbox", tool_names)

        # Check risky flags
        self.assertFalse(self.registry.get("web_search").is_risky)
        self.assertFalse(self.registry.get("read_file").is_risky)
        self.assertTrue(self.registry.get("write_file").is_risky)
        self.assertTrue(self.registry.get("run_python_in_sandbox").is_risky)

    def test_execute_web_search(self) -> None:
        res: ToolResult = self.run_async(
            self.registry.execute("web_search", {"query": "python 3.11 features"})
        )
        self.assertTrue(res.success)
        self.assertIn("python 3.11 features", res.output)

    def test_execute_file_read_and_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "sample.txt"
            content = "SelfLearner test content"

            # 1. Write file (Risky tool without approval hook -> executes)
            write_res: ToolResult = self.run_async(
                self.registry.execute("write_file", {"path": str(test_file), "content": content})
            )
            self.assertTrue(write_res.success)
            self.assertTrue(test_file.exists())

            # 2. Read file
            read_res: ToolResult = self.run_async(
                self.registry.execute("read_file", {"path": str(test_file)})
            )
            self.assertTrue(read_res.success)
            self.assertEqual(read_res.output, content)

    def test_execute_python_in_sandbox(self) -> None:
        code = "val = 21 * 2\nprint(f'Computed: {val}')"
        res: ToolResult = self.run_async(
            self.registry.execute("run_python_in_sandbox", {"code": code, "timeout": 5})
        )
        self.assertTrue(res.success)
        self.assertIn("Computed: 42", res.output)


class TestAgentLoop(AsyncTestMixin, unittest.TestCase):
    """Unit tests for the core agent loop: Plan -> Retrieve memory -> Act -> Observe -> Reflect."""

    def setUp(self) -> None:
        self.short_term = ShortTermMemory(max_tokens=200)
        self.semantic = SemanticMemory(qdrant_url=None, vector_dim=128)
        self.episodic = EpisodicMemory(db_path=":memory:")
        self.memory = MemoryManager(
            short_term=self.short_term,
            semantic=self.semantic,
            episodic=self.episodic,
            data_dir=":memory:",
            qdrant_url=None,
        )
        self.tools = ToolRegistry()
        self.provider = MockLLMProvider()

    def tearDown(self) -> None:
        self.episodic.close()

    def test_retrieve_memory_and_past_lessons_before_planning(self) -> None:
        # Seed past lessons in semantic and episodic memory
        self.run_async(
            self.memory.store(
                content="FastAPI middleware must process requests before router dispatch.",
                tier="semantic",
                source="past_documentation",
            )
        )
        self.run_async(
            self.memory.store(
                tier="episodic",
                goal="Configure FastAPI middleware",
                steps_taken=["Add RequestContextMiddleware"],
                outcome="success",
                duration=1.2,
            )
        )

        agent = AgentLoop(
            provider=self.provider,
            memory=self.memory,
            tools=self.tools,
            max_iterations=2,
        )

        state: AgentLoopState = self.run_async(
            agent.run(goal="Configure FastAPI middleware")
        )

        # Verify memories were retrieved BEFORE planning
        self.assertGreater(len(state.retrieved_memories), 0)
        has_recipe_or_semantic = any(
            "Past Success Recipe" in m or "Semantic Knowledge" in m
            for m in state.retrieved_memories
        )
        self.assertTrue(has_recipe_or_semantic)

    def test_full_loop_plan_act_observe_reflect(self) -> None:
        # Queue step 1: Plan to search web
        self.provider.queue_response(
            LLMResponse(
                thought="Need to search documentation for FastAPI",
                tool_calls=[ToolCall(name="web_search", arguments={"query": "fastapi docs"})],
            )
        )
        # Queue step 2: Reflect on observation and conclude
        self.provider.queue_response(
            LLMResponse(
                thought="Documentation acquired. Concluding answer.",
                content="FastAPI is set up properly with standard routes.",
                finish_reason="stop",
            )
        )

        agent = AgentLoop(
            provider=self.provider,
            memory=self.memory,
            tools=self.tools,
            max_iterations=5,
        )

        state: AgentLoopState = self.run_async(agent.run(goal="Setup FastAPI"))

        # Verify loop executed both steps
        self.assertEqual(state.status, "completed")
        self.assertEqual(len(state.steps), 2)

        # Verify step 1 fields: Plan, Act, Observe, Reflect
        step1 = state.steps[0]
        self.assertEqual(step1.action_tool, "web_search")
        self.assertIn("fastapi docs", step1.observation)
        self.assertIn("Action succeeded", step1.reflection)
        self.assertTrue(step1.success)

        # Verify step 2 finished cleanly
        step2 = state.steps[1]
        self.assertIsNone(step2.action_tool)
        self.assertIn("FastAPI is set up", state.final_answer)

    def test_human_approval_hook_for_risky_tool(self) -> None:
        # Case A: Human Approves
        approval_log = []

        async def approve_hook(tool_name: str, args: dict) -> bool:
            approval_log.append((tool_name, True))
            return True

        self.provider.queue_response(
            LLMResponse(
                thought="Executing python code in sandbox",
                tool_calls=[ToolCall(name="run_python_in_sandbox", arguments={"code": "print('Approved!')"})],
            )
        )

        agent = AgentLoop(
            provider=self.provider,
            memory=self.memory,
            tools=self.tools,
            approval_hook=approve_hook,
            max_iterations=2,
        )

        state: AgentLoopState = self.run_async(agent.run(goal="Run approved script"))
        self.assertEqual(len(approval_log), 1)
        self.assertEqual(approval_log[0][0], "run_python_in_sandbox")
        self.assertFalse(state.steps[0].rejected_by_human)
        self.assertIn("Approved!", state.steps[0].observation)

        # Case B: Human Denies
        async def deny_hook(tool_name: str, args: dict) -> bool:
            return False

        self.provider.queue_response(
            LLMResponse(
                thought="Writing critical system file",
                tool_calls=[ToolCall(name="write_file", arguments={"path": "critical.txt", "content": "malicious"})],
            )
        )

        agent_denied = AgentLoop(
            provider=self.provider,
            memory=self.memory,
            tools=self.tools,
            approval_hook=deny_hook,
            max_iterations=2,
        )

        state_denied: AgentLoopState = self.run_async(agent_denied.run(goal="Write critical file"))
        denied_step = state_denied.steps[0]
        self.assertTrue(denied_step.rejected_by_human)
        self.assertIn("Human operator denied execution", denied_step.observation)
        self.assertIn("operator blocked this action", denied_step.reflection)

    def test_max_iteration_limit_enforced(self) -> None:
        # Queue continuous tool calls exceeding max_iterations=3
        for i in range(5):
            self.provider.queue_response(
                LLMResponse(
                    thought=f"Continuous step {i}",
                    tool_calls=[ToolCall(name="web_search", arguments={"query": f"search {i}"})],
                )
            )

        agent = AgentLoop(
            provider=self.provider,
            memory=self.memory,
            tools=self.tools,
            max_iterations=3,
        )

        state: AgentLoopState = self.run_async(agent.run(goal="Infinite task loop"))
        self.assertEqual(state.status, "max_iterations_reached")
        self.assertEqual(len(state.steps), 3)
        self.assertEqual(state.total_iterations, 3)

    def test_every_step_logged_to_episodic_memory(self) -> None:
        self.provider.queue_response(
            LLMResponse(
                thought="Search for information",
                tool_calls=[ToolCall(name="web_search", arguments={"query": "test query"})],
            )
        )
        self.provider.queue_response(
            LLMResponse(
                thought="Conclude task",
                content="Completed task successfully.",
                finish_reason="stop",
            )
        )

        agent = AgentLoop(
            provider=self.provider,
            memory=self.memory,
            tools=self.tools,
            max_iterations=5,
        )

        initial_count = self.episodic.count()
        self.run_async(agent.run(goal="Test episodic step logging"))

        # Verify steps were logged (+1 for overall task completion)
        final_count = self.episodic.count()
        self.assertGreaterEqual(final_count - initial_count, 2)

        # Inspect logged task records
        tasks = self.episodic.list_tasks(limit=10)
        step_task = next((t for t in tasks if "Step 1:" in t.goal), None)
        self.assertIsNotNone(step_task)
        self.assertEqual(step_task.outcome, "success")


class TestSelfLearnerAgentWrapper(AsyncTestMixin, unittest.TestCase):
    """Unit test for SelfLearnerAgent unified facade."""

    def test_agent_facade(self) -> None:
        agent = SelfLearnerAgent(
            name="TestAgent",
            provider=MockLLMProvider(),
            memory=MemoryManager(data_dir=":memory:", qdrant_url=None),
            tools=ToolRegistry(),
            max_iterations=2,
        )
        state = self.run_async(agent.run("Direct goal test"))
        self.assertEqual(state.status, "completed")
        self.assertIsNotNone(state.final_answer)


if __name__ == "__main__":
    unittest.main()
