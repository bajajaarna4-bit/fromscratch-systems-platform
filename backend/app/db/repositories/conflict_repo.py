from __future__ import annotations

import datetime
from typing import List, Optional
from sqlalchemy import desc, select

from backend.app.db.repositories.base_repo import BaseRepository
from backend.app.domain.models import Approval, Conflict, Lock


class LockRepository(BaseRepository[Lock]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(Lock, session)

    async def get_by_resource_id(self, resource_id: str) -> Optional[Lock]:
        stmt = select(Lock).where(Lock.resource_id == resource_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_lock(self, resource_id: str) -> Optional[Lock]:
        now = datetime.datetime.now(datetime.timezone.utc)
        stmt = select(Lock).where(Lock.resource_id == resource_id, Lock.expires_at > now)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class ApprovalRepository(BaseRepository[Approval]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(Approval, session)

    async def list_pending(self) -> List[Approval]:
        stmt = select(Approval).where(Approval.status == "pending").order_by(desc(Approval.created_at))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_for_run(self, run_id: str) -> List[Approval]:
        stmt = select(Approval).where(Approval.run_id == run_id).order_by(desc(Approval.created_at))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class ConflictRepository(BaseRepository[Conflict]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(Conflict, session)

    async def list_for_run(self, run_id: str) -> List[Conflict]:
        stmt = select(Conflict).where(Conflict.run_id == run_id).order_by(desc(Conflict.created_at))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_unresolved(self) -> List[Conflict]:
        stmt = (
            select(Conflict)
            .where(Conflict.status.in_(["detected", "resolving", "escalated"]))
            .order_by(desc(Conflict.created_at))
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
