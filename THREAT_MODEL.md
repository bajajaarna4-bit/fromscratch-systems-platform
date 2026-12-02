# NEXUS Orchestrator — STRIDE Threat Model

## 1. Scope & Trust Boundaries

NEXUS Orchestrator operates across four primary trust boundaries:
1. **External Client ↔ API Gateway**: Untrusted internet/browser requests authenticated via JWT / API Keys / TOTP.
2. **Orchestration Core ↔ LLM Planner**: Probabilistic model context where raw secrets MUST NEVER appear.
3. **Execution Engine ↔ Tool Adapters**: External HTTP services, MCP servers, and sandboxed subprocesses.
4. **Application Tier ↔ Persistence & Vault**: Encrypted storage (`Secret`), hash-chained `AuditLog`, and relational state.

---

## 2. STRIDE Analysis & Mitigations

| Category | Threat Scenario | Likelihood | Impact | Implemented Mitigation |
| :--- | :--- | :--- | :--- | :--- |
| **Spoofing** | Attacker replays stolen JWT or brute-forces user login | Medium | High | Short-lived JWTs (15m TTL), rotating refresh tokens with **family-wide reuse detection**, PBKDF2-SHA256 (600k rounds) / Argon2id password hashing, optional RFC 6238 TOTP MFA, SHA-256 hashed API keys. |
| **Spoofing** | Replayed ephemeral tool credential | Medium | High | `ScopeCeilingManager` mints single-use JWTs (`jti` tracked) bound to a specific `tool_id` and `run_id` with 60s TTL. |
| **Tampering** | Insider or attacker modifies historical audit logs | Low | Critical | `AuditRepository` computes a cryptographic SHA-256 hash chain (`prev_hash || seq || timestamp || actor || action || resource || payload_hash`). `/api/v1/audit/verify` validates integrity from genesis to head. |
| **Tampering** | Stale worker overwrites shared resource after lease expiry | Medium | High | Distributed `LockManager` issues monotonically increasing **fencing tokens**; mutations with stale tokens are rejected. |
| **Repudiation** | Operator denies approving a critical action (e.g., `email_send`) | Low | High | Approver separation (`requester_id != approver_id` enforced), immutable `Approval` records, and hash-chained `AuditLog` entries. |
| **Information Disclosure** | Secret leakage via LLM prompt or structured logs | High | Critical | Secrets stored with **AES-256-GCM envelope encryption** (KEK + per-secret DEK). LLM never receives raw secrets; `OutputSanitizer.redact_sensitive_data()` strips API keys, JWTs, emails, SSNs from logs/traces. |
| **Information Disclosure** | SSRF against cloud metadata (`169.254.169.254`) or internal network | High | Critical | `HttpRestAdapter` runs `validate_url_against_ssrf()` blocking private RFC1918, loopback, link-local, multicast, and metadata IPs after DNS resolution. |
| **Denial of Service** | Cyclic workflow DAG or API flood | High | Medium | Tarjan/DFS cycle rejection on DAG creation, per-user/tool/IP `TokenBucketRateLimiter`, `CircuitBreaker` per tool version, and `asyncio.wait_for` timeouts. |
| **Elevation of Privilege** | Indirect prompt injection in untrusted tool output hijacks planner | High | Critical | Three-tier channel separation (`data_only=True`), `OutputSanitizer` regex/heuristic stripping of injection payloads, and `ALLOWED_PLANNER_ACTIONS` allow-list. |
| **Elevation of Privilege** | Requester approves own critical-risk workflow step | Medium | High | Strict approver separation check + ABAC `PolicyEngine` (deny-by-default, `DENY > ALLOW`). |
