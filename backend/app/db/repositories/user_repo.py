from __future__ import annotations

from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.app.db.repositories.base_repo import BaseRepository
from backend.app.domain.models import ApiKey, Role, Scope, User


class UserRepository(BaseRepository[User]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(User, session)

    async def get_by_email(self, email: str) -> Optional[User]:
        stmt = (
            select(User)
            .options(selectinload(User.roles).selectinload(Role.scopes))
            .where(User.email == email.lower(), User.is_deleted == False)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_with_roles(self, user_id: str) -> Optional[User]:
        stmt = (
            select(User)
            .options(selectinload(User.roles).selectinload(Role.scopes))
            .where(User.id == user_id, User.is_deleted == False)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_active_users(self, skip: int = 0, limit: int = 100) -> List[User]:
        stmt = (
            select(User)
            .options(selectinload(User.roles).selectinload(Role.scopes))
            .where(User.is_deleted == False)
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class RoleRepository(BaseRepository[Role]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(Role, session)

    async def get_by_name(self, name: str) -> Optional[Role]:
        stmt = select(Role).options(selectinload(Role.scopes)).where(Role.name == name)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_with_scopes(self) -> List[Role]:
        stmt = select(Role).options(selectinload(Role.scopes))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class ScopeRepository(BaseRepository[Scope]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(Scope, session)

    async def get_by_name(self, name: str) -> Optional[Scope]:
        stmt = select(Scope).where(Scope.name == name)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class ApiKeyRepository(BaseRepository[ApiKey]):
    def __init__(self, session) -> None:  # type: ignore[no-untyped-def]
        super().__init__(ApiKey, session)

    async def get_by_hash(self, key_hash: str) -> Optional[ApiKey]:
        stmt = select(ApiKey).options(selectinload(ApiKey.user)).where(ApiKey.key_hash == key_hash, ApiKey.is_active == True)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(self, user_id: str) -> List[ApiKey]:
        stmt = select(ApiKey).where(ApiKey.user_id == user_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
