import math
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional
from pydantic import BaseModel, Field


def estimate_tokens(text: str) -> int:
    """Accurate heuristic token count (~4 characters or ~0.75 words per token)."""
    if not text:
        return 0
    words = text.split()
    by_words = int(len(words) * 1.33)
    by_chars = math.ceil(len(text) / 4.0)
    return max(1, max(by_words, by_chars))


class ContextItem(BaseModel):
    """A single dialogue or task item stored in short-term context."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    role: str = "user"  # "system", "user", "assistant", "tool"
    content: str
    tokens: int = 0
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = Field(default_factory=dict)


def default_extractive_summarizer(items: List[ContextItem]) -> str:
    """Summarizes a sequence of context items into concise bullet points."""
    summary_lines = []
    for item in items:
        clean_text = item.content.strip().replace("\n", " ")
        if len(clean_text) > 120:
            clean_text = clean_text[:117] + "..."
        summary_lines.append(f"- [{item.role.upper()}]: {clean_text}")
    return "Previous Context Summary:\n" + "\n".join(summary_lines)


class ShortTermMemory:
    """In-memory active conversation/task context with token limits and automatic summarization."""

    def __init__(
        self,
        max_tokens: int = 2000,
        token_counter: Optional[Callable[[str], int]] = None,
        summarizer: Optional[Callable[[List[ContextItem]], str]] = None,
        prune_ratio: float = 0.5,
    ) -> None:
        self.max_tokens = max_tokens
        self.prune_ratio = prune_ratio
        self.token_counter = token_counter or estimate_tokens
        self.summarizer = summarizer or default_extractive_summarizer
        self.items: List[ContextItem] = []
        self.summary_prefix: Optional[str] = None
        self._summary_tokens: int = 0

    @property
    def current_tokens(self) -> int:
        """Total token count including active items and current summary prefix."""
        items_tokens = sum(item.tokens for item in self.items)
        return self._summary_tokens + items_tokens

    def add(
        self,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
        item_id: Optional[str] = None,
    ) -> ContextItem:
        """Add a new item to short-term memory, triggering summarization if token limit is exceeded."""
        tokens = self.token_counter(content)
        item = ContextItem(
            id=item_id or str(uuid.uuid4()),
            role=role,
            content=content,
            tokens=tokens,
            metadata=metadata or {},
        )

        # Check if adding this item would breach max_tokens
        if (self.current_tokens + tokens) > self.max_tokens and self.items:
            self._summarize_and_prune()

        self.items.append(item)
        return item

    def _summarize_and_prune(self) -> None:
        """Compress older items into the summary prefix to free up token capacity."""
        if not self.items:
            return

        # Determine how many items to summarize (at least 1, up to prune_ratio of items)
        prune_count = max(1, int(len(self.items) * self.prune_ratio))
        items_to_summarize = self.items[:prune_count]
        self.items = self.items[prune_count:]

        new_summary = self.summarizer(items_to_summarize)
        if self.summary_prefix:
            combined = f"{self.summary_prefix}\n{new_summary}"
        else:
            combined = new_summary

        self.summary_prefix = combined
        self._summary_tokens = self.token_counter(combined)

    def get_context(self) -> List[Dict[str, Any]]:
        """Returns the full context including the summary prefix and active recent messages."""
        result: List[Dict[str, Any]] = []
        if self.summary_prefix:
            result.append({
                "role": "system",
                "content": self.summary_prefix,
                "is_summary": True,
                "tokens": self._summary_tokens,
            })
        for item in self.items:
            result.append({
                "id": item.id,
                "role": item.role,
                "content": item.content,
                "tokens": item.tokens,
                "timestamp": item.timestamp.isoformat(),
                "metadata": item.metadata,
                "is_summary": False,
            })
        return result

    def get_formatted_text(self) -> str:
        """Render readable multi-line conversation context."""
        parts: List[str] = []
        if self.summary_prefix:
            parts.append(f"=== SUMMARY ===\n{self.summary_prefix}\n===============")
        for item in self.items:
            parts.append(f"[{item.role.upper()}]: {item.content}")
        return "\n\n".join(parts)

    def forget(self, item_id: str) -> bool:
        """Remove a specific item by its ID."""
        initial_count = len(self.items)
        self.items = [item for item in self.items if item.id != item_id]
        return len(self.items) < initial_count

    def get_item(self, item_id: str) -> Optional[ContextItem]:
        """Fetch item by ID."""
        for item in self.items:
            if item.id == item_id:
                return item
        return None

    def clear(self) -> None:
        """Clear all active items and summary prefix."""
        self.items = []
        self.summary_prefix = None
        self._summary_tokens = 0
