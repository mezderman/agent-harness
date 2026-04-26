# schemas.py
# Shared schemas used across the harness.
# IMPORTANT: keep this file runtime-generic only.
# Domain output schemas belong in src/app/schemas.py.

from typing import Any, Literal
from pydantic import BaseModel, Field


class AgentEvent(BaseModel):
    type: Literal[
        "step.start",
        "tool.start",
        "tool.done",
        "text.done",
        "step.done",
        "error",
        "done",
    ]
    task_id: str
    agent_type: str
    payload: dict[str, Any] = Field(default_factory=dict)


class AgentRunResult(BaseModel):
    output: dict[str, Any] = Field(default_factory=dict)
    finish_reason: Literal["complete", "stopped", "max_steps", "error"] = "complete"
    steps_used: int = 0
    messages: list[Any] = Field(default_factory=list)
