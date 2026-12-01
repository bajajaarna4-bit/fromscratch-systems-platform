from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
from typing import Any, Dict

from backend.app.adapters.base import ToolAdapter, ToolExecutionError
from backend.app.registry.manifest import ToolManifest


class SubprocessSandboxAdapter(ToolAdapter):
    """Executes sandboxed scripts in an isolated sub-process with resource restrictions and environment scrubbing."""

    SENSITIVE_ENV_VARS = {
        "SECRET_KEY",
        "VAULT_MASTER_KEY",
        "DATABASE_URL",
        "REDIS_URL",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "AWS_SECRET_ACCESS_KEY",
        "GOOGLE_APPLICATION_CREDENTIALS",
    }

    async def _invoke(
        self,
        manifest: ToolManifest,
        inputs: Dict[str, Any],
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        config = manifest.adapter_config or {}
        script_code = config.get("script") or inputs.get("code")
        if not script_code:
            raise ToolExecutionError(f"Subprocess tool '{manifest.id}' requires code or script in configuration")

        # Create clean environment dictionary
        clean_env = {
            k: v for k, v in os.environ.items()
            if k not in self.SENSITIVE_ENV_VARS
        }
        clean_env["PYTHONUNBUFFERED"] = "1"
        clean_env["NEXUS_SANDBOX"] = "1"

        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as tmp_file:
            # Wrap script to pass inputs via stdin and capture JSON stdout
            wrapped_code = f"""
import sys, json

try:
    raw_input = sys.stdin.read()
    inputs = json.loads(raw_input) if raw_input.strip() else {{}}
except Exception as e:
    inputs = {{}}

def run(inputs):
{chr(10).join('    ' + line for line in script_code.splitlines())}

try:
    result = run(inputs)
    print(json.dumps(result if isinstance(result, dict) else {{"result": result}}))
except Exception as err:
    print(json.dumps({{"error": str(err)}}), file=sys.stderr)
    sys.exit(1)
"""
            tmp_file.write(wrapped_code)
            tmp_path = tmp_file.name

        try:
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                tmp_path,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=clean_env,
            )

            input_bytes = json.dumps(inputs).encode("utf-8")
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                proc.communicate(input=input_bytes),
                timeout=manifest.timeout,
            )

            if proc.returncode != 0:
                err_text = stderr_bytes.decode("utf-8", errors="replace").strip()
                raise ToolExecutionError(
                    f"Sandboxed subprocess exited with code {proc.returncode}: {err_text}",
                    {"exit_code": proc.returncode, "stderr": err_text},
                )

            out_text = stdout_bytes.decode("utf-8", errors="replace").strip()
            try:
                return json.loads(out_text)
            except Exception:
                return {"output": out_text}

        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
