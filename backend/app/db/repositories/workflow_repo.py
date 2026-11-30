from __future__ import annotations

from typing import List, Optional
from sqlalchemy import desc, select
from sqlalchemy.orm import selectinload

from backend.app.db.repositories.base_repo import BaseRepository
from backend.app.domain.models import (
    Checkpoint,
    RoutingDecision,
    TaskAttempt,
    TaskNode,
    Workflow,
    WorkflowRun,
)


class WorkflowRepository(BaseRepository[Workflow]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(Workflow, session)

    async def get_by_id_with_runs(self, workflow_id: str) -> Optional[Workflow]:
        stmt = (
            select(Workflow)
            .options(selectinload(Workflow.runs))
            .where(Workflow.id == workflow_id, Workflow.is_deleted == False)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_active(self, skip: int = 0, limit: int = 100) -> List[Workflow]:
        stmt = (
            select(Workflow)
            .where(Workflow.is_deleted == False)
            .order_by(desc(Workflow.created_at))
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class WorkflowRunRepository(BaseRepository[WorkflowRun]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(WorkflowRun, session)

    async def get_with_details(self, run_id: str) -> Optional[WorkflowRun]:
        stmt = (
            select(WorkflowRun)
            .options(
                selectinload(WorkflowRun.task_nodes).selectinload(TaskNode.attempts),
                selectinload(WorkflowRun.task_nodes).selectinload(TaskNode.tool_version),
                selectinload(WorkflowRun.approvals),
                selectinload(WorkflowRun.conflicts),
                selectinload(WorkflowRun.checkpoints),
            )
            .where(WorkflowRun.id == run_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_workflow(self, workflow_id: str, limit: int = 50) -> List[WorkflowRun]:
        stmt = (
            select(WorkflowRun)
            .options(selectinload(WorkflowRun.task_nodes))
            .where(WorkflowRun.workflow_id == workflow_id)
            .order_by(desc(WorkflowRun.created_at))
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class TaskNodeRepository(BaseRepository[TaskNode]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(TaskNode, session)

    async def get_by_run_and_node_id(self, run_id: str, node_id: str) -> Optional[TaskNode]:
        stmt = (
            select(TaskNode)
            .options(selectinload(TaskNode.attempts))
            .where(TaskNode.run_id == run_id, TaskNode.node_id == node_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_run(self, run_id: str) -> List[TaskNode]:
        stmt = (
            select(TaskNode)
            .options(selectinload(TaskNode.attempts))
            .where(TaskNode.run_id == run_id)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class CheckpointRepository(BaseRepository[Checkpoint]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(Checkpoint, session)

    async def get_latest_for_run(self, run_id: str) -> Optional[Checkpoint]:
        stmt = (
            select(Checkpoint)
            .where(Checkpoint.run_id == run_id)
            .order_by(desc(Checkpoint.sequence_number))
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_run(self, run_id: str) -> List[Checkpoint]:
        stmt = (
            select(Checkpoint)
            .where(Checkpoint.run_id == run_id)
            .order_by(Checkpoint.sequence_number)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class RoutingDecisionRepository(BaseRepository[RoutingDecision]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(RoutingDecision, session)

    async def list_for_run(self, run_id: str) -> List[RoutingDecision]:
        stmt = (
            select(RoutingDecision)
            .where(RoutingDecision.run_id == run_id)
            .order_by(RoutingDecision.created_at)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
