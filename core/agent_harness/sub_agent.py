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

