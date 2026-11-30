from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime

class UserBase(BaseModel):
    email: str
    name: str
    role: str = "developer"

class UserCreate(UserBase):
    password: str

class UserResponse(UserBase):
    id: str
    created_at: datetime
    class Config:
        from_attributes = True

class AgentCreate(BaseModel):
    name: str
    role: str
    system_prompt: str
    model: str = "mock"
    permissions: List[str] = Field(default_factory=list)

class AgentResponse(AgentCreate):
    id: str
    created_at: datetime
    class Config:
        from_attributes = True

class TaskResponse(BaseModel):
    id: str
    run_id: str
    title: str
    description: Optional[str] = None
    assigned_agent_id: Optional[str] = None
    status: str
    dependencies: List[str] = Field(default_factory=list)
    risk_level: str
    output_result: Optional[Dict[str, Any]] = None
    created_at: datetime
    class Config:
        from_attributes = True

class GoalRunCreate(BaseModel):
    prompt: str
    mode: Optional[str] = "autonomous"  # autonomous or step_by_step
    workspace_path: Optional[str] = "./workspace"

class GoalRunResponse(BaseModel):
    id: str
    user_prompt: str
    status: str
    total_tokens: int
    total_cost: float
    created_at: datetime
    tasks: List[TaskResponse] = Field(default_factory=list)
    class Config:
        from_attributes = True

class ApprovalDecision(BaseModel):
    approval_id: str
    approved: bool
    reviewer_notes: Optional[str] = None

class ApprovalResponse(BaseModel):
    id: str
    run_id: str
    task_id: str
    action_type: str
    command: str
    risk_level: str
    reason: str
    status: str
    created_at: datetime
    class Config:
        from_attributes = True

class AuditLogResponse(BaseModel):
    id: str
    run_id: str
    agent_name: str
    action: str
    risk_level: str
    details: Dict[str, Any]
    timestamp: datetime
    class Config:
        from_attributes = True
