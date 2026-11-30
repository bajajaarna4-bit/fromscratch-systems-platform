"""Sandbox execution runner for testing and invoking skills with subprocess isolation."""

import json
import logging
import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from app.skills.models import SkillExecutionResult, SkillTestResult

logger = logging.getLogger("selflearner.skills.sandbox")


class SkillSandboxRunner:
    """Harness that runs skill unit tests and isolated executions inside the sandbox environment."""

    def __init__(self, runner_fn: Optional[Callable[[str, int], Dict[str, Any]]] = None) -> None:
        if runner_fn is not None:
            self._execute_code = runner_fn
        else:
            self._execute_code = self._resolve_sandbox_executor()

    def _resolve_sandbox_executor(self) -> Callable[[str, int], Dict[str, Any]]:
        """Resolve the sandbox execute_code function from sandbox.runner."""
        try:
            from sandbox.runner import execute_code
            return execute_code
        except ImportError:
            try:
                import sys
                backend_dir = Path(__file__).resolve().parents[2]
                sandbox_dir = backend_dir.parent / "sandbox"
                if str(sandbox_dir) not in sys.path:
                    sys.path.insert(0, str(sandbox_dir))
                from runner import execute_code
                return execute_code
            except Exception as e:
                logger.warning(f"Could not import sandbox.runner: {e}. Using fallback runner.")
                return self._fallback_runner

    def _fallback_runner(self, code: str, timeout_seconds: int = 30) -> Dict[str, Any]:
        """In-process isolated exec fallback when sandbox harness is unavailable."""
        import sys
        import io
        import contextlib

        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        start = time.perf_counter()
        success = True
        exit_code = 0

        globals_dict: Dict[str, Any] = {"__name__": "__main__"}
        try:
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                exec(code, globals_dict)
        except SystemExit as se:
            exit_code = int(se.code) if se.code is not None else 0
            success = (exit_code == 0)
        except Exception as exc:
            success = False
            exit_code = 1
            stderr_buf.write(f"Execution Error: {exc}\n")

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        return {
            "success": success,
            "exit_code": exit_code,
            "stdout": stdout_buf.getvalue(),
            "stderr": stderr_buf.getvalue(),
            "duration_ms": duration_ms,
            "timed_out": False,
        }

    def run_skill_tests(self, code: str, tests: str, timeout_seconds: int = 30) -> SkillTestResult:
        """Run a skill's unit tests in the sandbox. Tests must pass before saving/promoting a skill."""
        # Assemble harness script
        test_harness = f"""# --- SKILL IMPLEMENTATION ---
{code.strip()}

# --- SKILL UNIT TESTS ---
{tests.strip()}

# --- TEST DISCOVERY & EXECUTION RUNNER ---
if __name__ == '__main__':
    import unittest
    import sys
    
    test_cases = [
        cls for cls in list(globals().values())
        if isinstance(cls, type) and issubclass(cls, unittest.TestCase)
    ]
    if test_cases:
        suite = unittest.TestSuite()
        loader = unittest.TestLoader()
        for tc in test_cases:
            suite.addTests(loader.loadTestsFromTestCase(tc))
        runner = unittest.TextTestRunner(verbosity=2, stream=sys.stderr)
        res = runner.run(suite)
        if not res.wasSuccessful():
            sys.exit(1)
        else:
            print(f"PASS: Executed {{res.testsRun}} tests successfully.")
            sys.exit(0)
    else:
        # If no unittest.TestCase classes were declared, assert code ran without exception
        print("PASS: Direct assertions passed.")
        sys.exit(0)
"""
        raw_res = self._execute_code(test_harness, timeout_seconds)

        stdout = raw_res.get("stdout", "")
        stderr = raw_res.get("stderr", "")
        exit_code = raw_res.get("exit_code", 1)
        duration_ms = raw_res.get("duration_ms", 0.0)
        timed_out = raw_res.get("timed_out", False)

        passed = (raw_res.get("success", False) is True) and (exit_code == 0) and not timed_out
        error_msg = None
        if not passed:
            if timed_out:
                error_msg = f"Skill tests timed out after {timeout_seconds} seconds."
            else:
                error_msg = stderr.strip() or stdout.strip() or f"Tests failed with exit code {exit_code}."

        logger.info(f"Skill tests completed: passed={passed}, exit_code={exit_code}, duration={duration_ms}ms")
        return SkillTestResult(
            passed=passed,
            exit_code=exit_code,
            stdout=stdout,
            stderr=stderr,
            duration_ms=duration_ms,
            error_message=error_msg,
        )

    def execute_skill(
        self,
        code: str,
        inputs: Dict[str, Any],
        skill_name: str = "skill",
        timeout_seconds: int = 30,
    ) -> SkillExecutionResult:
        """Execute a verified skill inside the sandbox with structured input/output JSON passing."""
        inputs_json = json.dumps(inputs)
        runner_script = f"""# --- SKILL IMPLEMENTATION ---
{code.strip()}

# --- EXECUTION HARNESS ---
if __name__ == '__main__':
    import json
    import sys

    raw_inputs = json.loads({json.dumps(inputs_json)})
    result = None

    try:
        if 'execute' in globals() and callable(globals()['execute']):
            result = globals()['execute'](raw_inputs)
        elif '{skill_name}' in globals() and callable(globals()['{skill_name}']):
            func = globals()['{skill_name}']
            if isinstance(raw_inputs, dict):
                result = func(**raw_inputs)
            else:
                result = func(raw_inputs)
        else:
            raise RuntimeError("No callable entrypoint 'execute' or '{skill_name}' found.")

        print("__SKILL_OUT_START__")
        print(json.dumps(result))
        print("__SKILL_OUT_END__")
    except Exception as exc:
        print(f"RUNTIME_ERROR: {{str(exc)}}", file=sys.stderr)
        sys.exit(1)
"""
        raw_res = self._execute_code(runner_script, timeout_seconds)
        stdout = raw_res.get("stdout", "")
        stderr = raw_res.get("stderr", "")
        exit_code = raw_res.get("exit_code", 1)
        duration_ms = raw_res.get("duration_ms", 0.0)

        if exit_code != 0 or not raw_res.get("success", False):
            return SkillExecutionResult(
                success=False,
                output=None,
                error=stderr.strip() or f"Execution failed with exit code {exit_code}",
                duration_ms=duration_ms,
            )

        # Extract output between delimiters
        if "__SKILL_OUT_START__" in stdout and "__SKILL_OUT_END__" in stdout:
            try:
                payload = stdout.split("__SKILL_OUT_START__")[1].split("__SKILL_OUT_END__")[0].strip()
                parsed = json.loads(payload)
                return SkillExecutionResult(
                    success=True,
                    output=parsed,
                    error=None,
                    duration_ms=duration_ms,
                )
            except Exception as e:
                return SkillExecutionResult(
                    success=False,
                    output=None,
                    error=f"Failed to parse skill output JSON: {e}",
                    duration_ms=duration_ms,
                )

        return SkillExecutionResult(
            success=True,
            output=stdout.strip(),
            error=None,
            duration_ms=duration_ms,
        )
