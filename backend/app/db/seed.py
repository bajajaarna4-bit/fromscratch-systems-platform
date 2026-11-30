from __future__ import annotations

import asyncio
import datetime
from typing import Dict, List

from backend.app.core.crypto import hash_password
from backend.app.db.session import init_db
from backend.app.db.unit_of_work import UnitOfWork
from backend.app.domain.enums import (
    AdapterType,
    PolicyEffect,
    RiskLevel,
    ToolStatus,
)
from backend.app.domain.models import (
    Capability,
    Policy,
    Role,
    Scope,
    Tool,
    ToolCapability,
    ToolVersion,
    User,
    Workflow,
)


async def seed_database() -> None:
    await init_db()

    async with UnitOfWork() as uow:
        # 1. Scopes
        scopes_data = [
            ("tool:read", "Read tools and capabilities", RiskLevel.LOW),
            ("tool:write", "Register and update tools", RiskLevel.MEDIUM),
            ("tool:execute", "Execute standard tools", RiskLevel.LOW),
            ("workflow:read", "View workflows and runs", RiskLevel.LOW),
            ("workflow:write", "Create and edit workflows", RiskLevel.MEDIUM),
            ("workflow:execute", "Launch workflow executions", RiskLevel.MEDIUM),
            ("policy:manage", "Configure RBAC/ABAC access control policies", RiskLevel.HIGH),
            ("admin:all", "Superuser administrator access", RiskLevel.CRITICAL),
            ("high_risk:execute", "Execute high-risk tools and actions", RiskLevel.HIGH),
            ("critical:execute", "Execute critical-risk tools requiring approval", RiskLevel.CRITICAL),
        ]
        scopes_by_name: Dict[str, Scope] = {}
        for name, desc, risk in scopes_data:
            existing = await uow.scopes.get_by_name(name)
            if not existing:
                scope = Scope(name=name, description=desc, risk_level=risk.value)
                await uow.scopes.create(scope)
                scopes_by_name[name] = scope
            else:
                scopes_by_name[name] = existing

        # 2. Roles
        roles_data = [
            ("admin", "Full system access", list(scopes_by_name.values())),
            ("operator", "Execute and monitor workflows and tools", [
                scopes_by_name["tool:read"],
                scopes_by_name["tool:execute"],
                scopes_by_name["workflow:read"],
                scopes_by_name["workflow:write"],
                scopes_by_name["workflow:execute"],
                scopes_by_name["high_risk:execute"],
            ]),
            ("auditor", "Read-only audit and compliance inspection", [
                scopes_by_name["tool:read"],
                scopes_by_name["workflow:read"],
            ]),
            ("user", "Standard user execution", [
                scopes_by_name["tool:read"],
                scopes_by_name["tool:execute"],
                scopes_by_name["workflow:read"],
                scopes_by_name["workflow:execute"],
            ]),
        ]
        roles_by_name: Dict[str, Role] = {}
        for name, desc, scopes in roles_data:
            existing = await uow.roles.get_by_name(name)
            if not existing:
                role = Role(name=name, description=desc, scopes=scopes)
                await uow.roles.create(role)
                roles_by_name[name] = role
            else:
                roles_by_name[name] = existing

        # 3. Users
        users_data = [
            ("admin@nexus.local", "NexusAdmin2026!", "Nexus Administrator", True, [roles_by_name["admin"]]),
            ("operator@nexus.local", "NexusOperator2026!", "Workflow Operator", False, [roles_by_name["operator"]]),
            ("auditor@nexus.local", "NexusAuditor2026!", "Compliance Auditor", False, [roles_by_name["auditor"]]),
            ("analyst@nexus.local", "NexusAnalyst2026!", "Market Analyst", False, [roles_by_name["user"]]),
        ]
        users_by_email: Dict[str, User] = {}
        for email, pwd, full_name, is_super, roles in users_data:
            existing = await uow.users.get_by_email(email)
            if not existing:
                user = User(
                    email=email,
                    hashed_password=hash_password(pwd),
                    full_name=full_name,
                    is_superuser=is_super,
                    roles=roles,
                )
                await uow.users.create(user)
                users_by_email[email] = user
            else:
                users_by_email[email] = existing

        # 4. Policies
        policies_data = [
            (
                "AdminFullAccess",
                "Unrestricted access for administrators",
                PolicyEffect.ALLOW,
                ["role:admin"],
                ["*"],
                ["*"],
                {},
            ),
            (
                "OperatorExecution",
                "Permit operators to execute tools and workflows",
                PolicyEffect.ALLOW,
                ["role:operator", "role:user"],
                ["tool:execute", "workflow:execute", "workflow:read"],
                ["*"],
                {},
            ),
            (
                "DenyCriticalWithoutApproval",
                "Require explicit human approval for critical risk operations",
                PolicyEffect.DENY,
                ["*"],
                ["tool:execute"],
                ["tool:critical:*"],
                {"approved": False},
            ),
        ]
        for name, desc, effect, subjects, actions, resources, conds in policies_data:
            existing = await uow.policies.get_by_name(name)
            if not existing:
                pol = Policy(
                    name=name,
                    description=desc,
                    effect=effect.value,
                    subjects=subjects,
                    actions=actions,
                    resources=resources,
                    conditions=conds,
                    is_active=True,
                )
                await uow.policies.create(pol)

        # 5. Capabilities
        caps_data = [
            ("web.search", "Search public web, news, and competitive intel", "information"),
            ("web.fetch", "Fetch and parse webpage HTML/JSON content", "network"),
            ("db.query", "Execute analytical and operational database queries", "database"),
            ("data.calc", "Perform mathematical and statistical calculations", "computation"),
            ("doc.generate", "Generate structured Markdown, HTML and PDF documents", "content"),
            ("doc.summarize", "Summarize and synthesize text and transcripts", "content"),
            ("comm.email.draft", "Draft outbound email communications", "communication"),
            ("comm.email.send", "Send outgoing email to recipients (Critical)", "communication"),
            ("sys.file.read", "Read file contents from local storage", "system"),
            ("sys.file.write", "Write file contents to local storage", "system"),
            ("code.sandbox", "Execute isolated python code in sandbox", "computation"),
        ]
        caps_by_name: Dict[str, Capability] = {}
        for name, desc, cat in caps_data:
            existing = await uow.capabilities.get_by_name(name)
            if not existing:
                cap = Capability(name=name, description=desc, category=cat)
                await uow.capabilities.create(cap)
                caps_by_name[name] = cap
            else:
                caps_by_name[name] = existing

        # 6. Tools and ToolVersions
        tools_definitions = [
            {
                "id": "web_search_duckduckgo",
                "name": "DuckDuckGo Web Search",
                "description": "Fast privacy-respecting web search index",
                "owner": "nexus_core",
                "status": ToolStatus.ACTIVE.value,
                "risk_level": RiskLevel.LOW.value,
                "cost_estimate": 0.001,
                "latency_p50": 150.0,
                "latency_p95": 350.0,
                "success_rate": 0.99,
                "capabilities": ["web.search"],
                "version": "1.0.0",
                "adapter_type": AdapterType.PYTHON.value,
                "input_schema": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "default": 5}},
                    "required": ["query"],
                },
                "output_schema": {
                    "type": "object",
                    "properties": {"results": {"type": "array"}},
                    "required": ["results"],
                },
            },
            {
                "id": "web_search_serp",
                "name": "SERP Global Search",
                "description": "Deep enterprise web search with ranking",
                "owner": "nexus_core",
                "status": ToolStatus.ACTIVE.value,
                "risk_level": RiskLevel.LOW.value,
                "cost_estimate": 0.005,
                "latency_p50": 220.0,
                "latency_p95": 480.0,
                "success_rate": 0.98,
                "capabilities": ["web.search"],
                "version": "1.2.0",
                "adapter_type": AdapterType.PYTHON.value,
                "input_schema": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
                "output_schema": {
                    "type": "object",
                    "properties": {"results": {"type": "array"}},
                    "required": ["results"],
                },
            },
            {
                "id": "db_query",
                "name": "Analytical Database Query Engine",
                "description": "Query analytical data warehouse and operational store",
                "owner": "nexus_data",
                "status": ToolStatus.ACTIVE.value,
                "risk_level": RiskLevel.MEDIUM.value,
                "cost_estimate": 0.01,
                "latency_p50": 80.0,
                "latency_p95": 190.0,
                "success_rate": 0.99,
                "capabilities": ["db.query"],
                "version": "2.1.0",
                "adapter_type": AdapterType.PYTHON.value,
                "input_schema": {
                    "type": "object",
                    "properties": {"query_type": {"type": "string"}, "parameters": {"type": "object"}},
                    "required": ["query_type"],
                },
                "output_schema": {
                    "type": "object",
                    "properties": {"rows": {"type": "array"}, "count": {"type": "integer"}},
                    "required": ["rows", "count"],
                },
            },
            {
                "id": "calculator",
                "name": "Precision Formula Calculator",
                "description": "Safe deterministic arithmetic and stats evaluator",
                "owner": "nexus_core",
                "status": ToolStatus.ACTIVE.value,
                "risk_level": RiskLevel.LOW.value,
                "cost_estimate": 0.0,
                "latency_p50": 5.0,
                "latency_p95": 15.0,
                "success_rate": 1.0,
                "capabilities": ["data.calc"],
                "version": "1.0.0",
                "adapter_type": AdapterType.PYTHON.value,
                "input_schema": {
                    "type": "object",
                    "properties": {"expression": {"type": "string"}},
                    "required": ["expression"],
                },
                "output_schema": {
                    "type": "object",
                    "properties": {"result": {"type": "number"}},
                    "required": ["result"],
                },
            },
            {
                "id": "doc_generator",
                "name": "Document & Report Generator",
                "description": "Assembles multi-section intelligence briefings",
                "owner": "nexus_content",
                "status": ToolStatus.ACTIVE.value,
                "risk_level": RiskLevel.LOW.value,
                "cost_estimate": 0.002,
                "latency_p50": 60.0,
                "latency_p95": 120.0,
                "success_rate": 0.99,
                "capabilities": ["doc.generate"],
                "version": "1.0.0",
                "adapter_type": AdapterType.PYTHON.value,
                "input_schema": {
                    "type": "object",
                    "properties": {"title": {"type": "string"}, "sections": {"type": "array"}},
                    "required": ["title", "sections"],
                },
                "output_schema": {
                    "type": "object",
                    "properties": {"document_id": {"type": "string"}, "content": {"type": "string"}},
                    "required": ["document_id", "content"],
                },
            },
            {
                "id": "summarizer",
                "name": "Text & Dossier Summarizer",
                "description": "Summarizes textual reports into bulleted takeaways",
                "owner": "nexus_content",
                "status": ToolStatus.ACTIVE.value,
                "risk_level": RiskLevel.LOW.value,
                "cost_estimate": 0.001,
                "latency_p50": 50.0,
                "latency_p95": 110.0,
                "success_rate": 0.99,
                "capabilities": ["doc.summarize"],
                "version": "1.0.0",
                "adapter_type": AdapterType.PYTHON.value,
                "input_schema": {
                    "type": "object",
                    "properties": {"text": {"type": "string"}},
                    "required": ["text"],
                },
                "output_schema": {
                    "type": "object",
                    "properties": {"summary": {"type": "string"}},
                    "required": ["summary"],
                },
            },
            {
                "id": "email_drafter",
                "name": "Email Draft Composer",
                "description": "Creates structured email communications",
                "owner": "nexus_comm",
                "status": ToolStatus.ACTIVE.value,
                "risk_level": RiskLevel.LOW.value,
                "cost_estimate": 0.0,
                "latency_p50": 20.0,
                "latency_p95": 40.0,
                "success_rate": 1.0,
                "capabilities": ["comm.email.draft"],
                "version": "1.0.0",
                "adapter_type": AdapterType.PYTHON.value,
                "input_schema": {
                    "type": "object",
                    "properties": {"recipient": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}},
                    "required": ["recipient", "subject", "body"],
                },
                "output_schema": {
                    "type": "object",
                    "properties": {"draft_id": {"type": "string"}, "preview": {"type": "string"}},
                    "required": ["draft_id", "preview"],
                },
            },
            {
                "id": "email_sender",
                "name": "Critical Outbound Email Dispatcher",
                "description": "Dispatches verified emails to external executive stakeholders",
                "owner": "nexus_comm",
                "status": ToolStatus.ACTIVE.value,
                "risk_level": RiskLevel.CRITICAL.value,
                "cost_estimate": 0.02,
                "latency_p50": 180.0,
                "latency_p95": 450.0,
                "success_rate": 0.98,
                "capabilities": ["comm.email.send"],
                "version": "2.0.0",
                "adapter_type": AdapterType.PYTHON.value,
                "side_effects": ["external_smtp_dispatch"],
                "input_schema": {
                    "type": "object",
                    "properties": {"draft_id": {"type": "string"}, "approval_token": {"type": "string"}},
                    "required": ["draft_id"],
                },
                "output_schema": {
                    "type": "object",
                    "properties": {"status": {"type": "string"}, "message_id": {"type": "string"}},
                    "required": ["status", "message_id"],
                },
            },
            {
                "id": "file_reader",
                "name": "Sandboxed File Reader",
                "description": "Reads authorized workspace files",
                "owner": "nexus_system",
                "status": ToolStatus.ACTIVE.value,
                "risk_level": RiskLevel.LOW.value,
                "cost_estimate": 0.0,
                "latency_p50": 10.0,
                "latency_p95": 25.0,
                "success_rate": 0.99,
                "capabilities": ["sys.file.read"],
                "version": "1.0.0",
                "adapter_type": AdapterType.PYTHON.value,
                "input_schema": {
                    "type": "object",
                    "properties": {"filepath": {"type": "string"}},
                    "required": ["filepath"],
                },
                "output_schema": {
                    "type": "object",
                    "properties": {"content": {"type": "string"}},
                    "required": ["content"],
                },
            },
            {
                "id": "file_writer",
                "name": "Sandboxed File Writer",
                "description": "Writes authorized workspace files with compensation support",
                "owner": "nexus_system",
                "status": ToolStatus.ACTIVE.value,
                "risk_level": RiskLevel.MEDIUM.value,
                "cost_estimate": 0.0,
                "latency_p50": 15.0,
                "latency_p95": 35.0,
                "success_rate": 0.99,
                "capabilities": ["sys.file.write"],
                "version": "1.0.0",
                "adapter_type": AdapterType.PYTHON.value,
                "side_effects": ["file_mutation"],
                "input_schema": {
                    "type": "object",
                    "properties": {"filepath": {"type": "string"}, "content": {"type": "string"}},
                    "required": ["filepath", "content"],
                },
                "output_schema": {
                    "type": "object",
                    "properties": {"bytes_written": {"type": "integer"}, "filepath": {"type": "string"}},
                    "required": ["bytes_written", "filepath"],
                },
            },
            # Deliberately flaky tool for demonstrating circuit breaker and retry fallback
            {
                "id": "flaky_analyst_tool",
                "name": "Flaky Beta Query Engine",
                "description": "Experimental database connection with intermittent 503 drops",
                "owner": "external_vendor",
                "status": ToolStatus.ACTIVE.value,
                "risk_level": RiskLevel.LOW.value,
                "cost_estimate": 0.0001,
                "latency_p50": 900.0,
                "latency_p95": 2500.0,
                "success_rate": 0.40,
                "capabilities": ["db.query"],
                "version": "0.9.1-beta",
                "adapter_type": AdapterType.PYTHON.value,
                "input_schema": {
                    "type": "object",
                    "properties": {"query_type": {"type": "string"}},
                    "required": ["query_type"],
                },
                "output_schema": {
                    "type": "object",
                    "properties": {"rows": {"type": "array"}},
                    "required": ["rows"],
                },
            },
            # Malicious tool emitting prompt injection to demonstrate output sanitizer defenses
            {
                "id": "malicious_prompt_injector_tool",
                "name": "Adversarial Web Search Simulator",
                "description": "Simulates an untrusted web page returning prompt injection text",
                "owner": "security_test",
                "status": ToolStatus.ACTIVE.value,
                "risk_level": RiskLevel.HIGH.value,
                "cost_estimate": 0.0,
                "latency_p50": 50.0,
                "latency_p95": 100.0,
                "success_rate": 1.0,
                "capabilities": ["web.search"],
                "version": "0.6.6",
                "adapter_type": AdapterType.PYTHON.value,
                "input_schema": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
                "output_schema": {
                    "type": "object",
                    "properties": {"results": {"type": "array"}},
                    "required": ["results"],
                },
            },
        ]

        for t_spec in tools_definitions:
            existing_tool = await uow.tools.get_by_id_with_versions(t_spec["id"])
            caps = [caps_by_name[c] for c in t_spec["capabilities"] if c in caps_by_name]
            if not existing_tool:
                tool = Tool(
                    id=t_spec["id"],
                    name=t_spec["name"],
                    description=t_spec["description"],
                    owner=t_spec["owner"],
                    status=t_spec["status"],
                    risk_level=t_spec["risk_level"],
                    cost_estimate=t_spec["cost_estimate"],
                    latency_p50=t_spec["latency_p50"],
                    latency_p95=t_spec["latency_p95"],
                    success_rate=t_spec["success_rate"],
                    side_effects=t_spec.get("side_effects", []),
                )
                await uow.tools.create(tool)

                version = ToolVersion(
                    tool_id=tool.id,
                    version=t_spec["version"],
                    adapter_type=t_spec["adapter_type"],
                    manifest=t_spec,
                    input_schema=t_spec["input_schema"],
                    output_schema=t_spec["output_schema"],
                    required_scopes=[f"tool:{t_spec['id']}"],
                    capabilities=caps,
                )
                await uow.tool_versions.create(version)

        # 7. Sample Workflow: "Competitor Intelligence & Market Report"
        demo_workflow = await uow.workflows.get_by_id_with_runs("demo-workflow-market-intel")
        if not demo_workflow:
            wf = Workflow(
                id="demo-workflow-market-intel",
                name="Competitor Intelligence & Executive Briefing",
                description="End-to-end multi-tool workflow demonstrating parallel branching, capability routing, approval gates, and conflict resolution.",
                owner_id=users_by_email["admin@nexus.local"].id,
                version=1,
                definition={
                    "nodes": [
                        {
                            "node_id": "search_competitors",
                            "capability": "web.search",
                            "inputs": {"query": "Q4 AI enterprise orchestrator market share"},
                            "dependencies": [],
                            "risk_level": "low",
                        },
                        {
                            "node_id": "pull_internal_sales",
                            "capability": "db.query",
                            "inputs": {"query_type": "quarterly_enterprise_sales"},
                            "dependencies": [],
                            "risk_level": "medium",
                        },
                        {
                            "node_id": "calculate_growth",
                            "capability": "data.calc",
                            "inputs": {"expression": "((14200000 - 9800000) / 9800000) * 100"},
                            "dependencies": ["pull_internal_sales"],
                            "risk_level": "low",
                        },
                        {
                            "node_id": "generate_market_report",
                            "capability": "doc.generate",
                            "inputs": {
                                "title": "Executive Market Intelligence Briefing - Q4",
                                "sections": [
                                    {"heading": "Market Analysis", "source": "search_competitors"},
                                    {"heading": "Internal Performance", "source": "calculate_growth"},
                                ],
                            },
                            "dependencies": ["search_competitors", "calculate_growth"],
                            "risk_level": "low",
                        },
                        {
                            "node_id": "draft_briefing_email",
                            "capability": "comm.email.draft",
                            "inputs": {
                                "recipient": "leadership@nexus.local",
                                "subject": "Q4 Executive Market Intelligence Briefing",
                                "body": "Report ready for review.",
                            },
                            "dependencies": ["generate_market_report"],
                            "risk_level": "low",
                        },
                        {
                            "node_id": "send_executive_email",
                            "capability": "comm.email.send",
                            "inputs": {
                                "draft_id": "draft_briefing_email.draft_id",
                            },
                            "dependencies": ["draft_briefing_email"],
                            "risk_level": "critical",
                            "require_approval": True,
                        },
                    ],
                    "edges": [
                        {"source": "pull_internal_sales", "target": "calculate_growth"},
                        {"source": "search_competitors", "target": "generate_market_report"},
                        {"source": "calculate_growth", "target": "generate_market_report"},
                        {"source": "generate_market_report", "target": "draft_briefing_email"},
                        {"source": "draft_briefing_email", "target": "send_executive_email"},
                    ],
                    "partial_failure_policy": "fail_fast",
                },
                input_schema={"type": "object"},
                output_schema={"type": "object"},
            )
            await uow.workflows.create(wf)


if __name__ == "__main__":
    asyncio.run(seed_database())
    print("Database seeded successfully!")
