import hashlib
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Set
from pydantic import BaseModel, Field

from app.core.logging import get_logger
from app.ingestion.fetchers import (
    BaseFetcher,
    RawDocument,
    detect_source_type,
    get_fetcher,
    html_unescape,
)
from app.memory.manager import MemoryManager
from app.memory.semantic import SemanticMemory, SemanticRecord, cosine_similarity, generate_deterministic_embedding

logger = get_logger("selflearner.ingestion.pipeline")


class CleanedDocument(BaseModel):
    """Normalized and sanitized document content."""
    document_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    text: str
    source_url: str
    source_type: str
    title: str
    trust_score: float
    char_count: int = 0
    word_count: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class IngestionChunk(BaseModel):
    """An individual text chunk enriched with embeddings, provenance, and trust score."""
    chunk_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    document_id: str
    chunk_index: int
    text: str
    embedding: List[float] = Field(default_factory=list)
    source_url: str
    source_type: str
    trust_score: float = 0.85
    title: str = ""
    content_hash: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)


class IngestionResult(BaseModel):
    """Final outcome summary of an end-to-end ingestion pipeline run."""
    document_id: str
    title: str
    source_url: str
    source_type: str
    trust_score: float
    total_chunks: int
    deduplicated_chunks: int
    stored_chunks: int
    duration_seconds: float
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class IngestionPipeline:
    """Production ingestion pipeline executing:
    fetch -> clean -> chunk -> embed -> deduplicate -> store with source URL and trust score.
    """

    def __init__(
        self,
        memory: Optional[MemoryManager] = None,
        chunk_size: int = 400,
        chunk_overlap: int = 50,
        embedder: Optional[Callable[[str], List[float]]] = None,
    ) -> None:
        self.memory = memory or MemoryManager()
        self.chunk_size = max(50, chunk_size)
        self.chunk_overlap = max(0, chunk_overlap)
        self.embedder = embedder or (lambda text: generate_deterministic_embedding(text, dim=128))
        self._seen_hashes: Set[str] = set()

    async def fetch(
        self,
        source: str,
        source_type: Optional[str] = None,
        trust_score: Optional[float] = None,
        **kwargs: Any,
    ) -> RawDocument:
        """Fetch step: pull raw content based on detected source type."""
        resolved_type = source_type or detect_source_type(source)
        fetcher: BaseFetcher = get_fetcher(resolved_type)
        fetch_kwargs = dict(kwargs)
        if trust_score is not None:
            fetch_kwargs["trust_score"] = trust_score
        return await fetcher.fetch(source, **fetch_kwargs)

    def clean(self, raw: RawDocument) -> CleanedDocument:
        """Clean step: strip HTML markup, scripts, boilerplate, normalize whitespace."""
        text = raw.content

        # Strip scripts, styles, header, footer, nav
        text = re.sub(r"<(script|style|nav|header|footer)[^>]*>.*?</\1>", " ", text, flags=re.DOTALL | re.IGNORECASE)
        # Strip all HTML tags
        text = re.sub(r"<[^>]+>", " ", text)
        # Decode HTML entities
        text = html_unescape(text)
        # Normalize non-breaking spaces and unicode whitespace
        text = text.replace("\u00a0", " ").replace("\r\n", "\n").replace("\r", "\n")
        # Collapse multi-blank lines and trailing spaces
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n\s*\n+", "\n\n", text).strip()

        words = text.split()
        return CleanedDocument(
            document_id=str(uuid.uuid4()),
            text=text,
            source_url=raw.source_url,
            source_type=raw.source_type,
            title=raw.title,
            trust_score=raw.trust_score,
            char_count=len(text),
            word_count=len(words),
            metadata=raw.metadata,
        )

    def chunk(self, doc: CleanedDocument) -> List[IngestionChunk]:
        """Chunk step: split cleaned text into overlapping semantic blocks."""
        chunks: List[IngestionChunk] = []
        text = doc.text
        if not text:
            return chunks

        # Split along paragraph boundaries if possible
        paragraphs = text.split("\n\n")
        current_block = ""
        chunk_idx = 0

        for p in paragraphs:
            p_clean = p.strip()
            if not p_clean:
                continue

            if len(current_block) + len(p_clean) <= self.chunk_size:
                current_block = f"{current_block}\n\n{p_clean}" if current_block else p_clean
            else:
                if current_block:
                    c_hash = hashlib.sha256(current_block.lower().strip().encode("utf-8")).hexdigest()
                    chunks.append(
                        IngestionChunk(
                            document_id=doc.document_id,
                            chunk_index=chunk_idx,
                            text=current_block,
                            source_url=doc.source_url,
                            source_type=doc.source_type,
                            trust_score=doc.trust_score,
                            title=doc.title,
                            content_hash=c_hash,
                            metadata={"doc_title": doc.title, **doc.metadata},
                        )
                    )
                    chunk_idx += 1

                    # Retain overlap from end of previous block
                    if self.chunk_overlap > 0 and len(current_block) > self.chunk_overlap:
                        overlap_text = current_block[-self.chunk_overlap:].strip()
                        current_block = f"{overlap_text}\n\n{p_clean}"
                    else:
                        current_block = p_clean
                else:
                    # Single paragraph exceeds chunk size -> split by character slices
                    start = 0
                    while start < len(p_clean):
                        end = start + self.chunk_size
                        slice_text = p_clean[start:end].strip()
                        if slice_text:
                            c_hash = hashlib.sha256(slice_text.lower().encode("utf-8")).hexdigest()
                            chunks.append(
                                IngestionChunk(
                                    document_id=doc.document_id,
                                    chunk_index=chunk_idx,
                                    text=slice_text,
                                    source_url=doc.source_url,
                                    source_type=doc.source_type,
                                    trust_score=doc.trust_score,
                                    title=doc.title,
                                    content_hash=c_hash,
                                    metadata={"doc_title": doc.title, **doc.metadata},
                                )
                            )
                            chunk_idx += 1
                        start += (self.chunk_size - self.chunk_overlap)
                    current_block = ""

        if current_block.strip():
            c_hash = hashlib.sha256(current_block.lower().strip().encode("utf-8")).hexdigest()
            chunks.append(
                IngestionChunk(
                    document_id=doc.document_id,
                    chunk_index=chunk_idx,
                    text=current_block.strip(),
                    source_url=doc.source_url,
                    source_type=doc.source_type,
                    trust_score=doc.trust_score,
                    title=doc.title,
                    content_hash=c_hash,
                    metadata={"doc_title": doc.title, **doc.metadata},
                )
            )

        return chunks

    def embed(self, chunks: List[IngestionChunk]) -> List[IngestionChunk]:
        """Embed step: compute normalized dense vector embeddings for all chunks."""
        for c in chunks:
            if not c.embedding:
                c.embedding = self.embedder(c.text)
        return chunks

    def deduplicate(
        self,
        chunks: List[IngestionChunk],
        similarity_threshold: float = 0.96,
    ) -> List[IngestionChunk]:
        """Deduplicate step: eliminate exact duplicate text hashes and near-duplicate vectors."""
        unique: List[IngestionChunk] = []

        for c in chunks:
            # 1. Exact hash check
            if c.content_hash in self._seen_hashes:
                logger.debug(f"Skipping exact duplicate chunk hash: {c.content_hash[:12]}")
                continue

            # 2. Near-duplicate vector cosine similarity check against current batch
            is_near_duplicate = False
            for u in unique:
                if cosine_similarity(c.embedding, u.embedding) >= similarity_threshold:
                    is_near_duplicate = True
                    logger.debug(f"Skipping near-duplicate vector chunk (sim >= {similarity_threshold})")
                    break

            if not is_near_duplicate:
                unique.append(c)
                self._seen_hashes.add(c.content_hash)

        return unique

    async def store(self, chunks: List[IngestionChunk]) -> int:
        """Store step: persist unique chunks into vector DB with source URL and trust score."""
        stored_count = 0
        for c in chunks:
            payload_meta = {
                "source_url": c.source_url,
                "source_type": c.source_type,
                "trust_score": c.trust_score,
                "title": c.title,
                "document_id": c.document_id,
                "chunk_index": c.chunk_index,
                "content_hash": c.content_hash,
                **c.metadata,
            }

            await self.memory.semantic.add(
                content=c.text,
                source=f"ingest:{c.source_type}",
                confidence_score=c.trust_score,
                metadata=payload_meta,
                record_id=c.chunk_id,
                embedding=c.embedding,
            )
            stored_count += 1

        logger.info(f"Stored {stored_count} chunks in semantic vector DB.")
        return stored_count

    async def process(
        self,
        source: str,
        source_type: Optional[str] = None,
        trust_score: Optional[float] = None,
        **kwargs: Any,
    ) -> IngestionResult:
        """Execute the full end-to-end ingestion pipeline:
        fetch -> clean -> chunk -> embed -> deduplicate -> store with source URL and trust score.
        """
        start_time = time.perf_counter()

        # 1. Fetch
        raw_doc = await self.fetch(source, source_type=source_type, trust_score=trust_score, **kwargs)

        # 2. Clean
        cleaned_doc = self.clean(raw_doc)

        # 3. Chunk
        chunks = self.chunk(cleaned_doc)
        total_chunks = len(chunks)

        # 4. Embed
        embedded_chunks = self.embed(chunks)

        # 5. Deduplicate
        unique_chunks = self.deduplicate(embedded_chunks)
        dedup_count = total_chunks - len(unique_chunks)

        # 6. Store with source URL and trust score
        stored_count = await self.store(unique_chunks)

        duration = round(time.perf_counter() - start_time, 3)

        return IngestionResult(
            document_id=cleaned_doc.document_id,
            title=cleaned_doc.title,
            source_url=cleaned_doc.source_url,
            source_type=cleaned_doc.source_type,
            trust_score=cleaned_doc.trust_score,
            total_chunks=total_chunks,
            deduplicated_chunks=dedup_count,
            stored_chunks=stored_count,
            duration_seconds=duration,
        )
