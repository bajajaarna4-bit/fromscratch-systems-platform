import asyncio
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.core.logging import get_logger
from app.ingestion.pipeline import IngestionPipeline, IngestionResult

logger = get_logger("selflearner.ingestion.queue")


class JobStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class IngestJob(BaseModel):
    """Tracks state and results of an asynchronous ingestion background job."""
    job_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source: str
    source_type: Optional[str] = None
    trust_score: float = 0.85
    status: JobStatus = JobStatus.QUEUED
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    result: Optional[IngestionResult] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class IngestionQueue:
    """Background asynchronous queue supervisor processing ingestion jobs."""

    def __init__(
        self,
        pipeline: Optional[IngestionPipeline] = None,
        max_workers: int = 1,
    ) -> None:
        self.pipeline = pipeline or IngestionPipeline()
        self.max_workers = max_workers
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._jobs: Dict[str, IngestJob] = {}
        self._worker_tasks: List[asyncio.Task] = []
        self._is_running = False

    def submit(
        self,
        source: str,
        source_type: Optional[str] = None,
        trust_score: float = 0.85,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> IngestJob:
        """Submit a new ingestion request to the background queue."""
        job = IngestJob(
            source=source,
            source_type=source_type,
            trust_score=trust_score,
            metadata=metadata or {},
        )
        self._jobs[job.job_id] = job
        try:
            self._queue.put_nowait(job.job_id)
        except Exception:
            # If queue is detached in certain synchronous contexts
            pass
        logger.info(f"Queued ingestion job '{job.job_id}' for source: {source}")
        return job

    def get_job(self, job_id: str) -> Optional[IngestJob]:
        """Fetch job status and payload by ID."""
        return self._jobs.get(job_id)

    def list_jobs(self, limit: int = 20) -> List[IngestJob]:
        """List recently submitted jobs."""
        all_jobs = list(self._jobs.values())
        all_jobs.sort(key=lambda j: j.created_at, reverse=True)
        return all_jobs[:limit]

    async def process_job(self, job_id: str) -> IngestJob:
        """Process an individual job through the ingestion pipeline."""
        job = self.get_job(job_id)
        if not job:
            raise ValueError(f"Job '{job_id}' not found.")

        job.status = JobStatus.PROCESSING
        logger.info(f"Worker processing job '{job.job_id}' (Source: {job.source})...")

        try:
            result = await self.pipeline.process(
                source=job.source,
                source_type=job.source_type,
                trust_score=job.trust_score,
                **job.metadata,
            )
            job.status = JobStatus.COMPLETED
            job.result = result
            job.completed_at = datetime.now(timezone.utc)
            logger.info(f"Job '{job.job_id}' completed: {result.stored_chunks} chunks stored.")
        except Exception as exc:
            job.status = JobStatus.FAILED
            job.error = str(exc)
            job.completed_at = datetime.now(timezone.utc)
            logger.error(f"Job '{job.job_id}' failed: {exc}", exc_info=True)

        return job

    async def process_sync(
        self,
        source: str,
        source_type: Optional[str] = None,
        trust_score: float = 0.85,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> IngestJob:
        """Submit and synchronously await completion of an ingestion job."""
        job = self.submit(source, source_type, trust_score, metadata)
        return await self.process_job(job.job_id)

    async def _worker_loop(self) -> None:
        """Internal asynchronous loop pulling jobs from the queue."""
        while self._is_running:
            try:
                job_id = await self._queue.get()
                await self.process_job(job_id)
                self._queue.task_done()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in ingestion worker loop: {e}", exc_info=True)

    def start_worker(self) -> None:
        """Start background worker task."""
        if not self._is_running:
            self._is_running = True
            for _ in range(self.max_workers):
                task = asyncio.create_task(self._worker_loop())
                self._worker_tasks.append(task)
            logger.info("Started IngestionQueue background workers.")

    def stop_worker(self) -> None:
        """Stop background worker task."""
        self._is_running = False
        for task in self._worker_tasks:
            task.cancel()
        self._worker_tasks.clear()
        logger.info("Stopped IngestionQueue background workers.")


# Global default instance
_default_queue: Optional[IngestionQueue] = None


def get_ingestion_queue() -> IngestionQueue:
    """Singleton getter for global IngestionQueue."""
    global _default_queue
    if _default_queue is None:
        _default_queue = IngestionQueue()
    return _default_queue
