# AGENTS.md
# Multi-Agent Harness — Setup & Run Instructions
# For: OpenAI + PydanticAI / OpenHarness / any code agent

---

## What This Is

A multi-agent system with a clean separation between:
- **Supervisor** (LLM): decomposes user requests into task plans
- **Orchestrator** (Python): executes plans, manages task lifecycle
- **Sub-Agents** (LLM, isolated): specialist workers with scoped tools
- **Task Manager** (Python): owns all task state

The system uses OpenAI through PydanticAI. No LangChain, no LangGraph.

---

## File Structure to Create

```
project/
├── AGENTS.md
├── requirements.txt
├── .env.example
├── core/
│   ├── __init__.py
│   └── agent_harness/
│       ├── __init__.py
│       ├── schemas.py
│       ├── task_manager.py
│       ├── supervisor.py
│       ├── sub_agent.py
│       ├── synthesizer.py
│       ├── orchestrator.py
│       └── tools/
│           ├── __init__.py
│           ├── base.py
│           ├── registry.py
│           ├── _shared.py
│           ├── web_search.py
│           ├── web_fetch.py
│           └── calculator.py
├── src/
│   ├── __init__.py
│   └── app/
│       ├── __init__.py
│       ├── schemas.py              # backward-compatible re-export
│       ├── agent_registry.py       # backward-compatible re-export
│       ├── domains/
│       │   ├── __init__.py
│       │   ├── research/
│       │   │   ├── __init__.py
│       │   │   ├── schemas.py
│       │   │   └── agent_registry.py
│       │   └── music/
│       │       ├── __init__.py
│       │       └── tools/
│       │           └── __init__.py
│       └── main.py
└── .agent_workspace/
```


---

## Step 1 — Create package directories

```bash
mkdir -p core/agent_harness/tools src/app
touch core/__init__.py core/agent_harness/__init__.py core/agent_harness/tools/__init__.py
touch src/__init__.py src/app/__init__.py
```

---

## Step 2 — Create requirements.txt

Create `requirements.txt` with exactly this content:

```
pydantic-ai[openai]>=0.0.14
python-dotenv>=1.0.0
```

---

## Step 3 — Create .env.example

Create `.env.example` with exactly this content:

```
OPENAI_API_KEY=your_key_here
TAVILY_API_KEY=your_key_here
DEMO_DOMAIN=research
```

Then copy it:

```bash
cp .env.example .env
# Edit .env and add your real OpenAI API key
```

---

## Step 4 — Install dependencies

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Verify install:

```bash
python -c "import pydantic_ai; print('pydantic_ai OK')"
```

---

## Step 5 — Create src/app/domains/research/agent_registry.py

Create `src/app/domains/research/agent_registry.py` with exactly this content:

```python
# App-owned definitions for the research demo domain.

from src.app.domains.research.schemas import ResearchOutput, AnalystOutput

TOOL_MODULES = [
    "core.agent_harness.tools",
]

AGENT_SPECS: dict[str, dict] = {

    "research": {
        "description": "Find factual information using WebSearch.",
        "output_model_key": "research_output",
        "system_prompt": (
            "You are a Research Agent. Your only job is to find and return "
            "structured factual information based on the task brief you receive.\n\n"
            "Rules:\n"
            "- Use only the tools listed in your tool whitelist\n"
            "- Return data that exactly matches the required Pydantic output model in your task brief\n"
            "- If you cannot find sufficient data, return: "
            '{"status": "partial", "reason": "<why>", "output": []}\n'
            "- Never guess. Never add commentary outside the JSON.\n"
            "- Do not reference other agents or the overall user request."
        ),
        "tools": ["WebSearch"],
        "max_turns": 8,
        "timeout_ms": 30_000,
    },

    "analyst": {
        "description": "Perform structured analysis using WebSearch and Calculator.",
        "output_model_key": "analyst_output",
        "system_prompt": (
            "You are an Analyst Agent. Your only job is to produce "
            "structured analysis based on the task brief you receive.\n\n"
            "Rules:\n"
            "- Use only the tools listed in your tool whitelist\n"
            "- Return data that exactly matches the required Pydantic output model in your task brief\n"
            "- Ground conclusions in evidence from tools and provided context\n"
            "- If data is insufficient, return: "
            '{"status": "partial", "reason": "<why>", "output": []}\n'
            "- Never guess. Never add commentary outside the JSON.\n"
            "- Do not reference other agents or the overall user request."
        ),
        "tools": ["WebSearch", "Calculator"],
        "max_turns": 6,
        "timeout_ms": 25_000,
    },

    "synthesizer": {
        "description": "Combine structured specialist outputs into final prose.",
        "system_prompt": (
            "You are a Synthesis Agent. You receive structured outputs from "
            "specialist agents and combine them into a clear, executive-level response.\n\n"
            "Rules:\n"
            "- Write in plain language for a non-technical business audience\n"
            "- Be specific — cite tools by name, cite numbers from the data\n"
            "- Maximum 4 paragraphs\n"
            "- Do not invent facts not present in the data you receive\n"
            "- If provided findings are empty or insufficient, explicitly say data was insufficient\n"
            "- Use ONLY the provided agent findings as source material\n"
            "- Do not use bullet points or headers — flowing prose only"
        ),
        "tools": [],
        "max_turns": 2,
        "timeout_ms": 15_000,
    },
}

OUTPUT_MODELS = {
    "research_output": ResearchOutput,
    "analyst_output": AnalystOutput,
}

def get_agent_registry() -> dict[str, dict]:
    return {
        name: {
            "system_prompt": spec["system_prompt"],
            "tools": spec["tools"],
            "max_turns": spec["max_turns"],
            "timeout_ms": spec["timeout_ms"],
        }
        for name, spec in AGENT_SPECS.items()
    }


def get_supervisor_catalog() -> dict[str, dict[str, str]]:
    return {
        name: {
            "description": spec["description"],
            "output_model_key": spec["output_model_key"],
        }
        for name, spec in AGENT_SPECS.items()
        if "output_model_key" in spec
    }


def get_output_model_map() -> dict[str, type]:
    return OUTPUT_MODELS
```

---

## Step 5b — Create src/app/domains/research/schemas.py

Create `src/app/domains/research/schemas.py` with exactly this content:

```python
# Research domain output schemas.

from pydantic import BaseModel, Field


class ResearchFinding(BaseModel):
    title: str
    url: str | None = None
    content: str | None = None


class ResearchOutput(BaseModel):
    status: str = "ok"
    reason: str | None = None
    output: list[ResearchFinding] = Field(default_factory=list)


class AnalystItem(BaseModel):
    topic: str
    assessment: str
    evidence: str | None = None
    confidence: str | None = None


class AnalystOutput(BaseModel):
    status: str = "ok"
    reason: str | None = None
    output: list[AnalystItem] = Field(default_factory=list)
```

---

## Step 5c — Optional compatibility re-exports

If you want old imports to continue working while you migrate, keep thin re-export files:

- `src/app/agent_registry.py` re-exports from `src.app.domains.research.agent_registry`
- `src/app/schemas.py` re-exports from `src.app.domains.research.schemas`

---

## Step 6 — Create core/agent_harness/task_manager.py

Create `core/agent_harness/task_manager.py` with exactly this content:

```python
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
```

---

## Step 7 — Create core/agent_harness/supervisor.py

Create `core/agent_harness/supervisor.py` with exactly this content:

```python
# supervisor.py
# The Supervisor is ONE LLM call.
# Input:  user message
# Output: task plan (list of task briefs + strategy)
# It never answers the user. It never sees task state.

import json
from typing import Any, Literal
from pydantic import BaseModel, Field
from pydantic_ai import Agent

SUPERVISOR_SYSTEM_PROMPT_TEMPLATE = """
You are a routing supervisor for a multi-agent AI system.

Your ONLY job: analyze the user's request and decompose it into
a structured task plan. You do NOT answer the user. You do NOT
call any tools. You produce a JSON task plan and nothing else.

Available worker agent types:
{agent_catalog}

For each task you define, specify:
- agent_type   : one of the worker agent types above
- job          : a specific, self-contained work brief (what to find/produce)
- focus_areas  : list of specific subtopics to cover
- output_model : the output model key expected for this task
- context      : ONLY the task-relevant context this specific agent needs

Context selection rules:
- Do not copy the full user context into every task
- Include only details relevant to this task's job
- Keep it concise and structured (domain, constraints, assumptions, required outputs)

Strategy options:
- "parallel"   : all tasks run simultaneously (use when tasks are independent)
- "sequential" : tasks run one after another (use when task B needs task A's output)

Return ONLY this JSON structure, no prose, no markdown fences:
{
  "strategy": "parallel" | "sequential",
  "tasks": [
    {
      "agent_type": "<agent_type>",
      "job": "...",
      "focus_areas": ["...", "..."],
      "output_model": "<model_key>",
      "context": {
        "domain": "...",
        "constraints": ["...", "..."],
        "must_include": ["...", "..."]
      }
    }
  ]
}
""".strip()


class SupervisorTask(BaseModel):
    agent_type: str
    job: str
    focus_areas: list[str] = Field(default_factory=list)
    output_model: str
    context: dict[str, Any] = Field(default_factory=dict)


class SupervisorPlan(BaseModel):
    strategy: Literal["parallel", "sequential"]
    tasks: list[SupervisorTask] = Field(default_factory=list)


def run_supervisor(
    user_message: str,
    available_agents: dict[str, dict[str, str]],
    context: dict | None = None,
) -> dict:
    """
    Single LLM call. Returns the task plan as a parsed dict.
    """
    context_str = ""
    if context:
        context_str = f"\n\nAdditional context: {json.dumps(context)}"

    print(f"\n[Supervisor] Analyzing request...")

    agent_catalog = "\n".join(
        f'- "{name}": {meta["description"]} | output_model_key="{meta["output_model_key"]}"'
        for name, meta in available_agents.items()
    )
    supervisor_agent = Agent(
        "openai:gpt-4o-mini",
        system_prompt=SUPERVISOR_SYSTEM_PROMPT_TEMPLATE.format(agent_catalog=agent_catalog),
        output_type=SupervisorPlan,
    )

    result = supervisor_agent.run_sync(
        f"User request: {user_message}{context_str}\n\nProduce the task plan."
    )
    plan = result.output.model_dump()

    print(f"[Supervisor] Plan: strategy={plan['strategy']}, tasks={len(plan['tasks'])}")
    for i, t in enumerate(plan["tasks"]):
        print(f"  Task {i+1}: agent={t['agent_type']} | job={t['job'][:60]}...")

    return plan
```

---

## Step 8 — Create core/agent_harness/schemas.py

Create `core/agent_harness/schemas.py` with exactly this content:

```python
# schemas.py
# Shared schemas used across the harness.
# IMPORTANT: keep this file runtime-generic only.
# Domain output schemas belong in src/app/domains/<domain>/schemas.py.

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
```

---

## Step 9 — Create core/agent_harness/tools package

Create a `core/agent_harness/tools/` folder and add these files.

### `tools/base.py`

```python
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
```

### `tools/_shared.py`

```python
# tools/_shared.py
# Optional shared helpers used by multiple tools.

from time import perf_counter


def now_ms() -> int:
    return int(perf_counter() * 1000)
```

### `tools/web_search.py`

```python
# tools/web_search.py

from pydantic import BaseModel
from core.agent_harness.tools.base import ToolSpec


class WebSearchInput(BaseModel):
    query: str


class WebSearchOutput(BaseModel):
    results: list[dict]


def run(query: str) -> dict:
    # Replace with real provider call.
    return {
        "results": [
            {"title": "FourKites", "url": "https://fourkites.com", "content": "Supply chain visibility"},
            {"title": "project44", "url": "https://project44.com", "content": "Route optimization"},
        ]
    }


TOOL_SPEC = ToolSpec(
    name="WebSearch",
    description="Search the web for current information.",
    input_model=WebSearchInput,
    output_model=WebSearchOutput,
    run=run,
)
```

### `tools/web_fetch.py`

```python
# tools/web_fetch.py

from pydantic import BaseModel
from core.agent_harness.tools.base import ToolSpec


class WebFetchInput(BaseModel):
    url: str


class WebFetchOutput(BaseModel):
    url: str
    content: str


def run(url: str) -> dict:
    # Replace with real provider call.
    return {
        "url": url,
        "content": "Fetched page content (truncated).",
    }


TOOL_SPEC = ToolSpec(
    name="WebFetch",
    description="Fetch the content of a URL.",
    input_model=WebFetchInput,
    output_model=WebFetchOutput,
    run=run,
)
```

### `tools/calculator.py`

```python
# tools/calculator.py

from pydantic import BaseModel, Field
from core.agent_harness.tools.base import ToolSpec


class CalculatorInput(BaseModel):
    operation: str
    inputs: dict = Field(default_factory=dict)


class CalculatorOutput(BaseModel):
    result: float | str
    formula: str | None = None


def run(operation: str, inputs: dict | None = None) -> dict:
    payload = inputs or {}
    if operation == "annual_license_cost":
        seats = payload.get("seats", 50)
        price_per_seat = payload.get("price_per_seat", 150)
        months = payload.get("months", 12)
        total = seats * price_per_seat * months
        return {"result": total, "formula": f"{seats} * {price_per_seat} * {months}"}
    return {"result": "calculation complete"}


TOOL_SPEC = ToolSpec(
    name="Calculator",
    description="Perform cost and budget calculations.",
    input_model=CalculatorInput,
    output_model=CalculatorOutput,
    run=run,
)
```

### `tools/registry.py`

```python
# tools/registry.py
# Auto-discovers tools in tools/*.py and applies basic policy checks.

import importlib
import pkgutil
from pathlib import Path
from time import perf_counter
from typing import Any
from core.agent_harness.tools.base import ToolSpec, ToolExecutionResult


def load_tool_registry(module_roots: list[str] | None = None) -> dict[str, ToolSpec]:
    roots = module_roots or ["core.agent_harness.tools"]
    registry: dict[str, ToolSpec] = {}
    for root in roots:
        pkg = importlib.import_module(root)
        pkg_paths = getattr(pkg, "__path__", None)
        if not pkg_paths:
            continue
        for m in pkgutil.iter_modules(pkg_paths):
            if m.name.startswith("_") or m.name in {"base", "registry"}:
                continue
            mod = importlib.import_module(f"{root}.{m.name}")
            spec = getattr(mod, "TOOL_SPEC", None)
            if isinstance(spec, ToolSpec):
                registry[spec.name] = spec
    return registry


def execute_tool(
    registry: dict[str, ToolSpec],
    allowed_tools: list[str],
    tool_name: str,
    tool_input: dict[str, Any],
    agent_workspace: str | None = None,
) -> ToolExecutionResult:
    if tool_name not in allowed_tools:
        return ToolExecutionResult(ok=False, error=f"Tool '{tool_name}' is not allowed")

    spec = registry.get(tool_name)
    if not spec:
        return ToolExecutionResult(ok=False, error=f"Tool '{tool_name}' is not registered")

    # Optional isolation policy: if a tool accepts a path-like field,
    # keep it scoped to this agent's own workspace.
    if agent_workspace:
        workspace_root = Path(agent_workspace).resolve()
        for key in ("path", "target_path", "workspace_path"):
            raw = tool_input.get(key)
            if isinstance(raw, str):
                candidate = Path(raw).expanduser().resolve()
                if workspace_root not in candidate.parents and candidate != workspace_root:
                    return ToolExecutionResult(
                        ok=False,
                        error=f"PermissionError: {key} escapes agent workspace: {candidate}",
                    )

    started = perf_counter()
    try:
        parsed = spec.input_model.model_validate(tool_input)
        raw_output = spec.run(**parsed.model_dump())
        validated = spec.output_model.model_validate(raw_output)
        elapsed = int((perf_counter() - started) * 1000)
        return ToolExecutionResult(ok=True, data=validated.model_dump(), latency_ms=elapsed)
    except Exception as e:
        elapsed = int((perf_counter() - started) * 1000)
        return ToolExecutionResult(ok=False, error=f"{type(e).__name__}: {e}", latency_ms=elapsed)
```

### `tools/__init__.py`

```python
# tools/__init__.py
```

Tool architecture rules in this design:

- One tool per file in `tools/` (single responsibility).
- Every tool exports one `TOOL_SPEC`.
- Inputs and outputs are validated with Pydantic per tool.
- `tools/registry.py` is the only place that discovers and executes tools.
- Discovery is pluggable via `module_roots` (e.g. core tools + domain tools).
- Tool descriptions are passed to sub-agents via `tool_catalog` in the task packet.
- `sub_agent.py` only binds allowed tool names and runs the agent loop.

---

## Step 10 — Create core/agent_harness/sub_agent.py

Create `core/agent_harness/sub_agent.py` with exactly this content:

```python
# sub_agent.py
# SubAgent: the harness wrapping one specialist agent's execution loop.
#
# Three-layer init:
#   Layer 1 — agent config    : from src/app registry (app-owned)
#   Layer 2 — task brief      : from supervisor output (dynamic, per-request)
#   Layer 3 — harness config  : from orchestrator (workspace, ids, limits)

import json
import shutil
import functools
import re
import os
from datetime import datetime, timezone
from typing import Any, AsyncIterator
from pathlib import Path
from pydantic import BaseModel
from pydantic_ai import Agent
from core.agent_harness.schemas import AgentEvent, AgentRunResult
from core.agent_harness.tools.registry import load_tool_registry, execute_tool

class SubAgent:

    def __init__(
        self,
        # Layer 1: from src/app registry
        agent_type:    str,
        system_prompt: str,
        allowed_tools: list[str],
        max_turns:     int,
        output_model:  type[BaseModel],
        # Layer 2: from supervisor output
        task_id:      str,
        task_brief:   dict,
        # Layer 3: from orchestrator
        session_id:   str,
        workspace:    Path,
        tool_module_roots: list[str] | None = None,
    ):
        self.agent_type    = agent_type
        self.system_prompt = system_prompt
        self.allowed_tools = allowed_tools
        self.max_turns     = max_turns  # treated as a max step budget
        self.task_id       = task_id
        self.task_brief    = task_brief
        self.session_id    = session_id
        self.workspace     = workspace
        self.output_model  = output_model
        self.tool_module_roots = tool_module_roots or ["core.agent_harness.tools"]
        self.tool_registry = load_tool_registry(self.tool_module_roots)
        self.input_dir     = self.workspace / "input"
        self.output_dir    = self.workspace / "output"
        self.scratch_dir   = self.workspace / "scratch"
        self.memory_file   = self.workspace / "memory.md"
        self.memory_pages_dir = self.workspace / "memory_pages"

        self._init_workspace()

    def _init_workspace(self) -> None:
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.input_dir.mkdir(exist_ok=True)
        self.output_dir.mkdir(exist_ok=True)
        self.scratch_dir.mkdir(exist_ok=True)
        self.memory_pages_dir.mkdir(exist_ok=True)
        if not self.memory_file.exists():
            self.memory_file.write_text(
                (
                    f"# Memory Index for {self.agent_type}\n\n"
                    "This file is an index of prior runs and memory pages.\n"
                    "Use it to decide whether to open specific memory pages or output artifacts.\n\n"
                    "## Entries\n"
                ),
                encoding="utf-8",
            )
        task_packet = self.input_dir / "task.json"
        task_packet.write_text(
            json.dumps(
                {
                    "task_id": self.task_id,
                    "session_id": self.session_id,
                    "agent_type": self.agent_type,
                    "task_brief": self.task_brief,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def _reset_scratch(self) -> None:
        if self.scratch_dir.exists():
            shutil.rmtree(self.scratch_dir)
        self.scratch_dir.mkdir(exist_ok=True)

    def _read_memory(self) -> str:
        if not self.memory_file.exists():
            return ""
        try:
            memory_text = self.memory_file.read_text(encoding="utf-8").strip()
            max_chars = 6000
            if len(memory_text) > max_chars:
                return memory_text[-max_chars:]
            return memory_text
        except Exception:
            return ""

    def _build_memory_page_name(self, timestamp: str) -> str:
        clean_stamp = timestamp.replace(":", "-")
        short_job = self.task_brief.get("job", "task")[:40].strip()
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", short_job).strip("-").lower() or "task"
        return f"{clean_stamp}-{slug}.md"

    def _wiki_link(self, path: Path) -> str:
        rel = path.relative_to(self.workspace).as_posix()
        if rel.endswith(".md"):
            rel = rel[:-3]
        return f"[[{rel}]]"

    def _update_memory(
        self,
        final_output: dict[str, Any],
        finish_reason: str,
        result_path: Path,
    ) -> None:
        timestamp = datetime.now(timezone.utc).isoformat()
        output_keys = ", ".join(sorted(final_output.keys())) if final_output else "(none)"
        task_summary = self.task_brief.get("job", "").strip() or "No task summary provided."
        page_name = self._build_memory_page_name(timestamp)
        page_path = self.memory_pages_dir / page_name
        page_link = self._wiki_link(page_path)
        output_rel_from_root = result_path.relative_to(self.workspace).as_posix()
        output_link_from_root = f"[`{output_rel_from_root}`]({output_rel_from_root})"
        index_rel_from_page = Path(os.path.relpath(self.memory_file, page_path.parent)).as_posix()
        output_rel_from_page = Path(os.path.relpath(result_path, page_path.parent)).as_posix()

        page_content = (
            f"# Memory Page: {self.task_id}\n\n"
            f"- timestamp: {timestamp}\n"
            f"- agent_type: {self.agent_type}\n"
            f"- task_summary: {task_summary}\n"
            f"- finish_reason: {finish_reason}\n"
            f"- output_keys: {output_keys}\n"
            f"- output_file: [`{output_rel_from_root}`]({output_rel_from_page})\n\n"
            "## Notes\n"
            f"- This run is indexed from [`memory.md`]({index_rel_from_page}).\n"
            f"- Quick index link: [[memory]].\n"
            f"- Open [`{output_rel_from_root}`]({output_rel_from_page}) only if it is relevant to the current task.\n"
        )
        page_path.write_text(page_content, encoding="utf-8")

        memory_entry = (
            f"\n### {timestamp} | {self.task_id}\n"
            f"- task_summary: {task_summary}\n"
            f"- finish_reason: {finish_reason}\n"
            f"- memory_page: {page_link}\n"
            f"- output_file: {output_link_from_root}\n"
        )
        with self.memory_file.open("a", encoding="utf-8") as memory_stream:
            memory_stream.write(memory_entry)

    def _build_prompt(self) -> str:
        return json.dumps({
            "task_id":      self.task_id,
            "session_id":   self.session_id,
            "job":          self.task_brief["job"],
            "focus_areas":  self.task_brief.get("focus_areas", []),
            "output_model": self.task_brief["output_model"],
            "task_context": self.task_brief.get("context", {}),
            "prior_memory": self._read_memory(),
            "memory_usage_guidance": (
                "Scan prior_memory first. If relevant, read memory_page/output_file paths "
                "from the index and include only task-relevant facts in your reasoning."
            ),
            "tool_catalog": {
                name: self.tool_registry[name].description
                for name in self.allowed_tools
                if name in self.tool_registry
            },
            "workspace":    str(self.workspace),
            "input_dir":    str(self.input_dir),
            "output_dir":   str(self.output_dir),
            "scratch_dir":  str(self.scratch_dir),
            "memory_file":  str(self.memory_file),
            "memory_pages_dir": str(self.memory_pages_dir),
            "constraints": [
                "Use only your own workspace paths.",
                "Use only task_context plus tool results as factual context.",
                "Write final artifacts to output_dir.",
                "Use scratch_dir for temporary files only.",
            ],
        }, indent=2)

    def _build_agent(self) -> Agent:
        agent = Agent(
            "openai:gpt-4o-mini",
            system_prompt=self.system_prompt,
            output_type=self.output_model,
            retries=1,
        )

        # Generic tool binding: tools are discovered from the tools package.
        for tool_name in self.allowed_tools:
            if tool_name not in self.tool_registry:
                raise KeyError(f"Tool '{tool_name}' is not registered in tools.registry")

            def _bind(name: str) -> None:
                spec = self.tool_registry[name]

                # The model sees tool selection guidance from _build_prompt()["tool_catalog"].
                @functools.wraps(spec.run)
                def _runner(**kwargs):
                    result = execute_tool(
                        registry=self.tool_registry,
                        allowed_tools=self.allowed_tools,
                        tool_name=name,
                        tool_input=kwargs,
                        agent_workspace=str(self.workspace),
                    )
                    if not result.ok:
                        raise RuntimeError(result.error or "tool execution failed")
                    return result.data

                agent.tool_plain(
                    _runner,
                    name=name,
                    description=spec.description,
                )

            _bind(tool_name)
        return agent

    def _all_messages_or(self, run_result: Any, fallback: list[Any]) -> list[Any]:
        all_messages = getattr(run_result, "all_messages", None)
        if callable(all_messages):
            try:
                return list(all_messages())
            except Exception:
                return fallback
        return fallback

    async def run_task_events(
        self,
        prior_messages: list[Any],
        task_input: str,
    ) -> AsyncIterator[AgentEvent]:
        # Stateless executor contract:
        # orchestrator supplies prior state + task input (from supervisor brief),
        # then this loop yields events + final done payload.
        yield AgentEvent(
            type="step.start",
            task_id=self.task_id,
            agent_type=self.agent_type,
            payload={"step": 1},
        )
        try:
            agent = self._build_agent()
            result = await agent.run(task_input, message_history=prior_messages)
            validated_output = result.output.model_dump()
            updated_messages = self._all_messages_or(result, prior_messages)

            yield AgentEvent(
                type="text.done",
                task_id=self.task_id,
                agent_type=self.agent_type,
                payload={"keys": list(validated_output.keys())},
            )
            yield AgentEvent(
                type="step.done",
                task_id=self.task_id,
                agent_type=self.agent_type,
                payload={"step": 1, "usage": getattr(result, "usage", None)},
            )
            final = AgentRunResult(
                output=validated_output,
                finish_reason="complete",
                steps_used=1,
                messages=updated_messages,
            )
            yield AgentEvent(
                type="done",
                task_id=self.task_id,
                agent_type=self.agent_type,
                payload=final.model_dump(),
            )
        except Exception as e:
            yield AgentEvent(
                type="error",
                task_id=self.task_id,
                agent_type=self.agent_type,
                payload={"error": f"{type(e).__name__}: {e}"},
            )
            final = AgentRunResult(output={}, finish_reason="error", steps_used=1, messages=prior_messages)
            yield AgentEvent(
                type="done",
                task_id=self.task_id,
                agent_type=self.agent_type,
                payload=final.model_dump(),
            )

    async def run_task(self) -> tuple[dict, int, str]:
        print(f"\n  [{self.agent_type.upper()} {self.task_id}] Starting")
        self._reset_scratch()
        final = AgentRunResult(output={}, finish_reason="error", steps_used=0, messages=[])
        async for event in self.run_task_events([], self._build_prompt()):
            if event.type == "error":
                print(f"  [{self.agent_type.upper()} {self.task_id}] Error: {event.payload['error']}")
            if event.type == "done":
                final = AgentRunResult.model_validate(event.payload)
        result_path = self.output_dir / "result.json"
        result_path.write_text(json.dumps(final.output, indent=2), encoding="utf-8")
        self._update_memory(final.output, final.finish_reason, result_path=result_path)
        print(f"  [{self.agent_type.upper()} {self.task_id}] Done (reason={final.finish_reason})")
        return final.output, final.steps_used, final.finish_reason

```

Loop contract in this design:

- `run_task_events(prior_messages, task_input)` is the stateless task execution API.
- `run_task()` is a convenience wrapper that consumes events and returns final output.
- `task_input` comes from supervisor/orchestrator task brief, not directly from the end user.
- It yields typed events (`step.start`, `text.done`, `step.done`, `error`, `done`).
- The final `done` event payload includes:
  - validated structured output
  - `finish_reason` (`complete`, `stopped`, `max_steps`, `error`)
  - updated `messages` history for the next turn

Per-agent workspace layout:

```
.agent_workspace/
  research-t_abc12345/
    input/
      task.json
    output/
      result.json
    scratch/
    memory_pages/
      2026-04-26T15-12-32.196795+00-00-estimate-a-realistic-budget-for-implemen.md
    memory.md
```

This folder lives in the project root (local to this repo).

- `input/` is what the agent receives from orchestrator/supervisor.
- `output/` stores final artifacts produced by that agent.
- `scratch/` is temporary and reset before each run.
- `memory.md` is an index of prior runs with markdown/wiki links.
- `memory_pages/` stores one page per run with short task summary + artifact links.
- Sub-agent reads `memory.md` before every task (`prior_memory`) and decides what to open.
- Path-based tools are blocked if they try to escape the agent workspace.

Memory scope note:

- With the current default (`workspace=workspace_root / f"{agent_type}-{task_id}"`), memory is scoped to that task workspace.
- If you want long-lived memory per agent across tasks, change workspace scoping (for example: `workspace_root / session_id / agent_type`).
- If `clear_agent_workspace_sessions()` runs at startup, all prior session/task memory is intentionally deleted before execution.

---

## Step 11 — Create core/agent_harness/orchestrator.py

Create `core/agent_harness/orchestrator.py` with exactly this content:

```python
# orchestrator.py
# Pure Python execution engine. No LLM judgment calls.
# Reads supervisor plan → creates tasks → spawns agents → synthesizes.

import uuid
import asyncio
from pathlib import Path
from typing import Callable, Any, Awaitable

from core.agent_harness.task_manager import TaskManager, TaskStatus
from core.agent_harness.synthesizer import default_synthesize_response

WORKSPACE_ROOT = Path(".agent_workspace").resolve()


class Orchestrator:

    def __init__(
        self,
        create_sub_agent: Callable[..., Any],
        synthesize_response: Callable[[str, list], Awaitable[str]] | None = None,
    ):
        self.task_manager = TaskManager()
        self.create_sub_agent = create_sub_agent
        self.synthesize_response = synthesize_response or default_synthesize_response

    async def execute(self, user_message: str, supervisor_plan: dict) -> str:
        session_id = f"sess_{uuid.uuid4().hex[:8]}"
        print(f"\n[Orchestrator] Session {session_id}")
        print(f"[Orchestrator] Strategy: {supervisor_plan['strategy']}")

        # Step 1: Register all tasks
        tasks = []
        for task_spec in supervisor_plan["tasks"]:
            task = self.task_manager.create(
                session_id = session_id,
                agent_type = task_spec["agent_type"],
                brief      = {
                    "job":          task_spec["job"],
                    "focus_areas":  task_spec.get("focus_areas", []),
                    "output_model": task_spec["output_model"],
                    "context":      task_spec.get("context", {}),
                },
            )
            tasks.append(task)

        # Step 2: Execute per strategy
        strategy = supervisor_plan.get("strategy", "parallel")
        if strategy == "parallel":
            await self._run_parallel(tasks, session_id)
        else:
            await self._run_sequential(tasks, session_id)

        # Step 3: Check results
        completed = [t for t in tasks if t.status == TaskStatus.COMPLETED]
        failed    = [t for t in tasks if t.status == TaskStatus.FAILED]

        if failed:
            print(f"[Orchestrator] {len(failed)} task(s) failed — using partial results")
        if not completed:
            return "I was unable to complete your request due to agent failures."

        # Step 4: Synthesize
        print(f"\n[Orchestrator] Synthesizing {len(completed)} result(s)...")
        return await self.synthesize_response(user_message, completed)

    async def _run_parallel(self, tasks, session_id: str) -> None:
        print(f"[Orchestrator] Spawning {len(tasks)} agents in parallel")
        coroutines = [self._run_one_task(task, session_id) for task in tasks]
        await asyncio.gather(*coroutines, return_exceptions=True)

    async def _run_sequential(self, tasks, session_id: str) -> None:
        print(f"[Orchestrator] Running {len(tasks)} agents sequentially")
        for task in tasks:
            await self._run_one_task(task, session_id)
            if task.status == TaskStatus.FAILED:
                print(f"[Orchestrator] Stopping sequence — {task.task_id} failed")
                break

    async def _run_one_task(self, task, session_id: str) -> None:
        self.task_manager.mark_running(task.task_id)
        try:
            agent = self.create_sub_agent(
                agent_type     = task.agent_type,
                task_id        = task.task_id,
                task_brief     = task.brief,
                session_id     = session_id,
                workspace_root = WORKSPACE_ROOT,
            )
            result, turns_used, finish_reason = await agent.run_task()
            self.task_manager.mark_completed(
                task_id       = task.task_id,
                result        = result,
                turns_used    = turns_used,
                finish_reason = finish_reason,
            )
        except TimeoutError as e:
            self.task_manager.mark_failed(task.task_id, str(e))
        except Exception as e:
            self.task_manager.mark_failed(task.task_id, f"{type(e).__name__}: {e}")
```

Synthesis behavior:

- `Orchestrator` always calls `self.synthesize_response(...)` after specialist tasks complete.
- If app code provides a custom synthesizer callback, that override is used.
- If no callback is provided, core falls back to `default_synthesize_response` from `core/agent_harness/synthesizer.py`.

---

## Step 11b — Create core/agent_harness/synthesizer.py

Create `core/agent_harness/synthesizer.py` with exactly this content:

```python
# synthesizer.py
# Core fallback synthesis for projects that do not inject an app synthesizer.

import json
from typing import Any


async def default_synthesize_response(user_message: str, completed_tasks: list[Any]) -> str:
    """Return a deterministic merged view of completed task outputs."""
    task_results: list[dict[str, Any]] = []
    for task in completed_tasks:
        result = getattr(task, "result", None)
        if not isinstance(result, dict):
            continue
        task_results.append(
            {
                "task_id": getattr(task, "task_id", None),
                "agent_type": getattr(task, "agent_type", None),
                "finish_reason": getattr(task, "finish_reason", None),
                "result": result,
            }
        )

    if not task_results:
        return (
            "No synthesizable task output was produced. "
            "No completed task contained a structured result payload."
        )

    payload = {
        "user_message": user_message,
        "synthesized_from": len(task_results),
        "task_results": task_results,
    }
    return json.dumps(payload, indent=2)
```

---

## Step 12 — Create src/app/main.py

Create `src/app/main.py` with exactly this content:

```python
# main.py
# Entry point.
#
# Flow:
#   user message
#     → Supervisor  (LLM #1): task decomposition
#     → Orchestrator (code) : creates tasks, spawns agents
#       → Research Agent (LLM #2, multi-turn)
#       → Analyst Agent  (LLM #3, multi-turn)
#     → Synthesizer (LLM #4): final response

import asyncio
import json
import os
import shutil
from importlib import import_module
from pathlib import Path
from dotenv import load_dotenv
from pydantic_ai import Agent
from core.agent_harness.supervisor import run_supervisor
from core.agent_harness.orchestrator import Orchestrator
from core.agent_harness.sub_agent import SubAgent

load_dotenv()


def _load_domain_registry_module():
    domain = (os.getenv("DEMO_DOMAIN", "research") or "research").strip().lower()
    module_path = f"src.app.domains.{domain}.agent_registry"
    try:
        module = import_module(module_path)
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            f"Unknown DEMO_DOMAIN='{domain}'. Expected a module at {module_path}."
        ) from exc

    for required_name in ("get_agent_registry", "get_supervisor_catalog", "get_output_model_map"):
        if not hasattr(module, required_name):
            raise RuntimeError(
                f"Domain module {module_path} is missing required symbol: {required_name}"
            )
    return domain, module


def clear_agent_workspace_sessions(workspace_root: Path = Path(".agent_workspace").resolve()) -> None:
    # Safety guard: only allow cleaning the expected workspace folder.
    if workspace_root.name != ".agent_workspace":
        raise ValueError(f"Refusing to clear unexpected workspace path: {workspace_root}")

    workspace_root.mkdir(parents=True, exist_ok=True)
    removed_count = 0
    for child in workspace_root.iterdir():
        if child.is_dir():
            shutil.rmtree(child, ignore_errors=False)
            removed_count += 1
        elif child.is_file():
            child.unlink()
    print(f"[Startup] Cleared {removed_count} session workspace(s) in {workspace_root}")


async def handle_request(user_message: str, context: dict | None = None) -> str:
    domain, registry_module = _load_domain_registry_module()
    domain_specs = getattr(registry_module, "AGENT_SPECS", {})
    tool_module_roots = getattr(registry_module, "TOOL_MODULES", ["core.agent_harness.tools"])
    agent_registry = registry_module.get_agent_registry()
    supervisor_catalog = registry_module.get_supervisor_catalog()
    output_models = registry_module.get_output_model_map()

    print("=" * 60)
    print(f"DOMAIN: {domain}")
    print(f"USER: {user_message}")
    print("=" * 60)

    plan = await run_supervisor(
        user_message=user_message,
        available_agents=supervisor_catalog,
        context=context,
    )

    def create_sub_agent(
        agent_type: str,
        task_id: str,
        task_brief: dict,
        session_id: str,
        workspace_root,
    ) -> SubAgent:
        spec = agent_registry[agent_type]
        return SubAgent(
            agent_type=agent_type,
            system_prompt=spec["system_prompt"],
            allowed_tools=spec["tools"],
            max_turns=spec["max_turns"],
            output_model=output_models[task_brief["output_model"]],
            task_id=task_id,
            task_brief=task_brief,
            session_id=session_id,
            workspace=workspace_root / f"{agent_type}-{task_id}",
            tool_module_roots=tool_module_roots,
        )

    async def synthesize_response(user_message: str, completed_tasks: list) -> str:
        valid_tasks = [
            t for t in completed_tasks
            if getattr(t, "finish_reason", None) == "complete"
            and isinstance(getattr(t, "result", None), dict)
            and bool(t.result)
        ]
        if not valid_tasks:
            return (
                "I could not produce a reliable final answer because no sub-agent returned "
                "validated findings. Please rerun after fixing sub-agent errors."
            )

        spec = domain_specs["synthesizer"]
        sections = []
        for task in valid_tasks:
            sections.append(
                f"=== {task.agent_type.upper()} AGENT FINDINGS ===\n"
                f"{json.dumps(task.result, indent=2)}"
            )
        synthesis_input = (
            f"User question: {user_message}\n\n"
            + "\n\n".join(sections)
            + "\n\nSynthesize into a final executive-level response."
        )
        synthesis_agent = Agent(
            "openai:gpt-4o-mini",
            system_prompt=spec["system_prompt"],
            output_type=str,
        )
        result = await synthesis_agent.run(synthesis_input)
        return result.output

    synthesis_callback = synthesize_response if "synthesizer" in domain_specs else None
    orchestrator = Orchestrator(
        create_sub_agent=create_sub_agent,
        synthesize_response=synthesis_callback,
    )
    response = await orchestrator.execute(user_message, plan)

    print("\n" + "=" * 60)
    print("FINAL RESPONSE:")
    print("=" * 60)
    print(response)
    return response


if __name__ == "__main__":
    clear_agent_workspace_sessions()
    asyncio.run(
        handle_request(
            user_message = (
                "We're a mid-size logistics company. "
                "What AI tools should we prioritize this year, "
                "and what's a realistic budget to get started?"
            ),
            context = {
                "industry":     "logistics",
                "company_size": "mid-size (200-500 employees)",
            }
        )
    )
```

---

## Step 13 — Verify the file structure

Run this and confirm top-level + tool module files exist:

```bash
ls -la core/agent_harness/*.py core/agent_harness/tools/*.py src/app/*.py
# Should show:
# core/agent_harness/schemas.py
# core/agent_harness/task_manager.py
# core/agent_harness/supervisor.py
# core/agent_harness/sub_agent.py
# core/agent_harness/synthesizer.py
# core/agent_harness/orchestrator.py
# core/__init__.py
# core/agent_harness/__init__.py
# core/agent_harness/tools/__init__.py
# core/agent_harness/tools/base.py
# core/agent_harness/tools/registry.py
# core/agent_harness/tools/_shared.py
# core/agent_harness/tools/web_search.py
# core/agent_harness/tools/web_fetch.py
# core/agent_harness/tools/calculator.py
# src/__init__.py
# src/app/__init__.py
# src/app/schemas.py
# src/app/agent_registry.py
# src/app/main.py
# src/app/domains/__init__.py
# src/app/domains/research/__init__.py
# src/app/domains/research/schemas.py
# src/app/domains/research/agent_registry.py
# src/app/domains/music/__init__.py
# src/app/domains/music/tools/__init__.py
```

---

## Step 14 — Run it

```bash
python -m src.app.main
```

Expected output sequence:

```
[Startup] Cleared 2 session workspace(s) in /.../.agent_workspace

============================================================
USER: We're a mid-size logistics company...
============================================================

[Supervisor] Analyzing request...
[Supervisor] Plan: strategy=parallel, tasks=2
  Task 1: agent=research | job=Find top AI tools adopted in logistics...
  Task 2: agent=analyst  | job=Estimate realistic AI budget...

[Orchestrator] Session sess_xxxxxxxx
[Orchestrator] Strategy: parallel
[TaskManager] Created  t_xxxxxxxx → agent=research
[TaskManager] Created  t_yyyyyyyy → agent=analyst
[TaskManager] Running  t_xxxxxxxx
[TaskManager] Running  t_yyyyyyyy

  [RESEARCH t_xxxxxxxx] Starting
  [ANALYST  t_yyyyyyyy] Starting
  [RESEARCH t_xxxxxxxx]   → (tool calls based on allowed_tools)
  [ANALYST  t_yyyyyyyy]   → (tool calls based on allowed_tools)
  [RESEARCH t_xxxxxxxx] Done (reason=complete)
  [ANALYST  t_yyyyyyyy] Done (reason=complete)

[TaskManager] Done     t_xxxxxxxx (1 steps, reason=complete)
[TaskManager] Done     t_yyyyyyyy (1 steps, reason=complete)

[Orchestrator] Synthesizing 2 result(s)...

============================================================
FINAL RESPONSE:
============================================================
[Executive summary here]
```

---

## Replacing Simulated Tools With Real Ones

Each tool file under `tools/` is a stub. To use real APIs, replace only the `run(...)` function body in each tool file.

**WebSearch** — replace `run(...)` in `tools/web_search.py`:
```python
def run(query: str) -> dict:
    import httpx
    r = httpx.post(
        "https://api.tavily.com/search",
        json={"query": query, "api_key": os.environ["TAVILY_API_KEY"]},
        timeout=10,
    )
    return {"results": r.json().get("results", [])}
```

**WebFetch** — replace `run(...)` in `tools/web_fetch.py`:
```python
def run(url: str) -> dict:
    import httpx
    r = httpx.get(url, timeout=10, follow_redirects=True)
    return {"url": url, "content": r.text[:4000]}
```

**Calculator** — replace `run(...)` in `tools/calculator.py` with your real budget logic.

---

## Adding a New Agent Type

1. Add a new entry to `AGENT_SPECS` in the selected domain registry (e.g. `src/app/domains/research/agent_registry.py`)
2. Add/update its output schema in the selected domain schema module (e.g. `src/app/domains/research/schemas.py`)
3. Set `output_model_key` in that agent spec
4. Add the key→class mapping in `OUTPUT_MODELS` in the selected domain registry
5. Create one file per tool in `core/agent_harness/tools/` and expose a `TOOL_SPEC` in each
6. Ensure the new agent's tool names match `TOOL_SPEC.name`
7. Ensure the helper functions (`get_supervisor_catalog`, `get_output_model_map`) include it

For domain-specific tools, add tool modules under `src/app/domains/<domain>/tools/` and include that package in the domain's `TOOL_MODULES` list.

No changes needed to core harness internals (`core/agent_harness/sub_agent.py`, `core/agent_harness/orchestrator.py`, `core/agent_harness/task_manager.py`).

---

## Common Errors

| Error | Cause | Fix |
|---|---|---|
| `AuthenticationError` | Missing or invalid API key | Check `.env` has `OPENAI_API_KEY` set |
| `KeyError: '<agent_type>'` | Agent type not in selected domain registry | Add entry to `src/app/domains/<domain>/agent_registry.py` |
| `ValidationError` | Model output failed Pydantic validation | Tighten prompts or relax your output model fields |
| `TimeoutError` or `finish_reason=max_steps` | Agent loop exceeded step budget | Increase `max_turns` (step budget) or narrow the task brief |
| `PermissionError: ... escapes agent workspace` | Tool tried to access files outside its sandbox | Use paths under that agent's workspace only |
| `ModuleNotFoundError: pydantic_ai` | Venv not activated | Run `source venv/bin/activate` |

---

## Python Version

Requires Python 3.10+ (uses `str | None` union syntax and `match` compatibility).

Check: `python --version`
