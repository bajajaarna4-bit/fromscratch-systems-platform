from __future__ import annotations

from typing import List, Optional

from backend.app.core.config import settings
from backend.app.core.crypto import EnvelopeEncryptionVault
from backend.app.db.unit_of_work import UnitOfWork
from backend.app.domain.models import Secret


class SecretsVaultService:
    """Manages envelope-encrypted secrets with key rotation and zero plaintext logging."""

    def __init__(self, master_key_hex: Optional[str] = None) -> None:
        self._key_version = 1
        self._crypto = EnvelopeEncryptionVault(master_key_hex or settings.VAULT_MASTER_KEY)

    async def store_secret(
        self,
        uow: UnitOfWork,
        name: str,
        plaintext_value: str,
        owner_id: str = "system",
        tags: Optional[List[str]] = None,
    ) -> Secret:
        enc_dek, enc_val, nonce = self._crypto.encrypt_secret(plaintext_value)
        existing = await uow.secrets.get_by_name(name)
        if existing:
            existing.encrypted_dek = enc_dek
            existing.encrypted_value = enc_val
            existing.nonce = nonce
            existing.key_version = self._key_version
            if tags is not None:
                existing.tags = tags
            secret = await uow.secrets.update(existing)
        else:
            secret = Secret(
                name=name,
                encrypted_dek=enc_dek,
                encrypted_value=enc_val,
                nonce=nonce,
                key_version=self._key_version,
                owner_id=owner_id,
                tags=tags or [],
            )
            await uow.secrets.create(secret)

        await uow.audit.record_event(
            actor_id=owner_id,
            actor_type="user",
            action="vault:store_secret",
            resource_type="secret",
            resource_id=name,
            payload={"key_version": self._key_version},  # Never log secret value!
        )
        return secret

    async def retrieve_secret(self, uow: UnitOfWork, name: str, actor_id: str = "system") -> str:
        secret = await uow.secrets.get_by_name(name)
        if not secret:
            raise KeyError(f"Secret '{name}' not found in vault")
        plaintext = self._crypto.decrypt_secret(
            secret.encrypted_dek, secret.encrypted_value, secret.nonce
        )
        await uow.audit.record_event(
            actor_id=actor_id,
            actor_type="system",
            action="vault:retrieve_secret",
            resource_type="secret",
            resource_id=name,
            payload={"key_version": secret.key_version},
        )
        return plaintext

    async def rotate_master_key(self, uow: UnitOfWork, new_master_key_hex: str, actor_id: str = "admin") -> int:
        """Rotates the Key Encryption Key (KEK) by decrypting with old KEK and re-encrypting with new KEK."""
        new_crypto = EnvelopeEncryptionVault(new_master_key_hex)
        all_secrets = await uow.secrets.list_all_metadata()
        new_version = self._key_version + 1

        for sec in all_secrets:
            plaintext = self._crypto.decrypt_secret(sec.encrypted_dek, sec.encrypted_value, sec.nonce)
            enc_dek, enc_val, nonce = new_crypto.encrypt_secret(plaintext)
            sec.encrypted_dek = enc_dek
            sec.encrypted_value = enc_val
            sec.nonce = nonce
            sec.key_version = new_version
            await uow.secrets.update(sec)

        self._crypto = new_crypto
        self._key_version = new_version

        await uow.audit.record_event(
            actor_id=actor_id,
            actor_type="user",
            action="vault:rotate_key",
            resource_type="vault",
            resource_id="master_kek",
            payload={"new_key_version": new_version, "rotated_count": len(all_secrets)},
        )
        return len(all_secrets)
