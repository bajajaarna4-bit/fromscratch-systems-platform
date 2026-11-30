from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator, model_validator

from backend.app.domain.enums import AdapterType, RiskLevel, ToolStatus


SEMVER_REGEX = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<prerelease>(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+(?P<buildmetadata>[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)

CAPABILITY_NAME_REGEX = re.compile(r"^[a-z0-9]+(?:\.[a-z0-9_-]+)+$")

DANGEROUS_SCOPES = {
    "admin:all",
    "root:all",
    "system:raw_socket",
    "filesystem:unrestricted",
    "vault:master_key_export",
}


class SemVer(BaseModel):
    major: int
    minor: int
    patch: int
    prerelease: Optional[str] = None
    buildmetadata: Optional[str] = None

    @classmethod
    def parse(cls, version_str: str) -> "SemVer":
        match = SEMVER_REGEX.match(version_str.strip())
        if not match:
            raise ValueError(f"Invalid semver version string: '{version_str}'")
        groups = match.groupdict()
        return cls(
            major=int(groups["major"]),
            minor=int(groups["minor"]),
            patch=int(groups["patch"]),
            prerelease=groups.get("prerelease"),
            buildmetadata=groups.get("buildmetadata"),
        )

    def __lt__(self, other: "SemVer") -> bool:
        if (self.major, self.minor, self.patch) != (other.major, other.minor, other.patch):
            return (self.major, self.minor, self.patch) < (other.major, other.minor, other.patch)
        if self.prerelease is None and other.prerelease is not None:
            return False
        if self.prerelease is not None and other.prerelease is None:
            return True
        return (self.prerelease or "") < (other.prerelease or "")

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return False
        return (self.major, self.minor, self.patch, self.prerelease) == (
            other.major,
            other.minor,
            other.patch,
            other.prerelease,
        )

    def __str__(self) -> str:
        s = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            s += f"-{self.prerelease}"
        if self.buildmetadata:
            s += f"+{self.buildmetadata}"
        return s


class ToolManifest(BaseModel):
    id: str = Field(..., description="Unique tool identifier, e.g. web_search_duckduckgo")
    name: str = Field(..., max_length=200)
    version: str = Field(..., description="Semver string, e.g. 1.0.0")
    description: str = Field(..., min_length=5)
    capabilities: List[str] = Field(..., min_length=1)
    adapter_type: AdapterType = AdapterType.PYTHON
    input_schema: Dict[str, Any] = Field(default_factory=dict)
    output_schema: Dict[str, Any] = Field(default_factory=dict)
    required_scopes: List[str] = Field(default_factory=list)
    risk_level: RiskLevel = RiskLevel.LOW
    cost_estimate: float = Field(default=0.0, ge=0.0)
    latency_p50: float = Field(default=100.0, gt=0.0)
    latency_p95: float = Field(default=300.0, gt=0.0)
    rate_limit: int = Field(default=60, gt=0)
    timeout: float = Field(default=30.0, gt=0.0)
    idempotent: bool = True
    side_effects: List[str] = Field(default_factory=list)
    owner: str = "system"
    status: ToolStatus = ToolStatus.ACTIVE
    checksum: str = ""
    adapter_config: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("id")
    @classmethod
    def validate_tool_id(cls, v: str) -> str:
        v = v.strip()
        if not re.match(r"^[a-z0-9_-]+$", v):
            raise ValueError(f"Tool id '{v}' must be lowercase alphanumeric with underscores/hyphens only")
        return v

    @field_validator("version")
    @classmethod
    def validate_semver(cls, v: str) -> str:
        SemVer.parse(v)
        return v.strip()

    @field_validator("capabilities")
    @classmethod
    def validate_capabilities(cls, caps: List[str]) -> List[str]:
        cleaned = []
        for cap in caps:
            c = cap.strip()
            if not CAPABILITY_NAME_REGEX.match(c):
                raise ValueError(
                    f"Capability name '{c}' must follow hierarchical dot-notation (e.g. 'web.search', 'db.query')"
                )
            cleaned.append(c)
        return cleaned

    @field_validator("required_scopes")
    @classmethod
    def check_dangerous_scopes(cls, scopes: List[str]) -> List[str]:
        for s in scopes:
            if s in DANGEROUS_SCOPES:
                raise ValueError(
                    f"Security Alert: Tool manifest requests prohibited dangerous scope '{s}'"
                )
        return scopes

    @model_validator(mode="after")
    def validate_manifest_integrity(self) -> "ToolManifest":
        if self.latency_p50 > self.latency_p95:
            raise ValueError(
                f"latency_p50 ({self.latency_p50}) cannot exceed latency_p95 ({self.latency_p95})"
            )
        # Compute checksum if omitted
        if not self.checksum:
            content = f"{self.id}|{self.version}|{','.join(sorted(self.capabilities))}|{self.adapter_type.value}"
            self.checksum = hashlib.sha256(content.encode("utf-8")).hexdigest()
        return self

    def verify_checksum(self, expected_checksum: str) -> bool:
        return self.checksum == expected_checksum
