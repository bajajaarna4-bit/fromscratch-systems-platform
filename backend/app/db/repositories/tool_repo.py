from __future__ import annotations

from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.app.db.repositories.base_repo import BaseRepository
from backend.app.domain.models import Capability, Tool, ToolVersion


class ToolRepository(BaseRepository[Tool]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(Tool, session)

    async def get_by_id_with_versions(self, tool_id: str) -> Optional[Tool]:
        stmt = (
            select(Tool)
            .options(selectinload(Tool.versions).selectinload(ToolVersion.capabilities))
            .where(Tool.id == tool_id, Tool.is_deleted == False)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_active_tools(self, skip: int = 0, limit: int = 100) -> List[Tool]:
        stmt = (
            select(Tool)
            .options(selectinload(Tool.versions).selectinload(ToolVersion.capabilities))
            .where(Tool.is_deleted == False)
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class ToolVersionRepository(BaseRepository[ToolVersion]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(ToolVersion, session)

    async def get_by_tool_and_version(self, tool_id: str, version: str) -> Optional[ToolVersion]:
        stmt = (
            select(ToolVersion)
            .options(selectinload(ToolVersion.capabilities), selectinload(ToolVersion.tool))
            .where(ToolVersion.tool_id == tool_id, ToolVersion.version == version)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_capability(self, capability_name: str) -> List[ToolVersion]:
        stmt = (
            select(ToolVersion)
            .join(ToolVersion.capabilities)
            .options(selectinload(ToolVersion.capabilities), selectinload(ToolVersion.tool))
            .where(Capability.name == capability_name, ToolVersion.is_active == True)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class CapabilityRepository(BaseRepository[Capability]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(Capability, session)

    async def get_by_name(self, name: str) -> Optional[Capability]:
        stmt = select(Capability).where(Capability.name == name)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
