from __future__ import annotations

import abc
import asyncio
import time
from typing import Any, Dict, Optional
import jsonschema

from backend.app.registry.manifest import ToolManifest


class ToolExecutionError(Exception):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class ToolTimeoutError(ToolExecutionError):
    pass


class ToolValidationError(ToolExecutionError):
    pass


class ToolAdapter(abc.ABC):
    """Abstract Base Class for all tool invocation adapters."""

    @abc.abstractmethod
    async def _invoke(
        self,
        manifest: ToolManifest,
        inputs: Dict[str, Any],
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Concrete invocation logic implemented by specific adapters."""
        raise NotImplementedError

    def validate_inputs(self, manifest: ToolManifest, inputs: Dict[str, Any]) -> None:
        if manifest.input_schema:
            try:
                jsonschema.validate(instance=inputs, schema=manifest.input_schema)
            except jsonschema.ValidationError as err:
                raise ToolValidationError(
                    f"Tool '{manifest.id}' input schema validation failed: {err.message}",
                    {"schema_error": err.message, "path": list(err.path)},
                ) from err

    def validate_outputs(self, manifest: ToolManifest, outputs: Dict[str, Any]) -> None:
        if manifest.output_schema:
            try:
                jsonschema.validate(instance=outputs, schema=manifest.output_schema)
            except jsonschema.ValidationError as err:
                raise ToolValidationError(
                    f"Tool '{manifest.id}' output schema validation failed: {err.message}",
                    {"schema_error": err.message, "path": list(err.path)},
                ) from err

    async def execute(
        self,
        manifest: ToolManifest,
        inputs: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Executes the tool with schema validation, timeouts, and latency tracking."""
        ctx = context or {}
        self.validate_inputs(manifest, inputs)

        start_time = time.perf_counter()
        timeout = float(ctx.get("timeout_override") or manifest.timeout or 30.0)

        try:
            raw_output = await asyncio.wait_for(
                self._invoke(manifest, inputs, ctx),
                timeout=timeout,
            )
        except asyncio.TimeoutError as err:
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            raise ToolTimeoutError(
                f"Tool '{manifest.id}' timed out after {timeout:.2f}s ({duration_ms:.1f}ms elapsed)",
                {"timeout": timeout, "duration_ms": duration_ms},
            ) from err
        except ToolExecutionError:
            raise
        except Exception as exc:
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            raise ToolExecutionError(
                f"Tool '{manifest.id}' execution failed: {str(exc)}",
                {"exception": str(exc), "duration_ms": duration_ms},
            ) from exc

        duration_ms = (time.perf_counter() - start_time) * 1000.0
        self.validate_outputs(manifest, raw_output)
        return raw_output
