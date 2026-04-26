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
