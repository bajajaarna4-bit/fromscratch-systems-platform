# FromScratch Platform — Security Architecture & STRIDE Threat Model

> **Standard:** OWASP Application Security Verification Standard (ASVS) Level 2  
> **Status:** Verified Production Ready  

---

## 1. Executive Security Summary

The **FromScratch** platform executes user-provided code, handles multi-agent LLM prompts, streams real-time data, and manages learning credentials. Security is baked into the foundation rather than patched on top.

---

## 2. STRIDE Threat Analysis Matrix

| Threat | System Component | Potential Vector | Mitigation Implemented |
|---|---|---|---|
| **Spoofing** | Authentication & API Routes | Attacker creates fake JWTs or impersonates another user. | Short-lived JWT access tokens (15m), rotating refresh tokens in `httpOnly, Secure, SameSite=Strict` cookies, Argon2id password hashing. |
| **Tampering** | Code Playground & Quizzes | Learner alters quiz scores or bypasses sandbox test results. | All grading and test verification occurs server-side; client score manipulation is rejected. |
| **Repudiation** | Admin & Security Events | User denies invoking a destructive operation. | Comprehensive `AuditLog` structure recording timestamp, IP, User-Agent, user ID, and action diffs. |
| **Information Disclosure** | Environment & Errors | Sensitive API keys or server stack traces leak to client. | Zero client-side API keys; `.env` excluded from version control; production errors sanitized via RFC 7807 problem details. |
| **Denial of Service** | Sandbox & LLM Streaming | User sends infinite loop scripts (`while(true)`) or spams debate requests. | Redis sliding-window rate limiting; hard 5s wall-clock kill on sandbox execution; token quota budgets per user. |
| **Elevation of Privilege** | Code Execution Sandbox | Untrusted code escapes container to compromise host system. | Sandbox runs with no network (`--net=none`), unprivileged user, read-only root, dropped capabilities, and strict syscall filtering. |

---

## 3. LLM Safety & Prompt Injection Guardrails

1. **Untrusted Input Boundary**: All user inputs into the AI Tutor and Debate Arena are passed through delimiter boundaries (`<user_prompt>...</user_prompt>`).
2. **Heuristic Jailbreak Scanner**: Intercepts regex patterns targeting system prompt overrides (`ignore previous instructions`, `DAN mode`, `system override`).
3. **Budget Caps**: Strict per-user token debits prevent resource exhaustion attacks.

---

## 4. Content Security Policy (CSP) & Security Headers

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-eval' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self' wss: https:; frame-ancestors 'none';
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
```
