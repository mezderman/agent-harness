# tools/base.py

from typing import Any, Callable
from pydantic import BaseModel, Field


class ToolExecutionResult(BaseModel):
    ok: bool
    data: Any = None
    error: str | None = None
    latency_ms: int = 0


class ToolSpec(BaseModel):
    name: str
    # Keep this precise: what the tool does, when to use it, and when not to.
    description: str
    input_model: type[BaseModel]
    output_model: type[BaseModel]
    run: Callable[..., Any]
