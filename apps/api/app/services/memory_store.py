from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

class MemoryStore:
    def __init__(self):
        # Short-term blackboard key-value store per run
        self._blackboards: Dict[str, Dict[str, Any]] = {}
        # Long-term knowledge memories
        self._long_term: List[Dict[str, Any]] = []

    def set_blackboard_value(self, run_id: str, key: str, value: Any):
        if run_id not in self._blackboards:
            self._blackboards[run_id] = {}
        self._blackboards[run_id][key] = value

    def get_blackboard_value(self, run_id: str, key: str) -> Optional[Any]:
        return self._blackboards.get(run_id, {}).get(key)

    def get_full_blackboard(self, run_id: str) -> Dict[str, Any]:
        return self._blackboards.get(run_id, {})

    def add_long_term_memory(self, scope: str, key: str, content: str, metadata: Optional[Dict[str, Any]] = None):
        self._long_term.append({
            "scope": scope,
            "key": key,
            "content": content,
            "metadata": metadata or {},
            "created_at": datetime.now(timezone.utc).isoformat()
        })

    def search_memory(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        # Keyword-based relevance matching
        query_words = set(query.lower().split())
        results = []
        for mem in self._long_term:
            content_words = set(mem["content"].lower().split())
            overlap = len(query_words.intersection(content_words))
            results.append((overlap, mem))
        results.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in results[:limit]]

memory_store = MemoryStore()
