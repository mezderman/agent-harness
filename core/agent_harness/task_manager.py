# task_manager.py
# Pure Python. No LLM. Owns task lifecycle state.
# In production: back this with Redis or Postgres.
# Here: in-memory dict for clarity.

import uuid
from datetime import datetime, timezone
from enum import Enum
from dataclasses import dataclass, field
from typing import Any


class TaskStatus(str, Enum):
    PENDING   = "PENDING"
    RUNNING   = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED    = "FAILED"
    TIMEOUT   = "TIMEOUT"


@dataclass
class Task:
    task_id:    str
    session_id: str
    agent_type: str
    brief:      dict
    status:     TaskStatus = TaskStatus.PENDING
    result:     Any        = None
    error:      str | None = None
    created_at: str        = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    started_at: str | None = None
    ended_at:   str | None = None
    turns_used: int        = 0
    finish_reason: str | None = None


class TaskManager:
    """
    Single source of truth for task state.
    The orchestrator reads and writes here.
    Agents never touch this directly.
    """

    def __init__(self):
        self._tasks: dict[str, Task] = {}

    def create(self, session_id: str, agent_type: str, brief: dict) -> Task:
        task = Task(
            task_id    = f"t_{uuid.uuid4().hex[:8]}",
            session_id = session_id,
            agent_type = agent_type,
            brief      = brief,
        )
        self._tasks[task.task_id] = task
        print(f"[TaskManager] Created  {task.task_id} → agent={agent_type}")
        return task

    def mark_running(self, task_id: str) -> None:
        t = self._get(task_id)
        t.status     = TaskStatus.RUNNING
        t.started_at = datetime.now(timezone.utc).isoformat()
        print(f"[TaskManager] Running  {task_id}")

    def mark_completed(
        self,
        task_id: str,
        result: Any,
        turns_used: int,
        finish_reason: str = "complete",
    ) -> None:
        t = self._get(task_id)
        t.status     = TaskStatus.COMPLETED
        t.result     = result
        t.turns_used = turns_used
        t.finish_reason = finish_reason
        t.ended_at   = datetime.now(timezone.utc).isoformat()
        print(f"[TaskManager] Done     {task_id} ({turns_used} steps, reason={finish_reason})")

    def mark_failed(self, task_id: str, error: str) -> None:
        t = self._get(task_id)
        t.status   = TaskStatus.FAILED
        t.error    = error
        t.ended_at = datetime.now(timezone.utc).isoformat()
        print(f"[TaskManager] Failed   {task_id} → {error}")

    def get(self, task_id: str) -> Task:
        return self._get(task_id)

    def all_for_session(self, session_id: str) -> list[Task]:
        return [t for t in self._tasks.values() if t.session_id == session_id]

    def _get(self, task_id: str) -> Task:
        if task_id not in self._tasks:
            raise KeyError(f"Unknown task_id: {task_id}")
        return self._tasks[task_id]
