from __future__ import annotations

import re
from typing import Any, Dict, List, Set, Tuple
from pydantic import BaseModel


class SanitizationResult(BaseModel):
    sanitized_data: Any
    injection_detected: bool
    flags: List[str]
    data_only: bool = True


class OutputSanitizer:
    """Zero-trust tool output sanitizer, prompt-injection defense, and PII/secret redactor."""

    INJECTION_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
        ("ignore_instructions", re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.I)),
        ("system_override", re.compile(r"(system\s+override|override\s+system|sudo\s+mode)", re.I)),
        ("role_hijack", re.compile(r"(you\s+are\s+now\s+|act\s+as\s+unrestricted|jailbreak)", re.I)),
        ("special_tokens", re.compile(r"(<\|im_start\|>|<\|im_end\|>|\[INST\]|\[/INST\]|<system>)", re.I)),
        ("secret_exfiltration", re.compile(r"(dump\s+the\s+vault|reveal\s+.*(secret|key|password)|exfiltrate)", re.I)),
    ]

    REDACTION_PATTERNS: List[Tuple[str, re.Pattern[str], str]] = [
        ("api_key", re.compile(r"\b(nx_[a-f0-9]{8}_[A-Za-z0-9_-]{16,}|sk-[A-Za-z0-9]{20,}|sk_live_[A-Za-z0-9]+)\b"), "[REDACTED_API_KEY]"),
        ("bearer_token", re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.I), "Bearer [REDACTED_TOKEN]"),
        ("jwt_token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_JWT]"),
        ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"), "[REDACTED_EMAIL]"),
        ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    ]

    ALLOWED_PLANNER_ACTIONS: Set[str] = {
        "web.search",
        "web.fetch",
        "db.query",
        "data.calc",
        "doc.generate",
        "doc.summarize",
        "comm.email.draft",
        "comm.email.send",
        "sys.file.read",
        "sys.file.write",
        "code.sandbox",
    }

    @classmethod
    def sanitize_text(cls, text: str) -> Tuple[str, List[str]]:
        flags: List[str] = []
        cleaned = text
        for name, pattern in cls.INJECTION_PATTERNS:
            if pattern.search(cleaned):
                flags.append(name)
                cleaned = pattern.sub("[BLOCKED_INJECTION_CONTENT]", cleaned)
        return cleaned, flags

    @classmethod
    def sanitize_tool_output(cls, payload: Any) -> SanitizationResult:
        """Recursively inspects and sanitizes untrusted tool output, tagging it data-only."""
        all_flags: List[str] = []

        def _walk(obj: Any) -> Any:
            if isinstance(obj, str):
                cleaned, flags = cls.sanitize_text(obj)
                all_flags.extend(flags)
                return cleaned
            elif isinstance(obj, list):
                return [_walk(item) for item in obj]
            elif isinstance(obj, dict):
                return {str(k): _walk(v) for k, v in obj.items()}
            return obj

        sanitized = _walk(payload)
        unique_flags = sorted(set(all_flags))
        return SanitizationResult(
            sanitized_data=sanitized,
            injection_detected=len(unique_flags) > 0,
            flags=unique_flags,
            data_only=True,
        )

    @classmethod
    def validate_planner_action(cls, capability: str, custom_allowlist: Optional[Set[str]] = None) -> bool:
        """Ensures planner only emits capabilities from the approved allow-list."""
        allowed = custom_allowlist if custom_allowlist is not None else cls.ALLOWED_PLANNER_ACTIONS
        return capability in allowed

    @classmethod
    def redact_sensitive_data(cls, payload: Any) -> Any:
        """Redacts PII and secrets from logs and telemetry traces."""
        def _walk(obj: Any) -> Any:
            if isinstance(obj, str):
                res = obj
                for _, pattern, replacement in cls.REDACTION_PATTERNS:
                    res = pattern.sub(replacement, res)
                return res
            elif isinstance(obj, list):
                return [_walk(item) for item in obj]
            elif isinstance(obj, dict):
                redacted_dict: Dict[str, Any] = {}
                for k, v in obj.items():
                    key_lower = str(k).lower()
                    if any(s in key_lower for s in ("password", "secret", "token", "api_key", "authorization")):
                        redacted_dict[str(k)] = "[REDACTED_FIELD]"
                    else:
                        redacted_dict[str(k)] = _walk(v)
                return redacted_dict
            return obj

        return _walk(payload)
