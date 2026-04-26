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
__AGENT_CATALOG__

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


async def run_supervisor(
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
        system_prompt=SUPERVISOR_SYSTEM_PROMPT_TEMPLATE.replace("__AGENT_CATALOG__", agent_catalog),
        output_type=SupervisorPlan,
    )

    result = await supervisor_agent.run(
        f"User request: {user_message}{context_str}\n\nProduce the task plan."
    )
    plan = result.output.model_dump()

    print(f"[Supervisor] Plan: strategy={plan['strategy']}, tasks={len(plan['tasks'])}")
    for i, t in enumerate(plan["tasks"]):
        print(f"  Task {i+1}: agent={t['agent_type']} | job={t['job'][:60]}...")

    return plan
