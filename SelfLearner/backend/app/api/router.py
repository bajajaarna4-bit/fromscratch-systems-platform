from fastapi import APIRouter
from app.api.routes.health import router as health_router
from app.api.routes.agent import router as agent_router
from app.api.routes.ingest import router as ingest_router

api_router = APIRouter()

# Mount routes under /api/v1
api_router.include_router(health_router, prefix="/api/v1")
api_router.include_router(agent_router, prefix="/api/v1")
api_router.include_router(ingest_router, prefix="/api/v1")
