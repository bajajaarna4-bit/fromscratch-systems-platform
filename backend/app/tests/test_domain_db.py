from __future__ import annotations

import datetime
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.crypto import (
    EnvelopeEncryptionVault,
    hash_password,
    verify_password,
)
from backend.app.db.unit_of_work import UnitOfWork
from backend.app.domain.enums import (
    ApprovalStatus,
    ConflictStatus,
    ConflictType,
    PolicyEffect,
    RiskLevel,
    TaskStatus,
    ToolStatus,
    WorkflowStatus,
)
from backend.app.domain.models import (
    Approval,
    Capability,
    Checkpoint,
    Conflict,
    Lock,
    Policy,
    Role,
    Scope,
    Secret,
    TaskNode,
    Tool,
    ToolVersion,
    User,
    Workflow,
    WorkflowRun,
)


@pytest.mark.asyncio
async def test_password_hashing_and_verification() -> None:
    password = "SuperSecretPassword123!"
    hashed = hash_password(password)

    assert hashed.startswith("$pbkdf2-sha256$")
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


@pytest.mark.asyncio
async def test_envelope_encryption_vault() -> None:
    vault = EnvelopeEncryptionVault("0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef")
    secret_value = "sk_live_very_secret_api_key_456"

    enc_dek, enc_val, nonce = vault.encrypt_secret(secret_value)
    assert enc_dek != secret_value
    assert enc_val != secret_value

    decrypted = vault.decrypt_secret(enc_dek, enc_val, nonce)
    assert decrypted == secret_value


@pytest.mark.asyncio
async def test_user_and_role_repositories(uow: UnitOfWork) -> None:
    scope = Scope(name="test:scope", description="A test scope", risk_level="low")
    await uow.scopes.create(scope)

    role = Role(name="tester", description="Tester role", scopes=[scope])
    await uow.roles.create(role)

    user = User(
        email="test@nexus.local",
        hashed_password=hash_password("Password123!"),
        full_name="Test User",
        roles=[role],
    )
    await uow.users.create(user)
    await uow.commit()

    fetched = await uow.users.get_by_email("test@nexus.local")
    assert fetched is not None
    assert fetched.full_name == "Test User"
    assert len(fetched.roles) == 1
    assert fetched.roles[0].name == "tester"
    assert len(fetched.roles[0].scopes) == 1
    assert fetched.roles[0].scopes[0].name == "test:scope"


@pytest.mark.asyncio
async def test_tool_version_and_capabilities(uow: UnitOfWork) -> None:
    cap = Capability(name="web.search", description="Search capability", category="web")
    await uow.capabilities.create(cap)

    tool = Tool(
        id="search_tool",
        name="Search Tool",
        description="Search tool description",
        status=ToolStatus.ACTIVE.value,
        risk_level=RiskLevel.LOW.value,
    )
    await uow.tools.create(tool)

    version = ToolVersion(
        tool_id="search_tool",
        version="1.0.0",
        adapter_type="python",
        capabilities=[cap],
    )
    await uow.tool_versions.create(version)
    await uow.commit()

    tools_for_cap = await uow.tool_versions.list_by_capability("web.search")
    assert len(tools_for_cap) == 1
    assert tools_for_cap[0].tool_id == "search_tool"
    assert tools_for_cap[0].version == "1.0.0"


@pytest.mark.asyncio
async def test_workflow_run_lifecycle(uow: UnitOfWork) -> None:
    wf = Workflow(
        id="wf-test-1",
        name="Test Workflow",
        definition={"nodes": [], "edges": []},
    )
    await uow.workflows.create(wf)

    run = WorkflowRun(
        id="run-test-1",
        workflow_id="wf-test-1",
        status=WorkflowStatus.RUNNING.value,
        inputs={"param": "value"},
    )
    await uow.workflow_runs.create(run)

    node = TaskNode(
        run_id="run-test-1",
        node_id="step_1",
        capability="web.search",
        status=TaskStatus.COMPLETED.value,
        inputs={"q": "nexus"},
        outputs={"res": "found"},
    )
    await uow.task_nodes.create(node)

    cp = Checkpoint(
        run_id="run-test-1",
        node_id="step_1",
        sequence_number=1,
        state_snapshot={"step_1": {"res": "found"}},
    )
    await uow.checkpoints.create(cp)
    await uow.commit()

    loaded_run = await uow.workflow_runs.get_with_details("run-test-1")
    assert loaded_run is not None
    assert len(loaded_run.task_nodes) == 1
    assert loaded_run.task_nodes[0].node_id == "step_1"

    latest_cp = await uow.checkpoints.get_latest_for_run("run-test-1")
    assert latest_cp is not None
    assert latest_cp.sequence_number == 1
    assert latest_cp.state_snapshot["step_1"]["res"] == "found"


@pytest.mark.asyncio
async def test_tamper_evident_audit_log_verification(uow: UnitOfWork) -> None:
    # 1. Record events
    entry1 = await uow.audit.record_event(
        actor_id="user-1",
        actor_type="user",
        action="workflow:create",
        resource_type="workflow",
        resource_id="wf-1",
        payload={"name": "Intel WF"},
    )
    entry2 = await uow.audit.record_event(
        actor_id="user-1",
        actor_type="user",
        action="workflow:run",
        resource_type="workflow_run",
        resource_id="run-1",
        payload={"inputs": {}},
    )
    await uow.commit()

    # 2. Verify untampered chain
    is_valid, count, broken_idx = await uow.audit.verify_chain()
    assert is_valid is True
    assert count == 2
    assert broken_idx is None

    # 3. Simulate tampering with entry1 payload
    entry1.payload_hash = "f" * 64
    await uow.commit()

    # 4. Chain verification should detect tampering
    is_valid_after_tamper, _, broken_idx = await uow.audit.verify_chain()
    assert is_valid_after_tamper is False
    assert broken_idx == 1


@pytest.mark.asyncio
async def test_distributed_lock_and_approvals(uow: UnitOfWork) -> None:
    now = datetime.datetime.now(datetime.timezone.utc)
    lock = Lock(
        resource_id="resource:exclusive_db",
        owner_id="worker_node_1",
        fencing_token=42,
        lease_duration_ms=5000,
        expires_at=now + datetime.timedelta(seconds=10),
    )
    await uow.locks.create(lock)

    approval = Approval(
        run_id="run-1",
        task_node_id="step-critical",
        requester_id="user-1",
        status=ApprovalStatus.PENDING.value,
        reason="Requires executive sign-off",
        risk_level=RiskLevel.CRITICAL.value,
        expires_at=now + datetime.timedelta(hours=1),
    )
    await uow.approvals.create(approval)
    await uow.commit()

    active_lock = await uow.locks.get_active_lock("resource:exclusive_db")
    assert active_lock is not None
    assert active_lock.fencing_token == 42

    pending_approvals = await uow.approvals.list_pending()
    assert len(pending_approvals) >= 1
    assert pending_approvals[0].risk_level == RiskLevel.CRITICAL.value
