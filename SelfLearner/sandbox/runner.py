#!/usr/bin/env python3
"""Isolated code execution runner harness for SelfLearner sandbox."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict


def execute_code(code: str, timeout_seconds: int = 30) -> Dict[str, Any]:
    """Execute code string inside a temporary file with subprocess isolation and timeout."""
    start_time = time.perf_counter()

    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, dir="/sandbox/workspace" if os.path.exists("/sandbox/workspace") else None) as tmp:
        tmp.write(code)
        tmp_path = tmp.name

    try:
        process = subprocess.run(
            [sys.executable, tmp_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout_seconds,
        )
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return {
            "success": process.returncode == 0,
            "exit_code": process.returncode,
            "stdout": process.stdout,
            "stderr": process.stderr,
            "duration_ms": duration_ms,
            "timed_out": False,
        }
    except subprocess.TimeoutExpired as exc:
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return {
            "success": False,
            "exit_code": -1,
            "stdout": exc.stdout if isinstance(exc.stdout, str) else "",
            "stderr": f"Execution timed out after {timeout_seconds} seconds",
            "duration_ms": duration_ms,
            "timed_out": True,
        }
    except Exception as exc:
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return {
            "success": False,
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Sandbox runner error: {str(exc)}",
            "duration_ms": duration_ms,
            "timed_out": False,
        }
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def main() -> None:
    parser = argparse.ArgumentParser(description="SelfLearner Sandbox Runner")
    parser.add_argument("--code", type=str, help="Python code string to execute")
    parser.add_argument("--file", type=str, help="Path to Python script to execute")
    parser.add_argument("--timeout", type=int, default=30, help="Execution timeout in seconds")
    parser.add_argument("--json", action="store_true", help="Output result as structured JSON")

    args = parser.parse_args()

    code_to_run = ""
    if args.code:
        code_to_run = args.code
    elif args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            code_to_run = f.read()
    elif not sys.stdin.isatty():
        input_data = sys.stdin.read()
        try:
            parsed = json.loads(input_data)
            code_to_run = parsed.get("code", "")
            if "timeout" in parsed:
                args.timeout = int(parsed["timeout"])
        except json.JSONDecodeError:
            code_to_run = input_data
    else:
        parser.print_help()
        sys.exit(1)

    result = execute_code(code_to_run, timeout_seconds=args.timeout)

    if args.json or not sys.stdin.isatty():
        print(json.dumps(result, indent=2))
    else:
        if result["stdout"]:
            print(result["stdout"], end="")
        if result["stderr"]:
            print(result["stderr"], file=sys.stderr, end="")
        sys.exit(result["exit_code"] if result["exit_code"] != -1 else 1)


if __name__ == "__main__":
    main()
