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
