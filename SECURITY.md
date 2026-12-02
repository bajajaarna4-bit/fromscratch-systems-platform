# NEXUS Orchestrator — Security Architecture & Operations Guide

## 1. Authentication & Session Security
- **Password Hashing**: PBKDF2-HMAC-SHA256 (600,000 iterations) with per-user 16-byte cryptographic salt (`$pbkdf2-sha256$` prefix) and constant-time comparison (`secrets.compare_digest`).
- **JWT Access Tokens**: Signed with HS256, 15-minute TTL, required `exp`, `sub`, `jti`, `type` claims.
- **Rotating Refresh Tokens**: Tracked by token family (`fam`). Any reuse of a previously rotated refresh token immediately revokes the entire token family.
- **API Keys**: Prefixed (`nx_`), generated with `secrets.token_urlsafe(32)`, stored exclusively as SHA-256 digests.
- **MFA**: RFC 6238 6-digit TOTP with ±1 time-step drift tolerance.

## 2. Authorization (RBAC + ABAC)
- **Deny-by-Default**: `PolicyEngine.evaluate()` returns `DENY` unless an active `ALLOW` policy matches `(subject, action, resource, context)` and no `DENY` policy matches.
- **Explicit Precedence**: `DENY > REQUIRE_APPROVAL > ALLOW`.
- **Scope Ceilings**: Each `WorkflowRun` is bounded by a `scope_ceiling` (intersection of user scopes and requested ceiling). Each `TaskNode` receives only the minimal scopes required by its selected tool.

## 3. Secrets Vault & Key Rotation
- Implemented in `backend/app/security/vault.py` & `backend/app/core/crypto.py`.
- **Envelope Encryption**: Each secret is encrypted with a fresh 256-bit DEK using AES-256-GCM; the DEK is wrapped using the Master KEK.
- **Key Rotation**: `SecretsVaultService.rotate_master_key()` atomically re-wraps all stored secrets under a new KEK version and records an audit event without logging plaintext.

## 4. Tool Execution & Prompt-Injection Defense
- **Strict Input/Output Validation**: JSON Schema validation on every tool invocation (`jsonschema`).
- **Untrusted Data Isolation**: Tool outputs are wrapped with `data_only=True`. `OutputSanitizer` scans for instruction-override patterns (`ignore previous instructions`, `system override`, `<|im_start|>`, etc.) and neutralizes them.
- **SSRF Guard**: `HttpRestAdapter` blocks `localhost`, `127.0.0.1`, `::1`, `169.254.169.254`, and all private/reserved IPv4/IPv6 ranges.
- **Subprocess Sandbox**: `SubprocessSandboxAdapter` scrubs sensitive environment variables (`SECRET_KEY`, `VAULT_MASTER_KEY`, `DATABASE_URL`, API keys) and enforces execution timeouts.

## 5. Tamper-Evident Audit Logging
- Every security-relevant event (auth, policy evaluation, vault access, tool registration, approval, conflict resolution) is appended to `audit_logs` with a SHA-256 hash linking `prev_hash` and `sequence_number`.
- Integrity can be verified at any time via `GET /api/v1/audit/verify`.
