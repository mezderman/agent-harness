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
