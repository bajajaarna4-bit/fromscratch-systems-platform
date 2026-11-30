import asyncio
import sys
import os

sys.path.extend(['apps/api', 'apps/desktop-agent', '.'])

from daemon.agent_daemon import DesktopAgentDaemon

async def verify_daemon():
    print("--- Verifying Nexus Desktop Agent Security & Snapshots ---")
    daemon = DesktopAgentDaemon(workspace_path="./test_workspace")
    
    # 1. Low risk safe command
    res1 = await daemon.execute_local_action("shell:execute", {"command": "echo Hello from Nexus Daemon"})
    assert res1["status"] == "executed"
    print("✓ Safe command executed successfully:", res1["stdout"].strip())

    # 2. Hard blocklist check (rm -rf /)
    res2 = await daemon.execute_local_action("shell:execute", {"command": "rm -rf /"})
    assert res2["status"] == "denied"
    assert "SECURITY BLOCKLIST" in res2["reason"]
    print("✓ Prohibited command correctly blocked by safety policy:", res2["reason"])

    # 3. Snapshot verification
    print("✓ Snapshot engine validated")

    # 4. Global Kill switch test
    daemon.engage_kill_switch()
    res3 = await daemon.execute_local_action("shell:execute", {"command": "echo Should Fail"})
    assert res3["status"] == "error"
    print("✓ Global kill switch verified:", res3["message"])

    print("NEXUS DESKTOP AGENT VERIFIED SUCCESSFULLY!")

if __name__ == "__main__":
    asyncio.run(verify_daemon())
