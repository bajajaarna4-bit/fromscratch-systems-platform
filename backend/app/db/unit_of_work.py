from __future__ import annotations

from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.repositories.audit_repo import AuditRepository
from backend.app.db.repositories.conflict_repo import (
    ApprovalRepository,
    ConflictRepository,
    LockRepository,
)
from backend.app.db.repositories.policy_repo import PolicyRepository
from backend.app.db.repositories.secret_repo import SecretRepository
from backend.app.db.repositories.tool_repo import (
    CapabilityRepository,
    ToolRepository,
    ToolVersionRepository,
)
from backend.app.db.repositories.user_repo import (
    ApiKeyRepository,
    RoleRepository,
    ScopeRepository,
    UserRepository,
)
from backend.app.db.repositories.workflow_repo import (
    CheckpointRepository,
    RoutingDecisionRepository,
    TaskNodeRepository,
    WorkflowRepository,
    WorkflowRunRepository,
)
from backend.app.db.session import async_session_factory


class UnitOfWork:
    def __init__(self, session: Optional[AsyncSession] = None) -> None:
        self._session_factory = async_session_factory
        self.session: AsyncSession = session or self._session_factory()
        self._is_external_session = session is not None

        # Instantiate repositories
        self.users = UserRepository(self.session)
        self.roles = RoleRepository(self.session)
        self.scopes = ScopeRepository(self.session)
        self.api_keys = ApiKeyRepository(self.session)
        self.policies = PolicyRepository(self.session)
        self.tools = ToolRepository(self.session)
        self.tool_versions = ToolVersionRepository(self.session)
        self.capabilities = CapabilityRepository(self.session)
        self.workflows = WorkflowRepository(self.session)
        self.workflow_runs = WorkflowRunRepository(self.session)
        self.task_nodes = TaskNodeRepository(self.session)
        self.checkpoints = CheckpointRepository(self.session)
        self.routing_decisions = RoutingDecisionRepository(self.session)
        self.locks = LockRepository(self.session)
        self.approvals = ApprovalRepository(self.session)
        self.conflicts = ConflictRepository(self.session)
        self.audit = AuditRepository(self.session)
        self.secrets = SecretRepository(self.session)

    async def __aenter__(self) -> "UnitOfWork":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:  # type: ignore[no-untyped-def]
        if exc_type:
            await self.rollback()
        else:
            await self.commit()

        if not self._is_external_session:
            await self.session.close()

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()
