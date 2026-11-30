from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
import json
import asyncio

class BaseLLMProvider(ABC):
    @abstractmethod
    async def generate_response(self, prompt: str, system_prompt: str, tools: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Generate response with structured output and token tracking"""
        pass

class MockLLMProvider(BaseLLMProvider):
    """
    High-fidelity deterministic offline agent simulator for 100% reliable air-gapped demo runs.
    Simulates intelligent planning, code generation, verification, and safety decisions.
    """
    async def generate_response(self, prompt: str, system_prompt: str, tools: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        await asyncio.sleep(0.3)  # Realistic inference latency
        
        # Determine intent from system prompt or prompt keywords
        if "planner" in system_prompt.lower() or "decompose" in prompt.lower():
            # Return realistic Task DAG decomposition
            plan = [
                {
                    "id": "task-1",
                    "title": "Analyze Repository Requirements & Environment",
                    "role": "researcher",
                    "risk_level": "READ_ONLY",
                    "dependencies": [],
                    "description": "Inspect filesystem, dependencies, and environment constraints."
                },
                {
                    "id": "task-2",
                    "title": "Scaffold Project Structure & Config Files",
                    "role": "coder",
                    "risk_level": "REVERSIBLE",
                    "dependencies": ["task-1"],
                    "description": "Generate directory layout, package.json, and primary application templates."
                },
                {
                    "id": "task-3",
                    "title": "Configure CI/CD Pipelines & Docker Services",
                    "role": "devops",
                    "risk_level": "REVERSIBLE",
                    "dependencies": ["task-2"],
                    "description": "Set up GitHub Actions workflow and docker-compose orchestration configuration."
                },
                {
                    "id": "task-4",
                    "title": "Install System Packages & Global Build Tools",
                    "role": "devops",
                    "risk_level": "DESTRUCTIVE",
                    "dependencies": ["task-3"],
                    "description": "Execute system package upgrades and global tool installation requiring policy check."
                },
                {
                    "id": "task-5",
                    "title": "End-to-End Test & Objective Verification",
                    "role": "verifier",
                    "risk_level": "READ_ONLY",
                    "dependencies": ["task-4"],
                    "description": "Autonomous Verifier executes smoke tests and validates goal completion."
                }
            ]
            content = json.dumps(plan, indent=2)
            tokens = 450
        elif "coder" in system_prompt.lower():
            content = "Successfully generated application core logic with strict typing and unit test stubs."
            tokens = 320
        elif "verifier" in system_prompt.lower():
            content = "VERIFICATION PASSED: All 5 validation checkpoints satisfied. System is healthy and operational."
            tokens = 180
        else:
            content = f"Execution completed successfully for step: {prompt[:80]}"
            tokens = 210

        return {
            "content": content,
            "tokens_used": tokens,
            "cost_usd": round(tokens * 0.000002, 6),
            "model": "bezubanloll-core-v1"
        }

class LLMProviderFactory:
    @staticmethod
    def get_provider(provider_type: str = "mock") -> BaseLLMProvider:
        # Defaults to MockLLMProvider for air-gapped demo reliability
        return MockLLMProvider()
