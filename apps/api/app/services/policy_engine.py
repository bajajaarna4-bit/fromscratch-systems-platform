import re
from typing import Tuple, Dict, Any

# Strict blocklist for immediate system-critical protection
BLOCKLIST_PATTERNS = [
    r"rm\s+-rf\s+[\/\\]",
    r"rm\s+-rf\s+~",
    r"chmod\s+-R\s+777",
    r":\(\)\s*\{\s*:\|:&\s*\};:",  # Fork bomb
    r"curl.*\|\s*(bash|sh)",
    r"wget.*\|\s*(bash|sh)",
    r"mkfs\.",
    r"dd\s+if=.*of=\/dev",
    r">\s*\/etc\/passwd",
    r">\s*\/etc\/shadow",
    r"netcat.*-e",
    r"powershell.*DownloadString"
]

class RiskLevel:
    READ_ONLY = "READ_ONLY"
    REVERSIBLE = "REVERSIBLE"
    DESTRUCTIVE = "DESTRUCTIVE"
    SYSTEM_CRITICAL = "SYSTEM_CRITICAL"

class PolicyEngine:
    @staticmethod
    def classify_action(action_type: str, command_or_target: str) -> Tuple[str, str]:
        """
        Returns (risk_level, reason)
        """
        # 1. Hard check against blocklist patterns
        for pattern in BLOCKLIST_PATTERNS:
            if re.search(pattern, command_or_target, re.IGNORECASE):
                return (
                    RiskLevel.SYSTEM_CRITICAL,
                    f"Blocked by bezubanloll Policy Engine: Command matches prohibited pattern '{pattern}'"
                )

        # 2. Filesystem classification
        if action_type.startswith("fs:"):
            if action_type == "fs:read" or action_type == "fs:list":
                return (RiskLevel.READ_ONLY, "Safe read-only filesystem inspection")
            elif action_type == "fs:write" or action_type == "fs:create":
                return (RiskLevel.REVERSIBLE, "File creation/edit (backup snapshot automatically enabled)")
            elif action_type == "fs:delete":
                return (RiskLevel.DESTRUCTIVE, "File deletion requires human approval confirmation")

        # 3. Shell execution classification
        if action_type == "shell:execute":
            cmd = command_or_target.strip()
            # Read-only commands
            if cmd.startswith(("ls", "dir", "cat", "echo", "pwd", "git status", "git log", "git diff", "node -v", "python --version")):
                return (RiskLevel.READ_ONLY, "Informational or read-only shell command")
            # Safe reversible commands
            elif cmd.startswith(("npm install", "pip install", "touch", "mkdir", "git init", "git add", "git commit")):
                return (RiskLevel.REVERSIBLE, "Standard environment setup & dependency management")
            # Destructive or potentially mutating commands
            elif any(danger in cmd for danger in ["rm ", "del ", "drop ", "kill ", "pkill ", "systemctl stop", "net stop"]):
                return (RiskLevel.DESTRUCTIVE, "Process or resource termination requires human approval")
            else:
                return (RiskLevel.DESTRUCTIVE, "Unrecognized mutating shell command requires verification")

        # 4. Default fallback
        return (RiskLevel.REVERSIBLE, "Standard action permitted under supervised policy")

policy_engine = PolicyEngine()
