# NEXUS Orchestrator — System Architecture

## 1. Executive Summary & Vision

**NEXUS Orchestrator** is an enterprise-grade, multi-tool orchestration agent platform engineered to execute mission-critical, complex, distributed agentic workflows. Built with an uncompromising focus on **Security First, Correctness Second, Deep Backend Mechanics Third, and a Visually Stunning Always-Alive Frontend Fourth**, NEXUS provides resilient DAG execution, dynamic capability-based routing, zero-trust credential isolation, tamper-evident audit logging, and automated multi-layer conflict resolution.

---

## 2. Architectural Principles & Priorities

1. **Security as Tier-0 Invariant**:
   - Least privilege per workflow and per task node.
   - Zero-trust tool execution: tool outputs are treated as untrusted user data, never as execution instructions.
   - Short-lived, single-use, scoped credentials for tool invocations; secrets are sealed in an AES-256-GCM envelope vault and never revealed to LLMs.
   - Strict SSRF defense, sub-process sandboxing, token bucket rate-limiting, and SHA-256 hash-chained tamper-evident audit trails.
2. **Deterministic Correctness**:
   - Mathematical DAG validation (Tarjan/DFS cycle detection).
   - Fencing tokens for distributed resource locks, eliminating split-brain race conditions.
   - Deadlock detection via wait-for graph cycle resolution.
   - Checkpointing after every node execution for deterministic crash recovery and time-travel replay.
3. **Pluggable & Decoupled Abstractions**:
   - Capability-based routing: planners request capabilities (e.g. `web.search`), not brittle tool identifiers.
   - Dynamic multi-adapter tool registry supporting Python functions, REST/OpenAPI, MCP servers, isolated sub-processes, and sub-agents.
   - Storage abstractions with dual-mode drivers: PostgreSQL + Redis in production, SQLite async + In-Memory pub/sub/locks in development/test.
4. **Resilient Self-Healing & Sagas**:
   - Multi-version canary routing, circuit breaking (Closed, Open, Half-Open), and EMA-based adaptive reliability scoring.
   - Transactional saga rollbacks with inverse compensation execution for side-effecting operations.
   - Result conflict resolution via reliability-weighted voting and LLM verifier judges.
5. **Always-Alive Futuristic UI**:
   - Reactive 60fps glassmorphic command center with ambient dynamic starfields, pulsing DAG execution nodes, flowing edge data packets, live conflict timelines, and instant approval queues.

---

## 3. High-Level System Architecture Diagram

```mermaid
flowchart TD
    subgraph UI ["Client Tier (React 18 + TS + Framer Motion)"]
        Dashboard["Mission Control & Dashboard"]
        DAGView["Living Workflow Graph (React Flow)"]
        Inspector["Routing & Health Inspector"]
        ApprovalUI["Approval & Conflict Timeline"]
    end

    subgraph API ["Gateway & Security Perimeter (FastAPI)"]
        AuthMiddleware["Argon2id / JWT / MFA / API Key Auth"]
        RateLimiter["Token Bucket Rate Limiter"]
        PolicyEngine["ABAC/RBAC Policy Engine (Deny-by-default)"]
        AuditChaining["Tamper-Evident SHA-256 Audit Chain"]
        APIRouter["API v1 Endpoints & WebSockets"]
    end

    subgraph Core ["Orchestration Core"]
        Planner["Goal-to-DAG Planner + Dynamic Replanner"]
        CapRouter["Capability Scoring Engine (Weights & Strategies)"]
        Scheduler["Topological Scheduler + Priority Fair Queue"]
        ConflictEngine["Resource Locks + Deadlock Detector + Merging"]
        SagaCoordinator["Saga Compensation Coordinator"]
    end

    subgraph Registry ["Dynamic Tool Registry & Adapters"]
        ToolStore["Tool Manifest Store & Semver Resolver"]
        HealthMonitor["Health Probes & Circuit Breakers"]
        SemanticIdx["Semantic Capability Index"]
        PyAdapter["Python Function Adapter"]
        HttpAdapter["HTTP/REST Adapter (SSRF Guarded)"]
        McpAdapter["MCP Client Adapter"]
        SandboxAdapter["Subprocess Sandbox Adapter"]
        AgentAdapter["Sub-Agent Adapter"]
    end

    subgraph Data ["Persistence & Vault"]
        SQLStore[("PostgreSQL / SQLite Database")]
        StateCache[("Redis / In-Memory State Cache")]
        SecretsVault["Envelope Encrypted AES-256-GCM Vault"]
        ArtifactStore["Typed Artifact Store"]
    end

    UI <-->|REST v1 & WS Stream| API
    API --> AuthMiddleware --> RateLimiter --> PolicyEngine --> APIRouter
    APIRouter --> Core
    Core --> CapRouter --> Registry
    Core --> Scheduler --> ConflictEngine
    Core --> SagaCoordinator
    Registry --> PyAdapter & HttpAdapter & McpAdapter & SandboxAdapter & AgentAdapter
    Core <--> SQLStore & StateCache & SecretsVault & ArtifactStore
    APIRouter --> AuditChaining --> SQLStore
```

---

## 4. Module Decomposition

### 4.1 Backend (`/backend/app/`)

- **`core/`**:
  - `config.py`: Pydantic settings loading from environment with strict validation.
  - `crypto.py`: AES-256-GCM envelope encryption, key derivation (HKDF/PBKDF2), secret masking.
  - `tokens.py`: JWT access token signing, rotating refresh tokens with replay detection, API key generation & hashing.
  - `telemetry.py`: OpenTelemetry tracer setup, spans for planner -> router -> executor -> tools.
  - `logging.py`: Structured JSON logger with correlation IDs and PII/secret redaction filters.
  - `events.py`: In-process and distributed asynchronous pub/sub event bus for real-time WebSocket streaming.

- **`domain/`**:
  - Declarative SQLAlchemy models and Pydantic DTOs for all system entities:
    `User`, `Role`, `Scope`, `Policy`, `Tool`, `ToolVersion`, `Capability`, `Workflow`, `WorkflowRun`, `TaskNode`, `TaskAttempt`, `Lock`, `Approval`, `AuditLog`, `Conflict`, `Checkpoint`, `Secret`, `ApiKey`, `RoutingDecision`.

- **`db/`**:
  - `session.py`: Async engine and session factory supporting PostgreSQL (`asyncpg`) and SQLite (`aiosqlite`).
  - `unit_of_work.py`: Unit of work pattern wrapping transactions and repositories cleanly.
  - `repositories/`: Dedicated typed repositories for users, policies, tools, workflows, runs, approvals, conflicts, and audit records.
  - `seed.py`: Deterministic seed script provisioning administrator, operator, guest, demo tools, and full end-to-end demo workflows.

- **`registry/`**:
  - `manifest.py`: Pydantic model for rich tool manifests (semver, JSON schemas, risk levels, cost estimates, side effects, idempotent flags).
  - `registry.py`: Dynamic registry service managing runtime registration, hot updates, deprecations, and rollback without restart.
  - `health.py`: Rolling success rate calculation, latency percentiles (p50/p95), circuit breaker state machine (`CLOSED`, `OPEN`, `HALF_OPEN`).
  - `semantic.py`: Vector and keyword capability matching with cosine similarity and local fallback embedder.

- **`adapters/`**:
  - `base.py`: Abstract `ToolAdapter` protocol.
  - `python_adapter.py`: Dynamic secure in-process execution of verified Python callables.
  - `http_adapter.py`: Async HTTP client with strict SSRF filtering (blocks loopback, link-local, private RFC 1918, cloud metadata IPs).
  - `mcp_adapter.py`: Model Context Protocol client communicating via JSON-RPC.
  - `sandbox_adapter.py`: Sub-process execution with CPU/memory limits, process isolation, environment scrubbing, and dropped privileges.
  - `agent_adapter.py`: Recursive agent delegation supporting hierarchical multi-agent teams.

- **`router/`**:
  - `scoring.py`: Multi-objective scoring function:
    $$\text{Score} = w_{\text{cap}} S_{\text{cap}} + w_{\text{rel}} S_{\text{rel}} + w_{\text{lat}} S_{\text{lat}} + w_{\text{cost}} S_{\text{cost}} + w_{\text{fresh}} S_{\text{fresh}} + w_{\text{sec}} S_{\text{sec}}$$
  - `strategies.py`: Concrete routing algorithms:
    - `BestScoreStrategy`: highest aggregate score.
    - `CheapestStrategy`: minimal monetary cost subject to acceptable score.
    - `FastestStrategy`: lowest historical p95 latency.
    - `RedundancyStrategy`: concurrent invocation of $N$ tools with quorum comparison.
    - `CanaryStrategy`: probabilistic routing to newer/experimental tool versions.
  - `learner.py`: Exponential Moving Average (EMA) updater for tool reliability and latency tracking, including Bayesian cold-start priors.

- **`security/`**:
  - `auth.py`: Password hashing (Argon2id/bcrypt/PBKDF2), JWT verification, TOTP validation.
  - `policy_engine.py`: ABAC policy evaluator evaluating `(subject, action, resource, context)` with deny-by-default and policy version tracking.
  - `scoping.py`: Dynamic scope derivation, granting minimal single-use tokens to task executions.
  - `sanitizer.py`: Tool output inspection, prompt-injection pattern heuristics, instruction stripping, and action allow-lists.
  - `ssrf.py`: Robust IP resolution and subnet boundary enforcement.
  - `vault.py`: Envelope-encrypted secret management with versioned Key Encryption Keys (KEK) and Data Encryption Keys (DEK).
  - `audit.py`: Hash-chained tamper-evident audit journal:
    $$\text{Hash}_i = \text{SHA-256}(\text{Hash}_{i-1} \,\|\, \text{Timestamp} \,\|\, \text{Actor} \,\|\, \text{Action} \,\|\, \text{Payload})$$
  - `rate_limit.py`: Token bucket rate limiting with Redis and memory backends.

- **`planner/`**:
  - `planner.py`: Goal decomposition into a typed DAG of capabilities, inputs, dependencies, risk levels, and retry policies.
  - `validator.py`: Cycle detection and graph topology validation.
  - `replanner.py`: Sub-DAG dynamic rewriting upon permanent node failure.

- **`executor/`**:
  - `scheduler.py`: Topological concurrency engine with global and per-tool semaphores, priority queue, and fair scheduling.
  - `task_runner.py`: Reliable task runner managing timeouts, jittered exponential backoff, idempotency keys, dead-letter quarantine.
  - `checkpoints.py`: State snapshotting and crash recovery engine.
  - `artifacts.py`: Typed inter-node data routing and artifact persistence.

- **`conflicts/`**:
  - `locks.py`: Distributed lease manager with incrementing fencing tokens.
  - `deadlock.py`: Wait-for dependency graph with cycle detection and automated victim resolution.
  - `concurrency.py`: Optimistic concurrency control (ETags/versions), 3-way merging, and LWW audit trails.
  - `voting.py`: Result conflict resolution via reliability weighting and LLM verifier adjudication.
  - `saga.py`: Transactional compensation coordinator running compensations in reverse topological order.

- **`llm/`**:
  - `interface.py`: Abstract LLM provider interface.
  - `mock.py`: High-fidelity deterministic MockLLM supporting offline planning, tool synthesis, verification, and injection defense testing.
  - `providers.py`: OpenAI and Anthropic API connectors.

- **`observability/`**:
  - `metrics.py`: Prometheus counter, gauge, and histogram registry.
  - `accounting.py`: Fine-grained token and monetary cost tracker.

- **`api/`**:
  - FastAPI routers for `/api/v1/{auth,users,roles,policies,tools,capabilities,workflows,runs,approvals,conflicts,audit,metrics,settings}`.
  - WebSocket handler for `/api/v1/ws` broadcasting live system events.

---

## 5. Security Architecture (Threat Model & Defense in Depth)

| Threat Category (STRIDE) | Attack Vector | NEXUS Defense Mechanism |
| :--- | :--- | :--- |
| **Spoofing** | Compromised user or forged tool token | Short-lived JWTs, rotating refresh tokens with reuse detection, HMAC API keys, optional TOTP MFA. |
| **Tampering** | Tool altering execution state or audit records | Output JSON Schema enforcement, sanitization, immutable SHA-256 hash-chained audit log with verification endpoint. |
| **Repudiation** | Operator denying an approval or policy change | Signed audit entries, approver separation (cannot approve own request), cryptographic hash chain. |
| **Information Disclosure** | Tool leaking credentials or LLM exposing secrets | Envelope encryption (AES-256-GCM), short-lived ephemeral tokens, redaction filter on all logs/traces, LLM never sees raw secrets. |
| **Denial of Service** | Infinite workflow loop or tool resource exhaustion | Cycle detection on DAG construction, per-user/tool token bucket rate limiting, process sandboxing, circuit breakers. |
| **Elevation of Privilege** | Prompt injection via untrusted tool response | Untrusted data tagging, boundary separation between system/user/tool channels, strict action allow-list for subsequent planning. |

---

## 6. Execution & Conflict Resolution Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor User as Operator / Client
    participant Planner as LLM Planner
    participant Engine as Parallel Execution Engine
    participant Router as Capability Router
    participant LockMgr as Lock Manager & Deadlock Detector
    participant Adapter as Tool Adapter
    participant Saga as Saga Coordinator

    User->>Planner: Submit Goal
    Planner->>Planner: Formulate DAG + Tarjan Cycle Check
    Planner->>Engine: Enqueue Validated DAG
    Engine->>Engine: Compute In-degree 0 Nodes (Parallel)

    loop For each ready TaskNode
        Engine->>Router: Resolve Capability (e.g. "db.query")
        Router->>Router: Score Candidates (EMA reliability, latency, cost)
        Router-->>Engine: Winning Tool + Fallback Chain
        
        alt Tool requires Exclusive Resource
            Engine->>LockMgr: Acquire Lease (with Fencing Token)
            LockMgr->>LockMgr: Wait-For Cycle Check (Deadlock Detection)
            LockMgr-->>Engine: Grant Lease(token=T1)
        end

        alt Risk Level == HIGH or CRITICAL
            Engine->>User: Request Human-in-the-Loop Approval
            User-->>Engine: Approve Task Execution
        end

        Engine->>Adapter: Execute Tool with Scoped Ephemeral Token
        Adapter-->>Engine: Raw Output
        Engine->>Engine: Sanitize Output + Validate Schema + Injection Defense
        Engine->>Engine: Save Checkpoint to DB + Stream WS Event

        alt Task Fails Permanently & Has Compensations
            Engine->>Saga: Trigger Compensation Rollback
            Saga->>Adapter: Execute Inverse Compensations in Reverse Order
        end
    end

    Engine-->>User: Workflow Completed Successfully
```

---

## 7. Frontend Design System & Architecture

The frontend is crafted as a **deep-space cyberpunk cockpit** designed for mission-critical orchestration:
- **Palette**: Deep Void (`#050814`), Nebula Glass (`rgba(13, 19, 39, 0.75)`), Electric Cyan (`#00F0FF`), Neon Violet (`#9D00FF`), Laser Amber (`#FFB800`), Bio Red (`#FF2A6D`).
- **Interactive DAG (React Flow)**:
  - Custom glassmorphic nodes displaying capability badges, risk meters, and live status.
  - Dynamic animated particles flowing along edges indicating inter-node data routing.
  - Active execution glow, ripple animation on success, vibrational alert on failure.
- **Ambient Canvas/WebGL Background**:
  - Starfield / drifting particles with parallax responsiveness to mouse motion.
- **Always-Alive Reactive Updates**:
  - Full-duplex WebSocket connection updating node states, logs, and telemetry in real time.
  - Animated number counters, live circuit-breaker health rings, and smooth layout spring transitions.
- **Security & Accessibility**:
  - No secrets in localStorage.
  - Strict HTML sanitization for tool outputs (zero `dangerouslySetInnerHTML`).
  - WCAG AA contrast compliance and keyboard navigation.

---

## 8. Verification, Testing & Quality Targets

- **Test Suite**:
  - Unit tests: domain entities, cryptographic vault, policy engine, adapters, scoring engine.
  - Integration tests: database persistence, repository layer, API endpoints, WebSocket streams.
  - Property-based testing: DAG cycle detection, lock manager deadlock resolution, scheduler fairness.
  - Security test suite: prompt injection rejection, SSRF blocking, JWT replay attack rejection, rate limiting enforcement, audit tampering detection.
  - End-to-end demo test: complete multi-step demo workflow execution with crash recovery and conflict resolution.
- **Code Quality**:
  - Static typing with `mypy --strict`.
  - Linting and formatting with `ruff`.
  - Zero placeholder stubs.
