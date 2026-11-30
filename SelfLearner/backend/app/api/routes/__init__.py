"""Route collections for the SelfLearner API."""
from app.api.routes.health import router as health_router
from app.api.routes.agent import router as agent_router
from app.api.routes.ingest import router as ingest_router

__all__ = ["health_router", "agent_router", "ingest_router"]
