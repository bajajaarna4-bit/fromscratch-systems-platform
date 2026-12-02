from __future__ import annotations

import datetime
import uuid
from typing import Any, Dict, List, Optional, Set
import jwt

from backend.app.core.config import settings
from backend.app.security.auth import TokenError


class ScopedCredentialError(TokenError):
    pass


class ScopeCeilingManager:
    """Enforces least-privilege scope ceilings and single-use short-lived tool credentials."""

    def __init__(self) -> None:
        self._consumed_jtis: Set[str] = set()

    @staticmethod
    def compute_run_ceiling(user_scopes: List[str], requested_ceiling: Optional[List[str]] = None) -> Set[str]:
        user_set = set(user_scopes)
        if not requested_ceiling:
            return user_set
        if "*" in user_set or "admin:all" in user_set:
            return set(requested_ceiling)
        return user_set & set(requested_ceiling)

    @staticmethod
    def compute_task_minimal_scopes(run_ceiling: Set[str], tool_required_scopes: List[str]) -> Set[str]:
        req = set(tool_required_scopes)
        if "*" in run_ceiling or "admin:all" in run_ceiling:
            return req
        missing = req - run_ceiling
        if missing:
            raise ScopedCredentialError(
                f"Task exceeds workflow scope ceiling. Missing scopes: {sorted(missing)}"
            )
        return req

    def mint_single_use_tool_credential(
        self,
        run_id: str,
        task_node_id: str,
        tool_id: str,
        scopes: Set[str],
        ttl_seconds: int = 60,
    ) -> str:
        """Mints a short-lived, single-use JWT credential scoped strictly to one tool call."""
        now = datetime.datetime.now(datetime.timezone.utc)
        exp = now + datetime.timedelta(seconds=ttl_seconds)
        jti = str(uuid.uuid4())

        payload = {
            "sub": f"task:{task_node_id}",
            "run_id": run_id,
            "tool_id": tool_id,
            "scopes": sorted(scopes),
            "type": "ephemeral_tool",
            "jti": jti,
            "iat": int(now.timestamp()),
            "exp": int(exp.timestamp()),
        }
        return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

    def consume_tool_credential(self, token: str, expected_tool_id: str) -> Dict[str, Any]:
        """Validates and consumes a single-use tool credential, preventing replay."""
        try:
            payload = jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM],
                options={"require": ["exp", "sub", "jti", "type", "tool_id"]},
            )
        except jwt.InvalidTokenError as e:
            raise ScopedCredentialError(f"Invalid ephemeral tool credential: {str(e)}") from e

        if payload.get("type") != "ephemeral_tool":
            raise ScopedCredentialError("Credential is not an ephemeral tool token")
        if payload.get("tool_id") != expected_tool_id:
            raise ScopedCredentialError(
                f"Credential bound to tool '{payload.get('tool_id')}', not '{expected_tool_id}'"
            )

        jti = payload["jti"]
        if jti in self._consumed_jtis:
            raise ScopedCredentialError(f"Replay detected: ephemeral tool credential '{jti}' already consumed")

        self._consumed_jtis.add(jti)
        return payload
