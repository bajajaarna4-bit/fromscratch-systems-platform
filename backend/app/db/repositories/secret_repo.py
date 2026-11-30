from __future__ import annotations

from typing import List, Optional
from sqlalchemy import select

from backend.app.db.repositories.base_repo import BaseRepository
from backend.app.domain.models import Secret


class SecretRepository(BaseRepository[Secret]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(Secret, session)

    async def get_by_name(self, name: str) -> Optional[Secret]:
        stmt = select(Secret).where(Secret.name == name)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_all_metadata(self) -> List[Secret]:
        stmt = select(Secret).order_by(Secret.name)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
