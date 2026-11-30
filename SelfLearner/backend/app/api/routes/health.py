import time
from datetime import datetime, timezone
from typing import Dict, Literal
from fastapi import APIRouter, status
from pydantic import BaseModel, Field
from app.core.config import get_settings

router = APIRouter(tags=["Health"])

_START_TIME = time.time()


class ComponentStatus(BaseModel):
    name: str
    status: Literal["healthy", "degraded", "scaffolded"] = "healthy"
    message: str = "Ready"


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded", "error"] = "ok"
    app_name: str
    version: str
    environment: str
    timestamp: str
    uptime_seconds: float = Field(ge=0.0)
    components: Dict[str, ComponentStatus]


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Health Check",
    description="Returns system operational status, component readiness, uptime, and version.",
)
async def health_check() -> HealthResponse:
    settings = get_settings()
    now_utc = datetime.now(timezone.utc).isoformat()
    uptime = round(time.time() - _START_TIME, 2)

    components = {
        "agent_core": ComponentStatus(
            name="Agent Core",
            status="scaffolded",
            message="Base agent protocol and state machine initialized",
        ),
        "memory": ComponentStatus(
            name="Memory Engine",
            status="scaffolded",
            message="Working, episodic, and semantic stores scaffolded",
        ),
        "skills": ComponentStatus(
            name="Skills Registry",
            status="scaffolded",
            message="Skill registry ready for dynamic registration",
        ),
        "ingestion": ComponentStatus(
            name="Ingestion Pipeline",
            status="scaffolded",
            message="Document & trace ingestion interfaces loaded",
        ),
        "evaluation": ComponentStatus(
            name="Evaluation & Critique",
            status="scaffolded",
            message="Self-evaluation feedback interfaces active",
        ),
        "sandbox": ComponentStatus(
            name="Code Execution Sandbox",
            status="scaffolded",
            message="Isolated environment container configured",
        ),
    }

    return HealthResponse(
        status="ok",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=now_utc,
        uptime_seconds=uptime,
        components=components,
    )
