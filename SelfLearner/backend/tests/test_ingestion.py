import inspect
import sys
import tempfile
import unittest
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.api.routes.ingest import (
    IngestRequest,
    LearnRequest,
    get_ingest_job,
    learn_topic,
    submit_ingest,
)
from app.ingestion.fetchers import (
    GitHubFetcher,
    PDFFetcher,
    RawDocument,
    TextFetcher,
    WebFetcher,
    YouTubeFetcher,
    detect_source_type,
    get_fetcher,
)
from app.ingestion.learn_mode import AutonomousTopicLearner, TopicLearningResult
from app.ingestion.pipeline import (
    CleanedDocument,
    IngestionChunk,
    IngestionPipeline,
    IngestionResult,
)
from app.ingestion.queue import IngestJob, IngestionQueue, JobStatus
from app.memory.manager import MemoryManager
from app.memory.semantic import SemanticMemory


def run_coroutine_sync(coro):
    """Reliable coroutine trampoline runner executing async functions synchronously."""
    stack = [coro]
    val = None
    exc = None
    while stack:
        current = stack[-1]
        try:
            if exc is not None:
                to_raise = exc
                exc = None
                sub = current.throw(to_raise)
            else:
                sub = current.send(val)
            val = None
            if inspect.iscoroutine(sub):
                stack.append(sub)
            else:
                val = sub
        except StopIteration as e:
            stack.pop()
            val = e.value
            exc = None
        except Exception as e:
            stack.pop()
            exc = e
    if exc is not None:
        raise exc
    return val


class AsyncTestMixin:
    """Helper mixin to execute asynchronous coroutines synchronously in unittest."""

    def run_async(self, coro):
        return run_coroutine_sync(coro)


class TestSourceFetchers(AsyncTestMixin, unittest.TestCase):
    """Unit tests for source format detection and fetcher extraction."""

    def test_detect_source_type(self) -> None:
        self.assertEqual(detect_source_type("https://www.youtube.com/watch?v=dQw4w9WgXcQ"), "youtube")
        self.assertEqual(detect_source_type("https://youtu.be/dQw4w9WgXcQ"), "youtube")
        self.assertEqual(detect_source_type("https://github.com/tiangolo/fastapi"), "github")
        self.assertEqual(detect_source_type("research_paper.pdf"), "pdf")
        self.assertEqual(detect_source_type("https://fastapi.tiangolo.com/tutorial"), "web")
        self.assertEqual(detect_source_type("Just raw text input content"), "text")
        self.assertEqual(detect_source_type("README.md"), "text")

    def test_web_fetcher(self) -> None:
        fetcher = WebFetcher()
        doc = self.run_async(fetcher.fetch("https://docs.selflearner.org/agent-loop"))
        self.assertEqual(doc.source_type, "web")
        self.assertIn("docs.selflearner.org", doc.source_url)
        self.assertIn("<html", doc.content.lower())
        self.assertGreater(len(doc.title), 0)

    def test_text_fetcher_with_file_and_string(self) -> None:
        fetcher = TextFetcher()
        # Direct string
        raw_text = "# Title\nThis is direct text content for testing."
        doc_str = self.run_async(fetcher.fetch(raw_text))
        self.assertEqual(doc_str.source_type, "text")
        self.assertEqual(doc_str.content, raw_text)

        # From temporary file
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write("Markdown file content from disk.")
            tmp_path = f.name

        doc_file = self.run_async(fetcher.fetch(tmp_path))
        self.assertEqual(doc_file.content, "Markdown file content from disk.")
        self.assertEqual(doc_file.source_url, tmp_path)
        Path(tmp_path).unlink(missing_ok=True)

    def test_github_fetcher(self) -> None:
        fetcher = GitHubFetcher()
        doc = self.run_async(fetcher.fetch("https://github.com/tiangolo/fastapi"))
        self.assertEqual(doc.source_type, "github")
        self.assertEqual(doc.metadata["owner"], "tiangolo")
        self.assertEqual(doc.metadata["repo"], "fastapi")
        self.assertEqual(doc.trust_score, 0.95)
        self.assertIn("fastapi", doc.content.lower())

    def test_youtube_fetcher(self) -> None:
        fetcher = YouTubeFetcher()
        doc = self.run_async(fetcher.fetch("https://www.youtube.com/watch?v=dQw4w9WgXcQ"))
        self.assertEqual(doc.source_type, "youtube")
        self.assertEqual(doc.metadata["video_id"], "dQw4w9WgXcQ")
        self.assertIn("[00:", doc.content)
        self.assertIn("Transcript", doc.content)

    def test_pdf_fetcher(self) -> None:
        fetcher = PDFFetcher()
        # Simulated PDF stream
        simulated_pdf = b"%PDF-1.4\n1 0 obj\n<< /Length 45 >>\nstream\nBT\n/F1 12 Tf\n(SelfLearner PDF Ingestion Test) Tj\nET\nendstream\nendobj\nxref\ntrailer\n<< /Root 1 0 R >>\n%%EOF"
        with tempfile.NamedTemporaryFile("wb", suffix=".pdf", delete=False) as f:
            f.write(simulated_pdf)
            tmp_path = f.name

        doc = self.run_async(fetcher.fetch(tmp_path))
        self.assertEqual(doc.source_type, "pdf")
        self.assertIn("SelfLearner PDF Ingestion Test", doc.content)
        self.assertEqual(doc.trust_score, 0.90)
        Path(tmp_path).unlink(missing_ok=True)


class TestIngestionPipeline(AsyncTestMixin, unittest.TestCase):
    """Unit tests for the end-to-end pipeline: fetch -> clean -> chunk -> embed -> deduplicate -> store."""

    def setUp(self) -> None:
        self.memory = MemoryManager(data_dir=":memory:", qdrant_url=None)
        self.pipeline = IngestionPipeline(
            memory=self.memory,
            chunk_size=150,
            chunk_overlap=25,
        )

    def test_clean_html_markup(self) -> None:
        raw = RawDocument(
            content="<html><head><script>alert('xss');</script></head><body><h1>Guide</h1><p>Welcome to   SelfLearner &amp; AI agents.&nbsp; </p></body></html>",
            source_url="https://test.org",
            source_type="web",
            title="Test",
        )
        cleaned: CleanedDocument = self.pipeline.clean(raw)
        self.assertNotIn("<script>", cleaned.text)
        self.assertNotIn("alert", cleaned.text)
        self.assertNotIn("<p>", cleaned.text)
        self.assertIn("Guide", cleaned.text)
        self.assertIn("Welcome to SelfLearner & AI agents.", cleaned.text)

    def test_chunking_with_overlap_and_hashing(self) -> None:
        pipeline = IngestionPipeline(chunk_size=60, chunk_overlap=15)
        doc = CleanedDocument(
            text="Paragraph one with detailed instructions.\n\nParagraph two with implementation patterns.\n\nParagraph three with verification steps.",
            source_url="doc.txt",
            source_type="text",
            title="Instructions",
            trust_score=0.85,
        )
        chunks: list[IngestionChunk] = pipeline.chunk(doc)
        self.assertGreaterEqual(len(chunks), 2)
        for c in chunks:
            self.assertGreater(len(c.content_hash), 0)
            self.assertEqual(c.source_url, "doc.txt")
            self.assertEqual(c.trust_score, 0.85)

    def test_deduplication(self) -> None:
        doc = CleanedDocument(
            text="Identical content block.",
            source_url="test1.txt",
            source_type="text",
            title="Duplicate 1",
            trust_score=0.85,
        )
        chunks1 = self.pipeline.embed(self.pipeline.chunk(doc))
        chunks2 = self.pipeline.embed(self.pipeline.chunk(doc))

        # First batch accepted
        unique1 = self.pipeline.deduplicate(chunks1)
        self.assertEqual(len(unique1), 1)

        # Second identical batch should be deduplicated away
        unique2 = self.pipeline.deduplicate(chunks2)
        self.assertEqual(len(unique2), 0)

    def test_full_pipeline_process_and_storage(self) -> None:
        content = (
            "FastAPI is a modern, fast web framework for building APIs with Python 3.11+. "
            "Key features include automatic Swagger documentation, Pydantic type validation, "
            "and native asynchronous request handling via Starlette."
        )
        res: IngestionResult = self.run_async(
            self.pipeline.process(
                source=content,
                source_type="text",
                trust_score=0.92,
            )
        )
        self.assertGreaterEqual(res.stored_chunks, 1)
        self.assertEqual(res.trust_score, 0.92)

        # Verify chunks persisted in semantic vector memory
        count = self.run_async(self.memory.semantic.count())
        self.assertGreaterEqual(count, 1)

        # Search the ingested content
        search_results = self.run_async(
            self.memory.semantic.search("Pydantic type validation in FastAPI")
        )
        self.assertGreaterEqual(len(search_results), 1)
        top = search_results[0]
        self.assertEqual(top.record.metadata["trust_score"], 0.92)
        self.assertEqual(top.record.metadata["source_type"], "text")


class TestIngestionQueue(AsyncTestMixin, unittest.TestCase):
    """Unit tests for the background worker queue and job tracking."""

    def setUp(self) -> None:
        self.memory = MemoryManager(data_dir=":memory:", qdrant_url=None)
        self.pipeline = IngestionPipeline(memory=self.memory)
        self.queue = IngestionQueue(pipeline=self.pipeline)

    def test_submit_and_process_sync(self) -> None:
        job: IngestJob = self.run_async(
            self.queue.process_sync(
                source="Autonomous agents operate continuously via feedback loops.",
                source_type="text",
                trust_score=0.88,
            )
        )
        self.assertEqual(job.status, JobStatus.COMPLETED)
        self.assertIsNotNone(job.result)
        self.assertGreaterEqual(job.result.stored_chunks, 1)

        # Fetch job by ID
        fetched = self.queue.get_job(job.job_id)
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.status, JobStatus.COMPLETED)

    def test_queue_submission_lifecycle(self) -> None:
        job = self.queue.submit(
            source="https://docs.selflearner.org/queue-test",
            source_type="web",
        )
        self.assertEqual(job.status, JobStatus.QUEUED)

        # Process the queued job
        processed = self.run_async(self.queue.process_job(job.job_id))
        self.assertEqual(processed.status, JobStatus.COMPLETED)
        self.assertIsNotNone(processed.completed_at)


class TestAutonomousTopicLearner(AsyncTestMixin, unittest.TestCase):
    """Unit tests for Learn Mode: autonomous topic search, source reading, and citation storage."""

    def setUp(self) -> None:
        self.memory = MemoryManager(data_dir=":memory:", qdrant_url=None)
        self.pipeline = IngestionPipeline(memory=self.memory)
        self.learner = AutonomousTopicLearner(
            pipeline=self.pipeline,
            memory=self.memory,
        )

    def test_learn_mode_generates_summary_with_citations(self) -> None:
        result: TopicLearningResult = self.run_async(
            self.learner.learn(
                topic="Self-Improving AI Memory Architectures",
                max_sources=2,
                trust_score=0.90,
            )
        )

        self.assertEqual(result.topic, "Self-Improving AI Memory Architectures")
        self.assertGreaterEqual(result.sources_read, 1)
        self.assertGreaterEqual(len(result.citations), 1)
        self.assertGreater(len(result.summary), 0)

        # Verify inline citations exist in summary [1]
        self.assertIn("[1]", result.summary)

        # Verify citation structure
        c1 = result.citations[0]
        self.assertEqual(c1.index, 1)
        self.assertGreater(len(c1.source_url), 0)
        self.assertEqual(c1.trust_score, 0.90)

        # Verify knowledge was stored in semantic memory
        self.assertGreater(len(result.memory_record_id), 0)
        record = self.run_async(self.memory.semantic.get(result.memory_record_id))
        self.assertIsNotNone(record)
        self.assertEqual(record.source, "learn_mode:autonomous_research")
        self.assertTrue(record.metadata["is_learned_topic"])


class TestIngestionEndpoints(AsyncTestMixin, unittest.TestCase):
    """Unit tests for FastAPI Ingestion and Learn Mode endpoint handlers."""

    def test_submit_ingest_sync_endpoint(self) -> None:
        req = IngestRequest(
            source="MicroVM sandboxing isolates untrusted execution.",
            source_type="text",
            trust_score=0.91,
            sync=True,
        )
        res = self.run_async(submit_ingest(req))
        self.assertEqual(res.status, "completed")
        self.assertGreaterEqual(res.stored_chunks, 1)
        self.assertEqual(res.trust_score, 0.91)

        # Query job status endpoint
        job_res = self.run_async(get_ingest_job(res.job_id))
        self.assertEqual(job_res.job_id, res.job_id)
        self.assertEqual(job_res.status, "completed")

    def test_learn_topic_endpoint(self) -> None:
        req = LearnRequest(
            topic="Vector Cosine Similarity in Qdrant",
            max_sources=2,
            trust_score=0.93,
        )
        res = self.run_async(learn_topic(req))
        self.assertEqual(res.topic, "Vector Cosine Similarity in Qdrant")
        self.assertGreaterEqual(len(res.citations), 1)
        self.assertIn("[1]", res.summary)


if __name__ == "__main__":
    unittest.main()
