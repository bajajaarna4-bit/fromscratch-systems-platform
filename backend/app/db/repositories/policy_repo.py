from __future__ import annotations

from typing import List, Optional
from sqlalchemy import select

from backend.app.db.repositories.base_repo import BaseRepository
from backend.app.domain.models import Policy


class PolicyRepository(BaseRepository[Policy]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(Policy, session)

    async def get_by_name(self, name: str) -> Optional[Policy]:
        stmt = select(Policy).where(Policy.name == name)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_active_policies(self) -> List[Policy]:
        stmt = select(Policy).where(Policy.is_active == True).order_by(Policy.name)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
