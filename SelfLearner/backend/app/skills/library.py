"""Central Skill Library: manages extraction, sandbox verification, semantic vector indexing,
versioning, execution monitoring, and automatic rollback upon test failure or success rate degradation.
"""

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.agent.providers import BaseLLMProvider
from app.skills.extractor import SkillExtractor
from app.skills.models import (
    ExtractedSkillCandidate,
    RollbackRecord,
    Skill,
    SkillExecutionResult,
    SkillTestResult,
    SkillVersion,
)
from app.skills.sandbox_runner import SkillSandboxRunner
from app.skills.vector_store import SkillVectorStore

logger = logging.getLogger("selflearner.skills.library")


class SkillValidationError(Exception):
    """Raised when a candidate skill fails sandbox unit testing before saving."""
    pass


class SkillLibrary:
    """Manages the lifecycle of learned and verified agent skills.
    
    Features:
    - Extraction from task goals and working code.
    - Mandatory Docker/isolated sandbox test validation prior to saving.
    - Semantic vector embedding and natural language retrieval.
    - Multi-version tracking (v1, v2, ...).
    - Automatic rollback when a new version's tests fail or its production success rate drops.
    - Manual rollback to any previous version.
    """

    def __init__(
        self,
        sandbox_runner: Optional[SkillSandboxRunner] = None,
        vector_store: Optional[SkillVectorStore] = None,
        extractor: Optional[SkillExtractor] = None,
        storage_dir: Optional[str] = None,
        rollback_threshold: float = 0.70,
        min_eval_invocations: int = 3,
    ) -> None:
        self.sandbox_runner = sandbox_runner or SkillSandboxRunner()
        self.vector_store = vector_store or SkillVectorStore()
        self.extractor = extractor or SkillExtractor()
        self.rollback_threshold = rollback_threshold
        self.min_eval_invocations = min_eval_invocations
        self._skills: Dict[str, Skill] = {}

        self.storage_dir = Path(storage_dir) if storage_dir else None
        if self.storage_dir and str(self.storage_dir) != ":memory:":
            self.storage_dir.mkdir(parents=True, exist_ok=True)
            self._load_from_disk()

    # -------------------------------------------------------------------------
    # Extraction and Pre-Save Verification
    # -------------------------------------------------------------------------

    async def extract_and_save(
        self,
        task_goal: str,
        code: str,
        execution_output: str = "",
        provider: Optional[BaseLLMProvider] = None,
        tags: Optional[List[str]] = None,
    ) -> Skill:
        """Extract working code from a task, test it inside the sandbox, and save with embeddings."""
        candidate: ExtractedSkillCandidate = await self.extractor.extract_skill(
            task_goal=task_goal,
            code=code,
            execution_output=execution_output,
            provider=provider,
        )
        if tags:
            candidate.tags = list(set(candidate.tags + tags))

        return await self.save_candidate(candidate)

    async def save_candidate(self, candidate: ExtractedSkillCandidate) -> Skill:
        """Run candidate tests in the sandbox. If tests pass, save or upgrade skill; if fail, reject."""
        name = candidate.name
        existing = self._skills.get(name)

        target_version = (max(existing.versions.keys()) + 1) if existing else 1
        logger.info(f"Validating candidate skill '{name}' (version {target_version}) in sandbox...")

        # 1. Run tests inside the isolated sandbox BEFORE saving
        test_res: SkillTestResult = self.sandbox_runner.run_skill_tests(
            code=candidate.code,
            tests=candidate.tests,
        )

        if not test_res.passed:
            err_msg = (
                f"Pre-save sandbox tests failed for skill '{name}' v{target_version}: "
                f"{test_res.error_message or 'Unknown test error'}"
            )
            logger.error(err_msg)

            # If an existing version exists, record the failed upgrade attempt
            if existing:
                rejected_ver = SkillVersion(
                    version=target_version,
                    code=candidate.code,
                    tests=candidate.tests,
                    input_schema=candidate.input_schema,
                    output_schema=candidate.output_schema,
                    status="rejected",
                    test_results=test_res,
                    changelog=f"REJECTED: Pre-save tests failed. {test_res.error_message}",
                )
                existing.versions[target_version] = rejected_ver
                existing.rollback_history.append(
                    RollbackRecord(
                        from_version=target_version,
                        to_version=existing.active_version,
                        reason=f"Rejected upgrade: Sandbox tests failed. {test_res.error_message}",
                        trigger="test_failure",
                    )
                )
                self._persist_skill(existing)

            raise SkillValidationError(err_msg)

        # 2. Tests passed: assemble active SkillVersion
        new_version = SkillVersion(
            version=target_version,
            code=candidate.code,
            tests=candidate.tests,
            input_schema=candidate.input_schema,
            output_schema=candidate.output_schema,
            status="active",
            test_results=test_res,
            changelog=candidate.changelog or f"Version {target_version} verified and saved.",
        )

        now_iso = datetime.now(timezone.utc).isoformat()
        if existing:
            # Upgrade existing skill: mark old version as superseded
            old_ver = existing.current
            old_ver.status = "tested"
            existing.versions[target_version] = new_version
            existing.active_version = target_version
            existing.description = candidate.description
            existing.tags = list(set(existing.tags + candidate.tags))
            existing.updated_at = now_iso
            skill = existing
        else:
            # New skill creation
            skill = Skill(
                id=str(uuid.uuid4()),
                name=name,
                description=candidate.description,
                active_version=1,
                versions={1: new_version},
                tags=candidate.tags,
                created_at=now_iso,
                updated_at=now_iso,
            )
            self._skills[name] = skill

        # 3. Store in vector database with dense embeddings for natural language retrieval
        await self.vector_store.index_skill(skill)
        self._persist_skill(skill)

        logger.info(f"Successfully saved and indexed skill '{name}' (v{skill.active_version}) into SkillLibrary.")
        return skill

    async def add_version(
        self,
        skill_name: str,
        code: str,
        tests: str,
        input_schema: Optional[Dict[str, Any]] = None,
        output_schema: Optional[Dict[str, Any]] = None,
        changelog: Optional[str] = None,
    ) -> Skill:
        """Directly add a new version to an existing skill, verifying tests inside sandbox first."""
        existing = self.get_skill(skill_name)
        if not existing:
            raise KeyError(f"Skill '{skill_name}' does not exist in library.")

        candidate = ExtractedSkillCandidate(
            name=skill_name,
            description=existing.description,
            input_schema=input_schema or existing.current.input_schema,
            output_schema=output_schema or existing.current.output_schema,
            code=code,
            tests=tests,
            tags=existing.tags,
            changelog=changelog or f"Manual upgrade to version {max(existing.versions.keys()) + 1}",
        )
        return await self.save_candidate(candidate)

    # -------------------------------------------------------------------------
    # Retrieval by Semantic Description
    # -------------------------------------------------------------------------

    async def retrieve(
        self,
        query: str,
        k: int = 3,
        min_similarity: float = 0.0,
    ) -> List[Dict[str, Any]]:
        """Retrieve skills matching a description query using vector cosine embeddings."""
        matches = await self.vector_store.search_by_description(
            query=query,
            k=k,
            min_similarity=min_similarity,
        )

        results: List[Dict[str, Any]] = []
        for m in matches:
            skill = self.get_skill(m["name"])
            if skill:
                results.append({
                    "skill": skill,
                    "name": skill.name,
                    "description": skill.description,
                    "active_version": skill.active_version,
                    "similarity_score": m["similarity_score"],
                    "input_schema": skill.current.input_schema,
                    "output_schema": skill.current.output_schema,
                    "success_rate": skill.current.success_rate,
                })
        return results

    # -------------------------------------------------------------------------
    # Execution and Automatic Rollback on Success Rate Drop
    # -------------------------------------------------------------------------

    async def execute(
        self,
        skill_name: str,
        inputs: Dict[str, Any],
        timeout_seconds: int = 30,
    ) -> SkillExecutionResult:
        """Execute a skill inside the sandbox. Tracks success rates and triggers automatic rollback if rate degrades."""
        skill = self.get_skill(skill_name)
        if not skill:
            return SkillExecutionResult(
                success=False,
                error=f"Skill '{skill_name}' not found in library.",
            )

        active_ver = skill.current
        version_num = active_ver.version

        # 1. Run in isolated sandbox runner
        res: SkillExecutionResult = self.sandbox_runner.execute_skill(
            code=active_ver.code,
            inputs=inputs,
            skill_name=skill.name,
            timeout_seconds=timeout_seconds,
        )
        res.version_used = version_num

        # 2. Record invocation outcome
        new_sr = active_ver.record_run(success=res.success)
        logger.info(
            f"Executed skill '{skill_name}' v{version_num}: success={res.success}, "
            f"new_success_rate={new_sr} ({active_ver.success_count}/{active_ver.invocations_count})"
        )

        # 3. Check for automatic rollback conditions
        if skill.active_version > 1 and active_ver.invocations_count >= self.min_eval_invocations:
            # Condition: success rate fell below threshold (e.g. 0.70)
            if new_sr < self.rollback_threshold:
                target_ver = self._find_last_stable_version(skill)
                if target_ver and target_ver != skill.active_version:
                    reason = (
                        f"Success rate ({new_sr:.2f}) dropped below threshold ({self.rollback_threshold:.2f}) "
                        f"after {active_ver.invocations_count} runs."
                    )
                    await self.rollback(
                        skill_name=skill_name,
                        target_version=target_ver,
                        reason=reason,
                        trigger="success_rate_drop",
                    )
                    res.rolled_back = True
                    res.rollback_reason = reason

        self._persist_skill(skill)
        return res

    # -------------------------------------------------------------------------
    # Version Rollback
    # -------------------------------------------------------------------------

    async def rollback(
        self,
        skill_name: str,
        target_version: Optional[int] = None,
        reason: str = "Manual rollback",
        trigger: str = "manual",
    ) -> Skill:
        """Roll back a skill to a previous stable version and update its vector index."""
        skill = self.get_skill(skill_name)
        if not skill:
            raise KeyError(f"Skill '{skill_name}' does not exist.")

        from_ver = skill.active_version
        if target_version is None:
            target_version = self._find_last_stable_version(skill)

        if not target_version or target_version not in skill.versions:
            raise ValueError(
                f"Cannot roll back skill '{skill_name}': no valid target version available (tried {target_version})."
            )

        if target_version == from_ver:
            logger.info(f"Skill '{skill_name}' is already on version {target_version}.")
            return skill

        # Execute rollback
        skill.versions[from_ver].status = "rolled_back"
        skill.versions[target_version].status = "active"
        skill.active_version = target_version
        skill.updated_at = datetime.now(timezone.utc).isoformat()

        record = RollbackRecord(
            from_version=from_ver,
            to_version=target_version,
            reason=reason,
            trigger=trigger,  # type: ignore
        )
        skill.rollback_history.append(record)

        # Update vector database index with rolled back version
        await self.vector_store.index_skill(skill)
        self._persist_skill(skill)

        logger.warning(
            f"ROLLBACK EXECUTED for '{skill_name}': v{from_ver} -> v{target_version} [Trigger: {trigger}]. Reason: {reason}"
        )
        return skill

    def _find_last_stable_version(self, skill: Skill) -> Optional[int]:
        """Find the most recent earlier version that was not rejected or rolled back."""
        earlier_versions = sorted([v for v in skill.versions.keys() if v < skill.active_version], reverse=True)
        for v in earlier_versions:
            ver_obj = skill.versions[v]
            if ver_obj.status in ("active", "tested"):
                return v
        return earlier_versions[0] if earlier_versions else None

    # -------------------------------------------------------------------------
    # Accessors & Persistence
    # -------------------------------------------------------------------------

    def get_skill(self, name: str) -> Optional[Skill]:
        """Fetch a skill by exact identifier/name."""
        return self._skills.get(name)

    def list_skills(self) -> List[Skill]:
        """Return all managed skills in the library."""
        return list(self._skills.values())

    def _persist_skill(self, skill: Skill) -> None:
        """Save skill state to disk if storage_dir is configured."""
        if not self.storage_dir or str(self.storage_dir) == ":memory:":
            return
        try:
            skill_file = self.storage_dir / f"{skill.name}.json"
            skill_file.write_text(skill.model_dump_json(indent=2), encoding="utf-8")
        except Exception as exc:
            logger.warning(f"Could not persist skill '{skill.name}' to disk: {exc}")

    def _load_from_disk(self) -> None:
        """Load stored skills from disk on initialization."""
        if not self.storage_dir or not self.storage_dir.exists():
            return
        for file in self.storage_dir.glob("*.json"):
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
                skill = Skill.model_validate(data)
                self._skills[skill.name] = skill
            except Exception as e:
                logger.warning(f"Failed to load skill file '{file}': {e}")
