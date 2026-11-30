from abc import ABC, abstractmethod
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class MemoryType(str, Enum):
    WORKING = "working"      # Short-term active context
    EPISODIC = "episodic"    # Historical execution traces & past experiences
    SEMANTIC = "semantic"    # Synthesized knowledge, facts, and guidelines


class MemoryEntry(BaseModel):
    id: str
    memory_type: MemoryType
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    embedding: Optional[List[float]] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class BaseMemory(ABC):
    """Abstract interface for SelfLearner memory systems (working, episodic, semantic)."""

    @abstractmethod
    async def add(self, entry: MemoryEntry) -> str:
        """Store a new memory entry."""
        pass

    @abstractmethod
    async def retrieve(
        self,
        query: str,
        memory_type: Optional[MemoryType] = None,
        limit: int = 5,
    ) -> List[MemoryEntry]:
        """Retrieve relevant memories matching a query context."""
        pass

    @abstractmethod
    async def clear(self, memory_type: Optional[MemoryType] = None) -> None:
        """Clear memories of a given type or all memories."""
        pass
