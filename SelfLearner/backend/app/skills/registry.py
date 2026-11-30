"""Skill registry for managing built-in and dynamically learned agent capabilities."""

from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional
from pydantic import BaseModel, Field

from app.skills.models import Skill, SkillExecutionResult


class SkillParameter(BaseModel):
    name: str
    type_name: str
    description: str
    required: bool = True
    default: Optional[Any] = None


class SkillDefinition(BaseModel):
    name: str
    description: str
    parameters: List[SkillParameter] = Field(default_factory=list)
    is_learned: bool = False
    source_code: Optional[str] = None
    version: str = "1.0.0"


class BaseSkill(ABC):
    """Abstract interface for executable skills in SelfLearner."""

    def __init__(self, definition: SkillDefinition) -> None:
        self.definition = definition

    @abstractmethod
    async def execute(self, **kwargs: Any) -> Any:
        """Execute the skill with provided keyword arguments."""
        pass


class LearnedSkill(BaseSkill):
    """Executable adapter wrapping a verified skill managed by SkillLibrary."""

    def __init__(self, skill: Skill, library: Any) -> None:
        params: List[SkillParameter] = []
        in_schema = skill.current.input_schema
        props = in_schema.get("properties", {})
        req = in_schema.get("required", [])

        for prop_name, prop_spec in props.items():
            params.append(
                SkillParameter(
                    name=prop_name,
                    type_name=prop_spec.get("type", "any"),
                    description=prop_spec.get("description", f"Parameter {prop_name}"),
                    required=(prop_name in req),
                    default=prop_spec.get("default"),
                )
            )

        definition = SkillDefinition(
            name=skill.name,
            description=skill.description,
            parameters=params,
            is_learned=True,
            source_code=skill.current.code,
            version=f"{skill.active_version}.0.0",
        )
        super().__init__(definition)
        self.skill = skill
        self.library = library

    async def execute(self, **kwargs: Any) -> Any:
        """Delegate execution to SkillLibrary with sandbox isolation and metric tracking."""
        res: SkillExecutionResult = await self.library.execute(self.skill.name, kwargs)
        if not res.success:
            raise RuntimeError(f"Skill '{self.skill.name}' failed: {res.error}")
        return res.output


class SkillRegistry:
    """Registry maintaining active built-in and dynamically learned agent skills."""

    def __init__(self, library: Optional[Any] = None) -> None:
        self._skills: Dict[str, BaseSkill] = {}
        self.library = library
        if self.library:
            self.sync_from_library()

    def register(self, skill: BaseSkill) -> None:
        """Register an executable skill."""
        self._skills[skill.definition.name] = skill

    def get(self, name: str) -> Optional[BaseSkill]:
        """Retrieve a registered skill by name."""
        return self._skills.get(name)

    def list_definitions(self) -> List[SkillDefinition]:
        """Return metadata definitions for all registered skills."""
        return [skill.definition for skill in self._skills.values()]

    def sync_from_library(self) -> int:
        """Synchronize active learned skills from the connected SkillLibrary."""
        if not self.library:
            return 0
        skills = self.library.list_skills()
        for sk in skills:
            self.register(LearnedSkill(sk, self.library))
        return len(skills)
