import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Boolean, Integer, Float, DateTime, JSON, ForeignKey
from sqlalchemy.orm import relationship
from app.core.database import Base

def gen_uuid():
    return str(uuid.uuid4())

def utc_now():
    return datetime.now(timezone.utc)

class User(Base):
    __tablename__ = "users"
    id = Column(String(36), primary_key=True, default=gen_uuid)
    email = Column(String(255), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(50), default="developer")  # admin, developer, auditor
    created_at = Column(DateTime, default=utc_now)

class Organization(Base):
    __tablename__ = "organizations"
    id = Column(String(36), primary_key=True, default=gen_uuid)
    name = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=utc_now)

class Agent(Base):
    __tablename__ = "agents"
    id = Column(String(36), primary_key=True, default=gen_uuid)
    name = Column(String(100), nullable=False)
    role = Column(String(50), nullable=False)  # planner, coder, devops, researcher, designer, verifier, analyst
    system_prompt = Column(Text, nullable=False)
    model = Column(String(50), default="mock")
    permissions = Column(JSON, default=list)  # ["fs:read", "fs:write", "shell:execute", ...]
    created_at = Column(DateTime, default=utc_now)

class GoalRun(Base):
    __tablename__ = "goal_runs"
    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_prompt = Column(Text, nullable=False)
    status = Column(String(50), default="pending")  # pending, planning, executing, verifying, completed, failed, paused
    total_tokens = Column(Integer, default=0)
    total_cost = Column(Float, default=0.0)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)
    
    tasks = relationship("Task", back_populates="run", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="run", cascade="all, delete-orphan")

class Task(Base):
    __tablename__ = "tasks"
    id = Column(String(36), primary_key=True, default=gen_uuid)
    run_id = Column(String(36), ForeignKey("goal_runs.id"), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    assigned_agent_id = Column(String(36), ForeignKey("agents.id"), nullable=True)
    status = Column(String(50), default="pending")  # pending, ready, running, waiting_approval, completed, failed
    dependencies = Column(JSON, default=list)  # List of Task IDs
    risk_level = Column(String(50), default="READ_ONLY")  # READ_ONLY, REVERSIBLE, DESTRUCTIVE, SYSTEM_CRITICAL
    output_result = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=utc_now)
    completed_at = Column(DateTime, nullable=True)

    run = relationship("GoalRun", back_populates="tasks")

class PendingApproval(Base):
    __tablename__ = "pending_approvals"
    id = Column(String(36), primary_key=True, default=gen_uuid)
    run_id = Column(String(36), ForeignKey("goal_runs.id"), nullable=False)
    task_id = Column(String(36), ForeignKey("tasks.id"), nullable=False)
    action_type = Column(String(100), nullable=False)
    command = Column(Text, nullable=False)
    risk_level = Column(String(50), nullable=False)
    reason = Column(Text, nullable=False)
    status = Column(String(50), default="pending")  # pending, approved, rejected
    created_at = Column(DateTime, default=utc_now)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(String(36), primary_key=True, default=gen_uuid)
    run_id = Column(String(36), ForeignKey("goal_runs.id"), nullable=False)
    agent_name = Column(String(100), nullable=False)
    action = Column(String(100), nullable=False)
    risk_level = Column(String(50), nullable=False)
    details = Column(JSON, default=dict)
    timestamp = Column(DateTime, default=utc_now)

    run = relationship("GoalRun", back_populates="audit_logs")

class MemoryEntry(Base):
    __tablename__ = "memory_entries"
    id = Column(String(36), primary_key=True, default=gen_uuid)
    scope = Column(String(50), default="shared")  # shared or agent-specific
    agent_id = Column(String(36), nullable=True)
    key = Column(String(255), index=True)
    content = Column(Text, nullable=False)
    metadata_json = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utc_now)
