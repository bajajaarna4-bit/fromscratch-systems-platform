from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.agent.loop import AgentLoop, AgentLoopState, StepRecord
from app.agent.providers import BaseLLMProvider, ToolCall
from app.agent.tools import ApprovalHook, ToolRegistry
from app.evaluation.reflection import ReflectionModule
from app.memory.manager import MemoryManager
from app.skills.library import SkillLibrary


class AgentStatus(str, Enum):
    IDLE = "idle"
    PLANNING = "planning"
    EXECUTING = "executing"
    EVALUATING = "evaluating"
    LEARNING = "learning"
    COMPLETED = "completed"
    ERROR = "error"


class AgentStep(BaseModel):
    step_id: str
    action: str
    input_payload: Dict[str, Any] = Field(default_factory=dict)
    output_payload: Optional[Dict[str, Any]] = None
    success: bool = False
    duration_ms: float = 0.0


class AgentState(BaseModel):
    session_id: str
    goal: str
    status: AgentStatus = AgentStatus.IDLE
    current_iteration: int = 0
    max_iterations: int = 10
    steps: List[AgentStep] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class BaseAgent(ABC):
    """Abstract base class for SelfLearner agent implementations."""

    def __init__(self, name: str = "SelfLearnerCore") -> None:
        self.name = name

    @abstractmethod
    async def step(self, state: AgentState) -> AgentStep:
        """Execute a single reasoning and action cycle."""
        pass

    @abstractmethod
    async def run(self, goal: str) -> AgentLoopState:
        """Run the full goal resolution loop with evaluation and self-reflection."""
        pass


class SelfLearnerAgent(BaseAgent):
    """Concrete self-learning agent coordinating the core loop:
    Plan -> Retrieve memory -> Act -> Observe -> Reflect.
    """

    def __init__(
        self,
        name: str = "SelfLearnerAgent",
        provider: Optional[BaseLLMProvider] = None,
        memory: Optional[MemoryManager] = None,
        tools: Optional[ToolRegistry] = None,
        reflection_module: Optional[ReflectionModule] = None,
        skill_library: Optional[SkillLibrary] = None,
        approval_hook: Optional[ApprovalHook] = None,
        max_iterations: int = 10,
    ) -> None:
        super().__init__(name=name)
        self.loop = AgentLoop(
            provider=provider,
            memory=memory,
            tools=tools,
            reflection_module=reflection_module,
            skill_library=skill_library,
            approval_hook=approval_hook,
            max_iterations=max_iterations,
        )

    @property
    def skill_library(self) -> Optional[SkillLibrary]:
        return self.loop.skill_library

    @property
    def reflection_module(self) -> ReflectionModule:
        return self.loop.reflection_module

    async def step(self, state: AgentState) -> AgentStep:
        """Step delegation for single-step debugging."""
        raise NotImplementedError("Direct single-stepping is managed internally by the AgentLoop.")

    async def run(self, goal: str) -> AgentLoopState:
        """Execute the full autonomous loop for the given goal."""
        return await self.loop.run(goal=goal)
