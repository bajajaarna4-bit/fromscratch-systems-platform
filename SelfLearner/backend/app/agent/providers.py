import json
import os
import uuid
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.core.logging import get_logger

logger = get_logger("selflearner.agent.providers")


class ToolCall(BaseModel):
    """Represents a structured tool invocation requested by the LLM."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)


class LLMResponse(BaseModel):
    """Unified response from any LLM provider."""
    content: str = ""
    thought: Optional[str] = None
    tool_calls: List[ToolCall] = Field(default_factory=list)
    finish_reason: Optional[str] = "stop"
    raw: Optional[Dict[str, Any]] = None


class BaseLLMProvider(ABC):
    """Abstract interface for LLM providers (OpenAI, Anthropic, Gemini, local Ollama, Mock)."""

    def __init__(
        self,
        model: str,
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
    ) -> None:
        self.model = model
        self.api_key = api_key or ""
        self.api_base = api_base

    @abstractmethod
    async def generate(
        self,
        messages: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """Generate response given conversation history and optional tool schemas."""
        pass


class OpenAIProvider(BaseLLMProvider):
    """OpenAI API provider (and OpenAI-compatible gateways)."""

    def __init__(
        self,
        model: str = "gpt-4o",
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
    ) -> None:
        key = api_key or os.getenv("OPENAI_API_KEY", "")
        base = api_base or os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")
        super().__init__(model=model, api_key=key, api_base=base)

    async def generate(
        self,
        messages: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        import httpx

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        full_messages = []
        if system_prompt:
            full_messages.append({"role": "system", "content": system_prompt})
        full_messages.extend(messages)

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": full_messages,
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools

        async with httpx.AsyncClient(timeout=60.0) as client:
            res = await client.post(f"{self.api_base}/chat/completions", headers=headers, json=payload)
            res.raise_for_status()
            data = res.json()

        choice = data.get("choices", [{}])[0]
        msg = choice.get("message", {})
        content = msg.get("content") or ""
        tool_calls: List[ToolCall] = []

        if "tool_calls" in msg and msg["tool_calls"]:
            for tc in msg["tool_calls"]:
                func = tc.get("function", {})
                args = json.loads(func.get("arguments", "{}"))
                tool_calls.append(
                    ToolCall(
                        id=tc.get("id", str(uuid.uuid4())),
                        name=func.get("name", ""),
                        arguments=args,
                    )
                )

        return LLMResponse(
            content=content,
            tool_calls=tool_calls,
            finish_reason=choice.get("finish_reason", "stop"),
            raw=data,
        )


class AnthropicProvider(BaseLLMProvider):
    """Anthropic Claude API provider."""

    def __init__(
        self,
        model: str = "claude-3-5-sonnet-20241022",
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
    ) -> None:
        key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
        base = api_base or "https://api.anthropic.com/v1"
        super().__init__(model=model, api_key=key, api_base=base)

    async def generate(
        self,
        messages: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        import httpx

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }

        # Filter and adapt messages for Claude
        anthropic_msgs = []
        for m in messages:
            if m.get("role") in ("user", "assistant"):
                anthropic_msgs.append({"role": m["role"], "content": m["content"]})

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": anthropic_msgs,
            "max_tokens": 4096,
            "temperature": temperature,
        }
        if system_prompt:
            payload["system"] = system_prompt

        async with httpx.AsyncClient(timeout=60.0) as client:
            res = await client.post(f"{self.api_base}/messages", headers=headers, json=payload)
            res.raise_for_status()
            data = res.json()

        content_blocks = data.get("content", [])
        text_content = ""
        tool_calls: List[ToolCall] = []

        for b in content_blocks:
            if b.get("type") == "text":
                text_content += b.get("text", "")
            elif b.get("type") == "tool_use":
                tool_calls.append(
                    ToolCall(
                        id=b.get("id", str(uuid.uuid4())),
                        name=b.get("name", ""),
                        arguments=b.get("input", {}),
                    )
                )

        return LLMResponse(
            content=text_content,
            tool_calls=tool_calls,
            finish_reason=data.get("stop_reason", "stop"),
            raw=data,
        )


class GeminiProvider(BaseLLMProvider):
    """Google Gemini API provider."""

    def __init__(
        self,
        model: str = "gemini-2.5-flash",
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
    ) -> None:
        key = api_key or os.getenv("GEMINI_API_KEY", "")
        base = api_base or "https://generativelanguage.googleapis.com/v1beta"
        super().__init__(model=model, api_key=key, api_base=base)

    async def generate(
        self,
        messages: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        import httpx

        contents = []
        for m in messages:
            role = "user" if m.get("role") in ("user", "system") else "model"
            contents.append({
                "role": role,
                "parts": [{"text": str(m.get("content", ""))}],
            })

        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
            },
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        url = f"{self.api_base}/models/{self.model}:generateContent?key={self.api_key}"
        async with httpx.AsyncClient(timeout=60.0) as client:
            res = await client.post(url, json=payload)
            res.raise_for_status()
            data = res.json()

        candidates = data.get("candidates", [{}])
        parts = candidates[0].get("content", {}).get("parts", [{}])
        text_content = "".join([p.get("text", "") for p in parts if "text" in p])

        tool_calls: List[ToolCall] = []
        for p in parts:
            if "functionCall" in p:
                fc = p["functionCall"]
                tool_calls.append(
                    ToolCall(
                        name=fc.get("name", ""),
                        arguments=fc.get("args", {}),
                    )
                )

        return LLMResponse(content=text_content, tool_calls=tool_calls, raw=data)


class OllamaProvider(BaseLLMProvider):
    """Local Ollama provider for open-source self-hosted models."""

    def __init__(
        self,
        model: str = "llama3:latest",
        api_base: Optional[str] = None,
    ) -> None:
        base = api_base or os.getenv("OLLAMA_API_BASE", "http://localhost:11434")
        super().__init__(model=model, api_base=base)

    async def generate(
        self,
        messages: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        import httpx

        full_msgs = []
        if system_prompt:
            full_msgs.append({"role": "system", "content": system_prompt})
        full_msgs.extend(messages)

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": full_msgs,
            "stream": False,
            "options": {"temperature": temperature},
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            res = await client.post(f"{self.api_base}/api/chat", json=payload)
            res.raise_for_status()
            data = res.json()

        msg = data.get("message", {})
        content = msg.get("content", "")

        # Optional parsing for JSON-based tool call blocks if model outputs them
        tool_calls: List[ToolCall] = []
        if "```json" in content and '"action"' in content:
            try:
                snippet = content.split("```json")[1].split("```")[0].strip()
                parsed = json.loads(snippet)
                if "action" in parsed and parsed["action"] != "finish":
                    tool_calls.append(
                        ToolCall(
                            name=parsed.get("action"),
                            arguments=parsed.get("arguments", {}),
                        )
                    )
            except Exception:
                pass

        return LLMResponse(content=content, tool_calls=tool_calls, raw=data)


class MockLLMProvider(BaseLLMProvider):
    """Deterministic, configurable mock LLM provider for reliable unit tests and offline workflows."""

    def __init__(
        self,
        model: str = "mock-agent-v1",
        scripted_responses: Optional[List[LLMResponse]] = None,
    ) -> None:
        super().__init__(model=model)
        self.scripted_responses: List[LLMResponse] = list(scripted_responses or [])
        self.call_history: List[List[Dict[str, Any]]] = []

    def queue_response(self, response: LLMResponse) -> None:
        """Queue a predetermined response for subsequent generate calls."""
        self.scripted_responses.append(response)

    async def generate(
        self,
        messages: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.call_history.append(messages)

        # 1. Return scripted response if available
        if self.scripted_responses:
            return self.scripted_responses.pop(0)

        # 2. Default intelligent simulation: inspect latest message
        latest = messages[-1].get("content", "") if messages else ""

        # If previous step was an observation, produce reflection and finish
        if "Observation:" in latest:
            return LLMResponse(
                thought="The tool executed and provided the necessary data. The goal is now complete.",
                content="Based on the execution results, the objective has been successfully fulfilled.",
                finish_reason="stop",
            )

        # Default: produce a thought and finish
        return LLMResponse(
            thought="Analyzing requirements and formulating solution.",
            content="Plan established: Task objectives resolved directly.",
            finish_reason="stop",
        )


def get_llm_provider(
    provider_name: Optional[str] = None,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
) -> BaseLLMProvider:
    """Factory creating an LLM provider based on name or environment configuration."""
    name = (provider_name or os.getenv("DEFAULT_LLM_PROVIDER", "mock")).lower()

    if name in ("openai", "gpt"):
        return OpenAIProvider(model=model or "gpt-4o", api_key=api_key, api_base=api_base)
    elif name in ("anthropic", "claude"):
        return AnthropicProvider(model=model or "claude-3-5-sonnet-20241022", api_key=api_key, api_base=api_base)
    elif name in ("gemini", "google"):
        return GeminiProvider(model=model or "gemini-2.5-flash", api_key=api_key, api_base=api_base)
    elif name in ("ollama", "local"):
        return OllamaProvider(model=model or "llama3:latest", api_base=api_base)
    elif name == "mock":
        return MockLLMProvider(model=model or "mock-agent-v1")
    else:
        raise ValueError(f"Unsupported LLM provider: '{name}'. Choose from openai, anthropic, gemini, ollama, mock.")
