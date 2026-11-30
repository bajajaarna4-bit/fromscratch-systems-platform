from fastapi import APIRouter
from pydantic import BaseModel
from typing import Dict, Any

router = APIRouter(prefix="/agent", tags=["Agent Scaffolding"])


class AgentOverviewResponse(BaseModel):
    name: str
    status: str
    message: str
    capabilities: Dict[str, Any]


@router.get("/status", response_model=AgentOverviewResponse)
async def get_agent_status() -> AgentOverviewResponse:
    return AgentOverviewResponse(
        name="SelfLearner Core",
        status="scaffolded",
        message="Self-learning AI agent system initialized. Feature loops pending implementation.",
        capabilities={
            "isolated_sandbox": True,
            "episodic_memory": True,
            "skill_synthesis": True,
            "continuous_critique": True,
        },
    )
