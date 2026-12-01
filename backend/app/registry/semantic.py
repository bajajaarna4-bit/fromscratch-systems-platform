from __future__ import annotations

import collections
import math
import re
from typing import Dict, List, Optional, Tuple


class LocalTermEmbedder:
    """Local, offline TF-IDF and n-gram term vectorizer for semantic capability matching."""

    TOKEN_REGEX = re.compile(r"[a-z0-9_.]+")

    def __init__(self) -> None:
        self.doc_count: int = 0
        self.df: Dict[str, int] = collections.defaultdict(int)

    def tokenize(self, text: str) -> List[str]:
        words = self.TOKEN_REGEX.findall(text.lower())
        tokens: List[str] = []
        for w in words:
            tokens.append(w)
            # Add dot sub-tokens, e.g. "web.search" -> "web", "search"
            if "." in w:
                tokens.extend(w.split("."))
            # Add simple prefix/stemming n-grams (4-char prefix and 3-grams) for fuzzy matching
            clean = w.replace(".", "").replace("_", "")
            if len(clean) >= 4:
                tokens.append(clean[:4])
            if len(clean) >= 5:
                for i in range(len(clean) - 2):
                    tokens.append(clean[i : i + 3])
        return tokens

    def fit(self, documents: List[str]) -> None:
        self.doc_count = len(documents)
        self.df.clear()
        for doc in documents:
            unique_terms = set(self.tokenize(doc))
            for term in unique_terms:
                self.df[term] += 1

    def vectorize(self, text: str) -> Dict[str, float]:
        tokens = self.tokenize(text)
        if not tokens:
            return {}

        tf = collections.Counter(tokens)
        vector: Dict[str, float] = {}
        for term, count in tf.items():
            # Standard TF-IDF calculation
            idf = math.log((self.doc_count + 1.0) / (self.df.get(term, 0) + 1.0)) + 1.0
            vector[term] = float(count) * idf

        # L2 Normalize
        norm = math.sqrt(sum(v * v for v in vector.values()))
        if norm > 0:
            for term in vector:
                vector[term] /= norm
        return vector

    @staticmethod
    def cosine_similarity(vec_a: Dict[str, float], vec_b: Dict[str, float]) -> float:
        common_terms = set(vec_a.keys()) & set(vec_b.keys())
        if not common_terms:
            return 0.0
        return sum(vec_a[t] * vec_b[t] for t in common_terms)


class SemanticCapabilityIndex:
    """Indexes tool descriptions and capabilities for fuzzy capability lookup."""

    def __init__(self) -> None:
        self.embedder = LocalTermEmbedder()
        self.tool_documents: Dict[str, str] = {}
        self.tool_vectors: Dict[str, Dict[str, float]] = {}

    def index_tool(self, tool_id: str, name: str, description: str, capabilities: List[str]) -> None:
        doc = f"{name} {description} {' '.join(capabilities)}"
        self.tool_documents[tool_id] = doc
        self.rebuild_index()

    def rebuild_index(self) -> None:
        if not self.tool_documents:
            return
        self.embedder.fit(list(self.tool_documents.values()))
        self.tool_vectors = {
            t_id: self.embedder.vectorize(doc)
            for t_id, doc in self.tool_documents.items()
        }

    def search(self, query: str, top_k: int = 5, min_score: float = 0.05) -> List[Tuple[str, float]]:
        query_vec = self.embedder.vectorize(query)
        if not query_vec:
            return []

        scores: List[Tuple[str, float]] = []
        for t_id, t_vec in self.tool_vectors.items():
            sim = self.embedder.cosine_similarity(query_vec, t_vec)
            if sim >= min_score:
                scores.append((t_id, round(sim, 4)))

        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[:top_k]
