from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import secrets
import struct
import time
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple
import jwt

from backend.app.core.config import settings


class TokenError(Exception):
    pass


class RefreshTokenReuseDetected(TokenError):
    pass


class AuthTokenService:
    """Handles JWT access tokens, rotating refresh tokens with reuse detection, API keys, and RFC 6238 TOTP."""

    def __init__(self) -> None:
        # Tracks refresh token families: family_id -> {"active_jti": str, "used_jtis": set[str], "revoked": bool}
        self._refresh_families: Dict[str, Dict[str, Any]] = {}

    def create_access_token(
        self,
        subject: str,
        scopes: List[str],
        roles: List[str],
        expires_minutes: Optional[int] = None,
    ) -> str:
        now = datetime.datetime.now(datetime.timezone.utc)
        exp = now + datetime.timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        payload = {
            "sub": subject,
            "scopes": scopes,
            "roles": roles,
            "type": "access",
            "jti": str(uuid.uuid4()),
            "iat": int(now.timestamp()),
            "exp": int(exp.timestamp()),
        }
        return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

    def verify_access_token(self, token: str) -> Dict[str, Any]:
        try:
            payload = jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM],
                options={"require": ["exp", "sub", "jti", "type"]},
            )
            if payload.get("type") != "access":
                raise TokenError("Invalid token type")
            return payload
        except jwt.ExpiredSignatureError as e:
            raise TokenError("Access token expired") from e
        except jwt.InvalidTokenError as e:
            raise TokenError(f"Invalid access token: {str(e)}") from e

    def create_refresh_token(self, subject: str, family_id: Optional[str] = None) -> str:
        fam_id = family_id or str(uuid.uuid4())
        jti = str(uuid.uuid4())
        now = datetime.datetime.now(datetime.timezone.utc)
        exp = now + datetime.timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

        if fam_id not in self._refresh_families:
            self._refresh_families[fam_id] = {
                "active_jti": jti,
                "used_jtis": set(),
                "revoked": False,
            }
        else:
            self._refresh_families[fam_id]["active_jti"] = jti

        payload = {
            "sub": subject,
            "type": "refresh",
            "jti": jti,
            "fam": fam_id,
            "iat": int(now.timestamp()),
            "exp": int(exp.timestamp()),
        }
        return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

    def rotate_refresh_token(self, refresh_token: str) -> Tuple[str, str]:
        """Rotates a refresh token. Detects replay/reuse and revokes the entire token family."""
        try:
            payload = jwt.decode(
                refresh_token,
                settings.SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM],
                options={"require": ["exp", "sub", "jti", "fam", "type"]},
            )
        except jwt.InvalidTokenError as e:
            raise TokenError(f"Invalid refresh token: {str(e)}") from e

        if payload.get("type") != "refresh":
            raise TokenError("Invalid token type")

        fam_id = payload["fam"]
        jti = payload["jti"]
        subject = payload["sub"]

        fam = self._refresh_families.get(fam_id)
        if not fam:
            raise TokenError("Unknown refresh token family")
        if fam["revoked"]:
            raise RefreshTokenReuseDetected("Refresh token family has been revoked due to prior reuse")

        if jti in fam["used_jtis"] or jti != fam["active_jti"]:
            # Reuse detected! Revoke entire family immediately
            fam["revoked"] = True
            raise RefreshTokenReuseDetected(
                f"Security Alert: Refresh token reuse detected for family '{fam_id}'. All sessions revoked."
            )

        fam["used_jtis"].add(jti)
        new_refresh = self.create_refresh_token(subject=subject, family_id=fam_id)
        return subject, new_refresh

    @staticmethod
    def generate_api_key() -> Tuple[str, str, str]:
        """Generates (raw_key, prefix, key_hash)."""
        prefix_rand = secrets.token_hex(4)
        secret_part = secrets.token_urlsafe(32)
        prefix = f"{settings.API_KEY_PREFIX}{prefix_rand}"
        raw_key = f"{prefix}_{secret_part}"
        key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
        return raw_key, prefix, key_hash

    @staticmethod
    def hash_api_key(raw_key: str) -> str:
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    # =================================================================
    # RFC 6238 TOTP MFA (Pure Python)
    # =================================================================

    @staticmethod
    def generate_totp_secret() -> str:
        return base64.b32encode(secrets.token_bytes(20)).decode("ascii")

    @staticmethod
    def compute_totp(secret_b32: str, time_step: int = 30, offset: int = 0) -> str:
        key = base64.b32decode(secret_b32.upper().encode("ascii"))
        counter = int(time.time() // time_step) + offset
        msg = struct.pack(">Q", counter)
        digest = hmac.new(key, msg, hashlib.sha1).digest()
        pos = digest[-1] & 0x0F
        code = (struct.unpack(">I", digest[pos : pos + 4])[0] & 0x7FFFFFFF) % 1_000_000
        return f"{code:06d}"

    @classmethod
    def verify_totp(cls, secret_b32: str, code: str, window: int = 1) -> bool:
        if not code or not code.isdigit() or len(code) != 6:
            return False
        for offset in range(-window, window + 1):
            if secrets.compare_digest(cls.compute_totp(secret_b32, offset=offset), code):
                return True
        return False
