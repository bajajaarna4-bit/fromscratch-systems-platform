import json
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

class ToolParameter(BaseModel):
    name: str
    type: str
    description: str
    required: bool = True

class ToolDefinition(BaseModel):
    name: str
    description: str
    parameters: List[ToolParameter] = Field(default_factory=list)
    risk_level: str = "READ_ONLY"  # READ_ONLY, REVERSIBLE, DESTRUCTIVE, SYSTEM_CRITICAL

class PluginManifest(BaseModel):
    id: str
    name: str
    version: str
    description: str
    author: str
    permissions: List[str] = Field(default_factory=list)
    tools: List[ToolDefinition] = Field(default_factory=list)
    icon: Optional[str] = "Box"
    enabled: bool = True

class BaseNexusPlugin(ABC):
    def __init__(self, manifest: PluginManifest):
        self.manifest = manifest

    @abstractmethod
    async def execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a declared plugin tool with isolated sandbox arguments"""
        pass
