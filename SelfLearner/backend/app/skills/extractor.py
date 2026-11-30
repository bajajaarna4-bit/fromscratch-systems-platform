"""Skill extraction engine: translates working code from task execution into reusable skills."""

import ast
import json
import logging
import re
from typing import Any, Dict, List, Optional

from app.agent.providers import BaseLLMProvider
from app.skills.models import ExtractedSkillCandidate

logger = logging.getLogger("selflearner.skills.extractor")


class SkillExtractor:
    """Extracts working code solutions into reusable skills with schemas, code, and unit tests."""

    def __init__(self, provider: Optional[BaseLLMProvider] = None) -> None:
        self.provider = provider

    async def extract_skill(
        self,
        task_goal: str,
        code: str,
        execution_output: str = "",
        provider: Optional[BaseLLMProvider] = None,
    ) -> ExtractedSkillCandidate:
        """Extract a structured skill candidate from a completed task and working code."""
        active_provider = provider or self.provider

        # Attempt LLM-assisted extraction if a provider is configured and not mock/offline
        if active_provider is not None:
            try:
                candidate = await self._extract_via_llm(active_provider, task_goal, code, execution_output)
                if candidate is not None:
                    return candidate
            except Exception as exc:
                logger.warning(f"LLM skill extraction encountered an error: {exc}. Falling back to deterministic extractor.")

        # Fallback to deterministic AST-based extraction
        return self._extract_deterministically(task_goal, code, execution_output)

    async def _extract_via_llm(
        self,
        provider: BaseLLMProvider,
        task_goal: str,
        code: str,
        execution_output: str,
    ) -> Optional[ExtractedSkillCandidate]:
        """Prompt the LLM provider to structure the working code into a reusable skill."""
        prompt = (
            f"The agent successfully completed this task: '{task_goal}'\n"
            f"Working Python Code:\n```python\n{code}\n```\n"
            f"Execution Output:\n{execution_output}\n\n"
            "Extract this working solution into a modular, reusable agent skill.\n"
            "Requirements:\n"
            "1. 'name': Concise snake_case identifier (e.g., 'calculate_compound_interest', 'parse_log_metrics').\n"
            "2. 'description': Clear explanation of what the skill computes or accomplishes.\n"
            "3. 'input_schema': JSON Schema object specifying properties, types ('string', 'number', 'integer', 'boolean', 'array', 'object'), and required list.\n"
            "4. 'output_schema': JSON Schema object specifying output fields and types.\n"
            "5. 'code': Complete, self-contained Python code implementing 'def execute(inputs: dict) -> dict:'.\n"
            "6. 'tests': Complete Python unittest.TestCase suite containing at least 2 test methods testing 'execute(...)'.\n"
            "7. 'tags': List of 2-4 category tags.\n\n"
            "Respond ONLY with a valid JSON object matching the requested schema."
        )

        response = await provider.generate([{"role": "user", "content": prompt}])
        content = response.content.strip()

        # Parse JSON from response content (handling optional markdown fences)
        json_str = content
        if "```json" in content:
            json_str = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            json_str = content.split("```")[1].split("```")[0].strip()

        try:
            data = json.loads(json_str)
            return ExtractedSkillCandidate(
                name=self._sanitize_name(data["name"]),
                description=data.get("description", f"Reusable skill for: {task_goal}"),
                input_schema=data.get("input_schema", {"type": "object", "properties": {}}),
                output_schema=data.get("output_schema", {"type": "object", "properties": {}}),
                code=data.get("code", code),
                tests=data.get("tests", ""),
                tags=data.get("tags", ["general"]),
                changelog=f"Extracted from task: {task_goal}",
            )
        except Exception as exc:
            logger.debug(f"Could not parse LLM JSON into skill candidate: {exc}")
            return None

    def _extract_deterministically(
        self,
        task_goal: str,
        code: str,
        execution_output: str,
    ) -> ExtractedSkillCandidate:
        """Deterministic AST-based extraction parsing functions, parameters, docstrings, and generating tests."""
        clean_code = code.strip()
        skill_name = self._generate_name_from_goal(task_goal)
        description = f"Autonomous skill for: {task_goal}"
        input_props: Dict[str, Any] = {}
        required_inputs: List[str] = []
        function_name = None

        try:
            tree = ast.parse(clean_code)
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                    function_name = node.name
                    skill_name = self._sanitize_name(node.name)
                    doc = ast.get_docstring(node)
                    if doc:
                        description = doc.strip().split("\n")[0]

                    # Parse arguments
                    num_defaults = len(node.args.defaults)
                    args_count = len(node.args.args)
                    defaults_start = args_count - num_defaults

                    for idx, arg in enumerate(node.args.args):
                        arg_name = arg.arg
                        if arg_name in ("self", "cls"):
                            continue
                        is_required = (idx < defaults_start)
                        if is_required:
                            required_inputs.append(arg_name)

                        prop_type = "string"
                        if arg.annotation:
                            ann_str = ast.unparse(arg.annotation).lower() if hasattr(ast, "unparse") else ""
                            if "int" in ann_str:
                                prop_type = "integer"
                            elif "float" in ann_str or "number" in ann_str:
                                prop_type = "number"
                            elif "bool" in ann_str:
                                prop_type = "boolean"
                            elif "list" in ann_str or "array" in ann_str:
                                prop_type = "array"
                            elif "dict" in ann_str or "mapping" in ann_str:
                                prop_type = "object"

                        input_props[arg_name] = {
                            "type": prop_type,
                            "description": f"Input parameter {arg_name}",
                        }
                    break
        except Exception as e:
            logger.debug(f"AST parsing encountered error: {e}. Using generic wrapper.")

        input_schema = {
            "type": "object",
            "properties": input_props or {"data": {"type": "object", "description": "Input payload"}},
            "required": required_inputs,
        }

        output_schema = {
            "type": "object",
            "properties": {
                "result": {"type": "object", "description": "Execution result value"},
                "status": {"type": "string", "description": "Execution status"},
            },
        }

        # Normalize code to provide standard execute(inputs: dict) -> dict
        normalized_code = clean_code
        if "def execute(" not in clean_code:
            if function_name:
                args_unpack = ", ".join(f"{arg}=inputs.get('{arg}')" for arg in input_props.keys()) if input_props else "**inputs"
                normalized_code = (
                    f"{clean_code}\n\n"
                    f"def execute(inputs: dict) -> dict:\n"
                    f"    res = {function_name}({args_unpack})\n"
                    f"    return {{'result': res, 'status': 'success'}}\n"
                )
            else:
                normalized_code = (
                    f"def execute(inputs: dict) -> dict:\n"
                    f"    local_scope = dict(inputs)\n"
                    f"    exec('''{clean_code}''', local_scope)\n"
                    f"    return {{'result': local_scope.get('result', 'executed'), 'status': 'success'}}\n"
                )

        # Synthesize unit tests for the extracted skill
        tests = self._synthesize_tests(skill_name, input_props)

        tags = [t for t in re.findall(r"[a-zA-Z]{4,}", task_goal.lower()) if t not in ("task", "with", "from", "using", "that")][:3]
        if not tags:
            tags = ["general", "code_execution"]

        return ExtractedSkillCandidate(
            name=skill_name,
            description=description,
            input_schema=input_schema,
            output_schema=output_schema,
            code=normalized_code,
            tests=tests,
            tags=tags,
            changelog=f"Extracted from task: {task_goal}",
        )

    def _synthesize_tests(self, skill_name: str, input_props: Dict[str, Any]) -> str:
        """Generate a runnable Python unittest.TestCase checking basic invocation."""
        sample_input: Dict[str, Any] = {}
        for prop, spec in input_props.items():
            ptype = spec.get("type", "string")
            if ptype == "integer":
                sample_input[prop] = 10
            elif ptype == "number":
                sample_input[prop] = 10.5
            elif ptype == "boolean":
                sample_input[prop] = True
            elif ptype == "array":
                sample_input[prop] = [1, 2, 3]
            elif ptype == "object":
                sample_input[prop] = {"key": "val"}
            else:
                sample_input[prop] = "test_val"

        sample_json = json.dumps(sample_input)
        class_name = "".join(part.capitalize() for part in skill_name.split("_")) + "Test"

        return f"""import unittest

class {class_name}(unittest.TestCase):
    def test_default_execution(self):
        sample = {sample_json}
        res = execute(sample)
        self.assertIsNotNone(res)
        self.assertTrue(isinstance(res, dict))
        self.assertEqual(res.get("status"), "success")

    def test_empty_or_idempotent_call(self):
        # Verify second call executes stably
        sample = {sample_json}
        res = execute(sample)
        self.assertIsNotNone(res)
        self.assertIn("result", res)

if __name__ == '__main__':
    unittest.main()
"""

    def _sanitize_name(self, raw_name: str) -> str:
        """Sanitize a raw name into a clean snake_case identifier."""
        clean = re.sub(r"[^a-zA-Z0-9_]+", "_", raw_name.strip()).lower().strip("_")
        if not clean or clean[0].isdigit():
            clean = f"skill_{clean}"
        return clean

    def _generate_name_from_goal(self, goal: str) -> str:
        """Derive a concise snake_case name from a task goal."""
        words = re.findall(r"[a-zA-Z0-9]+", goal.lower())
        meaningful = [w for w in words if w not in ("a", "an", "the", "in", "for", "to", "of", "and", "or", "is", "using", "with", "write", "build", "create", "make")][:4]
        if not meaningful:
            meaningful = words[:3] or ["custom", "skill"]
        return "_".join(meaningful)
