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


def _default_demo_payload(domain: str) -> tuple[str, dict]:
    if domain == "music":
        return (
            "My lead vocal sounds harsh and uneven. Suggest a clean plugin chain and starter settings.",
            {
                "project_type": "pop mix",
                "target": "clear and natural lead vocal",
            },
        )
    return (
        "We're a mid-size logistics company. What AI tools should we prioritize this year, "
        "and what's a realistic budget to get started?",
        {
            "industry": "logistics",
            "company_size": "mid-size (200-500 employees)",
        },
    )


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
    domain_name, _ = _load_domain_registry_module()
    demo_user_message, demo_context = _default_demo_payload(domain_name)
    clear_agent_workspace_sessions()
    asyncio.run(
        handle_request(
            user_message=demo_user_message,
            context=demo_context,
        )
    )
