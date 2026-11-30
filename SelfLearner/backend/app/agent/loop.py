import json
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional
from pydantic import BaseModel, Field

from app.agent.providers import BaseLLMProvider, LLMResponse, ToolCall, get_llm_provider
from app.agent.tools import ApprovalHook, ToolDefinition, ToolRegistry, ToolResult
from app.core.logging import get_logger
from app.evaluation.reflection import (
    LessonRecord,
    ReflectionModule,
    TaskImprovementMetric,
    TaskReflection,
)
from app.memory.manager import MemoryManager, RetrievalBundle
from app.skills.library import SkillLibrary
from app.skills.models import Skill

logger = get_logger("selflearner.agent.loop")


class StepRecord(BaseModel):
    """Detailed record of an individual iteration cycle in the agent loop."""
    iteration: int
    plan_thought: str
    action_tool: Optional[str] = None
    action_arguments: Dict[str, Any] = Field(default_factory=dict)
    observation: str = ""
    reflection: str = ""
    success: bool = True
    duration_ms: float = 0.0
    rejected_by_human: bool = False
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AgentLoopState(BaseModel):
    """Execution state of a complete agent goal-resolution run."""
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    goal: str
    status: str = "initialized"  # "initialized", "running", "completed", "max_iterations_reached", "error"
    retrieved_memories: List[str] = Field(default_factory=list)
    retrieved_lessons: List[LessonRecord] = Field(default_factory=list)
    retrieved_skills: List[Dict[str, Any]] = Field(default_factory=list)
    steps: List[StepRecord] = Field(default_factory=list)
    final_answer: Optional[str] = None
    total_duration_seconds: float = 0.0
    total_iterations: int = 0
    error: Optional[str] = None
    reflection: Optional[TaskReflection] = None
    improvement_metric: Optional[TaskImprovementMetric] = None
    extracted_skill: Optional[Skill] = None


class AgentLoop:
    """Core autonomous agent execution loop implementing:
    
    Plan -> Retrieve memory -> Act -> Observe -> Reflect.
    
    Features:
    - Pre-planning retrieval from both general memory and dedicated 'lessons' vector collection.
    - Post-task structured self-critique (what worked, what failed, root cause, concrete lesson).
    - Longitudinal metric tracking for repeated task types.
    - Pluggable tool registry with human-approval gates for risky operations.
    - Pluggable multi-provider LLM abstraction (OpenAI, Anthropic, Gemini, Ollama, Mock).
    - Every step persisted into episodic task memory.
    - Configurable maximum iteration limit.
    """

    def __init__(
        self,
        provider: Optional[BaseLLMProvider] = None,
        memory: Optional[MemoryManager] = None,
        tools: Optional[ToolRegistry] = None,
        reflection_module: Optional[ReflectionModule] = None,
        skill_library: Optional[SkillLibrary] = None,
        approval_hook: Optional[ApprovalHook] = None,
        max_iterations: int = 10,
    ) -> None:
        self.provider = provider or get_llm_provider()
        self.memory = memory or MemoryManager()
        self.tools = tools or ToolRegistry()
        self.skill_library = skill_library
        if self.skill_library:
            self.tools.register_skill_library(self.skill_library)

        self.reflection_module = reflection_module or ReflectionModule(
            qdrant_url=getattr(self.memory.semantic, "qdrant_url", None)
        )
        self.approval_hook = approval_hook
        self.max_iterations = max(1, max_iterations)

    async def run(self, goal: str) -> AgentLoopState:
        """Run the full goal resolution lifecycle with pre-planning retrieval and post-task self-critique."""
        start_time = time.perf_counter()
        state = AgentLoopState(goal=goal, status="running")
        logger.info(f"Starting agent run for goal: '{goal}' (max_iterations={self.max_iterations})")

        # ---------------------------------------------------------------------
        # PHASE 0: RETRIEVE RELEVANT LESSONS & PAST MEMORIES BEFORE PLANNING
        # ---------------------------------------------------------------------
        past_lessons, lesson_records = await self._retrieve_memories_and_lessons(goal)
        state.retrieved_memories = past_lessons
        state.retrieved_lessons = lesson_records
        logger.info(f"Retrieved {len(lesson_records)} dedicated lessons and {len(past_lessons)} general memories.")

        # Retrieve relevant skills if library is connected
        if self.skill_library:
            try:
                matched_skills = await self.skill_library.retrieve(goal, k=2)
                state.retrieved_skills = matched_skills
                if matched_skills:
                    skills_text = "\n".join(
                        f"- Skill '{s['name']}' (v{s['active_version']}, success rate: {round(s['success_rate']*100)}%): {s['description']}"
                        for s in matched_skills
                    )
                    past_lessons.append(f"Available Learned Skills:\n{skills_text}")
                    logger.info(f"Retrieved {len(matched_skills)} relevant skills for goal '{goal}'.")
            except Exception as e:
                logger.warning(f"Error retrieving skills for goal '{goal}': {e}")

        # Store goal and retrieved lessons in working short-term memory
        self.memory.short_term.clear()
        self.memory.short_term.add(role="user", content=f"Goal: {goal}")
        if past_lessons:
            lessons_text = "\n".join(f"- {lesson}" for lesson in past_lessons)
            self.memory.short_term.add(
                role="system",
                content=f"Relevant Memories, Lessons & Skills for Planning:\n{lessons_text}",
                metadata={"type": "retrieved_context"},
            )

        # ---------------------------------------------------------------------
        # MAIN LOOP: PLAN -> ACT -> OBSERVE -> REFLECT (with episodic logging)
        # ---------------------------------------------------------------------
        for iteration in range(1, self.max_iterations + 1):
            step_start = time.perf_counter()
            state.total_iterations = iteration
            logger.info(f"--- Iteration {iteration}/{self.max_iterations} ---")

            # 1. PLAN (Incorporate retrieved lessons and context)
            plan_response = await self._plan_step(goal, past_lessons, lesson_records, state.steps)
            thought = plan_response.thought or plan_response.content or "Determining next action."

            # Check if agent has reached a conclusion / goal complete
            if not plan_response.tool_calls:
                final_answer = plan_response.content or thought
                reflection = "Goal successfully achieved. Formulated final response."
                step_record = StepRecord(
                    iteration=iteration,
                    plan_thought=thought,
                    action_tool=None,
                    action_arguments={},
                    observation="No further tool calls required.",
                    reflection=reflection,
                    success=True,
                    duration_ms=round((time.perf_counter() - step_start) * 1000, 2),
                )
                state.steps.append(step_record)
                state.final_answer = final_answer
                state.status = "completed"

                await self._log_step_to_episodic(goal, step_record)
                break

            # 2. ACT
            tool_call = plan_response.tool_calls[0]
            tool_name = tool_call.name
            tool_args = tool_call.arguments
            logger.info(f"Executing Action: Tool '{tool_name}' with arguments {tool_args}")

            tool_result: ToolResult = await self.tools.execute(
                name=tool_name,
                arguments=tool_args,
                approval_hook=self.approval_hook,
            )

            # 3. OBSERVE
            observation = tool_result.output
            logger.info(f"Observation from '{tool_name}': {observation[:160]}...")

            self.memory.short_term.add(
                role="assistant",
                content=f"Thought: {thought}\nAction: {tool_name}({tool_args})",
            )
            self.memory.short_term.add(
                role="tool",
                content=f"Observation: {observation}",
            )

            # 4. REFLECT ON STEP
            reflection = await self._reflect_on_step(goal, thought, tool_result)
            step_duration_ms = round((time.perf_counter() - step_start) * 1000, 2)

            step_record = StepRecord(
                iteration=iteration,
                plan_thought=thought,
                action_tool=tool_name,
                action_arguments=tool_args,
                observation=observation,
                reflection=reflection,
                success=tool_result.success,
                duration_ms=step_duration_ms,
                rejected_by_human=tool_result.rejected_by_human,
            )
            state.steps.append(step_record)

            # 5. LOG STEP TO EPISODIC MEMORY
            await self._log_step_to_episodic(goal, step_record)

            if "FINAL_ANSWER:" in observation:
                state.final_answer = observation.split("FINAL_ANSWER:", 1)[1].strip()
                state.status = "completed"
                break

        # Max iterations reached without clean finish
        if state.status == "running":
            state.status = "max_iterations_reached"
            state.final_answer = (
                f"Agent reached maximum iteration limit ({self.max_iterations}). "
                f"Last reflection: {state.steps[-1].reflection if state.steps else 'Incomplete task.'}"
            )
            logger.warning(f"Goal '{goal}' terminated: reached max iterations limit ({self.max_iterations}).")

        state.total_duration_seconds = round(time.perf_counter() - start_time, 3)

        # ---------------------------------------------------------------------
        # POST-TASK REFLECTION & LESSON STORAGE
        # ---------------------------------------------------------------------
        is_success = (state.status == "completed")
        task_reflection = await self.reflection_module.reflect_and_store(
            goal=goal,
            success=is_success,
            steps=state.steps,
            duration_seconds=state.total_duration_seconds,
            final_answer=state.final_answer,
            error_message=state.error,
            task_id=state.session_id,
        )
        state.reflection = task_reflection

        # Compute repeated task type improvement metric
        improvement_metric = self.reflection_module.tracker.compute_metric(task_reflection.task_type)
        state.improvement_metric = improvement_metric
        logger.info(f"Task critique complete: {task_reflection.concrete_lesson}")
        logger.info(f"Improvement tracker: {improvement_metric.summary}")

        # ---------------------------------------------------------------------
        # SKILL EXTRACTION (Extract working code solution into SkillLibrary)
        # ---------------------------------------------------------------------
        if is_success and self.skill_library:
            code_steps = [s for s in state.steps if s.action_tool == "run_python_in_sandbox" and s.success]
            if code_steps:
                last_code_step = code_steps[-1]
                code_to_extract = last_code_step.action_arguments.get("code", "")
                if code_to_extract and len(code_to_extract.strip()) > 10:
                    try:
                        logger.info(f"Extracting working code solution into reusable skill for goal: '{goal}'")
                        extracted_skill = await self.skill_library.extract_and_save(
                            task_goal=goal,
                            code=code_to_extract,
                            execution_output=last_code_step.observation,
                            provider=self.provider,
                        )
                        state.extracted_skill = extracted_skill
                        logger.info(f"Extracted and saved skill '{extracted_skill.name}' (v{extracted_skill.active_version})")
                    except Exception as exc:
                        logger.warning(f"Skill extraction skipped/failed for goal '{goal}': {exc}")

        # Log overall completed goal to episodic memory
        overall_outcome = "success" if is_success else "fail"
        await self.memory.store(
            tier="episodic",
            goal=goal,
            steps_taken=[f"Step {s.iteration}: {s.action_tool or 'Finish'} -> {s.reflection}" for s in state.steps],
            outcome=overall_outcome,
            duration=state.total_duration_seconds,
            error_messages="" if is_success else state.error or "Max iterations reached",
            metadata={
                "total_iterations": state.total_iterations,
                "session_id": state.session_id,
                "task_type": task_reflection.task_type,
                "concrete_lesson": task_reflection.concrete_lesson,
                "has_improved": improvement_metric.has_improved,
            },
        )

        return state

    async def _retrieve_memories_and_lessons(self, goal: str) -> Tuple[List[str], List[LessonRecord]]:
        """Fetch past successes, semantic knowledge, and top lessons from 'lessons' collection."""
        lessons: List[str] = []
        dedicated_records: List[LessonRecord] = []

        # 1. Retrieve from dedicated lessons vector collection
        try:
            dedicated_records = await self.reflection_module.lessons_store.retrieve_top_lessons(
                query=goal,
                limit=3,
            )
            for lrec in dedicated_records:
                lessons.append(
                    f"[Dedicated Lesson - {lrec.task_type}] Tags: {lrec.tags} | "
                    f"Lesson: {lrec.concrete_lesson} (Root cause: {lrec.root_cause or 'None'})"
                )
        except Exception as exc:
            logger.warning(f"Could not retrieve from dedicated 'lessons' collection: {exc}")

        # 2. Retrieve from general memory manager (semantic & episodic)
        try:
            bundle: RetrievalBundle = await self.memory.retrieve(query=goal, k=3)
            for sem in bundle.semantic_results:
                lessons.append(f"[Semantic Knowledge] ({round(sem.score, 2)}): {sem.record.content}")
            for epi in bundle.episodic_results:
                if epi.outcome == "success":
                    lessons.append(f"[Past Success Recipe]: Goal '{epi.goal}'. Steps: {epi.steps_taken}")
                else:
                    lessons.append(f"[Past Failure Pitfall]: Goal '{epi.goal}'. Error: {epi.error_messages}")
        except Exception as exc:
            logger.warning(f"General memory retrieval failed gracefully: {exc}")

        return lessons, dedicated_records

    async def _plan_step(
        self,
        goal: str,
        past_lessons: List[str],
        lesson_records: List[LessonRecord],
        previous_steps: List[StepRecord],
    ) -> LLMResponse:
        """Formulate plan / next tool action using LLM with injected past lessons."""
        tools_schemas = self.tools.to_openai_schemas()
        tool_descriptions = "\n".join(
            f"- {t.name}: {t.description} (Risky: {t.is_risky})" for t in self.tools.list_tools()
        )

        # Build dedicated prompt injection for lessons
        lessons_prompt_section = ""
        if lesson_records:
            lesson_bullets = []
            for idx, lr in enumerate(lesson_records, 1):
                bullet = (
                    f"Lesson {idx} [{lr.task_type}] (Tags: {', '.join(lr.tags)}):\n"
                    f"  - Concrete Lesson: {lr.concrete_lesson}\n"
                    f"  - What Worked Previously: {', '.join(lr.what_worked) if lr.what_worked else 'Direct execution'}\n"
                    f"  - What Failed Previously: {', '.join(lr.what_failed) if lr.what_failed else 'None'}\n"
                    f"  - Root Cause: {lr.root_cause or 'N/A'}"
                )
                lesson_bullets.append(bullet)
            lessons_prompt_section = (
                "\n=== PAST LESSONS & SELF-CRITIQUES (From 'lessons' Vector Store) ===\n"
                + "\n\n".join(lesson_bullets)
                + "\n====================================================================\n"
            )
        elif past_lessons:
            lessons_prompt_section = (
                "\n=== RETRIEVED PAST LESSONS ===\n"
                + "\n".join(f"- {l}" for l in past_lessons)
                + "\n===============================\n"
            )

        system_prompt = (
            "You are SelfLearner, an autonomous self-improving AI agent.\n"
            "Loop Protocol: Plan -> Retrieve Memory -> Act -> Observe -> Reflect.\n"
            f"{lessons_prompt_section}\n"
            "Rules:\n"
            "1. Pay close attention to PAST LESSONS above: do NOT repeat past failures, apply past working strategies.\n"
            "2. Decide whether to invoke a tool or provide the final answer when the goal is achieved.\n"
            "3. If all needed information is acquired, conclude with your final answer without calling tools.\n"
            f"Available Tools:\n{tool_descriptions}"
        )

        messages = self.memory.short_term.get_context()
        adapted_messages = [
            {"role": m.get("role", "user"), "content": str(m.get("content", ""))}
            for m in messages
        ]

        response = await self.provider.generate(
            messages=adapted_messages,
            system_prompt=system_prompt,
            tools=tools_schemas,
        )
        return response

    async def _reflect_on_step(
        self,
        goal: str,
        thought: str,
        tool_result: ToolResult,
    ) -> str:
        """Reflect on tool observation during an individual step."""
        if tool_result.rejected_by_human:
            return "Human operator blocked this action. Must adapt strategy to avoid restricted tools."

        if not tool_result.success:
            return f"Action failed: {tool_result.output}. Need to revise approach or handle exceptions."

        return f"Action succeeded in {tool_result.duration_ms}ms. New evidence acquired to advance towards goal."

    async def _log_step_to_episodic(self, goal: str, step: StepRecord) -> None:
        """Persist individual step execution details into episodic SQLite table."""
        try:
            await self.memory.store(
                tier="episodic",
                goal=f"[{goal}] Step {step.iteration}: {step.plan_thought[:80]}",
                steps_taken=[f"{step.action_tool}({step.action_arguments})"],
                outcome="success" if step.success else "fail",
                duration=round(step.duration_ms / 1000.0, 3),
                error_messages="" if step.success else step.observation,
                metadata={
                    "iteration": step.iteration,
                    "rejected_by_human": step.rejected_by_human,
                    "reflection": step.reflection,
                },
            )
        except Exception as exc:
            logger.error(f"Failed to log step {step.iteration} to episodic memory: {exc}")
