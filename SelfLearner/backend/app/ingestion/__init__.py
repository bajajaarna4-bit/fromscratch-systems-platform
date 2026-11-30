"""Ingestion module: Multi-source content fetching (Web, PDF, Text, GitHub, YouTube),
cleaning, chunking, embedding, deduplication, storage, background queue, and autonomous Learn Mode.
"""
from app.ingestion.fetchers import (
    BaseFetcher,
    GitHubFetcher,
    PDFFetcher,
    RawDocument,
    TextFetcher,
    WebFetcher,
    YouTubeFetcher,
    detect_source_type,
    get_fetcher,
)
from app.ingestion.learn_mode import AutonomousTopicLearner, Citation, TopicLearningResult
from app.ingestion.pipeline import (
    CleanedDocument,
    IngestionChunk,
    IngestionPipeline,
    IngestionResult,
)
from app.ingestion.queue import IngestJob, IngestionQueue, JobStatus, get_ingestion_queue

__all__ = [
    "BaseFetcher",
    "WebFetcher",
    "PDFFetcher",
    "TextFetcher",
    "GitHubFetcher",
    "YouTubeFetcher",
    "RawDocument",
    "detect_source_type",
    "get_fetcher",
    "CleanedDocument",
    "IngestionChunk",
    "IngestionResult",
    "IngestionPipeline",
    "IngestJob",
    "IngestionQueue",
    "JobStatus",
    "get_ingestion_queue",
    "AutonomousTopicLearner",
    "TopicLearningResult",
    "Citation",
]
