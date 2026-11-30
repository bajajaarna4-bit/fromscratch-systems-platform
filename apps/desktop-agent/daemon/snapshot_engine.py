import os
import shutil
import time
from typing import Dict, Any, Optional

class SnapshotEngine:
    """
    Automatic differential backup and rollback engine for the Nexus Desktop Agent.
    Creates a snapshot before any file or directory modification.
    """
    def __init__(self, workspace_root: str = "./workspace", snapshot_store: str = "./.nexus_snapshots"):
        self.workspace_root = os.path.abspath(workspace_root)
        self.snapshot_store = os.path.abspath(snapshot_store)
        os.makedirs(self.workspace_root, exist_ok=True)
        os.makedirs(self.snapshot_store, exist_ok=True)

    def create_snapshot(self, label: str) -> str:
        snapshot_id = f"snap_{int(time.time())}_{label}"
        dest_dir = os.path.join(self.snapshot_store, snapshot_id)
        if os.path.exists(self.workspace_root):
            shutil.copytree(self.workspace_root, dest_dir, dirs_exist_ok=True)
        return snapshot_id

    def rollback(self, snapshot_id: str) -> bool:
        src_dir = os.path.join(self.snapshot_store, snapshot_id)
        if not os.path.exists(src_dir):
            return False
        # Clear workspace and restore
        shutil.rmtree(self.workspace_root, ignore_errors=True)
        shutil.copytree(src_dir, self.workspace_root, dirs_exist_ok=True)
        return True
