"""Agent module: Core reasoning loop (Plan -> Retrieve memory -> Act -> Observe -> Reflect),
LLM providers, tool registry, human-in-the-loop approval, and episodic logging.
"""
from app.agent.core import AgentState, AgentStatus, AgentStep, BaseAgent, SelfLearnerAgent
from app.agent.loop import AgentLoop, AgentLoopState, StepRecord
from app.agent.providers import (
    AnthropicProvider,
    BaseLLMProvider,
    GeminiProvider,
    LLMResponse,
    MockLLMProvider,
    OllamaProvider,
    OpenAIProvider,
    ToolCall,
    get_llm_provider,
)
from app.agent.tools import ApprovalHook, ToolDefinition, ToolRegistry, ToolResult

__all__ = [
    "AgentState",
    "AgentStatus",
    "AgentStep",
    "BaseAgent",
    "SelfLearnerAgent",
    "AgentLoop",
    "AgentLoopState",
    "StepRecord",
    "BaseLLMProvider",
    "OpenAIProvider",
    "AnthropicProvider",
    "GeminiProvider",
    "OllamaProvider",
    "MockLLMProvider",
    "ToolCall",
    "LLMResponse",
    "get_llm_provider",
    "ToolDefinition",
    "ToolRegistry",
    "ToolResult",
    "ApprovalHook",
]
