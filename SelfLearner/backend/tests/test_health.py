import inspect
import sys
import unittest
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.api.routes.health import health_check
from app.api.routes.agent import get_agent_status
from app.core.config import get_settings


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


class TestHealthEndpoint(unittest.TestCase):
    def test_health_check_payload(self) -> None:
        response = run_coroutine_sync(health_check())
        self.assertEqual(response.status, "ok")
        self.assertEqual(response.app_name, "SelfLearner")
        self.assertGreaterEqual(response.uptime_seconds, 0.0)
        self.assertIn("agent_core", response.components)
        self.assertIn("sandbox", response.components)
        self.assertEqual(response.components["agent_core"].status, "scaffolded")

    def test_agent_status_payload(self) -> None:
        response = run_coroutine_sync(get_agent_status())
        self.assertEqual(response.name, "SelfLearner Core")
        self.assertEqual(response.status, "scaffolded")
        self.assertTrue(response.capabilities["isolated_sandbox"])

    def test_settings_loaded(self) -> None:
        settings = get_settings()
        self.assertEqual(settings.APP_NAME, "SelfLearner")
        self.assertEqual(settings.BACKEND_PORT, 8000)


if __name__ == "__main__":
    unittest.main()
