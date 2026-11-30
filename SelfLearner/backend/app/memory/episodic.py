import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Union
from pydantic import BaseModel, Field

from app.core.logging import get_logger

logger = get_logger("selflearner.memory.episodic")


class EpisodicTask(BaseModel):
    """Execution trace of a completed or failed agent task."""
    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    goal: str
    steps_taken: List[Any] = Field(default_factory=list)
    outcome: Literal["success", "fail"]
    error_messages: Optional[str] = None
    duration: float = 0.0
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = Field(default_factory=dict)


class EpisodicMemory:
    """Episodic memory storing task history, steps taken, outcomes, errors, and duration in SQLite."""

    def __init__(self, db_path: Union[str, Path] = "data/memory/episodic.db") -> None:
        self.db_path = str(db_path)
        self._shared_conn: Optional[sqlite3.Connection] = None
        if self.db_path == ":memory:" or "mode=memory" in self.db_path:
            # Maintain a single shared connection for in-memory databases
            self._shared_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._shared_conn.row_factory = sqlite3.Row
        else:
            path_obj = Path(self.db_path)
            path_obj.parent.mkdir(parents=True, exist_ok=True)
            self._shared_conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._shared_conn.row_factory = sqlite3.Row
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        if self._shared_conn is not None:
            return self._shared_conn
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        """Create the episodic_tasks table and indexes."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS episodic_tasks (
                task_id TEXT PRIMARY KEY,
                goal TEXT NOT NULL,
                steps_taken TEXT NOT NULL,
                outcome TEXT NOT NULL CHECK(outcome IN ('success', 'fail')),
                error_messages TEXT,
                duration REAL NOT NULL,
                timestamp TEXT NOT NULL,
                metadata TEXT
            )
            """
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_episodic_outcome ON episodic_tasks (outcome)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_episodic_timestamp ON episodic_tasks (timestamp)")
        conn.commit()

    def log_task(
        self,
        goal: str,
        steps_taken: Union[List[Any], str],
        outcome: Literal["success", "fail"],
        duration: float,
        error_messages: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        task_id: Optional[str] = None,
    ) -> EpisodicTask:
        """Log a task execution record."""
        t_id = task_id or str(uuid.uuid4())
        steps_list = steps_taken if isinstance(steps_taken, list) else [steps_taken]
        now = datetime.now(timezone.utc)

        task = EpisodicTask(
            task_id=t_id,
            goal=goal,
            steps_taken=steps_list,
            outcome=outcome,
            error_messages=error_messages or "",
            duration=round(max(0.0, duration), 3),
            timestamp=now,
            metadata=metadata or {},
        )

        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO episodic_tasks (
                task_id, goal, steps_taken, outcome, error_messages, duration, timestamp, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task.task_id,
                task.goal,
                json.dumps(task.steps_taken),
                task.outcome,
                task.error_messages,
                task.duration,
                task.timestamp.isoformat(),
                json.dumps(task.metadata),
            ),
        )
        conn.commit()

        logger.debug(f"Logged episodic task {t_id} with outcome={outcome}")
        return task

    def get_task(self, task_id: str) -> Optional[EpisodicTask]:
        """Retrieve a specific task by ID."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM episodic_tasks WHERE task_id = ?", (task_id,))
        row = cursor.fetchone()
        if not row:
            return None
        return self._row_to_task(row)

    def search_tasks(
        self,
        query: str,
        outcome: Optional[Literal["success", "fail"]] = None,
        limit: int = 5,
    ) -> List[EpisodicTask]:
        """Search tasks matching query text against goal or errors."""
        sql = "SELECT * FROM episodic_tasks WHERE (goal LIKE ? OR error_messages LIKE ?)"
        params: List[Any] = [f"%{query}%", f"%{query}%"]
        if outcome:
            sql += " AND outcome = ?"
            params.append(outcome)
        sql += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(sql, params)
        rows = cursor.fetchall()
        return [self._row_to_task(row) for row in rows]

    def list_tasks(
        self,
        outcome: Optional[Literal["success", "fail"]] = None,
        limit: int = 10,
        offset: int = 0,
    ) -> List[EpisodicTask]:
        """List tasks with optional outcome filter and pagination."""
        sql = "SELECT * FROM episodic_tasks"
        params: List[Any] = []
        if outcome:
            sql += " WHERE outcome = ?"
            params.append(outcome)
        sql += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(sql, params)
        rows = cursor.fetchall()
        return [self._row_to_task(row) for row in rows]

    def delete_task(self, task_id: str) -> bool:
        """Delete an episodic task entry."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM episodic_tasks WHERE task_id = ?", (task_id,))
        conn.commit()
        return cursor.rowcount > 0

    def count(self, outcome: Optional[Literal["success", "fail"]] = None) -> int:
        """Count total logged tasks."""
        sql = "SELECT COUNT(*) FROM episodic_tasks"
        params: List[Any] = []
        if outcome:
            sql += " WHERE outcome = ?"
            params.append(outcome)
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(sql, params)
        return int(cursor.fetchone()[0])

    def get_success_rate(self) -> float:
        """Calculate overall task success rate as a percentage (0.0 to 1.0)."""
        total = self.count()
        if total == 0:
            return 0.0
        successes = self.count(outcome="success")
        return round(successes / total, 4)

    def clear(self) -> None:
        """Delete all records in episodic_tasks."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM episodic_tasks")
        conn.commit()

    def close(self) -> None:
        """Close connection if open."""
        if self._shared_conn:
            self._shared_conn.close()
            self._shared_conn = None

    def _row_to_task(self, row: sqlite3.Row) -> EpisodicTask:
        return EpisodicTask(
            task_id=row["task_id"],
            goal=row["goal"],
            steps_taken=json.loads(row["steps_taken"]),
            outcome=row["outcome"],
            error_messages=row["error_messages"],
            duration=row["duration"],
            timestamp=datetime.fromisoformat(row["timestamp"]),
            metadata=json.loads(row["metadata"]) if row["metadata"] else {},
        )
