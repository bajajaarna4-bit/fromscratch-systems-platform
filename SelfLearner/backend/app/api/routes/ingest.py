from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.ingestion.learn_mode import AutonomousTopicLearner, TopicLearningResult
from app.ingestion.queue import IngestJob, IngestionQueue, JobStatus, get_ingestion_queue

router = APIRouter(tags=["Ingestion & Learn Mode"])


class IngestRequest(BaseModel):
    """Payload to trigger content ingestion."""
    source: str = Field(description="URL, file path, repository link, or text content")
    source_type: Optional[str] = Field(default=None, description="Optional override: web, pdf, text, github, youtube")
    trust_score: float = Field(default=0.85, ge=0.0, le=1.0, description="Confidence/trust rating (0.0 to 1.0)")
    sync: bool = Field(default=False, description="Whether to wait synchronously for processing to complete")
    metadata: Dict[str, Any] = Field(default_factory=dict)


class IngestJobResponse(BaseModel):
    """Status payload for an ingestion job."""
    job_id: str
    status: str
    source: str
    source_type: Optional[str]
    trust_score: float
    total_chunks: Optional[int] = None
    stored_chunks: Optional[int] = None
    duration_seconds: Optional[float] = None
    error: Optional[str] = None


class LearnRequest(BaseModel):
    """Payload to initiate autonomous topic learning with citations."""
    topic: str = Field(description="Topic or question to research and synthesize")
    max_sources: int = Field(default=3, ge=1, le=10, description="Maximum number of authoritative sources to read")
    trust_score: float = Field(default=0.88, ge=0.0, le=1.0)


@router.post(
    "/ingest",
    response_model=IngestJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Ingest Document or URL",
    description="Fetch, clean, chunk, embed, deduplicate, and store content with provenance and trust score.",
)
async def submit_ingest(request: IngestRequest) -> IngestJobResponse:
    queue = get_ingestion_queue()

    if request.sync:
        job = await queue.process_sync(
            source=request.source,
            source_type=request.source_type,
            trust_score=request.trust_score,
            metadata=request.metadata,
        )
    else:
        job = queue.submit(
            source=request.source,
            source_type=request.source_type,
            trust_score=request.trust_score,
            metadata=request.metadata,
        )

    return _job_to_response(job)


@router.get(
    "/ingest/{job_id}",
    response_model=IngestJobResponse,
    summary="Get Ingestion Job Status",
)
async def get_ingest_job(job_id: str) -> IngestJobResponse:
    queue = get_ingestion_queue()
    job = queue.get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ingestion job '{job_id}' not found.",
        )
    return _job_to_response(job)


@router.get(
    "/ingest",
    response_model=List[IngestJobResponse],
    summary="List Recent Ingestion Jobs",
)
async def list_ingest_jobs(limit: int = 20) -> List[IngestJobResponse]:
    queue = get_ingestion_queue()
    jobs = queue.list_jobs(limit=limit)
    return [_job_to_response(j) for j in jobs]


@router.post(
    "/ingest/learn",
    response_model=TopicLearningResult,
    status_code=status.HTTP_200_OK,
    summary="Autonomous Topic Learn Mode",
    description="Agent autonomously searches a topic, reads top sources, summarizes them, and stores knowledge with citations.",
)
async def learn_topic(request: LearnRequest) -> TopicLearningResult:
    learner = AutonomousTopicLearner()
    result = await learner.learn(
        topic=request.topic,
        max_sources=request.max_sources,
        trust_score=request.trust_score,
    )
    return result


def _job_to_response(job: IngestJob) -> IngestJobResponse:
    chunks_total = job.result.total_chunks if job.result else None
    chunks_stored = job.result.stored_chunks if job.result else None
    duration = job.result.duration_seconds if job.result else None

    return IngestJobResponse(
        job_id=job.job_id,
        status=job.status.value if isinstance(job.status, JobStatus) else str(job.status),
        source=job.source,
        source_type=job.source_type,
        trust_score=job.trust_score,
        total_chunks=chunks_total,
        stored_chunks=chunks_stored,
        duration_seconds=duration,
        error=job.error,
    )
